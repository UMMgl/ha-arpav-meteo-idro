# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Config and options flow tests of a weather location (quality: config-flow-test-coverage)."""

from unittest.mock import AsyncMock, patch

import pytest

pytest.importorskip("fcntl")  # Home Assistant tests need a POSIX system
pytest.importorskip("pytest_homeassistant")

import aiohttp  # noqa: E402
from voluptuous import UNDEFINED as vol_UNDEFINED  # noqa: E402
from homeassistant import config_entries  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from pytest_homeassistant.common import MockConfigEntry  # noqa: E402

from custom_components.arpav_meteo_idro.const import (  # noqa: E402
    CONF_AIR_QUALITY,
    CONF_INFER_CONDITION,
    CONF_INFER_CONDITION_FROM_SENSORS,
    CONF_INFER_CONDITION_FROM_SENSORS_WITH_CUSTOM_THRESHOLDS,
    CONF_OBSERVATIONS,
    DOMAIN,
)
from custom_components.arpav_meteo_idro.config_flow import station_options  # noqa: E402

FLOW = "custom_components.arpav_meteo_idro.config_flow"
COMUNI = ({"c1": "Padova (Pd)", "c2": "Vicenza (Vi)"}, {"c1": "z1", "c2": "z2"}, {"z1": "Zona z1", "z2": "Zona z2"})
ZONES = {"z1": "Pianura centrale", "z2": "Pedemontana"}
STATIONS = ({"s1": "Legnaro (Pd)"}, {"s1": {"codseqst": "s1", "latitudine": 45.34, "longitudine": 11.95}})


@pytest.fixture
def arpav_lists():
    """Mock the ARPAV lists used by the weather flow."""
    with (
        patch(f"{FLOW}.fetch_zones", AsyncMock(return_value=COMUNI)),
        patch(f"{FLOW}.fetch_zone_names", AsyncMock(return_value=ZONES)),
        patch(f"{FLOW}.fetch_stations", AsyncMock(return_value=STATIONS)),
    ):
        yield


async def _start_weather(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.MENU
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "weather"})


async def test_weather_flow_creates_entry(enable_custom_integrations, hass, arpav_lists):
    """Municipality → zone → station creates a weather location."""
    result = await _start_weather(hass)
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "weather"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1"})
    assert result["step_id"] == "zone"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1", "zone_id": "z1"})
    assert result["step_id"] == "station"

    with patch("custom_components.arpav_meteo_idro.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station_id": "s1"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["station_id"] == "s1"
    assert result["data"]["zone_id"] == "z1"
    assert result["data"]["station_latitude"] == 45.34
    assert result["result"].unique_id == "z1_s1"


async def test_weather_flow_rejects_duplicates(enable_custom_integrations, hass, arpav_lists):
    """The same zone and station cannot be configured twice."""
    MockConfigEntry(domain=DOMAIN, unique_id="z1_s1", data={"station_id": "s1"}).add_to_hass(hass)
    result = await _start_weather(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1", "zone_id": "z1"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station_id": "s1"})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"


@pytest.mark.parametrize("failing", ["fetch_zones", "fetch_zone_names", "fetch_stations"])
async def test_weather_flow_aborts_when_arpav_is_unreachable(enable_custom_integrations, hass, arpav_lists, failing):
    """A network error at any step aborts cleanly with cannot_connect."""
    with patch(f"{FLOW}.{failing}", AsyncMock(side_effect=aiohttp.ClientError("down"))):
        result = await _start_weather(hass)
        if result["type"] is FlowResultType.FORM:
            result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1"})
        if result["type"] is FlowResultType.FORM:
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {"comune_id": "c1", "zone_id": "z1"})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "cannot_connect"


def _weather_entry(hass):
    entry = MockConfigEntry(domain=DOMAIN, unique_id="z1_s1", data={
        "comune_id": "c1", "comune_name": "Padova (Pd)", "zone_id": "z1", "zone_name": "Pianura centrale",
        "station_id": "s1", "station_name": "Legnaro (Pd)", "station_latitude": 45.34, "station_longitude": 11.95})
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def option_lists():
    """Mock the lists of the weather options flow."""
    with (
        patch(f"{FLOW}.fetch_stations_air", AsyncMock(return_value=({"a1": "Padova - urbana"}, {}))),
        patch(f"{FLOW}.metar.async_fetch_stations", AsyncMock(return_value=[])),
    ):
        yield


