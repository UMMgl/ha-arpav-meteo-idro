# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Reconfiguration of a weather entry (quality: reconfiguration-flow).

The ARPAV lists are mocked at the ``fetch_*`` helpers of the flow; the end-to-end
test serves the recorded payloads of ``test_weather_entry`` (no network).
"""

from unittest.mock import AsyncMock, patch

import pytest

pytest.importorskip("fcntl")  # Home Assistant tests need a POSIX system
pytest.importorskip("pytest_homeassistant_custom_component")

import aiohttp  # noqa: E402
from homeassistant import config_entries  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from homeassistant.helpers import entity_registry as er  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402
from voluptuous import UNDEFINED as vol_UNDEFINED  # noqa: E402

import custom_components.arpav_meteo_idro as integration  # noqa: E402
from custom_components.arpav_meteo_idro.config_flow import async_migrate_entity_unique_ids  # noqa: E402
from custom_components.arpav_meteo_idro.const import (  # noqa: E402
    CONF_ENTRY_TYPE,
    CONF_HYDRO_RIVER,
    DOMAIN,
    ENTRY_TYPE_HYDRO,
    SENSOR_TYPES,
)

from .test_weather_entry import api  # noqa: E402,F401  (fixture: recorded ARPAV payloads)

FLOW = "custom_components.arpav_meteo_idro.config_flow"
COMUNI = ({"c1": "Padova (Pd)", "c2": "Vicenza (Vi)"}, {"c1": "z1", "c2": "z2"}, {"z1": "Zona z1", "z2": "Zona z2"})
ZONES = {"z1": "Pianura centrale", "z2": "Pedemontana"}
NAMES = {"s1": "Legnaro (Pd)", "s2": "Teolo (Pd)"}
STATIONS = (NAMES, {
    "s1": {"codseqst": "s1", "nome_stazione": "Legnaro", "provincia": "PADOVA", "latitudine": 45.34, "longitudine": 11.95},
    "s2": {"codseqst": "s2", "nome_stazione": "Teolo", "provincia": "PADOVA", "latitudine": 45.36, "longitudine": 11.68},
})


@pytest.fixture
def arpav_lists():
    """Mock the ARPAV lists used by the weather flow."""
    with (
        patch(f"{FLOW}.fetch_zones", AsyncMock(return_value=COMUNI)),
        patch(f"{FLOW}.fetch_zone_names", AsyncMock(return_value=ZONES)),
        patch(f"{FLOW}.fetch_stations", AsyncMock(return_value=STATIONS)),
    ):
        yield


@pytest.fixture(autouse=True)
def scheduled_reload():
    """Record the reloads scheduled for an entry that is not running (none is really set up)."""
    with patch("homeassistant.config_entries.ConfigEntries.async_schedule_reload") as schedule:
        yield schedule


def _entry(hass, *, unique_id="z1_s1", comune="c1", zone="z1", station="s1"):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=unique_id, title=f"{COMUNI[0][comune]} / Stazione di {NAMES[station]} ", data={
        "comune_id": comune, "comune_name": COMUNI[0][comune], "zone_id": zone, "zone_name": ZONES[zone],
        "station_id": station, "station_name": NAMES[station],
        "station_latitude": STATIONS[1][station]["latitudine"],
        "station_longitude": STATIONS[1][station]["longitudine"]},
        options={"update_interval": 5, "keep": "me"})
    entry.add_to_hass(hass)
    return entry


async def _start(hass, entry):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id})


async def _walk(hass, entry, comune, zone, station):
    """Run the three steps of the reconfiguration and return the last result."""
    result = await _start(hass, entry)
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": comune})
    assert result["step_id"] == "reconfigure_zone"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"comune_id": comune, "zone_id": zone})
    assert result["step_id"] == "reconfigure_station"
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"station_id": station})


def _default(result, key):
    """Return the default of a field of the form shown, or UNDEFINED."""
    marker = next(k for k in result["data_schema"].schema if k == key)
    return marker.default if marker.default is vol_UNDEFINED else marker.default()


async def test_forms_start_from_the_current_values(enable_custom_integrations, hass, arpav_lists):
    """The three steps preselect the municipality, the zone and the station in use."""
    entry = _entry(hass)
    result = await _start(hass, entry)
    assert _default(result, "comune_id") == "c1"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1"})
    assert _default(result, "comune_id") == "c1" and _default(result, "zone_id") == "z1"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1", "zone_id": "z1"})
    assert _default(result, "station_id") == "s1"
    options = result["data_schema"].schema["station_id"].config["options"]
    assert {o["value"] for o in options} == {"s1", "s2"}


async def test_zone_follows_the_new_municipality(enable_custom_integrations, hass, arpav_lists):
    """Choosing another municipality preselects the zone of that municipality."""
    entry = _entry(hass)
    result = await _start(hass, entry)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c2"})
    assert _default(result, "zone_id") == "z2"


async def test_values_no_longer_listed_are_not_preselected(enable_custom_integrations, hass, arpav_lists):
    """A municipality or station that left the ARPAV lists leaves the fields empty."""
    entry = _entry(hass, comune="c1", station="s1")
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "comune_id": "gone", "station_id": "gone"})
    result = await _start(hass, entry)
    assert _default(result, "comune_id") is vol_UNDEFINED
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1"})
    assert _default(result, "zone_id") == "z1"  # the zone of the chosen municipality
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1", "zone_id": "z1"})
    assert _default(result, "station_id") is vol_UNDEFINED


async def test_same_values_change_nothing(enable_custom_integrations, hass, arpav_lists):
    """Confirming the current values aborts as successful without touching the entry."""
    entry = _entry(hass)
    before = (dict(entry.data), dict(entry.options), entry.title, entry.unique_id)
    result = await _walk(hass, entry, "c1", "z1", "s1")
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reconfigure_successful"
    assert (dict(entry.data), dict(entry.options), entry.title, entry.unique_id) == before


async def test_new_station_keeps_the_entities(
        enable_custom_integrations, hass, arpav_lists, api, scheduled_reload):  # noqa: F811
    """A new location updates the entry and renames the unique IDs, not the entity IDs; it reloads once."""
    entry = _entry(hass)
    real_listener = integration.options_update_listener
    with patch.object(integration, "options_update_listener", AsyncMock(side_effect=real_listener)) as listener:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        registry = er.async_get(hass)
        before = {e.unique_id: e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)}
        assert "arpav_temperature_s1" in before and "weather.arpav_c1_s1" in before
        assert len(before) == len(SENSOR_TYPES) + 1

        result = await _walk(hass, entry, "c2", "z2", "s2")
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reconfigure_successful"
    assert listener.await_count == 1  # one update, one reload

    assert entry.unique_id == "z2_s2"
    assert entry.title == "Vicenza (Vi) / Stazione di Teolo (Pd) "
    assert entry.data["comune_id"] == "c2" and entry.data["zone_id"] == "z2"
    assert entry.data["zone_name"] == "Pedemontana" and entry.data["station_name"] == "Teolo (Pd)"
    assert (entry.data["station_latitude"], entry.data["station_longitude"]) == (45.36, 11.68)
    assert entry.options == {"update_interval": 5, "keep": "me"}

    after = {e.unique_id: e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)}
    assert len(after) == len(before)  # nothing orphaned, nothing duplicated
    assert all(uid.endswith("_s2") for uid in after)
    expected = {uid.replace("_s1", "_s2").replace("weather.arpav_c1_", "weather.arpav_c2_"): eid
                for uid, eid in before.items()}
    assert after == expected  # the same entity_id behind every new unique ID
    assert hass.states.get(after["weather.arpav_c2_s2"]) is not None
    assert hass.states.get(after["arpav_temperature_s2"]).attributes["station_id"] == "s2"
    scheduled_reload.assert_not_called()  # it was running: the update listener reloaded it
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_municipality_changed_on_the_zone_step(enable_custom_integrations, hass, arpav_lists, scheduled_reload):
    """The municipality can be changed again on the zone step: its name is saved, not the old one."""
    entry = _entry(hass)
    result = await _start(hass, entry)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c2", "zone_id": "z2"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station_id": "s2"})
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["comune_id"] == "c2" and entry.data["comune_name"] == "Vicenza (Vi)"
    assert entry.title == "Vicenza (Vi) / Stazione di Teolo (Pd) "
    # not running: nothing listens for the change, so the reload is scheduled
    scheduled_reload.assert_called_once_with(entry.entry_id)


async def test_nothing_is_scheduled_when_nothing_changes_or_the_entry_is_disabled(
        enable_custom_integrations, hass, arpav_lists, scheduled_reload):
    """No reload for unchanged values or for a disabled entry."""
    entry = _entry(hass)
    await _walk(hass, entry, "c1", "z1", "s1")
    scheduled_reload.assert_not_called()
    await hass.config_entries.async_set_disabled_by(entry.entry_id, config_entries.ConfigEntryDisabler.USER)
    scheduled_reload.reset_mock()
    await _walk(hass, entry, "c1", "z1", "s2")
    assert entry.data["station_id"] == "s2"
    scheduled_reload.assert_not_called()


async def test_station_shared_before_the_rule_can_still_change_zone(enable_custom_integrations, hass, arpav_lists):
    """An entry that shares its station with an older entry keeps it when reconfigured."""
    entry = _entry(hass)
    MockConfigEntry(domain=DOMAIN, unique_id="z2_s1", data={"station_id": "s1"}).add_to_hass(hass)
    result = await _walk(hass, entry, "c1", "z1", "s1")
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reconfigure_successful"


async def test_shared_station_entry_can_change_only_the_municipality(enable_custom_integrations, hass, arpav_lists):
    """The same station and zone, another municipality: allowed for an entry that shares its station."""
    entry = _entry(hass)
    MockConfigEntry(domain=DOMAIN, unique_id="z2_s1", data={"station_id": "s1"}).add_to_hass(hass)
    result = await _walk(hass, entry, "c2", "z1", "s1")
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["comune_id"] == "c2" and entry.unique_id == "z1_s1"


async def test_an_entry_waiting_to_retry_is_reloaded(enable_custom_integrations, hass, arpav_lists, scheduled_reload):
    """A silent station leaves the entry in SETUP_RETRY: reconfiguring it sets it up again."""
    entry = _entry(hass)
    entry.mock_state(hass, config_entries.ConfigEntryState.SETUP_RETRY)
    await _walk(hass, entry, "c1", "z1", "s2")
    scheduled_reload.assert_called_once_with(entry.entry_id)


async def test_target_owned_by_another_entry_aborts(enable_custom_integrations, hass, arpav_lists):
    """Zone and station of another entry cannot be taken over."""
    entry = _entry(hass)
    MockConfigEntry(domain=DOMAIN, unique_id="z1_s2", data={"station_id": "s2"}).add_to_hass(hass)
    result = await _walk(hass, entry, "c1", "z1", "s2")
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert entry.unique_id == "z1_s1" and entry.data["station_id"] == "s1"


async def test_station_in_use_by_another_entry_is_a_form_error(enable_custom_integrations, hass, arpav_lists):
    """The station of an entry of another zone is refused; the form stays open."""
    entry = _entry(hass)
    MockConfigEntry(domain=DOMAIN, unique_id="z2_s2", data={"station_id": "s2"}).add_to_hass(hass)
    result = await _walk(hass, entry, "c1", "z1", "s2")
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "reconfigure_station"
    assert result["errors"] == {"base": "station_in_use"}
    # the way out: the station the entry already has
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station_id": "s1"})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reconfigure_successful"
    assert entry.data["station_id"] == "s1"


async def test_station_of_a_hydro_entry_is_not_in_use(enable_custom_integrations, hass, arpav_lists):
    """Only weather entries count: a hydrometric entry has no weather station."""
    entry = _entry(hass)
    MockConfigEntry(domain=DOMAIN, unique_id="hydro_x", data={
        CONF_ENTRY_TYPE: ENTRY_TYPE_HYDRO, CONF_HYDRO_RIVER: "X", "station_id": "s2"}).add_to_hass(hass)
    result = await _walk(hass, entry, "c1", "z1", "s2")
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reconfigure_successful"
    assert entry.unique_id == "z1_s2"


async def test_creation_refuses_a_station_in_use(enable_custom_integrations, hass, arpav_lists):
    """A new weather entry cannot reuse the station of an entry of another zone."""
    MockConfigEntry(domain=DOMAIN, unique_id="z2_s2", data={"station_id": "s2"}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "weather"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1", "zone_id": "z1"})
    assert _default(result, "station_id") is vol_UNDEFINED  # nothing preselected on a new entry
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station_id": "s2"})
    assert result["type"] is FlowResultType.FORM and result["errors"] == {"base": "station_in_use"}
    with patch("custom_components.arpav_meteo_idro.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station_id": "s1"})
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("failing", ["fetch_zones", "fetch_zone_names", "fetch_stations"])
async def test_arpav_unreachable_aborts(enable_custom_integrations, hass, arpav_lists, failing):
    """A network error at any step aborts with cannot_connect and changes nothing."""
    entry = _entry(hass)
    before = dict(entry.data)
    with patch(f"{FLOW}.{failing}", AsyncMock(side_effect=aiohttp.ClientError("down"))):
        result = await _start(hass, entry)
        if result["type"] is FlowResultType.FORM:
            result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1"})
        if result["type"] is FlowResultType.FORM:
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {"comune_id": "c1", "zone_id": "z1"})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "cannot_connect"
    assert dict(entry.data) == before


async def test_a_hydro_entry_does_not_enter_the_weather_steps(enable_custom_integrations, hass, arpav_lists):
    """A hydrometric entry gets the river step, never the municipality one."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="hydro_bacchiglione",
                            data={CONF_ENTRY_TYPE: ENTRY_TYPE_HYDRO, CONF_HYDRO_RIVER: "Bacchiglione"})
    entry.add_to_hass(hass)
    with patch("custom_components.arpav_meteo_idro.hydro_config_flow.async_fetch_registry",
               AsyncMock(return_value=[])):
        result = await _start(hass, entry)
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "hydro_reconfigure"


