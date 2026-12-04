# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Home Assistant tests of the Repairs issues (Gold rule ``repair-issues``)."""

import pathlib
import re
from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch

import aiohttp
import pytest

pytest.importorskip("fcntl")  # Home Assistant tests need a POSIX system
pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.config_entries import ConfigEntryState  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from homeassistant.helpers import issue_registry as ir  # noqa: E402
from homeassistant.setup import async_setup_component  # noqa: E402
from homeassistant.util import dt as dt_util  # noqa: E402
from pytest_homeassistant_custom_component.common import async_fire_time_changed  # noqa: E402

from custom_components.arpav_meteo_idro import hydro, hydro_coordinator, repairs  # noqa: E402
from custom_components.arpav_meteo_idro.provenance import Provenance  # noqa: E402
from custom_components.arpav_meteo_idro.const import (  # noqa: E402
    CONF_HYDRO_AXIS_CEILING,
    CONF_HYDRO_STATIONS,
    DOMAIN,
)

from .helpers import load_json  # noqa: E402
from .test_hydro_ha import NOW, REGISTRY, STATIONS, _entry  # noqa: E402
from .test_weather_entry import (  # noqa: E402
    _arpav_now,
    _shifted,
    api,  # noqa: F401  the fixture serving the ARPAV and METAR payloads
)
from .test_weather_entry import _entry as _weather_entry  # noqa: E402

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
FILES = {name: (FIXTURES / name).read_bytes() for name in ("0287.xml", "0333.xml", "0334.xml")}
THRESHOLD = timedelta(hours=repairs.REPAIR_SILENT_HOURS)


def _serve(mock, registry=REGISTRY, failing=()):
    """Serve the ARPAV fixtures (the station files in ``failing`` raise a client error)."""
    mock.clear_requests()
    if isinstance(registry, Exception):
        mock.get(hydro.REGISTRY_URL, exc=registry)
    else:
        mock.get(hydro.REGISTRY_URL, content=registry)
    for name, content in FILES.items():
        if name in failing:
            mock.get(f"{hydro.XML_BASE}/{name}", exc=aiohttp.ClientError("unreachable"))
        else:
            mock.get(f"{hydro.XML_BASE}/{name}", content=content)


@pytest.fixture
def arpav(aioclient_mock):
    """Serve the ARPAV fixtures."""
    _serve(aioclient_mock)
    return aioclient_mock


def _registry_without(predicate):
    """Return the registry fixture keeping only the stations for which ``predicate`` holds."""
    blocks = re.findall(rb"<STAZIONE>.*?</STAZIONE>", REGISTRY, re.DOTALL)
    kept = b"".join(block for block in blocks if predicate(block))
    assert kept != b"".join(blocks)
    return b'<?xml version="1.0" encoding="ISO-8859-1"?>\n<METEOGRAMMI>' + kept + b"</METEOGRAMMI>"


def _issue(hass, kind, entry, station_id):
    return ir.async_get(hass).async_get_issue(DOMAIN, repairs.hydro_issue_id(kind, entry.entry_id, station_id))


def _issues(hass, kind=None):
    return {issue_id for domain, issue_id in ir.async_get(hass).issues
            if domain == DOMAIN and (kind is None or issue_id.startswith(kind))}


