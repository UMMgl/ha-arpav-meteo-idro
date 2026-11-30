# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Weather station step with the integer ``codseqst`` of the real ARPAV API.

The live API (222 stations, checked 29/11/2026) publishes ``codseqst`` as a JSON
integer, e.g. ``300000069``. The selector of the station step only accepts string
option values and submits a string, so the flow has to map it back to the integer
key: the entry must keep ``station_id`` as an ``int``, as it always did.
"""

import re
from unittest.mock import patch

import pytest

pytest.importorskip("fcntl")  # Home Assistant tests need a POSIX system
pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant import config_entries  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402

from custom_components.arpav_meteo_idro import config_flow as flow  # noqa: E402
from custom_components.arpav_meteo_idro.const import API_BASE, DOMAIN  # noqa: E402

JSON = {"Content-Type": "application/json"}
ZONE_NAMES = {"data": [{"zonaid": 1, "zona": "Pianura centrale"}]}
COMUNI = {"data": [{"id": "c1", "comune": "Padova", "provincia": "PADOVA", "zonaid": 1}]}
STATIONS = {"data": [
    {"codseqst": 300000069, "nome_stazione": "Valdagno", "provincia": "VICENZA",
     "latitudine": 45.64, "longitudine": 11.3},
    {"codseqst": 300000012, "nome_stazione": "Legnaro", "provincia": "PADOVA",
     "latitudine": 45.34, "longitudine": 11.95},
]}


@pytest.fixture
def arpav(aioclient_mock):
    """Serve the lists with integer station codes, through the real helpers."""
    for name, payload in (
        ("bollettini_meteo_simboli_en", ZONE_NAMES),
        ("meteo_comuni", COMUNI),
        ("meteo_meteogrammi", STATIONS),
    ):
        aioclient_mock.get(re.compile(re.escape(f"{API_BASE}/{name}")), json=payload, headers=JSON)
    return aioclient_mock


async def _station_form(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "weather"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1"})
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"comune_id": "c1", "zone_id": 1})


async def test_real_api_station_codes_are_integers(hass, arpav):
    """Guard: the fixture really has the shape of the API (integer keys)."""
    names, stations = await flow.fetch_stations(hass)
    assert all(isinstance(key, int) for key in names) and all(isinstance(key, int) for key in stations)


async def test_station_form_opens_with_string_options(enable_custom_integrations, hass, arpav):
    """The selector configuration is valid and every option value is a string."""
    result = await _station_form(hass)

    assert result["type"] is FlowResultType.FORM and result["step_id"] == "station"
    options = result["data_schema"].schema["station_id"].config["options"]
    assert {o["value"] for o in options} == {"300000012", "300000069"}
    assert all(isinstance(o["value"], str) for o in options)
    # the form can be validated and serialised, as the frontend does
    assert result["data_schema"]({"station_id": "300000069"}) == {"station_id": "300000069"}


async def test_station_submit_creates_the_entry_with_the_integer_id(enable_custom_integrations, hass, arpav):
    """The entry is the one created before the selector: ``station_id`` stays an ``int``."""
    result = await _station_form(hass)
    with patch("custom_components.arpav_meteo_idro.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station_id": "300000069"})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "1_300000069"
    assert result["title"] == "Padova (Padova) / Stazione di Valdagno (Vicenza) "
    assert result["data"]["station_id"] == 300000069 and isinstance(result["data"]["station_id"], int)
    assert result["data"] == {
        "comune_id": "c1",
        "comune_name": "Padova (Padova)",
        "zone_id": 1,
        "zone_name": "Pianura centrale",
        "station_id": 300000069,
        "station_name": "Valdagno (Vicenza)",
        "station_latitude": 45.64,
        "station_longitude": 11.3,
    }


async def test_station_already_configured_with_integer_id_aborts(enable_custom_integrations, hass, arpav):
    """The unique ID is built from the integer, so an existing entry is still found."""
    MockConfigEntry(domain=DOMAIN, unique_id="1_300000069", data={"station_id": 300000069}).add_to_hass(hass)
    result = await _station_form(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station_id": "300000069"})

    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