async def test_weather_options(enable_custom_integrations, hass, option_lists):
    """The options are saved; the custom thresholds open a second step."""
    entry = _weather_entry(hass)
    answers = {CONF_INFER_CONDITION: CONF_INFER_CONDITION_FROM_SENSORS, CONF_OBSERVATIONS: {}, CONF_AIR_QUALITY: {}}

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "init"
    result = await hass.config_entries.options.async_configure(result["flow_id"], answers)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_INFER_CONDITION] == CONF_INFER_CONDITION_FROM_SENSORS

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**answers, CONF_INFER_CONDITION: CONF_INFER_CONDITION_FROM_SENSORS_WITH_CUSTOM_THRESHOLDS})
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "thresholds"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_weather_options_abort_when_arpav_is_unreachable(enable_custom_integrations, hass):
    """The options flow aborts cleanly when the air quality lists cannot be read."""
    entry = _weather_entry(hass)
    fetch = AsyncMock(side_effect=aiohttp.ClientError("down"))
    with patch(f"{FLOW}.fetch_stations_air", fetch):
        result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "cannot_connect"
    # the first list fails: the other two requests are not even created, so none is
    # left pending (RuntimeWarning: coroutine ... was never awaited)
    assert fetch.call_count == fetch.await_count == 1


# --- the station list: nearest to home first, province shown once ---------------------

def _st(name, province, lat, lon):
    return {"nome_stazione": name, "provincia": province, "latitudine": lat, "longitudine": lon}


# Padova, Legnaro (about 8 km), Concadirame (Rovigo, about 50 km), Cortina (far), no coordinates
RAW = {
    "s_cort": _st("Cortina", "BELLUNO", 46.54, 12.14),
    "s_conc": _st("Concadirame (Rovigo)", "ROVIGO", 45.05, 11.55),
    "s_legn": _st("Legnaro", "PADOVA", 45.34, 11.95),
    "s_none": _st("Senza coordinate", "VENEZIA", None, None),
    "s_bad": _st("Coordinate rotte", "VICENZA", "north", "east"),
}
RAW_NAMES = {sid: f"{s['nome_stazione']} ({s['provincia'].title()})" for sid, s in sorted(
    RAW.items(), key=lambda item: item[1]["nome_stazione"])}
HOME = (45.4064, 11.8768)


def test_station_options_nearest_first_with_distance():
    """With a home position the stations are sorted by distance, each labelled with it."""
    options = station_options(RAW_NAMES, RAW, *HOME)
    assert [o["value"] for o in options] == ["s_legn", "s_conc", "s_cort", "s_bad", "s_none"]
    assert options[0]["label"].startswith("Legnaro (Padova) – ") and options[0]["label"].endswith(" km")
    assert options[1]["label"].startswith("Concadirame (Rovigo) – ")
    # no coordinates, or unusable ones: listed last, without distance, alphabetical
    assert options[3]["label"] == "Coordinate rotte (Vicenza)"
    assert options[4]["label"] == "Senza coordinate (Venezia)"


def test_station_options_without_home_is_the_alphabetical_list():
    """No usable home position: today's order, no distances."""
    for home in ((0.0, 0.0), (None, None), (float("nan"), 11.0), (95.0, 11.0)):
        options = station_options(RAW_NAMES, RAW, *home)
        assert [o["value"] for o in options] == list(RAW_NAMES)
        assert all(" km" not in o["label"] for o in options)


def test_station_options_ties_keep_the_alphabetical_order():
    """Stations at the same distance stay in the order of the (alphabetical) input."""
    twins = {"a": _st("Alfa", "PADOVA", 45.5, 11.9), "b": _st("Beta", "PADOVA", 45.5, 11.9)}
    names = {"a": "Alfa (Padova)", "b": "Beta (Padova)"}
    assert [o["value"] for o in station_options(names, twins, *HOME)] == ["a", "b"]


def test_station_label_does_not_repeat_the_province():
    """A name that already carries the province is not doubled; the others get it once."""
    stations = {
        "x": _st("Concadirame (Rovigo)", "ROVIGO", None, None),
        "y": _st("Legnaro", "PADOVA", None, None),
        "z": _st("Lozzo (rovigo)", "ROVIGO", None, None),
    }
    names = {"x": "stored x", "y": "stored y", "z": "stored z"}
    labels = {o["value"]: o["label"] for o in station_options(names, stations, 0.0, 0.0)}
    assert labels == {"x": "Concadirame (Rovigo)", "y": "Legnaro (Padova)", "z": "Lozzo (rovigo)"}