async def _setup(hass, freezer, at=NOW, **options):
    if at is not None:
        freezer.move_to(at)
    entry = _entry(**options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _newest(entry, station_id):
    return entry.runtime_data.coordinator.data[station_id].reading.observed_at


async def _refresh(hass, entry, freezer, at):
    freezer.move_to(at)
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()


async def _check_registry(hass, freezer, entry):
    """Let the daily registry timer of the entry fire."""
    hour, minute, second = repairs.registry_check_time(entry.entry_id)
    due = (dt_util.now() + timedelta(days=1)).replace(hour=hour, minute=minute, second=second, microsecond=0)
    freezer.move_to(due)
    async_fire_time_changed(hass, due)
    await hass.async_block_till_done()


# --------------------------------------------------------------------------
# silent stations
# --------------------------------------------------------------------------

async def test_no_issue_while_the_newest_sample_is_recent(enable_custom_integrations, hass, arpav, freezer):
    """A healthy station has no issue, also just inside the threshold."""
    entry = await _setup(hass, freezer)
    assert _issues(hass) == set()

    await _refresh(hass, entry, freezer, _newest(entry, "333") + THRESHOLD - timedelta(minutes=1))
    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333") is None


async def test_issue_after_the_threshold_and_deleted_on_recovery(enable_custom_integrations, hass, arpav, freezer):
    """The issue appears when the newest valid sample is older than 72 hours and goes with a recent one."""
    entry = await _setup(hass, freezer)
    observed = _newest(entry, "333")

    await _refresh(hass, entry, freezer, observed + THRESHOLD + timedelta(minutes=1))
    issue = _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333")
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.is_fixable is True
    assert issue.translation_key == repairs.TRANSLATION_SILENT
    assert issue.translation_placeholders["station"] == "Bacchiglione a Vicenza"
    assert issue.translation_placeholders["river"] == "Bacchiglione"
    assert "last_seen" in issue.translation_placeholders
    assert issue.learn_more_url == hydro.station_url("0333.xml", "333")
    assert issue.data == {"entry_id": entry.entry_id, "station_id": "333",
                          "last_seen": issue.translation_placeholders["last_seen"]}

    # a recent sample (the clock goes back to where the file is current) clears it
    await _refresh(hass, entry, freezer, NOW)
    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333") is None


async def test_issue_is_there_right_after_setup(enable_custom_integrations, hass, arpav, freezer):
    """The first refresh runs before any listener exists: the setup evaluates once."""
    entry = await _setup(hass, freezer, at=NOW + THRESHOLD + timedelta(hours=1))
    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333") is not None


async def test_no_issue_on_fetch_errors_or_backoff(enable_custom_integrations, hass, arpav, freezer):
    """An unreachable server says nothing about the station, and a standing issue is kept."""
    entry = await _setup(hass, freezer)
    late = _newest(entry, "333") + THRESHOLD + timedelta(hours=1)

    _serve(arpav, failing=("0333.xml",))
    await _refresh(hass, entry, freezer, late)
    assert entry.runtime_data.coordinator.data["333"].acquisition_status == "fetch_error"
    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333") is None

    # the second failure starts the back-off: still no issue
    await _refresh(hass, entry, freezer, late + timedelta(minutes=5))
    await _refresh(hass, entry, freezer, late + timedelta(minutes=10))
    assert entry.runtime_data.coordinator.data["333"].acquisition_status in ("fetch_error", "backoff")
    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333") is None

    # once ARPAV answers, the old file raises it, and a later error does not clear it
    _serve(arpav)
    await _refresh(hass, entry, freezer, late + timedelta(minutes=45))
    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333") is not None
    _serve(arpav, failing=("0333.xml",))
    await _refresh(hass, entry, freezer, late + timedelta(hours=2))
    assert entry.runtime_data.coordinator.data["333"].acquisition_status in ("fetch_error", "backoff")
    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333") is not None


def _broken(initial, empty):
    """Return the data of a file without a level series, or with only sentinels."""
    if empty == "no_level_series":
        return replace(initial.data, series=[])
    return replace(initial.data, series=[replace(initial.series, samples=[
        replace(initial.series.samples[-1], value=None, raw=">>")])])


@pytest.mark.parametrize("empty", ["no_level_series", "no_valid_samples"])
async def test_a_defective_file_is_judged_on_the_last_valid_sample_kept(
    enable_custom_integrations, hass, arpav, freezer, empty,
):
    """A defective file after a good one raises no issue while the kept sample is recent, one when it is old."""
    entry = await _setup(hass, freezer)
    coordinator = entry.runtime_data.coordinator
    initial = coordinator.data["333"]
    broken = _broken(initial, empty)
    healthy = {key: state.data for key, state in coordinator.data.items()}

    async def fetch(meta):
        return broken if meta["id"] == "333" else healthy[meta["id"]]

    with patch.object(coordinator, "_async_fetch_station", side_effect=fetch):
        await _refresh(hass, entry, freezer, NOW + timedelta(minutes=10))
        assert coordinator.data["333"].acquisition_status == empty
        # the sample kept is recent: nothing to report yet
        assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333") is None

        # the kept sample is older than the threshold: the issue says since when
        await _refresh(hass, entry, freezer, _newest(entry, "333") + THRESHOLD + timedelta(minutes=1))
        assert coordinator.data["333"].acquisition_status == empty
        issue = _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333")
        assert issue is not None
        assert issue.translation_key == repairs.TRANSLATION_SILENT
        assert "last_seen" in issue.translation_placeholders

    # the station publishes again (the clock goes back to where the file is current)
    coordinator.data["333"].next_retry_at = None
    await _refresh(hass, entry, freezer, NOW)
    assert coordinator.data["333"].acquisition_status == "ok"
    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333") is None


@pytest.mark.parametrize("empty", ["no_level_series", "no_valid_samples"])
async def test_issue_when_no_valid_sample_was_ever_kept(
    enable_custom_integrations, hass, arpav, freezer, empty,
):
    """Without any valid sample kept (the first file is already defective), the issue is raised at once."""
    probe = await _setup(hass, freezer)
    initial = probe.runtime_data.coordinator.data["333"]
    broken = _broken(initial, empty)
    healthy = {key: state.data for key, state in probe.runtime_data.coordinator.data.items()}
    assert await hass.config_entries.async_unload(probe.entry_id)
    assert await hass.config_entries.async_remove(probe.entry_id)
    await hass.async_block_till_done()

    async def fetch(self, meta):
        return broken if meta["id"] == "333" else healthy[meta["id"]]

    with patch.object(hydro_coordinator.HydroCoordinator, "_async_fetch_station", fetch):
        entry = await _setup(hass, freezer)
    assert entry.runtime_data.coordinator.data["333"].acquisition_status == empty
    issue = _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333")
    assert issue is not None
    assert issue.translation_key == repairs.TRANSLATION_NO_SAMPLES
    assert "last_seen" not in issue.translation_placeholders
    # the other stations are not affected
    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "334") is None


