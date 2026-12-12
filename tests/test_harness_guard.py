# SPDX-License-Identifier: Apache-2.0
"""Guards against Home Assistant tests that disappear without an error.

The Home Assistant test modules start with ``pytest.importorskip`` of the test
package: if the package is missing or renamed, pytest skips them and CI stays green.
``tests/conftest.py`` fails a POSIX session that skips anything; these tests check
that guard and keep the name of the old test package out of ``tests/``.
"""

import importlib.util
import os
import pathlib
import subprocess
import sys

import pytest

TESTS = pathlib.Path(__file__).resolve().parent
CONFTEST = TESTS / "conftest.py"
# split so that this file does not match its own check
OLD_PACKAGE = "pytest_homeassistant" + "_custom_component"


def test_tests_do_not_use_the_old_test_package():
    """pytest-homeassistant-custom-component cannot load from Home Assistant 2026.12.

    A module that still imports it (or skips on it) would be skipped on every system.
    """
    offenders = [
        f"{path.relative_to(TESTS.parent).as_posix()}:{number}"
        for path in sorted(TESTS.rglob("*.py"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if OLD_PACKAGE in line
    ]
    assert not offenders, f"use pytest_homeassistant instead of {OLD_PACKAGE}: {offenders}"


GUARD_CASES = {
    "module skipped at import": (
        'import pytest\npytest.importorskip("arpav_no_such_package")\n\ndef test_a():\n    pass\n',
        1,
    ),
    "test skipped": ("import pytest\n\ndef test_a():\n    pytest.skip('not here')\n", 1),
    "skip marker": ("import pytest\n\n@pytest.mark.skip\ndef test_a():\n    pass\n", 1),
    "expected failure": ("import pytest\n\n@pytest.mark.xfail\ndef test_a():\n    assert False\n", 0),
    "nothing skipped": ("def test_a():\n    pass\n", 0),
}


@pytest.mark.skipif(importlib.util.find_spec("fcntl") is None,
                    reason="the skip guard is active only where fcntl exists (POSIX systems)")
@pytest.mark.parametrize("case", GUARD_CASES)
def test_skip_guard_fails_a_session_with_skips(tmp_path, case):
    """A separate pytest session with the same conftest fails when something is skipped."""
    source, expected = GUARD_CASES[case]
    (tmp_path / "conftest.py").write_text(CONFTEST.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "test_case.py").write_text(source, encoding="utf-8")
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-c", str(tmp_path / "pytest.ini"),
         "--rootdir", str(tmp_path), str(tmp_path)],
        capture_output=True, text=True, env=env, cwd=tmp_path, timeout=120, check=False,
    )
    assert result.returncode == expected, result.stdout + result.stderr
    if expected:
        assert "unexpected skips on a POSIX system" in result.stdout
