# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Repair issues: stations that stop publishing or leave the ARPAV registry.

Two kinds of Repairs issue exist for a hydrometric entry, both for one station
(and a third one for a weather entry, see below):

* ``hydro_station_silent_{entry_id}_{station_id}``: the station file was read
  successfully and the newest valid level sample kept (from this or an earlier
  file, whatever is wrong with the current one) is older than
  ``REPAIR_SILENT_HOURS``, or there is none at all. A failed request (ARPAV unreachable, back-off) never
  raises it: the unavailable entity already says so.
* ``hydro_station_removed_{entry_id}_{station_id}``: the station is not in the
  ARPAV registry any more. The registry is read once a day with a timer of its
  own, and only a registry that still lists stations of the river is believed.

Both are fixable: the fix flow removes the station from the entry.

``weather_station_silent_{entry_id}`` belongs to a weather entry: the station
answers with no usable observation (the ``no_station_data`` failure of the
coordinator, so a network error never raises it) or its newest observation is
older than ``WEATHER_SILENT_HOURS``. It cannot be fixed from the Repairs page:
the description points to Reconfigure.

The issues carry no personal data, only the station, the river or the
municipality and a timestamp.
"""

from __future__ import annotations

import logging
import zlib
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import aiohttp
from homeassistant import data_entry_flow
from homeassistant.components.repairs import RepairsFlow
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_time_change, async_track_time_interval
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util

from . import hydro
from .const import (
    CONF_HYDRO_AXIS_CEILING,
    CONF_HYDRO_RIVER,
    CONF_HYDRO_STATIONS,
    DOMAIN,
    SOURCE_STATION,
)
from .hydro_coordinator import async_fetch_registry
from .hydro_topology import station_key

if TYPE_CHECKING:
    from .coordinator import ArpaVenetoDataUpdateCoordinator
    from .hydro_coordinator import HydroCoordinator, HydroStationState

_LOGGER = logging.getLogger(__name__)

# a station file covers the last 2-3 days, so beyond this the age of the newest
# sample cannot be measured any more and "no valid sample in the file" fires
REPAIR_SILENT_HOURS = 72

# once a day, at a time of its own (not the history archive job, which only
# exists when the option is on)
REGISTRY_CHECK_HOUR = 4
REGISTRY_CHECK_MINUTE = 40
# each entry reads the registry at its own stable offset (up to this many seconds
# after the base time), so that N entries do not send N requests in the same second
REGISTRY_CHECK_SPREAD_SECONDS = 1200


def registry_check_time(entry_id: str) -> tuple[int, int, int]:
    """Return the (hour, minute, second) of the daily registry read of an entry."""
    offset = zlib.crc32(entry_id.encode()) % REGISTRY_CHECK_SPREAD_SECONDS
    minutes, seconds = divmod(offset, 60)
    return REGISTRY_CHECK_HOUR, REGISTRY_CHECK_MINUTE + minutes, seconds

ISSUE_HYDRO_SILENT = "hydro_station_silent"
ISSUE_HYDRO_REMOVED = "hydro_station_removed"
HYDRO_ISSUE_PREFIXES = (ISSUE_HYDRO_SILENT, ISSUE_HYDRO_REMOVED)

# a weather station publishes every few minutes: a day without news is abnormal
WEATHER_SILENT_HOURS = 24
ISSUE_WEATHER_SILENT = "weather_station_silent"
# Home Assistant does not notify the listeners of two consecutive failures, so a
# station that turns from a network error into no data would never be noticed:
# the issue is also evaluated on a timer (no request, only what is in memory)
WEATHER_REEVALUATE_INTERVAL = timedelta(minutes=5)
# the translation key of the coordinator failure raised when the station has no data
NO_STATION_DATA = "no_station_data"

# translation keys of the silent issue: the file has old samples, or none at all
TRANSLATION_SILENT = "hydro_station_silent"
TRANSLATION_NO_SAMPLES = "hydro_station_no_samples"
TRANSLATION_REMOVED = "hydro_station_removed"

# statuses of an acquisition that reached the server and read a file
_READ_STATUSES = frozenset({"ok", "older_observation", "no_valid_samples", "no_level_series"})


def hydro_issue_id(kind: str, entry_id: str, station_id: str) -> str:
    """Return the issue ID of a station of an entry."""
    return f"{kind}_{entry_id}_{station_id}"


def weather_issue_id(entry_id: str) -> str:
    """Return the issue ID of a weather entry."""
    return f"{ISSUE_WEATHER_SILENT}_{entry_id}"


def _issue_ids(hass: HomeAssistant, entry_id: str, kind: str) -> list[str]:
    """Return the IDs of the issues of one kind that exist for an entry."""
    prefix = f"{kind}_{entry_id}_"
    return [issue_id for domain, issue_id in ir.async_get(hass).issues
            if domain == DOMAIN and issue_id.startswith(prefix)]


def _station_of(issue_id: str, kind: str, entry_id: str) -> str:
    return issue_id.removeprefix(f"{kind}_{entry_id}_")


@callback
def async_delete_entry_issues(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete every Repairs issue of an entry (the entry is being removed)."""
    ir.async_delete_issue(hass, DOMAIN, weather_issue_id(entry.entry_id))
    for kind in HYDRO_ISSUE_PREFIXES:
        for issue_id in _issue_ids(hass, entry.entry_id, kind):
            ir.async_delete_issue(hass, DOMAIN, issue_id)