# --------------------------------------------------------------------------
# stations that leave the registry
# --------------------------------------------------------------------------

async def test_registry_check_runs_once_a_day_with_the_history_archive_off(
    enable_custom_integrations, hass, arpav, freezer,
):
    """A selected station missing from the registry gets an issue, which goes when it is listed again."""
    entry = await _setup(hass, freezer)
    assert entry.options["archive_history"] is False
    # nothing is read at setup
    assert not [call for call in arpav.mock_calls if str(call[1]).endswith("stazioni_idro.xml")]
    assert _issues(hass, repairs.ISSUE_HYDRO_REMOVED) == set()

    _serve(arpav, registry=_registry_without(lambda block: b"<IDSTAZ>333</IDSTAZ>" not in block))
    await _check_registry(hass, freezer, entry)
    issue = _issue(hass, repairs.ISSUE_HYDRO_REMOVED, entry, "333")
    assert issue is not None
    assert issue.is_fixable is True
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.translation_key == repairs.TRANSLATION_REMOVED
    assert issue.translation_placeholders == {"station": "Bacchiglione a Vicenza", "river": "Bacchiglione"}
    assert _issues(hass, repairs.ISSUE_HYDRO_REMOVED) == {issue.issue_id}

    _serve(arpav)
    await _check_registry(hass, freezer, entry)
    assert _issues(hass, repairs.ISSUE_HYDRO_REMOVED) == set()


@pytest.mark.parametrize("registry", [
    aiohttp.ClientError("unreachable"),
    TimeoutError(),
    b"<html>maintenance</html>",
    _registry_without(lambda block: b"Bacchiglione" not in block),
], ids=["error", "timeout", "not-the-registry", "no-station-of-the-river"])
async def test_no_removed_issue_when_the_registry_says_nothing(
    enable_custom_integrations, hass, arpav, freezer, registry,
):
    """A registry that cannot be read, or lists nothing of the river, is not believed."""
    entry = await _setup(hass, freezer)
    _serve(arpav, registry=registry)
    await _check_registry(hass, freezer, entry)
    assert _issue(hass, repairs.ISSUE_HYDRO_REMOVED, entry, "333") is None
    assert _issues(hass, repairs.ISSUE_HYDRO_REMOVED) == set()