def test_station_label_falls_back_to_the_stored_name():
    """An entry without the raw name or province keeps the name built by fetch_stations."""
    options = station_options({"s1": "Legnaro (Pd)", "s2": "Altra (Pd)"},
                              {"s1": {"codseqst": "s1"}, "s2": {"nome_stazione": "Altra"}}, 0.0, 0.0)
    assert [o["label"] for o in options] == ["Legnaro (Pd)", "Altra (Pd)"]


async def _station_form(hass):
    result = await _start_weather(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1"})
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1", "zone_id": "z1"})


async def test_weather_flow_lists_stations_nearest_first(enable_custom_integrations, hass, caplog):
    """The station step is sorted by distance; the entry created is the same as before."""
    names = {"s_cort": "Cortina (Belluno)", "s_conc": "Concadirame (Rovigo) (Rovigo)", "s_legn": "Legnaro (Padova)"}
    stations = {k: dict(v, codseqst=k) for k, v in RAW.items() if k in names}
    await hass.config.async_update(latitude=HOME[0], longitude=HOME[1])
    caplog.clear()  # the core config update above logs the position itself
    with (
        patch(f"{FLOW}.fetch_zones", AsyncMock(return_value=COMUNI)),
        patch(f"{FLOW}.fetch_zone_names", AsyncMock(return_value=ZONES)),
        patch(f"{FLOW}.fetch_stations", AsyncMock(return_value=(names, stations))),
    ):
        result = await _station_form(hass)
        assert result["step_id"] == "station"
        options = result["data_schema"].schema["station_id"].config["options"]
        assert [o["value"] for o in options] == ["s_legn", "s_conc", "s_cort"]
        assert "Concadirame (Rovigo) – " in options[1]["label"] and "(Rovigo) (Rovigo)" not in options[1]["label"]

        with patch("custom_components.arpav_meteo_idro.async_setup_entry", return_value=True):
            result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station_id": "s_conc"})
    # unique ID, title and data are exactly what the flow always produced
    assert result["result"].unique_id == "z1_s_conc"
    assert result["title"] == "Padova (Pd) / Stazione di Concadirame (Rovigo) (Rovigo) "
    assert result["data"]["station_name"] == "Concadirame (Rovigo) (Rovigo)"
    assert result["data"]["station_latitude"] == 45.05
    assert "45.4064" not in str(result["data"]) and "11.8768" not in str(result["data"])
    ours = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("custom_components.arpav_meteo_idro"))
    assert "45.4064" not in ours and " km" not in ours


async def test_weather_flow_without_home_keeps_the_alphabetical_stations(enable_custom_integrations, hass):
    """No home position: alphabetical, no distance, nothing preselected."""
    names = {"s_conc": "Concadirame (Rovigo) (Rovigo)", "s_legn": "Legnaro (Padova)"}
    stations = {k: dict(v, codseqst=k) for k, v in RAW.items() if k in names}
    await hass.config.async_update(latitude=0.0, longitude=0.0)
    with (
        patch(f"{FLOW}.fetch_zones", AsyncMock(return_value=COMUNI)),
        patch(f"{FLOW}.fetch_zone_names", AsyncMock(return_value=ZONES)),
        patch(f"{FLOW}.fetch_stations", AsyncMock(return_value=(names, stations))),
    ):
        result = await _station_form(hass)
    key = next(k for k in result["data_schema"].schema if k == "station_id")
    assert key.default is vol_UNDEFINED
    options = result["data_schema"].schema["station_id"].config["options"]
    assert [(o["value"], o["label"]) for o in options] == [
        ("s_conc", "Concadirame (Rovigo)"), ("s_legn", "Legnaro (Padova)")]


def test_station_with_the_null_island_placeholder_has_no_distance():
    """A station published at (0, 0) is treated as having no coordinates."""
    stations = {"n": _st("Segnaposto", "PADOVA", 0, 0), "l": _st("Legnaro", "PADOVA", 45.34, 11.95)}
    names = {"n": "Segnaposto (Padova)", "l": "Legnaro (Padova)"}
    options = station_options(names, stations, *HOME)
    assert [o["value"] for o in options] == ["l", "n"]
    assert options[1]["label"] == "Segnaposto (Padova)"
