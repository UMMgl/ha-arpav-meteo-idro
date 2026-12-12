# SPDX-License-Identifier: Apache-2.0
"""Accepted pip-audit findings (.github/pip-audit-accepted.txt, SECURITY.md).

The Security workflow checks the same rules when it runs pip-audit; these tests
fail earlier, in every test run, when an entry is malformed, has expired, names
the manifest requirements or no longer matches the pinned version.
"""

import datetime as dt
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
ACCEPTED = ROOT / ".github" / "pip-audit-accepted.txt"
ENTRY = re.compile(r"([A-Z]+-[\w-]+) ([\w.-]+) ([\w.+!-]+) (requirements[\w-]*\.txt) (\d{4}-\d{2}-\d{2})")


def _entries():
    for number, line in enumerate(ACCEPTED.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip() and not line.startswith("#"):
            yield number, line.strip()


def _norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def test_entries_are_well_formed_and_not_expired():
    """Five fields, not expired, never the manifest requirements, an existing file."""
    today = dt.date.today()
    for number, line in _entries():
        match = ENTRY.fullmatch(line)
        assert match, f"pip-audit-accepted.txt:{number}: malformed entry: {line}"
        vuln, _package, _version, file, expires = match.groups()
        assert dt.date.fromisoformat(expires) >= today, f"line {number}: {vuln} expired on {expires}"
        assert file != "requirements_manifest.txt", f"line {number}: the manifest requirements accept nothing"
        assert (ROOT / file).is_file(), f"line {number}: {file} does not exist"


def test_entries_are_unique():
    """One entry per finding and requirements file."""
    keys = [(m.group(1), m.group(4)) for _n, line in _entries() if (m := ENTRY.fullmatch(line))]
    assert len(keys) == len(set(keys))


def test_pinned_version_still_matches():
    """An entry for a package pinned in its file must name the pinned version."""
    for number, line in _entries():
        match = ENTRY.fullmatch(line)
        assert match
        _vuln, package, version, file, _expires = match.groups()
        pins = {
            _norm(name): pinned
            for name, pinned in re.findall(r"(?m)^([A-Za-z0-9._-]+)==([^\s;\\]+)", (ROOT / file).read_text(encoding="utf-8"))
        }
        if _norm(package) in pins:
            assert pins[_norm(package)] == version, f"line {number}: {file} pins {package}=={pins[_norm(package)]}"


def test_every_accepted_finding_is_documented():
    """SECURITY.md names every accepted ID with its package and version."""
    security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    for number, line in _entries():
        vuln, package, version = line.split()[:3]
        assert vuln in security, f"line {number}: {vuln} is not in SECURITY.md"
        assert f"{package} {version}" in security, f"line {number}: {package} {version} is not in SECURITY.md"


def test_the_security_workflow_reads_the_file():
    """The pip-audit step of the Security workflow reads this file."""
    workflow = (ROOT / ".github" / "workflows" / "security.yml").read_text(encoding="utf-8")
    assert ".github/pip-audit-accepted.txt" in workflow
