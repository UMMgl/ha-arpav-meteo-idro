# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""A weather location end to end: coordinator, weather entity, sensors and services.

The ARPAV and METAR endpoints are served from recorded payloads under
``tests/fixtures`` (no network): timestamps are shifted to the present because
the integration compares them with the clock.
"""

import copy
import json
import logging
from datetime import UTC, datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest

pytest.importorskip("fcntl")  # Home Assistant tests need a POSIX system
pytest.importorskip("pytest_homeassistant")

import aiohttp  # noqa: E402
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError  # noqa: E402
from homeassistant.helpers import entity_registry as er  # noqa: E402
from homeassistant.helpers.update_coordinator import UpdateFailed  # noqa: E402
from homeassistant.setup import async_setup_component  # noqa: E402
from pytest_homeassistant.common import MockConfigEntry  # noqa: E402

from custom_components.arpav_meteo_idro import brightness_statistics as bs  # noqa: E402
from custom_components.arpav_meteo_idro import coordinator as coord  # noqa: E402
from custom_components.arpav_meteo_idro import const, http_limits, metar  # noqa: E402
from custom_components.arpav_meteo_idro.const import DOMAIN  # noqa: E402
from custom_components.arpav_meteo_idro.provenance import Provenance  # noqa: E402
from custom_components.arpav_meteo_idro.thresholds import DayThresholds, NightThresholds  # noqa: E402

from .helpers import FakeResponse, FakeSession, load_json  # noqa: E402

FMT = "%Y-%m-%dT%H:%M:%S"
STATION = "s1"
UNIQUE_WEATHER = "weather.arpav_c1_s1"


def _arpav_now():
    """Return the current time as ARPAV writes it: fixed UTC+1, no offset."""
    return (datetime.now(UTC) + timedelta(hours=1)).replace(tzinfo=None, microsecond=0)


def _shifted(payload, field, newest):
    """Return a copy of a recorded payload whose newest ``field`` is ``newest``."""
    payload = copy.deepcopy(payload)
    items = payload["data"]
    stamps = {}
    for index, item in enumerate(items):
        try:
            stamps[index] = datetime.strptime(item[field], FMT)
        except (KeyError, ValueError):
            continue
    delta = newest - max(stamps.values())
    for index, stamp in stamps.items():
        items[index][field] = (stamp + delta).strftime(FMT)
    return payload


def _with_rain_series(payload, hours=30, rain=None):
    """Replace the 3 sparse PREC rows with a complete 5-minute series up to the newest one.

    The newest sample holds 0.2 mm, the one 10 minutes earlier 0.4 mm and the one
    exactly 6 hours earlier 1.0 mm: 0.6 mm in 1 h and 3 h, 0.6 mm in 6 h (its
    start is left out), 1.6 mm in 12 h and 24 h.
    """
    rows = [row for row in payload["data"] if row.get("tipo") != "PREC"]
    newest = max(datetime.strptime(row["dataora"], FMT)
                 for row in payload["data"] if row.get("tipo") == "PREC")
    rain = rain if rain is not None else {0: "0.2", 2: "0.4", 72: "1.0"}
    for k in range(hours * 12):
        rows.append({"nome_stazione": "Legnaro", "tipo": "PREC", "unitnm": "mm",
                     "dataora": (newest - timedelta(minutes=5 * k)).strftime(FMT),
                     "valore": rain.get(k, "0.0")})
    return {**payload, "data": rows}


def _forecast_payload():
    payload = load_json("arpav_forecast.json")
    today = datetime.now().date()
    for entry, offset in zip(payload["data"], (0, 0, 1, 2), strict=True):
        entry["scadenza"] = str(today + timedelta(days=offset))
    return payload


def _air_quality_payload():
    stamp = _arpav_now().strftime(FMT)
    return {"data": [
        {"PARAMETRO": "PM10", "DATA_ORA": stamp, "MEDIA": 22, "STAZIONE": "Mandria", "DATA": stamp},
        {"PARAMETRO": "PM10", "DATA_ORA": "2020-01-01T00:00:00", "MEDIA": 99, "STAZIONE": "Mandria"},
        {"PARAMETRO": "PM2.5", "DATA_ORA": stamp, "MEDIA": 12, "STAZIONE": "Mandria", "DATA": stamp},
        {"PARAMETRO": "O3", "DATA_ORA": stamp, "MEDIA": 80, "STAZIONE": "Mandria", "DATA": stamp},
        {"PARAMETRO": "NO2", "DATA_ORA": stamp, "MEDIA": 5, "STAZIONE": "Mandria"},
    ]}


def _metar_payload():
    reports = load_json("metar_reports.json")[:1]
    reports[0]["reportTime"] = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    return reports


def _routes():
    now = _arpav_now()
    return {
        "meteo_meteogrammi_tabella": _with_rain_series(_shifted(
            load_json("arpav_meteogrammi_tabella.json"), "dataora", now - timedelta(minutes=5))),
        "bollettini_meteo_simboli_en": _forecast_payload(),
        "aria_valori_orari": _air_quality_payload(),
        "meteo_meteogrammi?rete=MGRAMMIBRI": load_json("arpav_brightness_network.json"),
        # the shared fixture also holds malformed rows, which sort after valid timestamps
        "meteo_brillanza_tabella?codseqst=902": {"data": [
            {"dataora": (now - timedelta(hours=1)).strftime(FMT), "valore": "21.0"},
            {"dataora": (now - timedelta(hours=2)).strftime(FMT), "valore": "20.0"}]},
        "meteo_brillanza_tabella": {"data": []},
        "aviationweather.gov": _metar_payload(),
    }


@pytest.fixture
def api():
    """Serve the recorded ARPAV and METAR payloads to every aiohttp session."""
    session = FakeSession(_routes())
    with (
        patch.object(coord, "async_get_clientsession", lambda hass: session),
        patch.object(metar, "async_get_clientsession", lambda hass: session),
        patch.object(bs, "async_get_clientsession", lambda hass: session),
    ):
        yield session


def _entry(options=None):
    return MockConfigEntry(
        domain=DOMAIN,
        data={"comune_name": "Padova (Pd)", "comune_id": "c1", "zone_id": 13, "zone_name": "Pianura",
              "station_name": "Legnaro", "station_id": STATION,
              "station_latitude": 45.34, "station_longitude": 11.95},
        options=options or {},
    )


async def _setup(hass, api, options=None):
    entry = _entry(options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _entity_id(hass, domain, unique_id):
    return er.async_get(hass).async_get_entity_id(domain, DOMAIN, unique_id)


async def test_setup_exposes_weather_and_sensors(enable_custom_integrations, hass, api):
    """Station readings feed the weather entity and one sensor per type."""
    entry = await _setup(hass, api)

    weather = hass.states.get(_entity_id(hass, "weather", UNIQUE_WEATHER))
    assert weather.state == "rainy"  # precipitation overrides everything
    attrs = weather.attributes
    assert attrs["temperature"] == 30.5
    assert attrs["humidity"] == 55
    assert attrs["pressure"] == 1013.2
    assert attrs["wind_speed"] == 9.0
    assert attrs["wind_bearing"] == "E"
    assert attrs["visibility"] == 9.0
    assert attrs["uv_index"] == 2
    assert attrs["condition_source_rule"] == "precipitation"
    assert attrs["forecast_today_description"] in {"Poco nuvoloso", "Rovesci", "Sereno", "?"}
    assert "METAR" not in attrs["attribution"]

    sensor = hass.states.get(_entity_id(hass, "sensor", f"arpav_temperature_{STATION}"))
    assert sensor.state == "30.5"
    assert sensor.attributes["station_id"] == STATION
    assert sensor.attributes["source"] == "station"
    hourly = hass.states.get(_entity_id(hass, "sensor", f"arpav_precipitation_hourly_{STATION}"))
    assert float(hourly.state) == 2.4
    for window, expected in (("1h", 0.6), ("3h", 0.6), ("6h", 0.6), ("12h", 1.6), ("24h", 1.6)):
        cumulative = hass.states.get(
            _entity_id(hass, "sensor", f"arpav_precipitation_cumulative_{window}_{STATION}"))
        assert float(cumulative.state) == expected
    probability = hass.states.get(_entity_id(hass, "sensor", f"arpav_precipitation_probability_{STATION}"))
    assert probability.attributes["source"] == "forecast"

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_rome_time_zone_is_created_once_and_reused(enable_custom_integrations, hass, api):
    """No update builds a new ZoneInfo: the module-level object is reused."""
    entry = await _setup(hass, api)
    coordinator = entry.runtime_data.coordinator
    created = []
    real = coord.zoneinfo.ZoneInfo

    def counting(key, *args, **kwargs):
        created.append(key)
        return real(key, *args, **kwargs)

    with patch.object(coord.zoneinfo, "ZoneInfo", counting):
        await coordinator.async_refresh()
        await coordinator.async_refresh()
    assert coordinator.last_update_success is True
    assert "Europe/Rome" not in created
    assert coord.ROME_TZ is real("Europe/Rome")
    assert str(coord.ROME_TZ) == "Europe/Rome"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_weather_forecasts(enable_custom_integrations, hass, api):
    """Daily forecasts merge the half-days, twice daily ones are passed through."""
    entry = await _setup(hass, api)
    entity_id = _entity_id(hass, "weather", UNIQUE_WEATHER)

    async def forecasts(kind):
        response = await hass.services.async_call(
            "weather", "get_forecasts", {"entity_id": entity_id, "type": kind},
            blocking=True, return_response=True)
        return response[entity_id]["forecast"]

    daily = await forecasts("daily")
    assert len(daily) == 3
    assert daily[0]["temperature"] >= 30
    assert daily[0]["templow"] <= 18
    assert daily[1]["temperature"] == 31
    assert "templow" not in daily[1]
    assert daily[2].get("condition") is None

    twice = await forecasts("twice_daily")
    assert len(twice) == 2
    assert {f["is_daytime"] for f in twice} == {True, False}

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_optional_attributes_air_quality_and_metar(enable_custom_integrations, hass, api):
    """Raw data, air quality and an aerodrome are exposed when configured."""
    entry = await _setup(hass, api, {
        const.CONF_EXPOSE_FORECAST_JSON: True,
        const.CONF_EXPOSE_FORECAST_RAW: True,
        const.CONF_EXPOSE_SENSORS_RAW: True,
        const.CONF_AIR_QUALITY: {const.CONF_PM10_STATION: "1", const.CONF_PM25_STATION: "2",
                                 const.CONF_OZONE_STATION: "3"},
        const.CONF_OBSERVATIONS: {const.CONF_METAR_STATION: "LIPZ"},
    })

    attrs = hass.states.get(_entity_id(hass, "weather", UNIQUE_WEATHER)).attributes
    assert "METAR by NOAA" in attrs["attribution"]
    assert attrs["cloud_coverage"] == 50
    assert json.loads(attrs["forecast"])
    assert json.loads(attrs["raw_forecast"])["data"]
    assert attrs["raw_TARIA"]
    assert "ghi" in attrs
    assert len(attrs["sensors_raw"]) >= 9

    for key, expected in (("pm10", "22"), ("pm25", "12"), ("ozone", "80")):
        state = hass.states.get(_entity_id(hass, "sensor", f"arpav_{key}_{STATION}"))
        assert state.state == expected
        assert state.attributes["source"] == "air_quality_station"

    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("infer", [
    const.CONF_INFER_CONDITION_FROM_SENSORS_WITH_CUSTOM_THRESHOLDS,
    const.CONF_INFER_CONDITION_DISABLED,
])
async def test_infer_condition_modes(enable_custom_integrations, hass, api, infer):
    """Custom thresholds are used; a disabled inference leaves the condition unset."""
    entry = await _setup(hass, api, {
        const.CONF_INFER_CONDITION: infer, const.CONF_INFER_CONDITION_DAY_CLEAR_THRESHOLD: 0.9,
        const.CONF_ARCHIVE_BRIGHTNESS: True,
    })
    data = entry.runtime_data.coordinator.data
    if infer == const.CONF_INFER_CONDITION_DISABLED:
        assert "condition" not in data["sensors"]
    else:
        assert data["sensors"]["condition"] == "rainy"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_services(enable_custom_integrations, hass, api):
    """refresh_data, archive_brightness and their validation."""
    assert await async_setup_component(hass, "homeassistant", {})
    entry = await _setup(hass, api)

    await hass.services.async_call(DOMAIN, "refresh_data", {}, blocking=True)
    await hass.services.async_call(DOMAIN, "refresh_data", {"entry_id": entry.entry_id}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "refresh_data", {"entry_id": "nope"}, blocking=True)

    # no recorder in this test: nothing to import, but the call goes through
    await hass.services.async_call(DOMAIN, "archive_brightness", {"entry_id": entry.entry_id}, blocking=True)
    with (
        patch("custom_components.arpav_meteo_idro.async_archive_brightness",
              AsyncMock(side_effect=aiohttp.ClientError("down"))),
        pytest.raises(HomeAssistantError),
    ):
        await hass.services.async_call(DOMAIN, "archive_brightness", {}, blocking=True)

    # the entity can also be refreshed explicitly
    await hass.services.async_call(
        "homeassistant", "update_entity",
        {"entity_id": _entity_id(hass, "sensor", f"arpav_humidity_{STATION}")}, blocking=True)

    assert await hass.config_entries.async_unload(entry.entry_id)


def _weather_entity_id(hass):
    return _entity_id(hass, "weather", UNIQUE_WEATHER)


async def test_update_does_not_log_a_warning(enable_custom_integrations, hass, api, caplog):
    """A routine update logs "Fetching data" at DEBUG only, never at WARNING."""
    caplog.set_level(logging.WARNING)
    entry = await _setup(hass, api)
    await entry.runtime_data.coordinator.async_refresh()
    assert not [r for r in caplog.records if r.name.startswith("custom_components.arpav_meteo_idro.coordinator")]

    caplog.clear()
    caplog.set_level(logging.DEBUG, logger="custom_components.arpav_meteo_idro.coordinator")
    await entry.runtime_data.coordinator.async_refresh()
    fetching = [r for r in caplog.records if r.getMessage() == "Fetching data"]
    assert fetching
    assert {r.levelno for r in fetching} == {logging.DEBUG}

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_failed_station_fetch_is_an_update_failure(enable_custom_integrations, hass, api):
    """A non-200 answer is reported as UpdateFailed, by every endpoint."""
    entry = await _setup(hass, api)
    coordinator = entry.runtime_data.coordinator

    for key, call in (
        ("meteo_meteogrammi_tabella", lambda: coordinator.fetch_station_data(STATION)),
        ("aria_valori_orari", lambda: coordinator.fetch_air_quality_data("1", "PM10")),
        ("bollettini_meteo_simboli_en", lambda: coord._fetch_forecast_data(hass, 13)),
        ("meteo_meteogrammi?rete=MGRAMMIBRI", lambda: coordinator.get_night_sky_brightness(45.3, 11.9)),
        ("meteo_brillanza_tabella?codseqst=902", lambda: coordinator._fetch_station_brightness("902")),
    ):
        original = api.routes[key]
        api.routes[key] = ({}, 500)
        with pytest.raises(UpdateFailed):
            await call()
        api.routes[key] = original

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_silent_station_is_a_translated_update_failure(enable_custom_integrations, hass, api):
    """A station answering with no rows fails the update with a clear key, then recovers."""
    entry = await _setup(hass, api)
    coordinator = entry.runtime_data.coordinator
    assert hass.states.get(_weather_entity_id(hass)).state != "unavailable"
    original = api.routes["meteo_meteogrammi_tabella"]

    unusable = {"data": [  # rows that exist but give no value the integration uses
        {"tipo": "UNKNOWN", "valore": "1", "dataora": "2026-11-28T10:00:00", "nome_stazione": "x"},
        {"tipo": "TARIA", "valore": None, "dataora": "2026-11-28T10:00:00", "nome_stazione": "x"},
    ]}
    for silent in ({"data": []}, {}, FakeResponse(body=b""), [], {"data": None}, unusable):
        api.routes["meteo_meteogrammi_tabella"] = silent
        with pytest.raises(UpdateFailed) as err:
            await coordinator.fetch_station_data(STATION)
        assert err.value.translation_domain == DOMAIN
        assert err.value.translation_key == "no_station_data"
        assert err.value.translation_placeholders == {"station": STATION}

    # a station with at least one usable value is not affected by the unusable rows
    usable = copy.deepcopy(unusable)
    usable["data"].append({"tipo": "PRESS", "valore": "1013.2", "dataora": "2026-11-28T10:00:00",
                           "nome_stazione": "x"})
    api.routes["meteo_meteogrammi_tabella"] = usable
    data, _raw, sources = await coordinator.fetch_station_data(STATION)
    assert data["pressure"] == 1013.2
    assert set(sources) == {"pressure"}

    # an unusable row that ties a usable one (same type and time) does not hide it
    tied = {"data": [
        {"tipo": "TARIA", "valore": None, "dataora": "2026-11-28T10:00:00", "nome_stazione": "x"},
        {"tipo": "TARIA", "valore": "12.5", "dataora": "2026-11-28T10:00:00", "nome_stazione": "x"},
    ]}
    api.routes["meteo_meteogrammi_tabella"] = tied
    data, _raw, _sources = await coordinator.fetch_station_data(STATION)
    assert data["temperature"] == 12.5

    # through the coordinator: no UnboundLocalError, the entities become unavailable
    api.routes["meteo_meteogrammi_tabella"] = {"data": []}
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert coordinator.last_update_success is False
    assert isinstance(coordinator.last_exception, UpdateFailed)
    assert coordinator.last_exception.translation_key == "no_station_data"
    assert hass.states.get(_weather_entity_id(hass)).state == "unavailable"

    api.routes["meteo_meteogrammi_tabella"] = original
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert coordinator.last_update_success is True
    assert hass.states.get(_weather_entity_id(hass)).state != "unavailable"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_oversized_response_is_an_update_failure(enable_custom_integrations, hass, api, monkeypatch):
    """A body over the limit is an unusable answer on every endpoint, and the last data is kept."""
    entry = await _setup(hass, api)
    coordinator = entry.runtime_data.coordinator
    last_data = coordinator.data
    assert last_data is not None
    monkeypatch.setattr(http_limits, "MAX_JSON_RESPONSE_BYTES", 10)

    for call in (
        lambda: coordinator.fetch_station_data(STATION),
        lambda: coordinator.fetch_air_quality_data("1", "PM10"),
        lambda: coord._fetch_forecast_data(hass, 13),
        lambda: coordinator.get_night_sky_brightness(45.3, 11.9),
        lambda: coordinator._fetch_station_brightness("902"),
    ):
        with pytest.raises(http_limits.ResponseTooLargeError):
            await call()

    # through the coordinator: the refresh fails, the previous data stays available
    await coordinator.async_refresh()
    assert coordinator.last_update_success is False
    assert coordinator.data is last_data

    monkeypatch.undo()
    await coordinator.async_refresh()
    assert coordinator.last_update_success is True
    assert coordinator.data is not last_data
    assert await hass.config_entries.async_unload(entry.entry_id)


# --- sky classification ----------------------------------------------------

DAY = datetime(2026, 8, 18, 12, 0, tzinfo=timezone(timedelta(hours=1)))
NIGHT = datetime(2026, 8, 18, 1, 0, tzinfo=timezone(timedelta(hours=1)))
LAT, LON = 45.34, 11.95


@pytest.fixture
async def coordinator(enable_custom_integrations, hass, api):
    """Load a coordinator, to call the classification directly."""
    entry = await _setup(hass, api)
    yield entry.runtime_data.coordinator
    await hass.config_entries.async_unload(entry.entry_id)


async def _classify(coordinator, dt, sensors, **kwargs):
    return await coordinator.classify_sky(
        LAT, LON, dt, sensors, DayThresholds(), NightThresholds(), **kwargs)


@pytest.mark.parametrize(("sensors", "expected", "rule"), [
    ({"precipitation": 1, "temperature": -1}, "snowy", "precipitation"),
    ({"precipitation": 1, "temperature": 3}, "snowy-rainy", "precipitation"),
    ({"precipitation": 25, "temperature": 15}, "pouring", "precipitation"),
    ({"precipitation": 1, "temperature": 15}, "rainy", "precipitation"),
    ({"precipitation": 1}, "rainy", "precipitation"),
    ({"visibility": 0.5}, "fog", "visibility"),
    ({"visibility": 1.5, "humidity": 100}, "fog", "visibility"),
    ({"wind_speed": 45}, "windy", "wind"),
])
async def test_classify_overrides(coordinator, sensors, expected, rule):
    """Precipitation, visibility and wind override the sky."""
    condition, provenance = await _classify(coordinator, DAY, sensors)
    assert condition == expected
    assert provenance.rule == rule
    assert provenance.name is None or isinstance(provenance.name, str)


async def test_classify_override_uses_provenance_of_the_value(coordinator):
    """The value that decided keeps its own source."""
    sources = {"wind_speed": Provenance(source="metar", name="METAR X")}
    condition, provenance = await _classify(coordinator, DAY, {"wind_speed": 45}, sources=sources)
    assert (condition, provenance.source, provenance.name, provenance.rule) == ("windy", "metar", "METAR X", "wind")


@pytest.mark.parametrize(("ghi", "expected"), [(950, "sunny"), (550, "partlycloudy"), (100, "cloudy")])
async def test_classify_day_from_radiation(coordinator, ghi, expected):
    """The share of the clear-sky irradiance decides the day sky."""
    coordinator.day_condition = const.CONF_DAY_CONDITION_RADIATION
    condition, provenance = await _classify(coordinator, DAY, {"ghi": ghi})
    assert condition == expected
    assert provenance.rule == "solar_radiation"


async def test_classify_day_without_radiation_is_unknown(coordinator):
    """No pyranometer, no observed condition."""
    condition, provenance = await _classify(coordinator, DAY, {})
    assert (condition, provenance.source) == ("unknown", "unknown")


FORECAST = [
    {"datetime": datetime(2026, 8, 18, 8), "type": "twice_daily", "condition": "sunny"},
    {"datetime": datetime(2026, 8, 18, 17), "type": "twice_daily", "condition": "cloudy"},
    {"datetime": datetime(2026, 8, 18, 12), "type": "daily", "condition": "rainy"},
    {"datetime": datetime(2026, 8, 18, 12), "type": "daily", "condition": None},
]
OBSERVATION = metar.MetarObservation("LIPZ", observed_at="2026-08-18T10:00:00+00:00", cloud_coverage=100)


@pytest.mark.parametrize(("mode", "ghi", "observation", "expected", "source"), [
    (const.CONF_DAY_CONDITION_UNKNOWN, 900, OBSERVATION, "unknown", "unknown"),
    (const.CONF_DAY_CONDITION_FORECAST, 900, OBSERVATION, "sunny", "forecast"),
    (const.CONF_DAY_CONDITION_METAR, None, OBSERVATION, "cloudy", "metar"),
    (const.CONF_DAY_CONDITION_METAR, None, None, "sunny", "forecast"),
    (const.CONF_DAY_CONDITION_RADIATION_OR_METAR, 950, OBSERVATION, "sunny", "station"),
    (const.CONF_DAY_CONDITION_RADIATION_OR_METAR, None, OBSERVATION, "cloudy", "metar"),
    (const.CONF_DAY_CONDITION_RADIATION_OR_METAR, None, None, "unknown", "unknown"),
])
async def test_classify_day_modes(coordinator, mode, ghi, observation, expected, source):
    """Each day mode, with its fallbacks."""
    coordinator.day_condition = mode
    sensors = {} if ghi is None else {"ghi": ghi}
    with patch.object(coordinator, "async_metar_observation", AsyncMock(return_value=observation)):
        condition, provenance = await _classify(coordinator, DAY, sensors, forecast=FORECAST)
    assert (condition, provenance.source) == (expected, source)


@pytest.mark.parametrize(("mode", "brightness", "observation", "expected", "source"), [
    (const.CONF_NIGHT_CONDITION_UNKNOWN, 21, None, "unknown", "unknown"),
    (const.CONF_NIGHT_CONDITION_FORECAST, 21, None, "clear-night", "forecast"),
    (const.CONF_NIGHT_CONDITION_METAR, 21, OBSERVATION, "cloudy", "metar"),
    (const.CONF_NIGHT_CONDITION_METAR, 21, None, "clear-night", "forecast"),
    (const.CONF_NIGHT_CONDITION_BRIGHTNESS, 25, None, "clear-night", "sky_brightness_station"),
    (const.CONF_NIGHT_CONDITION_BRIGHTNESS, 19.5, None, "partlycloudy", "sky_brightness_station"),
    (const.CONF_NIGHT_CONDITION_BRIGHTNESS, 15, None, "cloudy", "sky_brightness_station"),
    (const.CONF_NIGHT_CONDITION_BRIGHTNESS, None, None, "unknown", "unknown"),
    (const.CONF_NIGHT_CONDITION_BRIGHTNESS_OR_FORECAST, None, None, "clear-night", "forecast"),
    (const.CONF_NIGHT_CONDITION_BRIGHTNESS_OR_FORECAST, 25, None, "clear-night", "sky_brightness_station"),
])
async def test_classify_night_modes(coordinator, mode, brightness, observation, expected, source):
    """Each night mode, with its fallbacks."""
    coordinator.night_condition = mode
    reading = None if brightness is None else coord.SkyBrightnessReading(brightness, "Padova", "2026-08-18T01:00:00+01:00")
    with (
        patch.object(coordinator, "async_metar_observation", AsyncMock(return_value=observation)),
        patch.object(coordinator, "get_night_sky_brightness", AsyncMock(return_value=reading)),
        patch.object(coord, "moon_illumination", lambda _dt: 0),  # no moon offset
    ):
        condition, provenance = await _classify(coordinator, NIGHT, {}, forecast=FORECAST)
    assert (condition, provenance.source) == (expected, source)


async def test_forecast_condition_without_forecast_is_unknown(coordinator):
    """No bulletin, no condition."""
    condition, provenance = coordinator._forecast_condition(DAY, None)
    assert (condition, provenance.source) == ("unknown", "unknown")
    assert coordinator._nearest_forecast(DAY, [{"condition": None}]) is None


async def test_night_sky_brightness_reading(coordinator):
    """The nearest station with a usable, recent reading wins; station names come from the network."""
    reading = await coordinator.get_night_sky_brightness(LAT, LON)
    assert reading.station_name == "Good Station"
    assert reading.value == 21.0
    assert reading.observed_at.endswith("+01:00")


@pytest.mark.parametrize("readings", [
    {"data": []},
    {"data": [{"dataora": "2020-01-01T00:00:00", "valore": "21"}]},  # too old
    {"data": [{"dataora": "bad", "valore": "21"}]},
    {"data": [{"dataora": "2999-01-01T00:00:00", "valore": "nope"}]},
    {"data": [{"dataora": "2999-01-01T00:00:00", "valore": "0"}]},
])
async def test_station_brightness_unusable_readings(coordinator, readings, api):
    """No data, stale, malformed or zero readings are not usable."""
    api.routes["meteo_brillanza_tabella?codseqst=902"] = readings
    assert await coordinator._fetch_station_brightness("902") is None
    assert await coordinator._fetch_station_brightness(None) is None


async def test_no_usable_brightness_anywhere(coordinator, api):
    """When no nearby station has a reading the answer is None."""
    api.routes["meteo_brillanza_tabella?codseqst=902"] = {"data": []}
    assert await coordinator.get_night_sky_brightness(LAT, LON) is None


async def test_metar_observation_is_cached_and_expires(coordinator):
    """No station, no report; fetched reports are reused for a while and dropped when stale."""
    coordinator.metar_station = None
    assert await coordinator.async_metar_observation() is None

    coordinator.metar_station = "LIPZ"
    fresh = metar.MetarObservation("LIPZ", observed_at=datetime.now(UTC).isoformat(), cloud_coverage=0)
    with patch.object(metar, "async_fetch_observation", AsyncMock(return_value=fresh)) as fetch:
        assert await coordinator.async_metar_observation() is fresh
        assert await coordinator.async_metar_observation() is fresh
        assert fetch.await_count == 1  # the second call is within the minimum interval

        coordinator._metar_fetched_at = datetime.now(UTC) - timedelta(hours=1)
        fetch.return_value = None  # the aerodrome stopped answering: keep the last report
        assert await coordinator.async_metar_observation() is fresh

        coordinator._metar_observation = metar.MetarObservation(
            "LIPZ", observed_at=(datetime.now(UTC) - timedelta(hours=5)).isoformat())
        assert await coordinator.async_metar_observation() is None


# --- helpers ---------------------------------------------------------------

def test_values_from_observation():
    """Every ARPAV measurement type maps to the sensor values it feeds."""
    f = coord._values_from_observation
    assert f({"tipo": "TARIA_2", "valore": "3.5"}) == {"temperature": 3.5}
    assert f({"tipo": "UMID", "valore": "55"}) == {"humidity": 55}
    assert f({"tipo": "VISIB", "valore": "1500"}) == {"visibility": 1.5}
    assert f({"tipo": "PRESS", "valore": "1000"}) == {"pressure": 1000.0}
    assert f({"tipo": "PREC", "valore": "0.4"}) == {"precipitation": 0.4}
    for sentinel in (">>", "", "n.d.", "NaN", "-0.2"):  # a missing sample, never 0 (#47)
        assert f({"tipo": "PREC", "valore": sentinel}) == {}
    assert f({"tipo": "DVENTO", "valore": "180"})["wind_bearing"] == "S"
    assert f({"tipo": "VVENTO", "valore": "10"}) == {"wind_speed": 36.0}
    assert f({"tipo": "BFOGL", "valore": "7"}) == {"leaf_wetness": 7.0}
    assert f({"tipo": "RADSOL", "valore": "0.9", "unitnm": "MJ/m2"}) == {"uv_index": 2, "ghi": 250}
    assert f({"tipo": "RADSOL", "valore": "500", "unitnm": "w/m2"}) == {"uv_index": 1, "ghi": 500}
    assert f({"tipo": "RADSOL", "valore": "500", "unitnm": "kWh"}) == {}
    assert f({"tipo": "XYZ", "valore": "1"}) == {}
    assert f({"tipo": "TARIA", "valore": None}) == {}
    assert f({"valore": "1"}) == {}


def test_fill_missing_values_only_fills_gaps():
    """An aerodrome completes the station data, never overrides it."""
    sensors = {"temperature": 20.0, "pressure": None}
    sources = {}
    observation = metar.MetarObservation(
        "LIPZ", observed_at="t", values={"temperature": 25.0, "pressure": 1010.0, "visibility": None})
    coord._fill_missing_values(sensors, sources, observation)
    assert sensors == {"temperature": 20.0, "pressure": 1010.0}
    assert sources["pressure"].source == "metar"
    assert "temperature" not in sources


def test_metar_never_fills_a_rainfall_total():
    """Not even a report that carried rainfall keys fills a window of the station (#47)."""
    sensors = {"precipitation_cumulative_24h": None, "precipitation_cumulative_48h": None,
               "precipitation_hourly": None, "precipitation": None}
    sources = {}
    values = dict.fromkeys(sensors, 5.0) | {"temperature": 25.0}
    coord._fill_missing_values(
        sensors, sources, metar.MetarObservation("LIPZ", observed_at="t", values=values))
    assert all(value is None for key, value in sensors.items() if key != "temperature")
    assert sensors["temperature"] == 25.0
    assert not [key for key in sources if key.startswith("precipitation")]


def test_measured_temperature_extremes():
    """Extremes are those of the last day reported; unreadable values are skipped."""
    items = [
        {"dataora": "2026-08-17T10:00:00", "valore": "40"},
        {"dataora": "2026-08-18T05:00:00", "valore": "17.2"},
        {"dataora": "2026-08-18T14:00:00", "valore": "30.5"},
        {"dataora": "2026-08-18T15:00:00", "valore": "bad"},
        {"dataora": None, "valore": "1"},
    ]
    assert coord._measured_temperature_extremes(items) == {"date": "2026-08-18", "min": 17.2, "max": 30.5}
    assert coord._measured_temperature_extremes([]) is None
    assert coord._measured_temperature_extremes([{"dataora": "2026-08-18T05:00:00", "valore": None}]) is None


def test_arpav_isoformat():
    """ARPAV times get their fixed offset; garbage is returned unchanged."""
    assert coord._arpav_isoformat("2026-08-18T14:00:00") == "2026-08-18T14:00:00+01:00"
    assert coord._arpav_isoformat(None) is None
    assert coord._arpav_isoformat("bad") == "bad"


def test_geometry_and_astronomy():
    """Distances and moon illumination are sane."""
    assert coord.haversine(45.0, 11.0, 45.0, 11.0) == 0
    assert coord.haversine(45.0, 11.0, 46.0, 11.0) == pytest.approx(111.2, abs=0.5)
    places = [{"latitudine": 46.0, "longitudine": 11.0, "n": "far"},
              {"latitudine": 45.1, "longitudine": 11.0, "n": "near"}]
    assert coord.find_nearest_location(places, 45.0, 11.0)["n"] == "near"
    assert [p["n"] for p in coord.sort_locations_by_distance(places, 45.0, 11.0)] == ["near", "far"]
    assert coord.mj_to_wm2(3.6) == 1000
    assert 0 <= coord.moon_illumination(DAY) <= 100
    assert coord.moon_illumination(datetime(2026, 8, 28, tzinfo=UTC)) > 90  # full moon, 28 Aug 2026
    assert coord.moon_illumination(datetime(2026, 8, 12, tzinfo=UTC)) < 5  # new moon, 12 Aug 2026


def test_forecast_helpers():
    """Forecast bulletin fields are parsed defensively."""
    assert coord._get_forecast_condition("b6.png") == "pouring"
    assert coord._get_forecast_condition("a1") == "sunny"
    assert coord._get_forecast_condition("nope") is None
    assert coord._get_forecast_temperature_dict({"temperatura": "10/20"}) == {
        "native_templow": 10.0, "native_temperature": 20.0}
    assert coord._get_forecast_temperature_dict({"temperatura": "15"}) == {"native_temperature": 15.0}
    assert coord._get_forecast_temperature_dict({"temperatura": ""}) == {"tempmiss": True}
    assert coord._parse_precipitation_prob("") is None
    assert coord._parse_precipitation_prob("40%") == 40
    assert coord._get_forecast_type("") == "daily"
    assert coord._get_forecast_type("night/morning") == "twice_daily"
    assert coord._get_forecast_type("other") is None
    assert coord._get_forecast_daytime_dict("") == {"is_daytime": True}
    assert coord._get_forecast_daytime_dict("night/morning") == {"is_daytime": False}
    assert coord._get_forecast_datetime("2026-08-18", "afternoon/evening").hour == 16
    assert coord._get_forecast_datetime("2026-08-18", "").hour == 12
    with pytest.raises(ValueError):
        coord._get_forecast_datetime("2026-08-18", "weekend")


# --- rainfall windows (#47) ------------------------------------------------

def _state(hass, key):
    return hass.states.get(_entity_id(hass, "sensor", f"arpav_{key}_{STATION}"))


def _set_prec(api, steps_back, valore):
    """Change the PREC sample ``steps_back`` × 5 minutes before the newest one."""
    rows = api.routes["meteo_meteogrammi_tabella"]["data"]
    prec = sorted((row for row in rows if row.get("tipo") == "PREC"),
                  key=lambda row: row["dataora"], reverse=True)
    prec[steps_back]["valore"] = valore


async def test_rain_windows_expose_their_provenance(enable_custom_integrations, hass, api):
    """value_kind tells measured, derived and forecast apart; windows give their extent."""
    entry = await _setup(hass, api)

    one = _state(hass, "precipitation_cumulative_1h").attributes
    assert one["source"] == "station"  # unchanged
    assert one["source_name"] == "Legnaro"
    assert one["value_kind"] == "derived"
    assert one["samples_expected"] == one["samples_valid"] == 12
    assert one["coverage"] == 1
    assert "partial_sum" not in one
    assert one["window_end"] == one["source_observed_at"]
    window = datetime.fromisoformat(one["window_end"]) - datetime.fromisoformat(one["window_start"])
    assert window == timedelta(hours=1)
    assert 0 <= one["age_minutes"] <= 10
    assert _state(hass, "precipitation_cumulative_24h").attributes["samples_expected"] == 288

    for key, kind in (("precipitation", "measured"), ("temperature", "measured"),
                      ("precipitation_hourly", "derived"), ("precipitation_cumulative_today", "derived"),
                      ("precipitation_probability", "forecast")):
        assert _state(hass, key).attributes["value_kind"] == kind, key
    assert "window_start" not in _state(hass, "precipitation_hourly").attributes

    # the condition keeps its own provenance, without a value kind
    weather = hass.states.get(_entity_id(hass, "weather", UNIQUE_WEATHER)).attributes
    assert weather["condition_source"] == "station"
    assert "condition_value_kind" not in weather
    assert "condition_coverage" not in weather
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_rain_entity_metadata_and_the_disabled_48_hour_window(enable_custom_integrations, hass, api):
    """State class, unit and device class of the rainfall sensors; the 48 h one is opt-in."""
    entry = await _setup(hass, api)

    for key, unit, device_class, state_class in (
        ("precipitation", "mm", "precipitation", "measurement"),
        ("precipitation_hourly", "mm/h", "precipitation_intensity", "measurement"),
        ("precipitation_cumulative_1h", "mm", "precipitation", "measurement"),
        ("precipitation_cumulative_24h", "mm", "precipitation", "measurement"),
        ("precipitation_cumulative_today", "mm", "precipitation", "total_increasing"),
    ):
        attributes = _state(hass, key).attributes
        assert attributes["unit_of_measurement"] == unit, key
        assert attributes["device_class"] == device_class, key
        assert attributes["state_class"] == state_class, key

    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"arpav_precipitation_cumulative_48h_{STATION}")
    assert entity_id is not None  # the entity exists in the registry...
    assert registry.async_get(entity_id).disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get(entity_id) is None  # ...but is off until the user enables it
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_rain_gap_is_unknown_never_zero(enable_custom_integrations, hass, api):
    """A sentinel inside the windows: unknown with partial_sum, other observations intact."""
    entry = await _setup(hass, api)
    coordinator = entry.runtime_data.coordinator

    for sentinel in (">>", None, "", "n.d.", "NaN", "-1"):
        _set_prec(api, 1, sentinel)
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert coordinator.last_update_success is True
        one = _state(hass, "precipitation_cumulative_1h")
        assert one.state == "unknown"
        assert one.attributes["samples_valid"] == 11
        assert one.attributes["coverage"] == round(11 / 12, 4)
        assert one.attributes["partial_sum"] == 0.6
        assert _state(hass, "precipitation_cumulative_24h").state == "unknown"
        assert float(_state(hass, "precipitation").state) == 0.2
        assert float(_state(hass, "precipitation_hourly").state) == 2.4
        assert _state(hass, "temperature").state == "30.5"

    _set_prec(api, 1, "0.0")
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert float(_state(hass, "precipitation_cumulative_1h").state) == 0.6
    assert "partial_sum" not in _state(hass, "precipitation_cumulative_1h").attributes
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_rain_sentinel_as_latest_sample(enable_custom_integrations, hass, api):
    """The newest PREC row is a sentinel: rain now unknown, never the previous value or 0."""
    _set_prec(api, 0, ">>")
    entry = await _setup(hass, api)

    assert _state(hass, "precipitation").state == "unknown"
    assert _state(hass, "precipitation_hourly").state == "unknown"
    assert _state(hass, "precipitation_cumulative_1h").state == "unknown"
    assert _state(hass, "temperature").state == "30.5"
    assert hass.states.get(_entity_id(hass, "weather", UNIQUE_WEATHER)).state not in {"unavailable", "rainy"}
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_rain_failure_keeps_the_other_observations(enable_custom_integrations, hass, api, caplog):
    """Whatever goes wrong in the rainfall windows, the update and the rest survive."""
    caplog.set_level(logging.DEBUG, logger="custom_components.arpav_meteo_idro.coordinator")
    with patch.object(coord, "precipitation_windows", side_effect=RuntimeError("boom")):
        entry = await _setup(hass, api)
    coordinator = entry.runtime_data.coordinator

    assert coordinator.last_update_success is True
    assert _state(hass, "temperature").state == "30.5"
    assert float(_state(hass, "precipitation").state) == 0.2
    assert _state(hass, "precipitation_cumulative_1h").state == "unknown"
    assert "Rainfall windows of station s1 not computed" in caplog.text
    assert await hass.config_entries.async_unload(entry.entry_id)


