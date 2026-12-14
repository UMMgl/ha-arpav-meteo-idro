# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Rainfall over several time windows, from the PREC series of an ARPAV station.

This module has no Home Assistant dependency, so it can be tested on its own.

Each PREC row of ``meteo_meteogrammi_tabella`` is the rain that fell in the
5 minutes that *end* at its ``dataora`` (solar time, a fixed UTC+01:00 all year
round). The rules below come from the design note of #47:

* a window ends at the last published sample (``T_end``), not at the clock, so
  it always lasts as long as its name; how old it is is reported apart
  (``age_minutes``);
* a window is the half-open interval ``(start, end]``: the sample stamped
  ``start`` covers the 5 minutes before ``start`` and is left out;
* a missing sample is never 0: the total is a number only when every expected
  sample is there (``coverage == 1``); otherwise it is ``None`` and the sum of
  the samples found is kept apart as ``partial_sum``, a lower bound;
* a sentinel (``>>``, ``null``, text, NaN, infinity) or a negative value counts
  as a missing sample; nothing here ever raises on the content of the rows;
* a row off the 5-minute grid of ``T_end`` (another step, or a row out of line
  with the last one) makes every window that holds it ``None``: its rain could
  not be counted; a series shifted as a whole (all at :02, :07, ...) is fine,
  since the grid follows its last sample;
* a row stamped in the future (beyond ``now`` plus 10 minutes) is ignored, and
  a sample above 500 mm in 5 minutes counts as missing;
* rows with the same ``dataora`` count once: the first one that gives a value
  wins, the same rule the coordinator uses for the latest row of each type;
* "today" starts at midnight Europe/Rome (23 or 25 hours on the days the clock
  changes) and ends at ``T_end``.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ARPAV_TZ = timezone(timedelta(hours=1))
ROME_TZ = ZoneInfo("Europe/Rome")
ARPAV_FORMAT = "%Y-%m-%dT%H:%M:%S"

STEP = timedelta(minutes=5)
"""Expected interval between two PREC samples: what a window counts on."""

WINDOW_HOURS = (1, 3, 6, 12, 24, 48)
TODAY = "today"

STALE_MINUTES = 90
"""A window whose last sample is older than this is ``None``.

Same as ``hydro.DEFAULT_STALE_MINUTES``; ``3 × step + 30`` (45 minutes) is
smaller, so it does not apply. ARPAV publishes the samples 15-25 minutes late.
"""

FUTURE_TOLERANCE = timedelta(minutes=10)
"""A row stamped later than ``now`` plus this is ignored.

ARPAV publishes a sample 15-25 minutes after its time, so a real row is never
in the future; the margin only absorbs a Home Assistant clock a few minutes
slow. A row from the future would move ``T_end`` there: every window would be
empty, and today would span from midnight to that date.
"""

MAX_SAMPLE_MM = 500.0
"""Rain in one 5-minute sample above this (mm) is not a measurement.

The heaviest rain ever recorded is a few tens of mm in 5 minutes. The cap also
keeps every sum finite: values near the largest float would overflow.
"""

MAX_WINDOW_SAMPLES = 48 * 12
"""The longest window, the 48 hours one: a defence in depth."""


def sample_value(valore: object) -> float | None:
    """Return the rain of one sample, or None when it is not a valid value.

    Valid means a finite number from 0 to ``MAX_SAMPLE_MM``; anything else (a
    sentinel such as ``>>``, ``None``, text, NaN, infinity, a negative or an
    implausibly large number, a boolean) is a missing sample.
    """

    if isinstance(valore, bool):
        return None
    try:
        value = float(valore)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(value) or not 0 <= value <= MAX_SAMPLE_MM:
        return None
    return value


def parse_dataora(dataora: object) -> datetime | None:
    """Return an ARPAV timestamp as an aware datetime in UTC+01:00, or None."""

    if not isinstance(dataora, str):
        return None
    try:
        stamp = datetime.strptime(dataora, ARPAV_FORMAT)
    except ValueError:
        return None
    # far from any real sample, and too close to the limits of datetime for the windows
    if not 1900 <= stamp.year <= 9000:
        return None
    return stamp.replace(tzinfo=ARPAV_TZ)


@dataclass(frozen=True)
class RainWindow:
    """The rain of one window, with what it was computed from."""

    value: float | None
    """Total in mm, or None when the window is incomplete or stale."""

    start: datetime | None
    end: datetime | None
    samples_expected: int
    samples_valid: int
    partial_sum: float
    age_minutes: int | None

    @property
    def coverage(self) -> float | None:
        """Share of the expected samples that are valid, from 0 to 1."""

        if self.samples_expected <= 0:
            return None
        return round(self.samples_valid / self.samples_expected, 4)

    def attributes(self) -> dict[str, object]:
        """Return the window as extra state attributes."""

        attributes: dict[str, object] = {
            "window_start": self.start.isoformat() if self.start else None,
            "window_end": self.end.isoformat() if self.end else None,
            "samples_expected": self.samples_expected,
            "samples_valid": self.samples_valid,
            "coverage": self.coverage,
            "age_minutes": self.age_minutes,
        }
        coverage = self.coverage
        if coverage is not None and coverage < 1:
            # a lower bound only: the missing samples may have held rain
            attributes["partial_sum"] = self.partial_sum
        return attributes


