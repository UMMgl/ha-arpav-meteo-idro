# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Back-off and concurrency limit for the weather and METAR requests (CRA SR-8)."""

from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

# Same ceiling as the hydrometric stations (hydro_coordinator.MAX_RETRY_DELAY).
MAX_RETRY_DELAY = timedelta(minutes=30)
# Failures after which the wait stops doubling (base * 2**3 = 8 x the base).
MAX_BACKOFF_EXPONENT = 3
# Maximum jitter added on top of the wait, as a fraction of it.
JITTER_FRACTION = 0.2
# Weather and METAR requests allowed in flight at once, across all config entries.
MAX_CONCURRENT_REQUESTS = 3

_SEMAPHORE_KEY = "arpav_meteo_idro_request_slots"


def request_slot(hass: HomeAssistant) -> asyncio.Semaphore:
    """Return the semaphore shared by every weather and METAR request of this hass.

    The cap covers the periodic weather/METAR polling, not the daily brightness
    archive nor the aerodrome lookup of the config flow.
    """
    return hass.data.setdefault(_SEMAPHORE_KEY, asyncio.Semaphore(MAX_CONCURRENT_REQUESTS))


@dataclass
class BackoffState:
    """Retry schedule of one data source (weather, METAR) of a config entry."""

    consecutive_failures: int = 0
    next_retry_at: datetime | None = None
    last_error: BaseException | None = None

    def is_waiting(self, now: datetime) -> bool:
        """Whether the next attempt must still wait."""
        return self.next_retry_at is not None and now < self.next_retry_at

    def record_success(self) -> None:
        """One success ends the back-off."""
        self.consecutive_failures = 0
        self.next_retry_at = None
        self.last_error = None

    def record_failure(self, now: datetime, base: timedelta, error: BaseException) -> None:
        """Schedule the next attempt: the first failure retries at the normal cadence."""
        self.consecutive_failures += 1
        self.last_error = error
        if self.consecutive_failures > 1:
            delay = base * 2 ** min(self.consecutive_failures - 1, MAX_BACKOFF_EXPONENT)
            # jitter of the retry time, not a security use of randomness
            delay *= random.uniform(1.0, 1.0 + JITTER_FRACTION)  # nosec B311
            self.next_retry_at = now + min(delay, MAX_RETRY_DELAY)