# --------------------------------------------------------------------------
# deselection and removal
# --------------------------------------------------------------------------

async def test_issues_go_when_the_station_is_deselected(enable_custom_integrations, hass, arpav, freezer):
    """Both kinds of issue of a deselected station are deleted when the entry reloads."""
    entry = await _setup(hass, freezer, at=NOW + THRESHOLD + timedelta(hours=1))
    _serve(arpav, registry=_registry_without(lambda block: b"<IDSTAZ>333</IDSTAZ>" not in block))
    await _check_registry(hass, freezer, entry)
    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333") is not None
    assert _issue(hass, repairs.ISSUE_HYDRO_REMOVED, entry, "333") is not None
    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "334") is not None

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_HYDRO_STATIONS: [m for m in STATIONS if m["id"] != "333"]})
    await hass.async_block_till_done()

    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "333") is None
    assert _issue(hass, repairs.ISSUE_HYDRO_REMOVED, entry, "333") is None
    # the others stay
    assert _issue(hass, repairs.ISSUE_HYDRO_SILENT, entry, "334") is not None


async def test_issues_go_when_the_entry_is_removed(enable_custom_integrations, hass, arpav, freezer):
    """Removing the entry deletes every issue it raised."""
    entry = await _setup(hass, freezer, at=NOW + THRESHOLD + timedelta(hours=1))
    _serve(arpav, registry=_registry_without(lambda block: b"<IDSTAZ>287</IDSTAZ>" not in block))
    await _check_registry(hass, freezer, entry)
    assert _issue(hass, repairs.ISSUE_HYDRO_REMOVED, entry, "287") is not None
    assert _issues(hass)

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert _issues(hass) == set()


# --------------------------------------------------------------------------
# fix flow
# --------------------------------------------------------------------------

async def _flow(hass, issue_id):
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    flow = await repairs.async_create_fix_flow(hass, issue_id, issue.data)
    flow.hass = hass
    flow.handler = DOMAIN
    flow.flow_id = "test"
    return flow


