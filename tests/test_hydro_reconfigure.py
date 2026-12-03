# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Reconfiguration of a hydrometric entry: change of river (quality: reconfiguration-flow)."""

from unittest.mock import AsyncMock, patch

import aiohttp
import pytest

pytest.importorskip("fcntl")  # Home Assistant tests need a POSIX system
pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant import config_entries  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from homeassistant.helpers import device_registry as dr  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402

import custom_components.arpav_meteo_idro as integration  # noqa: E402
from custom_components.arpav_meteo_idro import hydro  # noqa: E402
from custom_components.arpav_meteo_idro.const import (  # noqa: E402
    CONF_HYDRO_ARCHIVE,
    CONF_HYDRO_AXIS_CEILING,
    CONF_HYDRO_RIVER,
    CONF_HYDRO_STALE_MINUTES,
    CONF_HYDRO_STATIONS,
    CONF_HYDRO_TREND_THRESHOLD,
    DOMAIN,
)

from .test_hydro_ha import FIXTURES, NOW, STATIONS, _entry, arpav  # noqa: E402,F401

HYDRO_FLOW = "custom_components.arpav_meteo_idro.hydro_config_flow"


@pytest.fixture(autouse=True)
def scheduled_reload():
    """Record the reloads scheduled for an entry that is not running."""
    with patch("homeassistant.config_entries.ConfigEntries.async_schedule_reload") as schedule:
        yield schedule


def _hydro_entry(hass, **options):
    entry = _entry(**{CONF_HYDRO_TREND_THRESHOLD: 7, CONF_HYDRO_STALE_MINUTES: 45, **options})
    entry.add_to_hass(hass)
    return entry


async def _start(hass, entry):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id})


def _default(result, key):
    marker = next(k for k in result["data_schema"].schema if k == key)
    return marker.default() if callable(marker.default) else marker.default


async def _reconfigure(hass, entry, river, stations):
    result = await _start(hass, entry)
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "hydro_reconfigure"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"river": river})
    if result["type"] is not FlowResultType.FORM:
        return result
    assert result["step_id"] == "hydro_reconfigure_stations"
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"stations": stations})


def _ids(entry):
    return [meta["id"] for meta in entry.options[CONF_HYDRO_STATIONS]]


async def test_forms_preselect_the_current_river_and_stations(
        enable_custom_integrations, hass, arpav):  # noqa: F811
    """The river step starts from the river in use, the stations step from its stations."""
    entry = _hydro_entry(hass)
    result = await _start(hass, entry)
    assert _default(result, "river") == "Bacchiglione"
    assert result["description_placeholders"] == {"river": "Bacchiglione"}
    rivers = [o["value"] for o in result["data_schema"].schema["river"].config["options"]]
    assert "Bacchiglione" in rivers and "Brenta" in rivers

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"river": "Bacchiglione"})
    assert result["step_id"] == "hydro_reconfigure_stations"
    assert sorted(_default(result, "stations")) == ["287", "333", "334"]

    # another river: nothing of the old selection applies
    result = await _start(hass, entry)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"river": "Brenta"})
    assert _default(result, "stations") == []


async def test_same_river_with_other_stations(
        enable_custom_integrations, hass, arpav, scheduled_reload):  # noqa: F811
    """Changing the stations only keeps the identity of the entry and every other option."""
    entry = _hydro_entry(hass, **{CONF_HYDRO_AXIS_CEILING: {"333": 3.0, "287": 2.0}, CONF_HYDRO_ARCHIVE: True})
    result = await _reconfigure(hass, entry, "Bacchiglione", ["333", "276"])
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reconfigure_successful_hydro"
    assert _ids(entry) == ["276", "333"]  # the verified order of the river
    assert entry.unique_id == "hydro_bacchiglione" and entry.title == "Bacchiglione (ARPAV)"
    assert entry.data[CONF_HYDRO_RIVER] == "Bacchiglione"
    assert entry.options[CONF_HYDRO_AXIS_CEILING] == {"333": 3.0}  # the one of 287 left with the station
    assert entry.options[CONF_HYDRO_TREND_THRESHOLD] == 7
    assert entry.options[CONF_HYDRO_STALE_MINUTES] == 45
    assert entry.options[CONF_HYDRO_ARCHIVE] is True
    scheduled_reload.assert_called_once_with(entry.entry_id)  # not running: nothing else reloads it


async def test_new_river(enable_custom_integrations, hass, arpav, scheduled_reload):  # noqa: F811
    """A new river changes the data, the title and the unique ID, and keeps the other options."""
    entry = _hydro_entry(hass, **{CONF_HYDRO_AXIS_CEILING: {"333": 3.0}})
    result = await _reconfigure(hass, entry, "Brenta", ["646", "374"])
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reconfigure_successful_hydro"
    assert entry.data[CONF_HYDRO_RIVER] == "Brenta"
    assert entry.title == "Brenta (ARPAV)" and entry.unique_id == "hydro_brenta"
    assert _ids(entry) == ["374", "646"]
    assert entry.options[CONF_HYDRO_AXIS_CEILING] == {}  # none of its stations is selected any more
    assert entry.options[CONF_HYDRO_TREND_THRESHOLD] == 7 and entry.options[CONF_HYDRO_STALE_MINUTES] == 45
    assert entry.options[CONF_HYDRO_ARCHIVE] is False
    scheduled_reload.assert_called_once_with(entry.entry_id)


