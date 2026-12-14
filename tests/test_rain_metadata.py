# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Metadata of the rainfall sensors: state class, unit, device class (#47; no Home Assistant needed).

``const.py`` and ``rain.py`` are loaded by path, as in ``test_rain.py``. The pairs
checked here are the ones Home Assistant accepts (``sensor/const.py`` of 2026.10.4:
``precipitation`` allows every state class and mm/cm/in; ``precipitation_intensity``
allows only ``measurement`` and the volumetric flux units).
"""

import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "arpav_meteo_idro"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"arpav_{name}", COMPONENT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


const = _load("const")
rain = _load("rain")

ROLLING = ("1h", "3h", "6h", "12h", "24h", "48h")
EXPECTED = {
    "precipitation": ("mm", "precipitation", "measurement"),
    "precipitation_hourly": ("mm/h", "precipitation_intensity", "measurement"),
    "precipitation_cumulative_today": ("mm", "precipitation", "total_increasing"),
    **{f"precipitation_cumulative_{window}": ("mm", "precipitation", "measurement") for window in ROLLING},
}


@pytest.mark.parametrize("key", sorted(EXPECTED))
def test_rain_sensor_metadata(key):
    """Snapshot: unit, device class and state class of every rainfall sensor."""
    sensor = const.SENSOR_TYPES[key]
    assert (sensor["unit"], sensor["device_class"], sensor["state_class"]) == EXPECTED[key]


def test_rolling_windows_are_not_total_increasing():
    """A rolling sum falls when the rain leaves the window: it is no meter (Recorder would add it up)."""
    for key, sensor in const.SENSOR_TYPES.items():
        if key.startswith("precipitation_cumulative_") and key != "precipitation_cumulative_today":
            assert sensor["state_class"] == "measurement", key


def test_only_the_48_hour_window_is_disabled_by_default():
    """Every other sensor is enabled; the 48 hour one is opt-in."""
    disabled = {key for key, sensor in const.SENSOR_TYPES.items() if sensor.get("enabled_default") is False}
    assert disabled == {"precipitation_cumulative_48h"}


def test_every_rain_window_has_a_sensor_and_a_translation():
    """The sensor keys follow the windows of rain.py, with the unique_id pattern of the others."""
    windows = {f"{hours}h" for hours in rain.WINDOW_HOURS} | {rain.TODAY}
    assert {key.removeprefix("precipitation_cumulative_")
            for key in const.SENSOR_TYPES if key.startswith("precipitation_cumulative_")} == windows
    for lang in ("en", "it"):
        sensors = json.loads((COMPONENT / "translations" / f"{lang}.json").read_text(encoding="utf-8"))[
            "entity"]["sensor"]
        for key in EXPECTED:
            assert "{station_name}" in sensors[key]["name"], (lang, key)


def test_the_longest_window_fits_the_loop_bound():
    """The defence in depth of rain.py must not cut the longest window."""
    assert max(rain.WINDOW_HOURS) * 12 <= rain.MAX_WINDOW_SAMPLES