async def test_fix_flow_removes_the_station_and_reloads(enable_custom_integrations, hass, arpav, freezer):
    """Confirming removes the station, its axis ceiling and its issue, and reloads the entry."""
    entry = await _setup(
        hass, freezer, at=NOW + THRESHOLD + timedelta(hours=1),
        **{CONF_HYDRO_AXIS_CEILING: {"333": 6.0, "334": 5.0}})
    issue_id = repairs.hydro_issue_id(repairs.ISSUE_HYDRO_SILENT, entry.entry_id, "333")
    coordinator = entry.runtime_data.coordinator
    issue_data = ir.async_get(hass).async_get_issue(DOMAIN, issue_id).data

    flow = await _flow(hass, issue_id)
    form = await flow.async_step_init()
    assert form["type"] is FlowResultType.FORM
    assert form["step_id"] == "confirm"
    assert form["description_placeholders"] == {
        "station": "Bacchiglione a Vicenza", "river": "Bacchiglione",
        "last_seen": issue_data["last_seen"]}
    assert issue_data["last_seen"]
    # nothing changes until the user confirms
    assert [m["id"] for m in entry.options[CONF_HYDRO_STATIONS]] == ["333", "334", "287"]

    result = await flow.async_step_confirm({})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    assert [m["id"] for m in entry.options[CONF_HYDRO_STATIONS]] == ["334", "287"]
    assert entry.options[CONF_HYDRO_AXIS_CEILING] == {"334": 5.0}
    # reloaded: a new coordinator without the station, and its issue deleted
    assert entry.runtime_data.coordinator is not coordinator
    assert set(entry.runtime_data.coordinator.data) == {"334", "287"}
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_fix_flow_of_a_removed_station_without_ceilings(enable_custom_integrations, hass, arpav, freezer):
    """The removed-station issue uses the same flow; options without ceilings stay without."""
    entry = await _setup(hass, freezer)
    _serve(arpav, registry=_registry_without(lambda block: b"<IDSTAZ>287</IDSTAZ>" not in block))
    await _check_registry(hass, freezer, entry)
    issue_id = repairs.hydro_issue_id(repairs.ISSUE_HYDRO_REMOVED, entry.entry_id, "287")

    flow = await _flow(hass, issue_id)
    assert (await flow.async_step_init())["type"] is FlowResultType.FORM
    assert (await flow.async_step_confirm({}))["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    assert [m["id"] for m in entry.options[CONF_HYDRO_STATIONS]] == ["333", "334"]
    assert CONF_HYDRO_AXIS_CEILING not in entry.options
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_fix_flow_leaves_the_only_station_alone(enable_custom_integrations, hass, arpav, freezer):
    """An entry cannot be empty: the flow changes nothing and explains what to do."""
    entry = await _setup(hass, freezer, at=NOW + THRESHOLD + timedelta(hours=1), stations=[STATIONS[0]])
    issue_id = repairs.hydro_issue_id(repairs.ISSUE_HYDRO_SILENT, entry.entry_id, "333")
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    coordinator = entry.runtime_data.coordinator

    flow = await _flow(hass, issue_id)
    result = await flow.async_step_init()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "last_station"
    await hass.async_block_till_done()

    assert entry.options[CONF_HYDRO_STATIONS] == [STATIONS[0]]
    assert entry.runtime_data.coordinator is coordinator
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None


async def test_fix_flow_of_a_missing_entry_or_station(enable_custom_integrations, hass, arpav, freezer):
    """Odd states end cleanly: the entry is gone, or the station was already deselected."""
    entry = await _setup(hass, freezer, at=NOW + THRESHOLD + timedelta(hours=1))
    issue_id = repairs.hydro_issue_id(repairs.ISSUE_HYDRO_SILENT, entry.entry_id, "333")
    flow = await _flow(hass, issue_id)

    # the station left the options by another way before the flow started
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_HYDRO_STATIONS: [m for m in STATIONS if m["id"] != "333"]})
    form = await flow.async_step_confirm()
    assert form["type"] is FlowResultType.FORM
    assert form["description_placeholders"]["station"] == "333"
    await hass.async_block_till_done()

    gone = repairs.HydroStationRemoveFlow("no-such-entry", "333")
    gone.hass = hass
    result = await gone.async_step_init()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "entry_not_found"

    with pytest.raises(ValueError, match="no station to fix"):
        await repairs.async_create_fix_flow(hass, "hydro_station_silent_x_1", None)
    with pytest.raises(ValueError, match="no station to fix"):
        await repairs.async_create_fix_flow(hass, "hydro_station_silent_x_1", {"entry_id": "x"})


async def test_fix_flow_through_the_repairs_api(enable_custom_integrations, hass, hass_client, arpav, freezer):
    """The Repairs dashboard drives the same flow over HTTP; the issue is deleted at the end."""
    assert await async_setup_component(hass, "repairs", {})
    # the clock is not moved: the access token of the client would not be valid yet.
    # The fixtures are weeks old, so the stations are silent anyway.
    entry = await _setup(hass, freezer, at=None)
    issue_id = repairs.hydro_issue_id(repairs.ISSUE_HYDRO_SILENT, entry.entry_id, "334")
    client = await hass_client()

    response = await client.post("/api/repairs/issues/fix", json={"handler": DOMAIN, "issue_id": issue_id})
    assert response.status == 200
    form = await response.json()
    assert form["type"] == "form"
    assert form["step_id"] == "confirm"

    response = await client.post(f"/api/repairs/issues/fix/{form['flow_id']}", json={})
    assert response.status == 200
    assert (await response.json())["type"] == "create_entry"
    await hass.async_block_till_done()

    assert [m["id"] for m in entry.options[CONF_HYDRO_STATIONS]] == ["333", "287"]
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