@callback
def _async_delete_deselected_issues(
    hass: HomeAssistant, entry: ConfigEntry, selected: set[str],
) -> None:
    """Delete the issues of the stations the user deselected."""
    for kind in HYDRO_ISSUE_PREFIXES:
        for issue_id in _issue_ids(hass, entry.entry_id, kind):
            if station_key(_station_of(issue_id, kind, entry.entry_id)) not in selected:
                ir.async_delete_issue(hass, DOMAIN, issue_id)


def _issue_data(
    entry: ConfigEntry, station_id: str, last_seen: str | None = None,
) -> dict[str, str | int | float | None]:
    """Return what the fix flow needs: the entry, the station and the text of the issue."""
    return {"entry_id": entry.entry_id, "station_id": station_id, "last_seen": last_seen}


def _placeholders(entry: ConfigEntry, meta: dict) -> dict[str, str]:
    return {"station": meta.get("name") or meta["id"],
            "river": entry.data.get(CONF_HYDRO_RIVER) or ""}


@callback
def _async_evaluate_silent(
    hass: HomeAssistant, entry: ConfigEntry, state: HydroStationState,
) -> None:
    """Create or delete the silent-station issue of one station."""
    if state.acquisition_status not in _READ_STATUSES:
        # fetch_error / backoff: ARPAV was not reached, nothing is known about the station
        return

    meta = state.meta
    issue_id = hydro_issue_id(ISSUE_HYDRO_SILENT, entry.entry_id, meta["id"])
    # whatever is wrong with the file, the judge is the newest valid sample kept
    last = hydro.last_valid_sample(state.series)
    now = dt_util.utcnow()
    placeholders = _placeholders(entry, meta)

    if last is not None and now - last.observed_at <= timedelta(hours=REPAIR_SILENT_HOURS):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return

    if last is None:
        translation_key = TRANSLATION_NO_SAMPLES
    else:
        translation_key = TRANSLATION_SILENT
        placeholders["last_seen"] = dt_util.as_local(last.observed_at).strftime("%Y-%m-%d %H:%M")
    ir.async_create_issue(
        hass, DOMAIN, issue_id,
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=translation_key,
        translation_placeholders=placeholders,
        learn_more_url=hydro.station_url(meta.get("link"), meta["id"]),
        data=_issue_data(entry, meta["id"], placeholders.get("last_seen")),
    )


@callback
def _async_evaluate_hydro(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: HydroCoordinator,
) -> None:
    """Evaluate the silent-station issue of every selected station."""
    for state in (coordinator.data or {}).values():
        _async_evaluate_silent(hass, entry, state)


async def async_check_registry(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: HydroCoordinator,
) -> None:
    """Create or delete the removed-station issues from the ARPAV registry."""
    try:
        registry = await async_fetch_registry(hass)
    except (aiohttp.ClientError, TimeoutError, hydro.HydroParseError) as err:
        # a registry that cannot be read says nothing about the stations
        _LOGGER.debug("Unable to read the ARPAV registry for the Repairs check: %s", err)
        return

    river = entry.data.get(CONF_HYDRO_RIVER)
    listed = {station_key(s.station_id) for s in registry if s.river == river}
    if not listed:
        # the river itself is gone or the document is incomplete: believe nothing
        _LOGGER.debug("The ARPAV registry lists no station of %s: Repairs check skipped", river)
        return

    for meta in coordinator.stations:
        issue_id = hydro_issue_id(ISSUE_HYDRO_REMOVED, entry.entry_id, meta["id"])
        if station_key(meta["id"]) in listed:
            ir.async_delete_issue(hass, DOMAIN, issue_id)
            continue
        ir.async_create_issue(
            hass, DOMAIN, issue_id,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=TRANSLATION_REMOVED,
            translation_placeholders=_placeholders(entry, meta),
            data=_issue_data(entry, meta["id"]),
        )