@dataclass(frozen=True)
class RainSummary:
    """Every window of one PREC series."""

    end: datetime | None
    """``T_end``: the timestamp of the last sample, valid or not."""

    step_minutes: int | None
    """The most frequent interval between samples, as published."""

    intensity: float | None
    """Rain of the last sample in mm/h, or None when that sample is missing."""

    windows: dict[str, RainWindow] = field(default_factory=dict)
    """Keyed ``"1h"``, ``"3h"``, ``"6h"``, ``"12h"``, ``"24h"``, ``"48h"`` and ``"today"``."""


def _samples(rows: Iterable[object]) -> dict[datetime, float | None]:
    """Map each timestamp to its value, None for a sentinel; duplicates once."""

    samples: dict[datetime, float | None] = {}
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        stamp = parse_dataora(row.get("dataora"))
        if stamp is None:
            continue
        # the first row that gives a value wins, as for the latest row of each type
        if samples.get(stamp) is None:
            samples[stamp] = sample_value(row.get("valore"))
    return samples


def _step_minutes(stamps: list[datetime]) -> int | None:
    """Return the most frequent interval between consecutive stamps, in minutes."""

    gaps = Counter(int((later - earlier).total_seconds() // 60)
                   for earlier, later in zip(stamps, stamps[1:], strict=False))
    gaps.pop(0, None)
    if not gaps:
        return None
    # on a tie the shorter interval wins, so that the result is deterministic
    return max(gaps, key=lambda gap: (gaps[gap], -gap))


def _window(samples: Mapping[datetime, float | None], start: datetime, end: datetime,
            age_minutes: int, stale: bool) -> RainWindow:
    """Return the rain in ``(start, end]``, counting the samples on the 5-minute grid."""

    expected = max(0, int((end - start) // STEP))
    if expected > MAX_WINDOW_SAMPLES:
        # cannot happen with the rows of ``precipitation_windows``: never loop on it
        return RainWindow(value=None, start=start, end=end, samples_expected=expected,
                          samples_valid=0, partial_sum=0.0, age_minutes=age_minutes)
    valid = [value for k in range(expected)
             if (value := samples.get(end - k * STEP)) is not None]
    total = round(math.fsum(valid), 2)
    # a row between two grid points of T_end (another step, or one row out of
    # line): its rain would be left out of the sum, so the window is not complete
    off_grid = any(start < stamp <= end and (end - stamp) % STEP for stamp in samples)
    complete = expected > 0 and len(valid) == expected and not off_grid
    return RainWindow(
        value=total if complete and not stale else None,
        start=start,
        end=end,
        samples_expected=expected,
        samples_valid=len(valid),
        partial_sum=total,
        age_minutes=age_minutes,
    )


def precipitation_windows(rows: Iterable[object], now: datetime) -> RainSummary:
    """Return the rain of the 1, 3, 6, 12, 24 and 48 hour windows and of today.

    ``rows`` are the PREC rows of the station (``dataora``, ``valore``); ``now``
    is an aware datetime, used for the age of the data and for today's midnight.
    Never raises on the content of ``rows``.
    """

    # a row from the future cannot be a sample yet: leave it out (see FUTURE_TOLERANCE)
    latest_possible = now + FUTURE_TOLERANCE
    samples = {stamp: value for stamp, value in _samples(rows).items() if stamp <= latest_possible}
    if not samples:
        return RainSummary(end=None, step_minutes=None, intensity=None)

    stamps = sorted(samples)
    end = stamps[-1]
    step = _step_minutes(stamps)

    # mm in the last interval → mm/h; with a single sample assume the nominal step
    minutes = step if step is not None else int(STEP.total_seconds() // 60)
    latest = samples[end]
    intensity = (round(latest * 60 / minutes, 2)
                 if latest is not None and 0 < minutes <= 60 and 60 % minutes == 0 else None)

    age_minutes = max(0, int((now - end).total_seconds() // 60))
    stale = age_minutes > STALE_MINUTES

    windows = {
        f"{hours}h": _window(samples, end - timedelta(hours=hours), end, age_minutes, stale)
        for hours in WINDOW_HOURS
    }

    # today: from midnight Europe/Rome of the current day, up to the last sample
    # (zoneinfo gives midnight its own offset, so a day of 23 or 25 hours keeps its length)
    midnight = now.astimezone(ROME_TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    midnight = midnight.astimezone(ARPAV_TZ)
    windows[TODAY] = _window(samples, midnight, end, age_minutes, stale)

    return RainSummary(end=end, step_minutes=step, intensity=intensity, windows=windows)