def test_metar_never_fills_rainfall():
    """An aerodrome has no rainfall comparable to the station's: never filled from METAR."""
    sensors = {"precipitation": None, "precipitation_cumulative_1h": None, "pressure": None}
    sources = {}
    observation = metar.MetarObservation("LIPZ", observed_at="t", values={
        "precipitation": 1.0, "precipitation_hourly": 2.0, "precipitation_cumulative_1h": 3.0,
        "precipitation_cumulative_today": 4.0, "pressure": 1010.0})
    coord._fill_missing_values(sensors, sources, observation)
    assert sensors == {"precipitation": None, "precipitation_cumulative_1h": None, "pressure": 1010.0}
    assert set(sources) == {"pressure"}
    assert sources["pressure"].kind == "measured"


def test_provenance_attributes():
    """value_kind and the details are added; source keeps its meaning."""
    plain = Provenance(source="station", name="Legnaro", observed_at="t")
    assert plain.as_attributes() == {"source": "station", "source_name": "Legnaro", "source_observed_at": "t"}
    derived = Provenance(source="station", kind="derived", details={"coverage": None, "samples_valid": 0})
    assert derived.as_attributes() == {"source": "station", "value_kind": "derived",
                                       "coverage": None, "samples_valid": 0}


async def test_recorder_skips_the_changing_attributes(
    recorder_mock, enable_custom_integrations, hass, api,
):
    """last_update, window_start, window_end and age_minutes stay out of the database."""
    from homeassistant.components.recorder import history  # noqa: PLC0415
    from homeassistant.util import dt as dt_util  # noqa: PLC0415

    start = dt_util.utcnow() - timedelta(seconds=1)
    entry = await _setup(hass, api)
    await hass.async_block_till_done()
    await recorder_mock.async_block_till_done()

    entity_ids = [_entity_id(hass, "sensor", f"arpav_{key}_{STATION}")
                  for key in ("precipitation_cumulative_1h", "temperature")]
    assert "window_start" in hass.states.get(entity_ids[0]).attributes  # in the state machine
    stored = await recorder_mock.async_add_executor_job(
        lambda: history.get_significant_states(
            hass, start, None, entity_ids, significant_changes_only=False))
    for entity_id in entity_ids:
        attributes = stored[entity_id][-1].attributes
        assert attributes["source"] == "station"
        assert attributes["value_kind"] in {"measured", "derived"}
        for unrecorded in ("last_update", "window_start", "window_end", "age_minutes"):
            assert unrecorded not in attributes
    one = stored[entity_ids[0]][-1].attributes
    assert one["coverage"] == 1
    assert one["samples_expected"] == 12
    assert "source_observed_at" in one  # kept in the history (decision 12)
    assert await hass.config_entries.async_unload(entry.entry_id)