# --------------------------------------------------------------------------
# weather station
# --------------------------------------------------------------------------

WEATHER_ROUTE = "meteo_meteogrammi_tabella"


def _weather_issue(hass, entry):
    return ir.async_get(hass).async_get_issue(DOMAIN, repairs.weather_issue_id(entry.entry_id))


async def _weather_setup(hass):
    entry = _weather_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _weather_refresh(hass, entry):
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()


async def test_weather_issue_when_the_station_has_no_data(enable_custom_integrations, hass, api):  # noqa: F811
    """A station answering without rows raises the issue, which is deleted when the data return."""
    entry = await _weather_setup(hass)
    healthy = api.routes[WEATHER_ROUTE]
    assert _weather_issue(hass, entry) is None

    api.routes[WEATHER_ROUTE] = {"data": []}
    await _weather_refresh(hass, entry)
    issue = _weather_issue(hass, entry)
    assert issue is not None
    assert issue.is_fixable is False
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.translation_key == repairs.ISSUE_WEATHER_SILENT
    assert issue.translation_placeholders == {"station": "Legnaro"}

    api.routes[WEATHER_ROUTE] = healthy
    await _weather_refresh(hass, entry)
    assert entry.runtime_data.coordinator.last_update_success is True
    assert _weather_issue(hass, entry) is None


async def test_weather_issue_when_the_newest_row_is_old(enable_custom_integrations, hass, api):  # noqa: F811
    """Rows older than 24 hours raise the issue; recent ones delete it."""
    entry = await _weather_setup(hass)
    payload = load_json("arpav_meteogrammi_tabella.json")

    api.routes[WEATHER_ROUTE] = _shifted(payload, "dataora", _arpav_now() - timedelta(hours=25))
    await _weather_refresh(hass, entry)
    assert entry.runtime_data.coordinator.last_update_success is True
    assert _weather_issue(hass, entry) is not None

    # just inside the limit: no issue
    api.routes[WEATHER_ROUTE] = _shifted(payload, "dataora", _arpav_now() - timedelta(hours=23))
    await _weather_refresh(hass, entry)
    assert _weather_issue(hass, entry) is None


async def test_weather_issue_is_not_raised_by_network_errors(enable_custom_integrations, hass, api):  # noqa: F811
    """A failing network says nothing about the station, and a standing issue is kept."""
    entry = await _weather_setup(hass)
    coordinator = entry.runtime_data.coordinator
    healthy = api.routes[WEATHER_ROUTE]

    api.routes[WEATHER_ROUTE] = aiohttp.ClientError("down")
    await _weather_refresh(hass, entry)
    assert coordinator.last_update_success is False
    assert _weather_issue(hass, entry) is None

    # Home Assistant notifies the listeners when the outcome changes: recover first
    coordinator._weather_backoff.record_success()
    api.routes[WEATHER_ROUTE] = healthy
    await _weather_refresh(hass, entry)
    assert coordinator.last_update_success is True
    api.routes[WEATHER_ROUTE] = {"data": []}
    await _weather_refresh(hass, entry)
    assert _weather_issue(hass, entry) is not None

    coordinator._weather_backoff.record_success()
    api.routes[WEATHER_ROUTE] = aiohttp.ClientError("down")
    await _weather_refresh(hass, entry)
    assert coordinator.last_update_success is False
    assert _weather_issue(hass, entry) is not None

    coordinator._weather_backoff.record_success()
    api.routes[WEATHER_ROUTE] = healthy
    await _weather_refresh(hass, entry)
    assert coordinator.last_update_success is True
    assert _weather_issue(hass, entry) is None


