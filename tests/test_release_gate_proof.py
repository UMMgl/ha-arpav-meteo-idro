# SPDX-License-Identifier: Apache-2.0
"""Structural guard of the release gate dry-run job (G6, SR-14).

The ``gate-proof`` job of ``release.yml`` replicates the publication gate of the
``release`` job on a manual run on a branch, so that a failing security gate can
be shown to keep it from running. These tests keep the two expressions from drifting.
"""

import pathlib
import re

import yaml

WORKFLOW = pathlib.Path(__file__).resolve().parents[1] / ".github" / "workflows" / "release.yml"

TAG_CLAUSE = "github.ref_type == 'tag'"
DRY_RUN_CLAUSE = "github.event_name == 'workflow_dispatch' && github.ref_type == 'branch'"
CHANGELOG_CLAUSE = "needs.changelog.result == 'success' &&"


def load_jobs() -> dict:
    """Return the jobs of release.yml (PyYAML parses the ``on`` key as ``True``)."""
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return document["jobs"]


def collapse(expression: str) -> str:
    """Collapse whitespace so that folded YAML scalars compare equal."""
    return re.sub(r"\s+", " ", expression).strip()


def test_gate_proof_if_is_the_release_if_with_two_declared_changes():
    """The dry-run condition equals the release one after exactly two normalisations."""
    jobs = load_jobs()
    release_if = collapse(jobs["release"]["if"])
    assert TAG_CLAUSE in release_if
    assert CHANGELOG_CLAUSE in release_if
    expected = release_if.replace(TAG_CLAUSE, DRY_RUN_CLAUSE).replace(CHANGELOG_CLAUSE + " ", "")
    assert collapse(jobs["gate-proof"]["if"]) == expected


def test_gate_proof_needs_are_the_release_needs_without_changelog():
    """The dry run waits for the same gates as the release, except the changelog."""
    jobs = load_jobs()
    expected = [name for name in jobs["release"]["needs"] if name != "changelog"]
    assert jobs["gate-proof"]["needs"] == expected


def test_gate_proof_cannot_publish_anything():
    """No permissions, no third-party action, no secret."""
    job = load_jobs()["gate-proof"]
    assert job["permissions"] == {}
    assert all("uses" not in step for step in job["steps"])
    assert "secrets." not in yaml.safe_dump(job)


def test_release_still_depends_on_the_security_gate():
    """The release needs the security, tier, quality and changelog jobs and the security result."""
    release = load_jobs()["release"]
    assert {"security", "tier", "quality", "changelog"} <= set(release["needs"])
    assert "needs.security.result == 'success'" in release["if"]


def test_publication_jobs_still_require_a_tag():
    """The release and changelog jobs run for a tag only."""
    jobs = load_jobs()
    assert TAG_CLAUSE in jobs["release"]["if"]
    assert TAG_CLAUSE in jobs["changelog"]["if"]


def test_only_the_gate_proof_job_reacts_to_a_manual_run():
    """No other job condition mentions workflow_dispatch."""
    for name, job in load_jobs().items():
        if name != "gate-proof":
            assert "workflow_dispatch" not in str(job.get("if", "")), name


def load_triggers() -> dict:
    """Return the triggers of release.yml (PyYAML parses the ``on`` key as ``True``)."""
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return document.get(True, document.get("on")) or {}


def test_release_workflow_can_be_run_by_hand():
    """Without the manual trigger the dry-run job is unreachable and proves nothing."""
    assert "workflow_dispatch" in load_triggers()


def test_security_gate_always_runs():
    """A condition or a dependency on the security job could skip it, and the dry run with it.

    A negative proof is read as: ``security`` ends in ``failure`` (not ``skipped``) and
    ``gate-proof`` is ``skipped``, with a green control run on the same base commit.
    """
    security = load_jobs()["security"]
    assert "if" not in security
    # a failed job in ``needs`` would skip the security gate just as well
    assert "needs" not in security