async def test_an_entry_without_axis_ceilings_gets_none(enable_custom_integrations, hass, arpav):  # noqa: F811
    """The option is not invented when the entry never had one."""
    entry = _hydro_entry(hass)
    await _reconfigure(hass, entry, "Brenta", ["646"])
    assert CONF_HYDRO_AXIS_CEILING not in entry.options


async def test_river_of_another_entry_aborts(enable_custom_integrations, hass, arpav):  # noqa: F811
    """A river that another entry already uses is refused, nothing changes."""
    entry = _hydro_entry(hass)
    MockConfigEntry(domain=DOMAIN, unique_id="hydro_brenta", data={CONF_HYDRO_RIVER: "Brenta"}).add_to_hass(hass)
    result = await _reconfigure(hass, entry, "Brenta", ["646"])
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert entry.unique_id == "hydro_bacchiglione" and _ids(entry) == [s["id"] for s in STATIONS]


async def test_no_stations_is_a_form_error(enable_custom_integrations, hass, arpav):  # noqa: F811
    """An empty selection keeps the form open; a valid one then completes."""
    entry = _hydro_entry(hass)
    result = await _start(hass, entry)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"river": "Brenta"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"stations": []})
    assert result["type"] is FlowResultType.FORM and result["errors"] == {"base": "no_stations"}
    assert entry.data[CONF_HYDRO_RIVER] == "Bacchiglione"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"stations": ["646"]})
    assert result["reason"] == "reconfigure_successful_hydro" and entry.data[CONF_HYDRO_RIVER] == "Brenta"


@pytest.mark.parametrize("error", [aiohttp.ClientError("down"), TimeoutError(), hydro.HydroParseError("bad")])
async def test_registry_unreachable_aborts(enable_custom_integrations, hass, error):
    """A registry that cannot be read stops the reconfiguration without touching the entry."""
    entry = _hydro_entry(hass)
    before = (dict(entry.data), dict(entry.options), entry.unique_id)
    with patch(f"{HYDRO_FLOW}.async_fetch_registry", AsyncMock(side_effect=error)):
        result = await _start(hass, entry)
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "cannot_connect"
    assert (dict(entry.data), dict(entry.options), entry.unique_id) == before


async def test_a_running_entry_reloads_once_and_drops_the_old_devices(
        enable_custom_integrations, hass, arpav, freezer, scheduled_reload):  # noqa: F811
    """On a loaded entry the update listener reloads once and the old stations' devices go."""
    freezer.move_to(NOW)
    # the stations of another river are served from a recorded file: only the devices matter here
    for name in ("0374.xml", "0629.xml"):
        arpav.get(f"{hydro.XML_BASE}/{name}", content=(FIXTURES / "0334.xml").read_bytes())
    entry = _hydro_entry(hass)
    real_listener = integration.options_update_listener
    with patch.object(integration, "options_update_listener", AsyncMock(side_effect=real_listener)) as listener:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        registry = dr.async_get(hass)

        def stations():
            return {identifier.removeprefix("hydro_")
                    for device in dr.async_entries_for_config_entry(registry, entry.entry_id)
                    for domain, identifier in device.identifiers if domain == DOMAIN}

        assert stations() == {"333", "334", "287"}
        result = await _reconfigure(hass, entry, "Brenta", ["374", "629"])
        await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful_hydro"
    assert listener.await_count == 1
    scheduled_reload.assert_not_called()
    assert entry.state is config_entries.ConfigEntryState.LOADED
    assert stations() == {"374", "629"}  # the devices of the previous river are gone
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_disabled_or_unchanged_entry_is_not_reloaded(
        enable_custom_integrations, hass, arpav, scheduled_reload):  # noqa: F811
    """No reload when nothing changes, none for an entry the user disabled."""
    entry = _hydro_entry(hass)
    await _reconfigure(hass, entry, "Bacchiglione", ["333", "334"])
    scheduled_reload.assert_called_once()  # a change on an entry that is not running
    scheduled_reload.reset_mock()
    result = await _reconfigure(hass, entry, "Bacchiglione", ["333", "334"])  # the same again
    assert result["reason"] == "reconfigure_successful_hydro"
    scheduled_reload.assert_not_called()

    await hass.config_entries.async_set_disabled_by(entry.entry_id, config_entries.ConfigEntryDisabler.USER)
    await _reconfigure(hass, entry, "Brenta", ["646"])
    assert entry.data[CONF_HYDRO_RIVER] == "Brenta"
    scheduled_reload.assert_not_called()


async def test_an_entry_waiting_to_retry_is_reloaded(
        enable_custom_integrations, hass, arpav, scheduled_reload):  # noqa: F811
    """A silent station leaves the entry in SETUP_RETRY: reconfiguring it sets it up again."""
    entry = _hydro_entry(hass)
    entry.mock_state(hass, config_entries.ConfigEntryState.SETUP_RETRY)
    await _reconfigure(hass, entry, "Brenta", ["646"])
    scheduled_reload.assert_called_once_with(entry.entry_id)


async def test_a_station_gone_from_the_registry_is_dropped(enable_custom_integrations, hass, arpav):  # noqa: F811
    """The list offers registry stations only: a selected one that left the registry is not kept."""
    gone = {"id": "999", "name": "Gone", "place": "Gone", "latitude": 45.0, "longitude": 11.0, "link": "0999.xml"}
    entry = _hydro_entry(hass, **{CONF_HYDRO_STATIONS: [*STATIONS, gone]})
    result = await _start(hass, entry)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"river": "Bacchiglione"})
    assert "999" not in _default(result, "stations")
    await hass.config_entries.flow.async_configure(result["flow_id"], {"stations": ["333"]})
    assert _ids(entry) == ["333"]
