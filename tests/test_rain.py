# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Rainfall windows from the PREC series of a station (#47; no Home Assistant needed).

The numbers in the comments refer to the tests listed in §10 of the design note
of #47: what the windows must do with complete, short, late, holed, irregular,
duplicated and malformed series.
"""

import importlib.util
import math
import pathlib
import sys
import time
from datetime import datetime, timedelta, timezone

import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

ROOT = pathlib.Path(__file__).resolve().parents[1]

# load the module by path: the package __init__ needs Home Assistant
_spec = importlib.util.spec_from_file_location(
    "arpav_rain", ROOT / "custom_components" / "arpav_meteo_idro" / "rain.py")
rain = importlib.util.module_from_spec(_spec)
sys.modules["arpav_rain"] = rain
_spec.loader.exec_module(rain)

TZ = timezone(timedelta(hours=1))
FMT = "%Y-%m-%dT%H:%M:%S"
END = datetime(2026, 11, 30, 21, 0, tzinfo=TZ)
EXPECTED = {"1h": 12, "3h": 36, "6h": 72, "12h": 144, "24h": 288, "48h": 576}


def _series(end=END, hours=69, step=5, value=lambda k: 0.1):
    """Return PREC rows every ``step`` minutes for ``hours`` up to ``end``; k=0 is the last."""
    count = hours * 60 // step
    return [{"tipo": "PREC", "dataora": (end - timedelta(minutes=k * step)).strftime(FMT),
             "valore": str(value(k))} for k in range(count)]


def _drop(rows, stamp):
    return [row for row in rows if row["dataora"] != stamp.strftime(FMT)]


# --- 1. step and windows ----------------------------------------------------

def test_complete_series_gives_every_window():
    """69 h every 5 minutes: 12/36/72/144/288 samples, coverage 1, exact sums."""
    summary = rain.precipitation_windows(_series(value=lambda k: k % 3 * 0.1), END)
    assert summary.end == END
    assert summary.step_minutes == 5
    for name, expected in EXPECTED.items():
        window = summary.windows[name]
        assert window.samples_expected == expected
        assert window.samples_valid == expected
        assert window.coverage == 1
        assert window.value == round(math.fsum(k % 3 * 0.1 for k in range(expected)), 2)
        assert window.end == END
        assert window.start == END - timedelta(hours=int(name[:-1]))
        attributes = window.attributes()
        assert "partial_sum" not in attributes  # only below full coverage
        assert attributes["window_end"] == "2026-11-30T21:00:00+01:00"
        assert attributes["coverage"] == 1
        assert attributes["samples_expected"] == attributes["samples_valid"] == expected


# --- 2. boundary (start, end] -----------------------------------------------

def test_window_excludes_its_start_and_includes_its_end():
    """The sample stamped start covers the 5 minutes before the window."""
    rows = _series(value=lambda k: 0.0)
    for row in rows:
        if row["dataora"] == (END - timedelta(hours=1)).strftime(FMT):
            row["valore"] = "5.0"  # exactly at T_end - 1 h: outside the 1 h window
        if row["dataora"] == END.strftime(FMT):
            row["valore"] = "0.3"  # at T_end: inside
    summary = rain.precipitation_windows(rows, END)
    assert summary.windows["1h"].value == 0.3
    assert summary.windows["3h"].value == 5.3


# --- 3. anchored on the last sample, not on the clock -----------------------

def test_window_ends_at_the_last_sample_not_at_the_clock():
    """23 minutes of publishing delay: the 1 h window still holds 12 samples."""
    summary = rain.precipitation_windows(_series(), END + timedelta(minutes=23))
    window = summary.windows["1h"]
    assert window.end == END
    assert window.samples_valid == window.samples_expected == 12
    assert window.value == 1.2
    assert window.age_minutes == 23


# --- 4. gaps: a missing sample is never 0 -----------------------------------

def test_a_missing_sample_makes_the_window_unknown():
    """One sample removed: unknown, coverage below 1, partial_sum as lower bound."""
    rows = _drop(_series(value=lambda k: 0.5), END - timedelta(minutes=10))
    summary = rain.precipitation_windows(rows, END)
    window = summary.windows["1h"]
    assert window.value is None
    assert window.samples_valid == 11
    assert window.coverage == round(11 / 12, 4)
    assert window.partial_sum == 5.5
    assert window.attributes()["partial_sum"] == 5.5
    # every window that holds the gap is unknown, never a smaller number
    assert all(summary.windows[name].value is None for name in EXPECTED)


def test_a_dry_window_with_a_gap_is_not_zero():
    """A dry period with a gap is unknown, not 0 mm."""
    rows = _drop(_series(value=lambda k: 0.0), END - timedelta(minutes=30))
    window = rain.precipitation_windows(rows, END).windows["1h"]
    assert window.value is None
    assert window.partial_sum == 0.0


# --- 5. sentinels and negatives: missing, never an exception ----------------

@pytest.mark.parametrize("sentinel", [">>", None, "", "n.d.", "NaN", "nan", "inf", "-0.2", -1, True, "1e400", "1e308", "500.1", [], {}])
def test_sentinels_count_as_missing(sentinel):
    """A sentinel is a missing sample, never 0 and never an exception."""
    rows = _series()
    rows[3]["valore"] = sentinel
    summary = rain.precipitation_windows(rows, END)
    window = summary.windows["1h"]
    assert window.value is None
    assert window.samples_valid == 11
    assert window.partial_sum == 1.1


def test_sample_value():
    """Only a finite number, zero or more, is a valid sample."""
    assert rain.sample_value("0.4") == 0.4
    assert rain.sample_value(0) == 0.0
    assert rain.sample_value("-0") == 0.0
    for invalid in (">>", None, "", "n.d.", "NaN", "inf", "-inf", "-0.1", -3, True, False, "1e400", object()):
        assert rain.sample_value(invalid) is None


def test_a_sentinel_as_last_sample_keeps_t_end_but_no_intensity():
    """T_end is the last sample even if it is a sentinel; the intensity is then unknown."""
    rows = _series()
    rows[0]["valore"] = ">>"
    summary = rain.precipitation_windows(rows, END)
    assert summary.end == END
    assert summary.intensity is None
    assert summary.windows["1h"].value is None


# --- 6. short history --------------------------------------------------------

def test_short_history():
    """50 h published: the 24 h window is complete; a 30 h history would not be."""
    summary = rain.precipitation_windows(_series(hours=50), END)
    assert summary.windows["24h"].coverage == 1
    assert summary.windows["24h"].value == 28.8
    short = rain.precipitation_windows(_series(hours=20), END)
    assert short.windows["12h"].value == 14.4
    assert short.windows["24h"].value is None
    assert short.windows["24h"].samples_valid == 240
    assert short.windows["24h"].coverage == round(240 / 288, 4)


def test_the_48_hour_window_with_the_history_arpav_publishes():
    """The shortest history seen (14/12, just after the series start moved) is 48.67 h: complete.

    584 samples, from 12/12 00:05 to 14/12 00:40 solar time, as measured.
    """
    end = datetime(2026, 12, 14, 0, 40, tzinfo=TZ)
    rows = [{"tipo": "PREC", "dataora": (end - timedelta(minutes=5 * k)).strftime(FMT), "valore": "0.1"}
            for k in range(584)]
    assert rows[-1]["dataora"] == "2026-12-12T00:05:00"
    window = rain.precipitation_windows(rows, end + timedelta(minutes=17)).windows["48h"]
    assert window.samples_expected == window.samples_valid == 576
    assert window.coverage == 1
    assert window.value == 57.6
    assert window.start == end - timedelta(hours=48)
    assert window.attributes()["window_end"] == "2026-12-14T00:40:00+01:00"


def test_the_48_hour_window_is_unknown_when_the_history_is_shorter():
    """Under 48 h of samples the window is unknown, with its partial sum, never a number."""
    summary = rain.precipitation_windows(_series(hours=47), END)
    window = summary.windows["48h"]
    assert window.value is None
    assert window.samples_valid == 47 * 12
    assert window.coverage == round(47 * 12 / 576, 4)
    assert window.attributes()["partial_sum"] == round(47 * 12 * 0.1, 2)
    assert summary.windows["24h"].value == 28.8  # the shorter windows are unaffected
    # one sample short of the 48 hours: still not a number
    almost = rain.precipitation_windows(_series(hours=48)[:-1], END).windows["48h"]
    assert almost.value is None
    assert almost.samples_valid == 575


def test_the_48_hour_window_follows_the_strict_rules():
    """A hole, a stale last sample: unknown, as for every other window."""
    rows = _series(hours=69)
    del rows[300]
    assert rain.precipitation_windows(rows, END).windows["48h"].value is None
    assert rain.precipitation_windows(_series(hours=69), END + timedelta(minutes=91)).windows["48h"].value is None


# --- 7. freshness ------------------------------------------------------------

def test_stale_data_makes_every_window_unknown():
    """With the last sample older than the threshold every window is unknown."""
    late = END + timedelta(minutes=rain.STALE_MINUTES + 1)
    summary = rain.precipitation_windows(_series(), late)
    for window in summary.windows.values():
        assert window.value is None
        assert window.age_minutes == rain.STALE_MINUTES + 1
    assert summary.windows["1h"].coverage == 1  # complete, only too old
    on_time = rain.precipitation_windows(_series(), END + timedelta(minutes=rain.STALE_MINUTES))
    assert on_time.windows["1h"].value == 1.2


# --- 8. today, from midnight Europe/Rome -------------------------------------

@pytest.mark.parametrize(("end", "midnight_solar", "expected"), [
    # winter: Rome midnight is solar midnight
    (datetime(2026, 11, 30, 21, 0, tzinfo=TZ), datetime(2026, 11, 30, 0, 0, tzinfo=TZ), 252),
    # summer: Rome midnight is 23:00 solar of the day before
    (datetime(2026, 8, 18, 14, 0, tzinfo=TZ), datetime(2026, 8, 17, 23, 0, tzinfo=TZ), 180),
    # spring forward (29/03/2026, a day of 23 hours): midnight still in CET
    (datetime(2026, 3, 29, 1, 55, tzinfo=TZ), datetime(2026, 3, 29, 0, 0, tzinfo=TZ), 23),
    (datetime(2026, 3, 29, 3, 0, tzinfo=TZ), datetime(2026, 3, 29, 0, 0, tzinfo=TZ), 36),
    (datetime(2026, 3, 29, 22, 55, tzinfo=TZ), datetime(2026, 3, 29, 0, 0, tzinfo=TZ), 275),
    # fall back (25/10/2026, a day of 25 hours): midnight in CEST, 23:00 solar
    (datetime(2026, 10, 25, 23, 55, tzinfo=TZ), datetime(2026, 10, 24, 23, 0, tzinfo=TZ), 299),
])
def test_today_starts_at_rome_midnight(end, midnight_solar, expected):
    """Today is (midnight Europe/Rome, T_end]: 23 or 25 hours on clock-change days."""
    summary = rain.precipitation_windows(_series(end=end, hours=72), end)
    today = summary.windows["today"]
    assert today.start == midnight_solar
    assert today.samples_expected == expected
    assert today.value == round(expected * 0.1, 2)


def test_day_lengths_on_clock_change_days():
    """The whole of the 23 and 25 hour days: 276 and 300 samples."""
    # 29/03/2026 ends at midnight CEST, 23:00 solar; 25/10/2026 at midnight CET, 00:00 solar
    for end, expected in ((datetime(2026, 3, 29, 23, 0, tzinfo=TZ), 276),
                          (datetime(2026, 10, 26, 0, 0, tzinfo=TZ), 300)):
        now = end - timedelta(minutes=1)  # still the same local day
        today = rain.precipitation_windows(_series(end=end, hours=72), now).windows["today"]
        assert today.samples_expected == expected
        assert today.value == round(expected * 0.1, 2)


def test_today_before_the_first_sample_of_the_day_is_unknown():
    """Just after midnight the last sample is from yesterday: today is unknown, not 0."""
    end = datetime(2026, 11, 30, 23, 55, tzinfo=TZ)
    now = datetime(2026, 12, 1, 0, 15, tzinfo=TZ)
    today = rain.precipitation_windows(_series(end=end), now).windows["today"]
    assert today.value is None
    assert today.samples_expected == 0
    assert today.coverage is None
    assert "partial_sum" not in today.attributes()


def test_today_never_decreases_within_the_day():
    """Following one day sample by sample, the total only grows."""
    rows = _series(end=datetime(2026, 12, 1, 23, 55, tzinfo=TZ), hours=72, value=lambda k: k % 7 * 0.1)
    previous = 0.0
    for minutes in range(5, 24 * 60 - 20, 5):  # until the clock reaches the next day
        end = datetime(2026, 12, 1, 0, 0, tzinfo=TZ) + timedelta(minutes=minutes)
        published = [row for row in rows if row["dataora"] <= end.strftime(FMT)]
        value = rain.precipitation_windows(published, end + timedelta(minutes=20)).windows["today"].value
        assert value is not None
        assert value >= previous
        previous = value


# --- 9. other or irregular steps ---------------------------------------------

def test_ten_minute_step_gives_unknown_windows_and_a_right_intensity():
    """Every 10 minutes: half the expected samples, so unknown; intensity × 6."""
    summary = rain.precipitation_windows(_series(step=10, value=lambda k: 0.5), END)
    assert summary.step_minutes == 10
    assert summary.intensity == 3.0
    assert all(window.value is None for window in summary.windows.values())
    assert summary.windows["1h"].samples_valid == 6


def test_irregular_step_gives_unknown_windows_and_no_intensity():
    """Every 7 minutes: off the grid and not a divisor of 60."""
    summary = rain.precipitation_windows(_series(step=7), END)
    assert summary.step_minutes == 7
    assert summary.intensity is None
    assert all(window.value is None for window in summary.windows.values())


def test_finer_step_is_not_a_complete_window():
    """Every minute: the 5-minute grid is full, but the rain in between would be lost."""
    summary = rain.precipitation_windows(_series(step=1), END)
    assert summary.step_minutes == 1
    assert summary.intensity == 6.0
    assert all(window.value is None for window in summary.windows.values())
    assert summary.windows["1h"].coverage == 1  # complete on the grid, but not trusted


def test_an_off_grid_sample_makes_its_windows_unknown():
    """A valid row between two grid points: the windows that hold it are unknown."""
    rows = _series() + [{"dataora": (END - timedelta(minutes=67)).strftime(FMT), "valore": "5"}]
    summary = rain.precipitation_windows(rows, END)
    assert summary.step_minutes == 5
    assert summary.windows["1h"].value == 1.2  # the row is before this window
    assert summary.windows["3h"].value is None
    assert summary.windows["24h"].value is None


def test_five_minute_intensity():
    """The usual case: mm in 5 minutes × 12."""
    assert rain.precipitation_windows(_series(value=lambda k: 0.2), END).intensity == 2.4


def test_single_sample_assumes_the_nominal_step():
    """One sample: intensity on 5 minutes, windows unknown."""
    summary = rain.precipitation_windows(_series()[:1], END)
    assert summary.step_minutes is None
    assert summary.intensity == 1.2
    assert summary.windows["1h"].value is None


# --- 10. duplicates ----------------------------------------------------------

def test_duplicates_count_once_and_a_value_beats_a_sentinel():
    """Same dataora twice: counted once; the first row that gives a value wins."""
    rows = _series()
    stamp = rows[2]["dataora"]
    rows += [{"dataora": stamp, "valore": "9.9"}]  # a later valid duplicate is ignored
    summary = rain.precipitation_windows(rows, END)
    assert summary.windows["1h"].samples_valid == 12
    assert summary.windows["1h"].value == 1.2

    rows = _series()
    rows[2]["valore"] = ">>"
    rows += [{"dataora": stamp, "valore": "0.1"}]  # a value after a sentinel fills it
    assert rain.precipitation_windows(rows, END).windows["1h"].value == 1.2


# --- robustness of the input --------------------------------------------------

def test_malformed_rows_are_skipped():
    """Rows that cannot be placed in time are ignored, never an exception."""
    rows = _series() + [None, 3, "x", [], {"dataora": None}, {"dataora": 20261130},
                        {"dataora": "garbage", "valore": "1"}, {"valore": "1"},
                        {"dataora": "0001-01-01T00:00:00", "valore": "1"},
                        {"dataora": "9999-12-31T23:55:00", "valore": "1"}]
    summary = rain.precipitation_windows(rows, END)
    assert summary.end == END
    assert summary.windows["1h"].value == 1.2


def test_no_usable_row():
    """Nothing to place in time: no windows at all."""
    summary = rain.precipitation_windows([{"dataora": "bad"}], END)
    assert summary.end is None
    assert summary.intensity is None
    assert summary.windows == {}


# --- rows from the future and implausible values (Fable review of #161) ------

def test_a_far_future_row_is_ignored_at_once():
    """A row of the year 8999 must not stretch today over millennia."""
    rows = _series() + [{"dataora": "8999-12-31T23:55:00", "valore": "0.1"}]
    started = time.monotonic()
    summary = rain.precipitation_windows(rows, END)
    assert time.monotonic() - started < 2  # it took minutes before the fix
    assert summary.end == END
    assert summary.windows["today"].samples_expected == 252
    assert summary.windows["1h"].value == 1.2


def test_a_row_dated_tomorrow_does_not_hide_the_windows():
    """A row stamped tomorrow is left out: T_end, windows and intensity stay right."""
    rows = _series(value=lambda k: 0.1) + [
        {"dataora": (END + timedelta(days=1)).strftime(FMT), "valore": "9.0"}]
    summary = rain.precipitation_windows(rows, END + timedelta(minutes=20))
    assert summary.end == END
    assert summary.intensity == 1.2
    for name, expected in EXPECTED.items():
        assert summary.windows[name].value == round(expected * 0.1, 2)


def test_a_row_within_the_clock_tolerance_is_kept():
    """A Home Assistant clock a few minutes slow does not drop the newest sample."""
    late_clock = END - rain.FUTURE_TOLERANCE
    assert rain.precipitation_windows(_series(), late_clock).end == END
    too_early = END - rain.FUTURE_TOLERANCE - timedelta(minutes=1)
    assert rain.precipitation_windows(_series(), too_early).end == END - timedelta(minutes=5)


def test_huge_values_are_missing_and_never_overflow():
    """Two of the largest floats in a window: missing samples, no OverflowError, no inf."""
    rows = _series()
    rows[0]["valore"] = sys.float_info.max
    rows[1]["valore"] = "1e308"
    summary = rain.precipitation_windows(rows, END)
    assert summary.intensity is None
    assert summary.windows["1h"].value is None
    assert summary.windows["1h"].partial_sum == 1.0
    assert rain.sample_value(rain.MAX_SAMPLE_MM) == rain.MAX_SAMPLE_MM
    assert rain.sample_value(rain.MAX_SAMPLE_MM + 0.1) is None


def test_the_window_loop_is_bounded():
    """Defence in depth: a window longer than 48 hours is never walked sample by sample."""
    started = time.monotonic()
    window = rain._window({END: 0.1}, END - timedelta(days=365 * 1000), END, 0, False)
    assert time.monotonic() - started < 1
    assert window.value is None
    assert window.samples_valid == 0
    assert window.samples_expected > rain.MAX_WINDOW_SAMPLES


# --- 15. properties (Hypothesis) ---------------------------------------------

FUZZ = settings(max_examples=200, deadline=None)
BIG = settings(max_examples=60, deadline=None, suppress_health_check=list(HealthCheck))

valore = st.one_of(
    # bounded, so the property never depends on how far beyond the cap a value is
    st.floats(min_value=-1e6, max_value=1e6, allow_nan=False),
    st.sampled_from([math.nan, math.inf, -math.inf, sys.float_info.max]),
    st.integers(min_value=-5, max_value=1000),
    st.sampled_from([">>", "", "n.d.", "NaN", "1e400", "-0.1", None, True, "0.2"]),
    st.text(max_size=6),
)
dataora = st.one_of(
    # mostly on or near the 5-minute grid of the last 30 hours
    st.integers(min_value=0, max_value=30 * 60).map(
        lambda minutes: (END - timedelta(minutes=minutes)).strftime(FMT)),
    st.sampled_from(["", "garbage", "0001-01-01T00:00:00", "9999-12-31T23:59:59",
                     "8999-12-31T23:55:00", "2027-06-01T12:00:00", "2126-01-01T00:00:00"]),
    # rows from the near future, around the clock of the test
    st.integers(min_value=1, max_value=3 * 24 * 60).map(
        lambda minutes: (END + timedelta(minutes=minutes)).strftime(FMT)),
    st.none(),
    st.integers(),
)
row = st.one_of(
    st.fixed_dictionaries({"dataora": dataora, "valore": valore}),
    st.dictionaries(st.text(max_size=8), st.one_of(st.none(), st.text(max_size=8), st.integers())),
    st.none(),
    st.integers(),
    st.text(max_size=5),
)
clock = st.integers(min_value=-60, max_value=3 * 24 * 60).map(lambda minutes: END + timedelta(minutes=minutes))


@FUZZ
@given(rows=st.lists(row, max_size=60), now=clock)
@example(rows=[{"dataora": "9999-12-31T23:55:00", "valore": "1"}], now=END)
@example(rows=[{"dataora": "1900-01-01T00:00:00", "valore": "1"}], now=END)
# two of the largest floats on the grid: their sum would overflow without the cap
@example(rows=[{"dataora": END.strftime(FMT), "valore": sys.float_info.max},
               {"dataora": (END - timedelta(minutes=5)).strftime(FMT), "valore": sys.float_info.max}],
         now=END)
def test_arbitrary_rows_never_raise(rows, now):
    """Whatever the rows, the result is consistent and nothing is raised."""
    summary = rain.precipitation_windows(rows, now)
    if summary.end is not None:
        assert summary.end <= now + rain.FUTURE_TOLERANCE
    if summary.intensity is not None:
        assert math.isfinite(summary.intensity)
    for window in summary.windows.values():
        assert 0 <= window.samples_valid <= window.samples_expected <= rain.MAX_WINDOW_SAMPLES
        assert math.isfinite(window.partial_sum)
        assert window.partial_sum >= 0
        if window.value is not None:
            assert window.coverage == 1
            assert window.value == window.partial_sum
            # every valid row inside the window was summed: nothing was dropped
            inside = math.fsum(
                value for stamp, value in rain._samples(rows).items()
                if value is not None and window.start < stamp <= window.end)
            assert window.value == round(inside, 2)
        window.attributes()


# 48 to 50 hours of random values: big for Hypothesis, so its size health check is off
complete_values = st.lists(st.floats(min_value=0, max_value=50, allow_nan=False), min_size=48 * 12,
                           max_size=50 * 12)


@BIG
@given(values=complete_values)
def test_windows_are_monotonic_and_bounded_by_the_total(values):
    """Complete series: each window ≤ the next longer one ≤ the sum of every sample."""
    rows = [{"dataora": (END - timedelta(minutes=5 * k)).strftime(FMT), "valore": repr(value)}
            for k, value in enumerate(values)]
    summary = rain.precipitation_windows(rows, END)
    total = math.fsum(values)
    previous = 0.0
    for name in EXPECTED:
        window = summary.windows[name]
        assert window.coverage == 1
        # each window is rounded to 2 decimals: allow for that rounding only
        assert window.value >= previous - 0.01
        assert window.value <= total + 0.005
        previous = window.value
