# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Rainfall after an update from 0.16.5: the long-term statistics and the documented automations.

The statistics are compiled by Home Assistant's own recorder, first from states with
the unit and state class of 0.16.5, then from the real sensors. The automations are
the YAML of ``docs/automations.md``, taken from the page as it is.
"""

import pathlib
import re
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

pytest.importorskip("fcntl")  # Home Assistant tests need a POSIX system
pytest.importorskip("pytest_homeassistant")

import yaml  # noqa: E402
from homeassistant.components.recorder.statistics import (  # noqa: E402
    async_update_statistics_metadata,
    get_metadata,
    statistics_during_period,
    validate_statistics,
)
from homeassistant.components.recorder.tasks import StatisticsTask  # noqa: E402
from homeassistant.core import CoreState  # noqa: E402
from homeassistant.helpers import entity_registry as er  # noqa: E402
from homeassistant.setup import async_setup_component  # noqa: E402
from pytest_homeassistant.common import async_fire_time_changed, async_mock_service  # noqa: E402
from pytest_homeassistant.components.recorder.common import async_wait_recording_done  # noqa: E402

from custom_components.arpav_meteo_idro import coordinator as coord  # noqa: E402
from custom_components.arpav_meteo_idro import metar  # noqa: E402
from custom_components.arpav_meteo_idro.const import DOMAIN, SENSOR_TYPES  # noqa: E402

from .helpers import FakeSession  # noqa: E402
from .test_weather_entry import STATION, _entry, _routes  # noqa: E402

START = datetime(2026, 12, 10, 10, 1, tzinfo=UTC)

# unit, device class and state class in 0.16.5 (const.py of that tag)
OLD = {
    "precipitation": ("mm/5min", "precipitation", "measurement"),
    "precipitation_hourly": ("mm/h", "precipitation_intensity", "total_increasing"),
    **{f"precipitation_cumulative_{w}": ("mm", "precipitation", "total_increasing")
       for w in ("1h", "3h", "6h", "12h", "24h", "today")},
}


async def _compile(recorder, hass, moment):
    """Compile the 5-minute statistics of the period that holds ``moment``."""
    await async_wait_recording_done(hass)
    period = moment.replace(minute=moment.minute - moment.minute % 5, second=0, microsecond=0)
    recorder.queue_task(StatisticsTask(period, False))
    await async_wait_recording_done(hass)  # also waits for a task that is running


async def _rows(recorder, hass, entity_id, *others):
    result = await recorder.async_add_executor_job(
        lambda: statistics_during_period(
            hass, START - timedelta(hours=1), None, {entity_id, *others}, "5minute", None, {"mean", "sum", "max"}))
    return result.get(entity_id, [])


async def _issues(recorder, hass, entity_ids):
    found = await recorder.async_add_executor_job(validate_statistics, hass)
    return {key: sorted(issue.type for issue in found.get(entity_id, []))
            for key, entity_id in entity_ids.items()}


async def _updated(recorder, hass, freezer):
    """Statistics of 0.16.5, then the sensors of this version under the same entity IDs."""
    freezer.move_to(START)
    assert await async_setup_component(hass, "sensor", {})  # its statistics platform
    await hass.async_block_till_done()
    entry = _entry()
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    ids = {key: registry.async_get_or_create(
        "sensor", DOMAIN, f"arpav_{key}_{STATION}", suggested_object_id=f"old_{key}", config_entry=entry).entity_id
        for key in OLD}
    for key, (unit, device_class, state_class) in OLD.items():
        hass.states.async_set(ids[key], "0.4", {
            "unit_of_measurement": unit, "device_class": device_class, "state_class": state_class})
    await _compile(recorder, hass, START)
    for entity_id in ids.values():
        assert len(await _rows(recorder, hass, entity_id)) == 1
        hass.states.async_remove(entity_id)

    now = START + timedelta(minutes=10)
    freezer.move_to(now)
    session = FakeSession(_routes())
    with (patch.object(coord, "async_get_clientsession", lambda hass: session),
          patch.object(metar, "async_get_clientsession", lambda hass: session)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    for key, entity_id in ids.items():
        state = hass.states.get(entity_id)
        assert state.attributes["unit_of_measurement"] == SENSOR_TYPES[key]["unit"]
        float(state.state)  # a number: the statistics have something to compile
    await _compile(recorder, hass, now)
    return entry, ids, now


async def test_statistics_after_the_update(recorder_mock, enable_custom_integrations, hass, freezer):
    """Only the 5-minute rain stops, with a reported issue; the totals go on with their new kind."""
    entry, ids, _ = await _updated(recorder_mock, hass, freezer)

    issues = await _issues(recorder_mock, hass, ids)
    assert issues == {key: ["units_changed"] if key == "precipitation" else [] for key in ids}
    metadata = await recorder_mock.async_add_executor_job(
        lambda: get_metadata(hass, statistic_ids=set(ids.values())))
    for key, entity_id in ids.items():
        rows = await _rows(recorder_mock, hass, entity_id)
        meta = metadata[entity_id][1]
        if key == "precipitation":
            assert len(rows) == 1  # nothing after the update
            assert meta["unit_of_measurement"] == "mm/5min"
        elif key == "precipitation_cumulative_today":
            assert len(rows) == 2 and rows[-1]["sum"] is not None
            assert meta["has_sum"] is True
        else:  # from a sum to mean, minimum and maximum
            assert len(rows) == 2 and rows[-1]["mean"] is not None
            assert all("sum" not in row for row in rows)  # asked alone: no sum at all
            # asked with a sensor that has a sum, the old value comes back, and no new one
            both = await _rows(recorder_mock, hass, entity_id, ids["precipitation_cumulative_today"])
            assert both[0]["sum"] is not None and both[-1]["sum"] is None
            assert meta["has_sum"] is False
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_fixing_the_unit_restarts_the_five_minute_rain(
    recorder_mock, enable_custom_integrations, hass, freezer,
):
    """Choosing the new unit (Developer tools, Statistics) keeps the history and goes on."""
    entry, ids, now = await _updated(recorder_mock, hass, freezer)
    entity_id = ids["precipitation"]
    async_update_statistics_metadata(hass, entity_id, new_unit_class="distance", new_unit_of_measurement="mm")
    await async_wait_recording_done(hass)

    later = now + timedelta(minutes=10)
    freezer.move_to(later)
    hass.states.async_set(entity_id, "0.6", hass.states.get(entity_id).attributes)
    await _compile(recorder_mock, hass, later)

    rows = await _rows(recorder_mock, hass, entity_id)
    assert [rows[0]["mean"], rows[-1]["max"]] == [0.4, 0.6]
    assert await _issues(recorder_mock, hass, {"precipitation": entity_id}) == {"precipitation": []}
    assert await hass.config_entries.async_unload(entry.entry_id)


# --- the automations of docs/automations.md -------------------------------------------------

PAGE = (pathlib.Path(__file__).parents[1] / "docs" / "automations.md").read_text(encoding="utf-8")
BLOCKS = [yaml.safe_load(re.sub(r"(?m)^  ", "", block))
          for block in re.findall(r"(?ms)^  ```yaml\n(.*?)^  ```", PAGE)]
RAIN = "sensor.arpa_veneto_weather_cumulative_precipitation_last_3_hours_in_legnaro_padova"
RIVER = "sensor.bacchiglione_a_vicenza_status"
HELPER = "input_boolean.rain_context_active"


def _automation(alias):
    return next(a for block in BLOCKS for a in (block.get("automation") or []) if a["alias"] == alias)


def _rain(hass, value, coverage=1, age=20):
    hass.states.async_set(RAIN, str(value), {
        "coverage": coverage, "age_minutes": age, "source_name": "Legnaro (Pd)",
        "window_start": "2026-12-10T07:40:00+00:00", "window_end": "2026-12-10T10:40:00+00:00"})


async def _pass(hass, freezer, minutes):
    """Let the time go by, one minute at a time."""
    for _ in range(minutes):
        freezer.tick(60)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()


async def _start(hass, alias, helper, initial=False):
    calls = async_mock_service(hass, "notify", "mobile_app_phone")
    if helper:
        assert await async_setup_component(hass, "input_boolean", {"input_boolean": {helper: {"initial": initial}}})
    assert await async_setup_component(hass, "automation", {"automation": [_automation(alias)]})
    await hass.async_block_till_done()
    return calls


async def test_rain_automation_sends_one_message_per_change(hass, freezer):
    """One message at the start, one at the end; gaps and swings between the thresholds send nothing."""
    freezer.move_to(START)
    await hass.config.async_set_time_zone("Europe/Rome")
    _rain(hass, 5)
    calls = await _start(hass, "Rainfall context at the station", "rain_context_active")
    assert calls == []

    _rain(hass, 25, coverage=0.9)  # incomplete, or too old: never a start
    await hass.async_block_till_done()
    _rain(hass, 25, age=70)
    await hass.async_block_till_done()
    assert calls == []

    _rain(hass, 22.4)
    await hass.async_block_till_done()
    assert len(calls) == 1 and hass.states.is_state(HELPER, "on")
    assert calls[0].data["title"] == "Accumulated rain at the station Legnaro (Pd)"
    message = calls[0].data["message"]
    assert "22.4 mm in 3 hours (from 2026-12-10 08:40 to 2026-12-10 11:40)" in message
    assert "above the 20 mm threshold" in message and "20 minutes old" in message

    for value in (15, 21, 18, 23):  # around the upper threshold: no more messages
        _rain(hass, value)
        await hass.async_block_till_done()
    assert len(calls) == 1
    _rain(hass, 15)  # between the thresholds for longer than the 30 minutes: not over
    await _pass(hass, freezer, 40)
    assert len(calls) == 1 and hass.states.is_state(HELPER, "on")

    _rain(hass, 8)
    await _pass(hass, freezer, 20)
    _rain(hass, "unknown", coverage=0.5)  # a gap: the 30 minutes start again
    await _pass(hass, freezer, 40)
    assert len(calls) == 1 and hass.states.is_state(HELPER, "on")
    _rain(hass, 8)
    await _pass(hass, freezer, 28)
    assert len(calls) == 1
    await _pass(hass, freezer, 4)
    assert len(calls) == 2 and hass.states.is_state(HELPER, "off")
    assert "Back to 8 mm in 3 hours" in calls[1].data["message"]


async def test_rain_automation_checks_the_state_after_a_reload(hass, freezer):
    """The total is already high when the automation is reloaded: the message is not lost."""
    freezer.move_to(START)
    _rain(hass, 30)
    calls = await _start(hass, "Rainfall context at the station", "rain_context_active")
    assert calls == []  # it was not running when the total crossed the threshold
    config = {"automation": [_automation("Rainfall context at the station")]}
    with patch("homeassistant.config.load_yaml_config_file", return_value=config):
        await hass.services.async_call("automation", "reload", blocking=True)
        await hass.async_block_till_done()
    assert len(calls) == 1 and hass.states.is_state(HELPER, "on")


@pytest.mark.parametrize(("value", "initial", "text"), [
    (30, False, "above the 20 mm threshold"), (4, True, "Back to 4 mm"), (15, True, None), (30, True, None)])
async def test_rain_automation_checks_the_state_at_start(hass, freezer, value, initial, text):
    """At the start of Home Assistant the helper is put right, with one message if it was wrong."""
    freezer.move_to(START)
    hass.set_state(CoreState.not_running)
    _rain(hass, value)
    calls = await _start(hass, "Rainfall context at the station", "rain_context_active", initial)
    assert calls == []
    await hass.async_start()  # the real start: it arms the automations, then fires the event
    await hass.async_block_till_done()
    assert [text in call.data["message"] for call in calls] == ([True] if text else [])
    assert hass.states.is_state(HELPER, "on" if value > 10 else "off")


async def test_rain_binary_sensor_variant(hass, freezer):
    """The variant without a helper: delays, gaps and one message per change."""
    freezer.move_to(START)
    _rain(hass, 5)
    template = next(block["template"] for block in BLOCKS if "template" in block)
    assert await async_setup_component(hass, "template", {"template": template})
    await hass.async_block_till_done()
    await _pass(hass, freezer, 31)
    calls = await _start(hass, "Rainfall context at the station (binary sensor)", None)
    sensor = "binary_sensor.rain_context_active"
    assert hass.states.is_state(sensor, "off") and calls == []

    _rain(hass, 25, coverage=0.9)  # incomplete: never a start
    await _pass(hass, freezer, 10)
    assert hass.states.is_state(sensor, "off") and calls == []
    _rain(hass, 25)
    await _pass(hass, freezer, 3)
    assert not hass.states.is_state(sensor, "on")
    await _pass(hass, freezer, 3)
    assert hass.states.is_state(sensor, "on") and len(calls) == 1
    _rain(hass, "unknown", coverage=0.5)
    await _pass(hass, freezer, 40)
    assert hass.states.is_state(sensor, "on") and len(calls) == 1
    _rain(hass, 15)  # between the thresholds
    await _pass(hass, freezer, 40)
    assert hass.states.is_state(sensor, "on") and len(calls) == 1
    _rain(hass, 8)
    await _pass(hass, freezer, 32)
    assert hass.states.is_state(sensor, "off") and len(calls) == 2
    assert calls[1].data["message"] == "The rain at the station Legnaro (Pd) is back low."


async def test_river_automation_waits_for_the_confirmation_time(hass, freezer):
    """A short excursion sends nothing; a confirmed one sends the band, then the return."""
    freezer.move_to(START)

    def river(state, level, quality="valid", age=0):
        hass.states.async_set(RIVER, state, {
            "quality": quality, "station_name": "Bacchiglione a Vicenza", "level_m": level, "trend": "rising",
            "source_observed_at": (datetime.now(UTC) - timedelta(minutes=age)).isoformat(),
            "guardia1_m": 3.0, "guardia2_m": 4.0, "guardia3_m": 5.0})

    river("below_g1", 1.0)
    calls = await _start(hass, "River level alert with confirmation", "vicenza_river_alert_sent")
    river("g1_g2", 3.2)
    await _pass(hass, freezer, 10)
    river("below_g1", 2.9)
    await _pass(hass, freezer, 25)
    assert calls == []  # neither the short excursion nor a return without an alert
    river("g1_g2", 3.4, quality="last_sample_invalid")
    await _pass(hass, freezer, 25)
    river("g1_g2", 3.4, age=80)  # older than 90 minutes before the 20 are over
    await _pass(hass, freezer, 25)
    assert calls == []
    river("below_g1", 2.9)
    river("g1_g2", 3.4)
    await _pass(hass, freezer, 22)
    assert len(calls) == 1 and "G1" in calls[0].data["message"]
    river("below_g1", 2.5)
    await _pass(hass, freezer, 22)
    assert len(calls) == 2
    assert hass.states.is_state("input_boolean.vicenza_river_alert_sent", "off")
    # its templates use now(): stop their timer
    await hass.services.async_call("automation", "turn_off", {"entity_id": "all"}, blocking=True)
