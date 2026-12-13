# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Configuration shared by the tests.

The Home Assistant fixtures (``hass``, ``enable_custom_integrations``, ...) come from
``pytest-homeassistant``, the test package published by Home Assistant core, whose
pytest plugin loads automatically: it must not be registered here (its bootstrap
hook runs before conftest files are imported). The Home Assistant test modules skip
themselves on systems without ``fcntl`` (e.g. Windows), where only the parser tests run.

On a POSIX system (where ``fcntl`` exists, as in CI) the whole suite must run: a
skipped module or test fails the session, unless its skip reason is listed in
``ALLOWED_POSIX_SKIPS``. Without this, a module whose ``pytest.importorskip`` names a
test package that is missing or was renamed would disappear without an error and CI
would stay green.
"""
from __future__ import annotations

import importlib.util

import pytest

# Skips accepted on a POSIX system: each entry is a substring of the skip reason,
# with a comment saying why the skip is legitimate. None at the moment, the whole
# suite runs on Linux. The skips for a missing ``fcntl`` need no entry: the guard
# is off on systems without it (Windows).
ALLOWED_POSIX_SKIPS: tuple[str, ...] = ()

GUARD_ACTIVE = importlib.util.find_spec("fcntl") is not None

_unexpected_skips: list[tuple[str, str]] = []


def _skip_reason(report: pytest.CollectReport | pytest.TestReport) -> str:
    longrepr = report.longrepr
    if isinstance(longrepr, tuple) and len(longrepr) == 3:
        return str(longrepr[2])
    return str(longrepr)


def _record_skip(report: pytest.CollectReport | pytest.TestReport) -> None:
    if not GUARD_ACTIVE or not report.skipped or hasattr(report, "wasxfail"):
        return
    reason = _skip_reason(report)
    if any(allowed in reason for allowed in ALLOWED_POSIX_SKIPS):
        return
    _unexpected_skips.append((report.nodeid, reason))


def pytest_collectreport(report: pytest.CollectReport) -> None:
    """Record a module skipped at import (``pytest.importorskip``, ``pytest.skip``)."""
    _record_skip(report)


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    """Record a test skipped by a marker, a fixture or ``pytest.skip``."""
    _record_skip(report)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Fail an otherwise successful session that skipped something."""
    if _unexpected_skips and exitstatus in (pytest.ExitCode.OK, pytest.ExitCode.NO_TESTS_COLLECTED):
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_terminal_summary(terminalreporter) -> None:
    """List the unexpected skips that failed the session."""
    if not _unexpected_skips:
        return
    terminalreporter.section("unexpected skips on a POSIX system", sep="=", red=True, bold=True)
    for nodeid, reason in _unexpected_skips:
        terminalreporter.line(f"SKIPPED {nodeid}: {reason}", red=True)
    terminalreporter.line(
        "The suite must run in full here: fix the import or the condition, or list the "
        "reason in ALLOWED_POSIX_SKIPS (tests/conftest.py) with why it is legitimate.",
        red=True,
    )