async def test_weather_issue_after_a_network_error_without_a_success_in_between(
    enable_custom_integrations, hass, api,  # noqa: F811
):
    """Home Assistant does not notify consecutive failures: the periodic evaluation still raises the issue."""
    entry = await _weather_setup(hass)
    coordinator = entry.runtime_data.coordinator
    healthy = api.routes[WEATHER_ROUTE]

    api.routes[WEATHER_ROUTE] = aiohttp.ClientError("down")
    await _weather_refresh(hass, entry)
    assert coordinator.last_update_success is False
    assert _weather_issue(hass, entry) is None

    # the station now answers, but without rows; no success happened in between
    api.routes[WEATHER_ROUTE] = {"data": []}
    await _weather_refresh(hass, entry)
    assert coordinator.last_update_success is False
    assert coordinator.last_exception.translation_key == "no_station_data"

    async_fire_time_changed(hass, dt_util.utcnow() + repairs.WEATHER_REEVALUATE_INTERVAL + timedelta(seconds=1))
    await hass.async_block_till_done()
    assert _weather_issue(hass, entry) is not None

    # the failures put the update in back-off: let the recovery through
    coordinator._weather_backoff.record_success()
    api.routes[WEATHER_ROUTE] = healthy
    await _weather_refresh(hass, entry)
    assert coordinator.last_update_success is True
    assert _weather_issue(hass, entry) is None

    # unloading cancels the timer: nothing evaluates a stopped entry
    assert await hass.config_entries.async_unload(entry.entry_id)
    api.routes[WEATHER_ROUTE] = {"data": []}
    async_fire_time_changed(hass, dt_util.utcnow() + 2 * repairs.WEATHER_REEVALUATE_INTERVAL)
    await hass.async_block_till_done()
    assert _weather_issue(hass, entry) is None


async def test_weather_issue_while_the_first_setup_is_retried(enable_custom_integrations, hass, api):  # noqa: F811
    """A silent station never gets past the first refresh: the issue is there while Home Assistant retries."""
    api.routes[WEATHER_ROUTE] = {"data": []}
    entry = _weather_entry()
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert _weather_issue(hass, entry) is not None

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert _weather_issue(hass, entry) is None


async def test_no_weather_issue_when_the_first_setup_fails_on_the_network(
    enable_custom_integrations, hass, api,  # noqa: F811
):
    """An unreachable server at startup is not a station problem."""
    api.routes[WEATHER_ROUTE] = aiohttp.ClientError("down")
    entry = _weather_entry()
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert _weather_issue(hass, entry) is None


async def test_weather_issue_goes_with_the_entry(enable_custom_integrations, hass, api):  # noqa: F811
    """Removing the entry deletes its issue."""
    entry = await _weather_setup(hass)
    api.routes[WEATHER_ROUTE] = {"data": []}
    await _weather_refresh(hass, entry)
    assert _weather_issue(hass, entry) is not None

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert _issues(hass) == set()


def test_newest_observation_only_counts_the_station_rows():
    """Only station observations with a timezone count; the other sources and bad stamps are ignored."""
    station = Provenance(source="station", observed_at="2026-11-28T10:00:00+01:00")
    older = Provenance(source="station", observed_at="2026-11-28T09:00:00+01:00")
    assert repairs._newest_observation({"sources": {"a": older, "b": station}}).hour == 10
    ignored = {
        "metar": Provenance(source="metar", observed_at="2026-11-29T10:00:00+01:00"),
        "none": Provenance(source="station"),
        "naive": Provenance(source="station", observed_at="2026-11-29T10:00:00"),
        "garbage": Provenance(source="station", observed_at="yesterday"),
    }
    assert repairs._newest_observation({"sources": ignored}) is None
    assert repairs._newest_observation({"sources": {**ignored, "ok": station}}).hour == 10
    assert repairs._newest_observation({}) is None
    assert repairs._newest_observation(None) is None


def test_registry_check_times_are_spread_and_stable():
    """Each entry reads the registry at its own stable second, within the window after the base time."""
    times = {repairs.registry_check_time(f"entry{index}") for index in range(200)}
    assert len(times) > 100
    for hour, minute, second in times:
        assert hour == repairs.REGISTRY_CHECK_HOUR
        assert repairs.REGISTRY_CHECK_MINUTE <= minute < 60
        assert 0 <= second < 60
    assert repairs.registry_check_time("abc") == repairs.registry_check_time("abc")
