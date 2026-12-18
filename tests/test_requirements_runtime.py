# SPDX-License-Identifier: Apache-2.0
"""requirements_runtime.txt: the hash-pinned runtime requirements used to build the SBOM.

The release job installs these (and only these) into the venv whose interpreter
``cyclonedx_py environment`` starts, in the job that holds ``contents: write`` and
``id-token: write``. The lock must stay equal to the manifest, and every pin must
carry hashes, so that nothing unverified runs there (blind review RC-01).
"""

import json
import pathlib
import re

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "custom_components" / "arpav_meteo_idro" / "manifest.json"
RUNTIME = ROOT / "requirements_runtime.txt"
RELEASE = ROOT / "requirements_release.txt"
WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"
PIN = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s\\]+)((?:\s*\\\s*--hash=sha256:[0-9a-f]{64})+)\s*$", re.MULTILINE)
HASH = re.compile(r"--hash=sha256:([0-9a-f]{64})")


def _pins(path):
    text = re.sub(r"^\s*#.*$", "", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
    return {canonicalize_name(m[1]): (m[2], set(HASH.findall(m[3]))) for m in PIN.finditer(text)}


def test_lock_covers_exactly_the_manifest_requirements():
    """Each manifest requirement is pinned to a version it allows, and nothing else is locked."""
    requirements = [Requirement(item) for item in json.loads(MANIFEST.read_text(encoding="utf-8"))["requirements"]]
    pins = _pins(RUNTIME)
    assert set(pins) == {canonicalize_name(req.name) for req in requirements}
    for req in requirements:
        version, hashes = pins[canonicalize_name(req.name)]
        assert req.specifier.contains(version), f"{req.name}=={version} violates {req.specifier}"
        assert hashes, f"{req.name} has no hashes"


def test_every_non_comment_line_is_a_hashed_pin():
    """No unpinned or unhashed line can hide in the lock (pip --require-hashes would refuse it)."""
    text = re.sub(r"^\s*#.*$", "", RUNTIME.read_text(encoding="utf-8"), flags=re.MULTILINE)
    assert len(PIN.sub("", text).strip()) == 0


def test_hashes_equal_those_of_the_release_lock():
    """The runtime pins are the ones already reviewed in the release lock (same version, same hashes)."""
    release = _pins(RELEASE)
    for name, entry in _pins(RUNTIME).items():
        assert release.get(name) == entry, f"{name} differs from requirements_release.txt"


def test_release_workflow_installs_the_lock_with_hashes():
    """The SBOM step installs requirements_runtime.txt with --require-hashes, never the bare manifest list."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "--require-hashes -r requirements_runtime.txt" in text
    assert '-r "$RUNNER_TEMP/requirements_runtime.txt"' not in text
