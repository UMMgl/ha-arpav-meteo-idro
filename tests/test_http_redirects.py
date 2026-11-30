# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Redirect handling of every request: each hop stays on the origin of its endpoint.

``get_within_origins`` is tested directly, then through the real fetch function of
each module that makes requests (weather coordinator, forecast, air quality, sky
brightness, setup flow, METAR), so that none of them can be sent to another host.
"""

import pathlib
import re
from urllib.parse import urlsplit

import aiohttp
import pytest

pytest.importorskip("fcntl")  # Home Assistant tests need a POSIX system
pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.helpers.aiohttp_client import async_get_clientsession  # noqa: E402
from homeassistant.helpers.update_coordinator import UpdateFailed  # noqa: E402

from custom_components.arpav_meteo_idro import (  # noqa: E402
    brightness_statistics,
    config_flow,
    coordinator,
    http_limits,
    hydro_coordinator,
    metar,
    weather,
)
from custom_components.arpav_meteo_idro.const import API_BASE  # noqa: E402

ARPAV = "https://api.arpa.veneto.it"
AVWX = "https://aviationweather.gov"
EVIL = "https://evil.example/x"
JSON = {"Content-Type": "application/json"}


def _redirect(mock, url, location, status=302):
    mock.get(url, status=status, headers={"Location": location})


def _requested(mock):
    return [str(url) for _method, url, _data, _headers in mock.mock_calls]


# --- the helper ---------------------------------------------------------------


def test_url_origin_accepts_only_plain_https():
    """Only https URLs without userinfo have an origin; the default port is explicit."""
    assert http_limits.url_origin("https://api.arpa.veneto.it/REST") == ("https", "api.arpa.veneto.it", 443)
    assert http_limits.url_origin("https://API.arpa.veneto.it:443/x") == ("https", "api.arpa.veneto.it", 443)
    for url in (
        "http://api.arpa.veneto.it/x",
        "ftp://api.arpa.veneto.it/x",
        "https://user@api.arpa.veneto.it/x",
        "https://:pw@api.arpa.veneto.it/x",
        "https://api.arpa.veneto.it:abc/x",
        "https:///x",
        "/relative/path",
    ):
        assert http_limits.url_origin(url) is None, url


def test_allowed_origins_refuses_an_invalid_base():
    """A base URL that is not plain https can never become an allowed origin."""
    with pytest.raises(ValueError):
        http_limits.allowed_origins("http://api.arpa.veneto.it/REST/v1")


def test_origin_sets_per_kind_of_request():
    """Each kind of request has exactly the origin of its fixed base URL."""
    assert {("https", "api.arpa.veneto.it", 443)} == http_limits.ARPAV_API_ORIGINS
    assert {("https", "aviationweather.gov", 443)} == metar.ALLOWED_ORIGINS
    assert {("https", "meteo.arpa.veneto.it", 443)} == hydro_coordinator._ALLOWED_ORIGINS


async def _get(session, url, origins=None):
    async with http_limits.get_within_origins(
        session, url, origins or http_limits.ARPAV_API_ORIGINS
    ) as response:
        response.raise_for_status()
        return await http_limits.read_json_limited(response)


async def test_same_origin_redirects_are_followed(enable_custom_integrations, hass, aioclient_mock):
    """Absolute, root-relative and path-relative redirects on the same origin work."""
    session = async_get_clientsession(hass)
    _redirect(aioclient_mock, f"{ARPAV}/a", f"{ARPAV}/b", 301)
    _redirect(aioclient_mock, f"{ARPAV}/b", "/REST/c", 307)
    _redirect(aioclient_mock, f"{ARPAV}/REST/c", "d", 308)
    _redirect(aioclient_mock, f"{ARPAV}/REST/d", "https://api.arpa.veneto.it:443/REST/e", 303)
    aioclient_mock.get(f"{ARPAV}/REST/e", json={"ok": True}, headers=JSON)
    assert await _get(session, f"{ARPAV}/a") == {"ok": True}
    assert aioclient_mock.call_count == 5


@pytest.mark.parametrize(
    "location",
    [
        EVIL,  # another host
        "https://api.arpa.veneto.it.evil.example/x",  # look-alike host
        "https://meteo.arpa.veneto.it/x",  # another ARPAV host, not allowed for this request
        "https://aviationweather.gov/api/data/metar",  # allowed for METAR, not for ARPAV
        "http://api.arpa.veneto.it/x",  # another scheme
        "https://user:pw@api.arpa.veneto.it/x",  # userinfo
        "https://api.arpa.veneto.it:8443/x",  # another port
        "https://api.arpa.veneto.it:abc/x",  # malformed port
        "//evil.example/x",  # scheme-relative, other host
        "https://169.254.169.254/latest/meta-data",
    ],
)
async def test_redirect_to_another_origin_is_rejected(
    enable_custom_integrations, hass, aioclient_mock, location
):
    """A redirect anywhere else is a failed request and the target is never requested."""
    session = async_get_clientsession(hass)
    _redirect(aioclient_mock, f"{ARPAV}/a", location)
    with pytest.raises(aiohttp.InvalidURL):
        await _get(session, f"{ARPAV}/a")
    assert aioclient_mock.call_count == 1


async def test_redirect_without_location_is_rejected(enable_custom_integrations, hass, aioclient_mock):
    """A redirect that names no destination is a failed request."""
    session = async_get_clientsession(hass)
    aioclient_mock.get(f"{ARPAV}/a", status=302)
    with pytest.raises(aiohttp.ClientError, match="redirect without Location"):
        await _get(session, f"{ARPAV}/a")


async def test_hop_limit(enable_custom_integrations, hass, aioclient_mock):
    """Five hops are followed, a sixth is refused before it is requested."""
    session = async_get_clientsession(hass)
    for hop in range(1, 6):
        _redirect(aioclient_mock, f"{ARPAV}/h{hop - 1}", f"{ARPAV}/h{hop}")
    aioclient_mock.get(f"{ARPAV}/h5", json=[1], headers=JSON)
    assert await _get(session, f"{ARPAV}/h0") == [1]

    aioclient_mock.clear_requests()
    for hop in range(1, 7):
        _redirect(aioclient_mock, f"{ARPAV}/h{hop - 1}", f"{ARPAV}/h{hop}")
    aioclient_mock.get(f"{ARPAV}/h6", json=[1], headers=JSON)
    with pytest.raises(aiohttp.ClientError, match="too many redirects"):
        await _get(session, f"{ARPAV}/h0")
    assert aioclient_mock.call_count == http_limits.MAX_REDIRECTS + 1
    assert f"{ARPAV}/h6" not in _requested(aioclient_mock)


async def test_redirect_loop_is_rejected(enable_custom_integrations, hass, aioclient_mock):
    """A redirect loop stops after the hop limit."""
    session = async_get_clientsession(hass)
    _redirect(aioclient_mock, f"{ARPAV}/a", f"{ARPAV}/b")
    _redirect(aioclient_mock, f"{ARPAV}/b", f"{ARPAV}/a")
    with pytest.raises(aiohttp.ClientError, match="too many redirects"):
        await _get(session, f"{ARPAV}/a")
    assert aioclient_mock.call_count == http_limits.MAX_REDIRECTS + 1


async def test_start_url_outside_the_origins_is_rejected(enable_custom_integrations, hass, aioclient_mock):
    """The first URL is checked too, before any request is made."""
    session = async_get_clientsession(hass)
    with pytest.raises(aiohttp.InvalidURL):
        await _get(session, EVIL)
    assert aioclient_mock.call_count == 0


async def test_error_status_after_a_redirect_is_returned(enable_custom_integrations, hass, aioclient_mock):
    """The final response is yielded whatever its status: the caller decides."""
    session = async_get_clientsession(hass)
    _redirect(aioclient_mock, f"{ARPAV}/a", f"{ARPAV}/b")
    aioclient_mock.get(f"{ARPAV}/b", status=503)
    async with http_limits.get_within_origins(session, f"{ARPAV}/a", http_limits.ARPAV_API_ORIGINS) as response:
        assert response.status == 503


async def test_size_limit_applies_after_a_redirect(enable_custom_integrations, hass, aioclient_mock):
    """The download limit applies to the response reached after a redirect."""
    session = async_get_clientsession(hass)
    _redirect(aioclient_mock, f"{ARPAV}/a", f"{ARPAV}/big")
    aioclient_mock.get(f"{ARPAV}/big", content=b"[" + b"1," * 1000 + b"1]", headers=JSON)
    async with http_limits.get_within_origins(session, f"{ARPAV}/a", http_limits.ARPAV_API_ORIGINS) as response:
        with pytest.raises(http_limits.ResponseTooLargeError):
            await http_limits.read_json_limited(response, 100)


# --- every module that makes requests -------------------------------------------


async def test_forecast_follows_a_same_origin_redirect(enable_custom_integrations, hass, aioclient_mock):
    """The forecast bulletin is still read after a redirect within the ARPAV API."""
    url = f"{API_BASE}/bollettini_meteo_simboli_en?zona=13"
    _redirect(aioclient_mock, url, f"{API_BASE}/moved?zona=13")
    aioclient_mock.get(f"{API_BASE}/moved?zona=13", json={"data": []}, headers=JSON)
    forecasts, data = await coordinator._fetch_forecast_data(hass, 13)
    assert forecasts == [] and data == {"data": []}


async def _call_coordinator(hass, method, *args):
    instance = object.__new__(coordinator.ArpaVenetoDataUpdateCoordinator)
    instance.hass = hass
    return await getattr(instance, method)(*args)


_SPAN = metar.SEARCH_RANGE_DEGREES
_BBOX = f"{45.4 - _SPAN:.4f},{11.9 - _SPAN:.4f},{45.4 + _SPAN:.4f},{11.9 + _SPAN:.4f}"

CROSS_ORIGIN_CASES = [
    # (request URL, call)
    (f"{API_BASE}/meteo_meteogrammi_tabella?codseqst=902",
     lambda hass: _call_coordinator(hass, "fetch_station_data", 902)),
    (f"{API_BASE}/aria_valori_orari?codseqst=500",
     lambda hass: _call_coordinator(hass, "fetch_air_quality_data", 500, "PM10")),
    (f"{API_BASE}/meteo_meteogrammi?rete=MGRAMMIBRI&coordcd=20067&orario=0",
     lambda hass: _call_coordinator(hass, "get_night_sky_brightness", 45.4, 11.9)),
    (f"{API_BASE}/meteo_brillanza_tabella?codseqst=300",
     lambda hass: _call_coordinator(hass, "_fetch_station_brightness", 300)),
    (f"{API_BASE}/bollettini_meteo_simboli_en?zona=13",
     lambda hass: coordinator._fetch_forecast_data(hass, 13)),
    (f"{API_BASE}/bollettini_meteo_giornate",
     lambda hass: weather.async_get_forecast(async_get_clientsession(hass))),
    (f"{API_BASE}/meteo_meteogrammi_tabella?codseqst=903",
     lambda hass: weather.async_get_current_conditions(async_get_clientsession(hass), 903)),
    (f"{API_BASE}/meteo_brillanza_tabella?codseqst=301",
     lambda hass: brightness_statistics._fetch(
         async_get_clientsession(hass), f"{API_BASE}/meteo_brillanza_tabella?codseqst=301")),
    (f"{API_BASE}/bollettini_meteo_simboli_en",
     lambda hass: config_flow.fetch_zone_names(hass)),
    (f"{API_BASE}/meteo_comuni",
     lambda hass: config_flow.fetch_zones(hass)),
    (f"{API_BASE}/meteo_meteogrammi?rete=MGRAMMI&coordcd=18&orario=0",
     lambda hass: config_flow.fetch_stations(hass)),
    (f"{API_BASE}/aria_elenco_stazioni?cod_parametro=5",
     lambda hass: config_flow.fetch_stations_air(hass, 5)),
    (f"{metar.API_BASE}/metar?ids=LIPZ&format=json",
     lambda hass: metar.async_fetch_observation(hass, "LIPZ", raise_errors=True)),
    (f"{metar.API_BASE}/stationinfo?bbox={_BBOX}&format=json",
     lambda hass: metar.async_fetch_stations(hass, 45.4, 11.9, lambda lat, lon: 0.0)),
]


@pytest.mark.parametrize(("url", "call"), CROSS_ORIGIN_CASES)
async def test_every_request_refuses_a_redirect_to_another_host(
    enable_custom_integrations, hass, aioclient_mock, url, call
):
    """Each fetch function refuses the redirect before contacting the other host.

    ``InvalidURL`` only comes from the origin check: without it the 302 would reach
    the caller and fail differently (``UpdateFailed``, ``ContentTypeError``).
    """
    _redirect(aioclient_mock, url, EVIL)
    aioclient_mock.get(EVIL, json={"data": []}, headers=JSON)
    with pytest.raises(aiohttp.InvalidURL):
        await call(hass)
    assert EVIL not in _requested(aioclient_mock)
    assert aioclient_mock.call_count == 1


@pytest.mark.parametrize(("url", "call"), CROSS_ORIGIN_CASES)
async def test_every_request_follows_a_same_origin_redirect(
    enable_custom_integrations, hass, aioclient_mock, url, call
):
    """Each fetch function follows a redirect on its own origin to the new URL.

    The target answers 503, so every caller fails on the status of the target,
    which proves it was requested (a distinct path: the mock matches queries loosely).
    """
    parts = urlsplit(url)
    target = f"{parts.scheme}://{parts.netloc}/moved/elsewhere"
    _redirect(aioclient_mock, url, target)
    aioclient_mock.get(target, status=503)
    with pytest.raises((aiohttp.ClientResponseError, UpdateFailed)):
        await call(hass)
    assert _requested(aioclient_mock)[-1] == target
    assert aioclient_mock.call_count == 2


async def test_metar_follows_a_same_origin_redirect(enable_custom_integrations, hass, aioclient_mock):
    """A METAR redirect within aviationweather.gov is followed and its answer is used."""
    url = f"{metar.API_BASE}/metar?ids=LIPZ&format=json"
    _redirect(aioclient_mock, url, f"{AVWX}/api/data/v2/metar?ids=LIPZ&format=json", 301)
    aioclient_mock.get(f"{AVWX}/api/data/v2/metar?ids=LIPZ&format=json", json=[], headers=JSON)
    assert await metar.async_fetch_observation(hass, "LIPZ", raise_errors=True) is None
    assert aioclient_mock.call_count == 2


async def test_metar_refuses_a_redirect_to_the_arpav_api(enable_custom_integrations, hass, aioclient_mock):
    """The origins are per kind of request: METAR may not be sent to ARPAV either."""
    url = f"{metar.API_BASE}/metar?ids=LIPZ&format=json"
    _redirect(aioclient_mock, url, f"{API_BASE}/meteo_comuni")
    with pytest.raises(aiohttp.InvalidURL):
        await metar.async_fetch_observation(hass, "LIPZ", raise_errors=True)
    assert aioclient_mock.call_count == 1


# requests made outside the helper: a method call on anything named like a session,
# a module-level aiohttp call or a session built by hand, other HTTP clients, or
# redirects tuned by hand
_BYPASS = re.compile(
    r"\b\w*session\w*\s*(\(\s*\w*\s*\))?\s*\.\s*(get|post|put|patch|delete|head|options|request|ws_connect)\s*\("
    r"|\baiohttp\s*\.\s*(request|ClientSession)\s*\("
    r"|\bgetattr\s*\(\s*\w*session"
    r"|^\s*(import|from)\s+(requests|httpx|urllib\.request|urllib3|http\.client)\b"
    r"|allow_redirects",
    re.IGNORECASE | re.MULTILINE,
)


def test_no_request_bypasses_the_redirect_check():
    """Every request of the package goes through ``get_within_origins``.

    The shared session may only be obtained and passed on: a request method called
    on something named like a session, in any module but ``http_limits.py``, fails.
    """
    package = pathlib.Path(__file__).parents[1] / "custom_components" / "arpav_meteo_idro"
    offenders = [
        f"{path.relative_to(package)}: {match.group(0)}"
        for path in sorted(package.rglob("*.py"))
        if path.name != "http_limits.py"
        for match in _BYPASS.finditer(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


@pytest.mark.parametrize(
    "line",
    [
        "async with session.get(url) as response:",
        "await self._session.post(url, json=body)",
        "async_get_clientsession(hass).get(url)",
        "async with aiohttp.ClientSession() as client:",
        "await aiohttp.request('GET', url)",
        "getattr(session, 'get')(url)",
        "import requests",
        "from urllib.request import urlopen",
        "session.get(url, allow_redirects=True)",
    ],
)
def test_bypass_pattern_catches_direct_requests(line):
    """The static check recognises the usual ways of making a request directly."""
    assert _BYPASS.search(line)