async def test_migration_leaves_a_taken_unique_id_alone(enable_custom_integrations, hass):
    """An entity whose new unique ID belongs to another entity is not renamed."""
    entry = _entry(hass)
    other = MockConfigEntry(domain=DOMAIN, unique_id="z9_s2", data={"station_id": "s2"})
    other.add_to_hass(hass)
    registry = er.async_get(hass)
    mine = registry.async_get_or_create("sensor", DOMAIN, "arpav_temperature_s1", config_entry=entry)
    movable = registry.async_get_or_create("sensor", DOMAIN, "arpav_humidity_s1", config_entry=entry)
    foreign = registry.async_get_or_create("sensor", DOMAIN, "arpav_temperature_s2", config_entry=other)
    unrelated = registry.async_get_or_create("sensor", DOMAIN, "something_else", config_entry=entry)

    async_migrate_entity_unique_ids(hass, entry, ("c1", "s1"), ("c1", "s2"))

    assert registry.async_get(mine.entity_id).unique_id == "arpav_temperature_s1"  # taken: kept
    assert registry.async_get(foreign.entity_id).unique_id == "arpav_temperature_s2"
    assert registry.async_get(movable.entity_id).unique_id == "arpav_humidity_s2"
    assert registry.async_get(unrelated.entity_id).unique_id == "something_else"
    # nothing to do when the station does not change
    async_migrate_entity_unique_ids(hass, entry, ("c1", "s2"), ("c1", "s2"))
    assert registry.async_get(movable.entity_id).unique_id == "arpav_humidity_s2"