@callback
def async_setup_hydro_repairs(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: HydroCoordinator,
) -> None:
    """Watch the stations of a hydrometric entry (called after the first refresh)."""
    selected = {station_key(meta["id"]) for meta in coordinator.stations}
    _async_delete_deselected_issues(hass, entry, selected)

    @callback
    def _updated() -> None:
        _async_evaluate_hydro(hass, entry, coordinator)

    # the first refresh ran before any listener existed: evaluate now, then on every update
    _async_evaluate_hydro(hass, entry, coordinator)
    entry.async_on_unload(coordinator.async_add_listener(_updated))

    async def _check_registry(_now=None) -> None:
        await async_check_registry(hass, entry, coordinator)

    hour, minute, second = registry_check_time(entry.entry_id)
    entry.async_on_unload(async_track_time_change(
        hass, _check_registry, hour=hour, minute=minute, second=second))


def _newest_observation(data: dict | None) -> datetime | None:
    """Return the time of the newest observation of the station itself, if any."""
    newest = None
    for provenance in ((data or {}).get("sources") or {}).values():
        if provenance.source != SOURCE_STATION or not provenance.observed_at:
            continue
        try:
            observed = datetime.fromisoformat(provenance.observed_at)
        except ValueError:
            continue
        if observed.tzinfo is None:
            continue
        if newest is None or observed > newest:
            newest = observed
    return newest


@callback
def async_evaluate_weather(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: ArpaVenetoDataUpdateCoordinator,
) -> None:
    """Create or delete the silent-station issue of a weather entry."""
    issue_id = weather_issue_id(entry.entry_id)
    if coordinator.last_update_success:
        newest = _newest_observation(coordinator.data)
        if newest is None or dt_util.utcnow() - newest <= timedelta(hours=WEATHER_SILENT_HOURS):
            ir.async_delete_issue(hass, DOMAIN, issue_id)
            return
    else:
        error = coordinator.last_exception
        if not (isinstance(error, UpdateFailed) and error.translation_key == NO_STATION_DATA):
            # the network, the server or the back-off: nothing is known about the station
            return

    ir.async_create_issue(
        hass, DOMAIN, issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_WEATHER_SILENT,
        translation_placeholders={
            "station": entry.data.get("station_name") or str(entry.data.get("station_id"))},
    )


@callback
def async_setup_weather_repairs(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: ArpaVenetoDataUpdateCoordinator,
) -> None:
    """Watch the station of a weather entry (called after the first refresh)."""

    @callback
    def _updated() -> None:
        async_evaluate_weather(hass, entry, coordinator)

    @callback
    def _tick(_now: datetime) -> None:
        async_evaluate_weather(hass, entry, coordinator)

    async_evaluate_weather(hass, entry, coordinator)
    entry.async_on_unload(coordinator.async_add_listener(_updated))
    entry.async_on_unload(async_track_time_interval(hass, _tick, WEATHER_REEVALUATE_INTERVAL))


class HydroStationRemoveFlow(RepairsFlow):
    """Remove a station from its hydrometric entry."""

    def __init__(self, entry_id: str, station_id: str, last_seen: str | None = None) -> None:
        """Remember what to remove, and the text the issue showed."""
        self._entry_id = entry_id
        self._station_id = station_id
        self._last_seen = last_seen or ""

    async def async_step_init(
        self, user_input: dict[str, str] | None = None,
    ) -> data_entry_flow.FlowResult:
        """Start the flow: it only has a confirmation step."""
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, str] | None = None,
    ) -> data_entry_flow.FlowResult:
        """Ask for confirmation, then update the options of the entry."""
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry is None:
            return self.async_abort(reason="entry_not_found")

        key = station_key(self._station_id)
        stations = entry.options.get(CONF_HYDRO_STATIONS, [])
        remaining = [meta for meta in stations if station_key(meta["id"]) != key]
        if not remaining:
            # an entry cannot be empty (the options forbid it): nothing is changed
            return self.async_abort(reason="last_station")

        if user_input is None:
            meta = next((m for m in stations if station_key(m["id"]) == key), None)
            return self.async_show_form(
                step_id="confirm",
                description_placeholders={
                    **_placeholders(entry, meta or {"id": self._station_id}),
                    "last_seen": self._last_seen},
            )

        options = {**entry.options, CONF_HYDRO_STATIONS: remaining}
        ceilings = entry.options.get(CONF_HYDRO_AXIS_CEILING)
        if ceilings:
            options[CONF_HYDRO_AXIS_CEILING] = {
                station_id: value for station_id, value in ceilings.items()
                if station_key(station_id) != key}
        # the entry reloads on an options update, and the setup deletes the issues
        # of the stations that are no longer selected
        self.hass.config_entries.async_update_entry(entry, options=options)
        return self.async_create_entry(data={})


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """Create the fix flow of a hydrometric station issue."""
    if not data or not data.get("entry_id") or not data.get("station_id"):
        raise ValueError(f"The issue {issue_id} has no station to fix")
    return HydroStationRemoveFlow(
        str(data["entry_id"]), str(data["station_id"]), data.get("last_seen") or None)
