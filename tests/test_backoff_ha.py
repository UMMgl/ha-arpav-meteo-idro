# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Back-off and concurrency limit of the weather and METAR requests, end to end (CRA SR-8).

The endpoints are served from recorded payloads (no network); the clock is frozen
and moved by hand to cross the retry times.
"""

import asyncio
import gc
from datetime import timedelta
from unittest.mock import patch

import pytest

pytest.importorskip("fcntl")  # Home Assistant tests need a POSIX system
pytest.importorskip("pytest_homeassistant")

import aiohttp  # noqa: E402
from homeassistant.helpers.update_coordinator import UpdateFailed  # noqa: E402
from homeassistant.util import dt as dt_util  # noqa: E402

from custom_components.arpav_meteo_idro import backoff, const, metar  # noqa: E402
from custom_components.arpav_meteo_idro import brightness_statistics as bs  # noqa: E402
from custom_components.arpav_meteo_idro import coordinator as coord  # noqa: E402

from .helpers import FakeSession  # noqa: E402
from .test_weather_entry import _entity_id, _routes, _setup  # noqa: E402

STATION_ROUTE = "meteo_meteogrammi_tabella"
METAR_ROUTE = "aviationweather.gov"
BASE = timedelta(minutes=5)  # the default update interval
JITTER = 1.0 + backoff.JITTER_FRACTION


def _patch_session(session):
    return (
        patch.object(coord, "async_get_clientsession", lambda hass: session),
        patch.object(metar, "async_get_clientsession", lambda hass: session),
        patch.object(bs, "async_get_clientsession", lambda hass: session),
    )


@pytest.fixture
def api():
    """Serve the recorded payloads to every aiohttp session."""
    session = FakeSession(_routes())
    p1, p2, p3 = _patch_session(session)
    with p1, p2, p3:
        yield session


def _station_requests(api):
    return sum(STATION_ROUTE in url for url in api.requests)


def _metar_requests(api):
    return sum(METAR_ROUTE in url for url in api.requests)


async def _refresh(hass, coordinator):
    await coordinator.async_refresh()
    await hass.async_block_till_done()


def _wait(state):
    return state.next_retry_at - dt_util.utcnow()


async def test_failures_back_off_and_a_success_resets(enable_custom_integrations, hass, api, freezer):
    """Requests stop while waiting, the wait grows up to the cap, one success resets it."""
    entry = await _setup(hass, api)
    coordinator = entry.runtime_data.coordinator
    state = coordinator._weather_backoff
    weather = _entity_id(hass, "weather", "weather.arpav_c1_s1")
    healthy = api.routes[STATION_ROUTE]
    assert state.consecutive_failures == 0

    api.routes[STATION_ROUTE] = ({}, 500)
    before = _station_requests(api)

    # first failure: no wait, the next regular update retries
    await _refresh(hass, coordinator)
    assert _station_requests(api) == before + 1
    assert state.consecutive_failures == 1
    assert state.next_retry_at is None
    assert coordinator.last_update_success is False
    assert hass.states.get(weather).state == "unavailable"

    # second failure: wait of 2 x the interval, plus up to 20 % of jitter
    await _refresh(hass, coordinator)
    assert _station_requests(api) == before + 2
    assert BASE * 2 <= _wait(state) <= BASE * 2 * JITTER

    # while waiting no request is made, and the update fails as before
    for _ in range(3):
        await _refresh(hass, coordinator)
    assert _station_requests(api) == before + 2
    assert coordinator.last_update_success is False
    assert isinstance(coordinator.last_exception, UpdateFailed)
    assert coordinator.last_exception.translation_key == "fetch_failed"
    assert hass.states.get(weather).state == "unavailable"

    # third failure: 4 x the interval
    freezer.tick(timedelta(minutes=13))
    await _refresh(hass, coordinator)
    assert _station_requests(api) == before + 3
    assert BASE * 4 <= _wait(state) <= BASE * 4 * JITTER

    # fourth and later failures: 8 x the interval would be 40 minutes, the cap is lower
    for _ in range(3):
        freezer.tick(backoff.MAX_RETRY_DELAY + timedelta(minutes=1))
        await _refresh(hass, coordinator)
        assert _wait(state) == backoff.MAX_RETRY_DELAY
    assert _station_requests(api) == before + 6

    # the endpoint recovers: the first attempt after the wait resets everything
    api.routes[STATION_ROUTE] = healthy
    freezer.tick(backoff.MAX_RETRY_DELAY + timedelta(minutes=1))
    await _refresh(hass, coordinator)
    assert coordinator.last_update_success is True
    assert state.consecutive_failures == 0
    assert state.next_retry_at is None
    assert hass.states.get(weather).state != "unavailable"

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_network_errors_back_off_too(enable_custom_integrations, hass, api, freezer):
    """A timeout or a connection error counts as a failure, and is re-raised while waiting."""
    entry = await _setup(hass, api)
    coordinator = entry.runtime_data.coordinator
    api.routes[STATION_ROUTE] = TimeoutError()
    before = _station_requests(api)

    await _refresh(hass, coordinator)
    await _refresh(hass, coordinator)
    assert _station_requests(api) == before + 2
    assert isinstance(coordinator.last_exception, TimeoutError)

    await _refresh(hass, coordinator)  # waiting: no request, same failure
    assert _station_requests(api) == before + 2
    assert isinstance(coordinator.last_exception, TimeoutError)
    assert coordinator.last_update_success is False

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_no_station_data_still_surfaces_while_backing_off(
        enable_custom_integrations, hass, api, freezer):
    """The no_station_data error of a silent station is not hidden by the back-off."""
    entry = await _setup(hass, api)
    coordinator = entry.runtime_data.coordinator
    api.routes[STATION_ROUTE] = {"data": []}
    before = _station_requests(api)

    for _ in range(4):
        await _refresh(hass, coordinator)
        assert coordinator.last_update_success is False
        assert isinstance(coordinator.last_exception, UpdateFailed)
        assert coordinator.last_exception.translation_key == "no_station_data"
        assert coordinator.last_exception.translation_placeholders == {"station": "s1"}
    assert _station_requests(api) == before + 2  # the other two attempts were skipped

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_healthy_path_is_unchanged(enable_custom_integrations, hass, api, freezer):
    """Without failures there is no wait and every update makes its requests."""
    entry = await _setup(hass, api)
    coordinator = entry.runtime_data.coordinator
    assert coordinator.update_interval == BASE

    before = _station_requests(api)
    for _ in range(3):
        await _refresh(hass, coordinator)
        assert coordinator.last_update_success is True
    assert _station_requests(api) == before + 3
    assert coordinator._weather_backoff.next_retry_at is None
    assert coordinator._weather_backoff.consecutive_failures == 0

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_metar_backs_off_independently_of_the_weather(
        enable_custom_integrations, hass, api, freezer):
    """A failing METAR waits longer; the station data keep updating, and vice versa."""
    entry = await _setup(hass, api, {const.CONF_OBSERVATIONS: {const.CONF_METAR_STATION: "LIPZ"}})
    coordinator = entry.runtime_data.coordinator
    metar_state, weather_state = coordinator._metar_backoff, coordinator._weather_backoff
    healthy = api.routes[METAR_ROUTE]
    assert metar_state.consecutive_failures == 0

    api.routes[METAR_ROUTE] = aiohttp.ClientError("down")
    before = _metar_requests(api)
    step = metar.MIN_FETCH_INTERVAL + timedelta(minutes=1)

    freezer.tick(step)
    await _refresh(hass, coordinator)
    assert _metar_requests(api) == before + 1
    assert metar_state.consecutive_failures == 1
    assert metar_state.next_retry_at is None

    freezer.tick(step)
    await _refresh(hass, coordinator)
    assert _metar_requests(api) == before + 2
    assert metar.MIN_FETCH_INTERVAL * 2 <= _wait(metar_state) <= metar.MIN_FETCH_INTERVAL * 2 * JITTER

    # the weather update succeeds and is not slowed down; no request to the METAR meanwhile
    freezer.tick(step)
    await _refresh(hass, coordinator)
    assert coordinator.last_update_success is True
    assert _metar_requests(api) == before + 2
    assert weather_state.consecutive_failures == 0
    assert weather_state.next_retry_at is None

    # the endpoint recovers: after the wait the report is fetched and the schedule resets
    api.routes[METAR_ROUTE] = healthy
    freezer.tick(backoff.MAX_RETRY_DELAY + timedelta(minutes=1))
    await _refresh(hass, coordinator)
    assert _metar_requests(api) == before + 3
    assert metar_state.consecutive_failures == 0
    assert metar_state.next_retry_at is None
    assert coordinator.data["metar"] is not None

    # the other way round: the station fails, the METAR schedule is not touched
    api.routes[STATION_ROUTE] = ({}, 500)
    for _ in range(2):
        freezer.tick(step)
        await _refresh(hass, coordinator)
    assert weather_state.consecutive_failures == 2
    assert metar_state.consecutive_failures == 0

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_metar_error_is_returned_as_none_by_default(hass, api):
    """Outside the coordinator a network error is still just 'no report'."""
    api.routes[METAR_ROUTE] = aiohttp.ClientError("down")
    assert await metar.async_fetch_observation(hass, "LIPZ") is None
    with pytest.raises(aiohttp.ClientError):
        await metar.async_fetch_observation(hass, "LIPZ", raise_errors=True)


class _TrackingSession(FakeSession):
    """A session that counts the requests in flight at once."""

    def __init__(self, routes):
        super().__init__(routes)
        self.in_flight = 0
        self.peak = 0

    def get(self, url, **kwargs):
        return _Tracked(super().get(url, **kwargs), self)


class _Tracked:
    def __init__(self, response, session):
        self._response = response
        self._session = session

    async def __aenter__(self):
        self._session.in_flight += 1
        self._session.peak = max(self._session.peak, self._session.in_flight)
        for _ in range(5):  # let the other callers run: a slot must keep them out
            await asyncio.sleep(0)
        return await self._response.__aenter__()

    async def __aexit__(self, *exc):
        self._session.in_flight -= 1
        return False


WEATHER_ROUTES = (STATION_ROUTE, "bollettini_meteo_simboli_en", "aria_valori_orari")


def _weather_requests(api, since):
    """Return the station, forecast and air-quality requests made after ``since``."""
    return [url for url in api.requests[since:] if any(r in url for r in WEATHER_ROUTES)]


async def test_failed_station_request_leaves_nothing_pending(
    enable_custom_integrations, hass, api, recwarn
):
    """A failing station request stops the update before the other requests are even created.

    The requests run one after the other; a coroutine created in advance and never
    awaited would be left pending (RuntimeWarning: coroutine ... was never awaited).
    """
    entry = await _setup(hass, api, {const.CONF_AIR_QUALITY: {
        const.CONF_PM10_STATION: "1", const.CONF_PM25_STATION: "2", const.CONF_OZONE_STATION: "3"}})
    coordinator = entry.runtime_data.coordinator
    created = []
    real_forecast, real_air = coord._fetch_forecast_data, coordinator.fetch_air_quality_data

    def forecast(*args):
        created.append("forecast")
        return real_forecast(*args)

    def air_quality(station_id, parametro):
        created.append(parametro)
        return real_air(station_id, parametro)

    healthy = api.routes[STATION_ROUTE]
    api.routes[STATION_ROUTE] = ({}, 500)
    with (
        patch.object(coord, "_fetch_forecast_data", forecast),
        patch.object(coordinator, "fetch_air_quality_data", air_quality),
    ):
        before = len(api.requests)
        await _refresh(hass, coordinator)
        gc.collect()  # a pending coroutine warns when it is collected
        assert coordinator.last_update_success is False
        assert isinstance(coordinator.last_exception, UpdateFailed)
        assert coordinator.last_exception.translation_key == "fetch_failed"
        assert created == []
        assert _weather_requests(api, before) == [f"{coord.API_BASE}/{STATION_ROUTE}?codseqst={coordinator.station_id}"]
        assert not [w for w in recwarn if "was never awaited" in str(w.message)]

        # once the station answers, the same requests as before, in the same order
        api.routes[STATION_ROUTE] = healthy
        coordinator._weather_backoff.record_success()
        before = len(api.requests)
        await _refresh(hass, coordinator)
    assert coordinator.last_update_success is True
    assert created == ["forecast", "PM10", "PM2.5", "O3"]
    assert [url.rsplit("/", 1)[1] for url in _weather_requests(api, before)] == [
        f"{STATION_ROUTE}?codseqst={coordinator.station_id}",
        f"bollettini_meteo_simboli_en?zona={coordinator.zone_id}",
        "aria_valori_orari?codseqst=1",
        "aria_valori_orari?codseqst=2",
        "aria_valori_orari?codseqst=3",
    ]

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_requests_in_flight_are_capped_across_entries(enable_custom_integrations, hass, api):
    """Weather and METAR requests of many entries share the same few slots."""
    entry = await _setup(hass, api, {const.CONF_OBSERVATIONS: {const.CONF_METAR_STATION: "LIPZ"}})
    coordinator = entry.runtime_data.coordinator
    tracking = _TrackingSession(_routes())
    p1, p2, p3 = _patch_session(tracking)
    with p1, p2, p3:
        now = dt_util.utcnow()
        await asyncio.gather(
            *(coordinator.fetch_air_quality_data("1", "PM10") for _ in range(6)),
            *(coordinator._async_fetch_metar(now) for _ in range(6)),
            *(coord._fetch_forecast_data(hass, 13) for _ in range(6)),
        )
    assert backoff.request_slot(hass) is backoff.request_slot(hass)
    assert tracking.peak == backoff.MAX_CONCURRENT_REQUESTS
    assert tracking.in_flight == 0
    assert len(tracking.requests) == 18

    assert await hass.config_entries.async_unload(entry.entry_id)
