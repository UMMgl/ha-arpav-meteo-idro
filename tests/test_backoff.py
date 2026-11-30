# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Retry schedule and request limit of the weather and METAR sources (CRA SR-8).

These tests need no Home Assistant: the schedule is plain data and the
semaphore is looked up in the ``hass.data`` dictionary.
"""

import asyncio
import importlib.util
import pathlib
import sys
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]

# load the module by path: the package __init__ needs Home Assistant
_spec = importlib.util.spec_from_file_location(
    "arpav_backoff", ROOT / "custom_components" / "arpav_meteo_idro" / "backoff.py")
backoff = importlib.util.module_from_spec(_spec)
sys.modules["arpav_backoff"] = backoff
_spec.loader.exec_module(backoff)

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
BASE = timedelta(minutes=5)
ERROR = RuntimeError("boom")


def _wait_after(state, failures, base=BASE):
    """Record ``failures`` failures at NOW and return the resulting wait."""
    for _ in range(failures):
        state.record_failure(NOW, base, ERROR)
    return state.next_retry_at - NOW if state.next_retry_at else None


def test_first_failure_retries_at_the_normal_cadence():
    """The first failure does not delay the next regular update."""
    state = backoff.BackoffState()
    assert _wait_after(state, 1) is None
    assert state.consecutive_failures == 1
    assert state.last_error is ERROR
    assert not state.is_waiting(NOW)


@pytest.mark.parametrize(("jitter", "factor"), [(1.0, 1.0), (1.2, 1.2)])
def test_wait_doubles_with_each_failure_up_to_the_cap(jitter, factor):
    """From the second failure the wait doubles, then stops at the documented cap."""
    with patch.object(backoff.random, "uniform", return_value=jitter) as uniform:
        waits = [_wait_after(backoff.BackoffState(), n) for n in range(2, 12)]
    uniform.assert_called_with(1.0, 1.2)
    # 5 min base: 10, 20, 40 (-> cap 30), then the exponent stops growing
    expected = [min(BASE * 2 ** min(n - 1, 3) * factor, backoff.MAX_RETRY_DELAY) for n in range(2, 12)]
    assert waits == expected
    assert waits[0] == BASE * 2 * factor
    assert max(waits) == backoff.MAX_RETRY_DELAY
    assert waits[-1] == backoff.MAX_RETRY_DELAY


def test_wait_never_exceeds_the_cap_even_with_a_long_base():
    """A base already above the cap is clamped as well."""
    wait = _wait_after(backoff.BackoffState(), 3, base=timedelta(hours=2))
    assert wait == backoff.MAX_RETRY_DELAY


def test_jitter_is_bounded():
    """The real jitter stays within [1.0, 1.2] x the exponential wait."""
    seen = set()
    for _ in range(300):
        wait = _wait_after(backoff.BackoffState(), 2)
        assert BASE * 2 <= wait <= BASE * 2 * 1.2
        seen.add(wait)
    assert len(seen) > 1  # the wait is actually randomised


def test_is_waiting_ends_at_the_retry_time():
    """The state waits until, and not after, next_retry_at."""
    state = backoff.BackoffState()
    wait = _wait_after(state, 2)
    assert state.is_waiting(NOW)
    assert state.is_waiting(NOW + wait - timedelta(seconds=1))
    assert not state.is_waiting(NOW + wait)


def test_one_success_resets_the_schedule():
    """After a success the next failure starts again from the normal cadence."""
    state = backoff.BackoffState()
    _wait_after(state, 5)
    state.record_success()
    assert state == backoff.BackoffState()
    assert _wait_after(state, 1) is None


def test_sources_are_independent():
    """Two states do not share anything."""
    weather, metar_state = backoff.BackoffState(), backoff.BackoffState()
    _wait_after(weather, 3)
    assert metar_state.consecutive_failures == 0
    assert not metar_state.is_waiting(NOW)


def test_request_slot_is_shared_per_hass():
    """Every caller of the same hass gets the same semaphore; another hass its own."""
    hass, other = SimpleNamespace(data={}), SimpleNamespace(data={})
    assert backoff.request_slot(hass) is backoff.request_slot(hass)
    assert backoff.request_slot(hass) is not backoff.request_slot(other)
    assert isinstance(backoff.request_slot(hass), asyncio.Semaphore)
