# SPDX-License-Identifier: Apache-2.0
"""Line links from the security documentation to the workflows still point inside the files.

The OWASP mapping and the risk assessment link to lines of the workflows
(``release.yml#L12-L20``). The links drifted twice when jobs were added; this test
catches a link that points past the end of its file or to blank lines only. It cannot
tell whether a link still points to the intended step: that stays a review item.
"""

import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = sorted((ROOT / "docs" / "security").glob("*.md"))
LINK = re.compile(
    r"\]\(((?:\.\./)+\.github/workflows/[\w.-]+\.ya?ml)#L(\d+)(?:-L(\d+))?\)"
)


def line_links() -> list[tuple[str, pathlib.Path, int, int]]:
    """Return every workflow line link of the security documentation."""
    links = []
    for doc in DOCS:
        for match in LINK.finditer(doc.read_text(encoding="utf-8")):
            target = (doc.parent / match.group(1)).resolve()
            start = int(match.group(2))
            end = int(match.group(3) or start)
            links.append((f"{doc.name}: {match.group(0)}", target, start, end))
    return links


def test_the_security_documentation_has_line_links():
    """Guard against a pattern that silently matches nothing."""
    assert len(line_links()) >= 10


@pytest.mark.parametrize(
    ("label", "target", "start", "end"), line_links(), ids=lambda value: str(value)
)
def test_line_link_points_inside_its_workflow(label, target, start, end):
    """The linked range exists in the workflow and is not only blank lines."""
    assert target.is_file(), label
    lines = target.read_text(encoding="utf-8").splitlines()
    assert 1 <= start <= end <= len(lines), (
        f"{label}: {len(lines)} lines in {target.name}"
    )
    assert any(line.strip() for line in lines[start - 1 : end]), (
        f"{label}: blank lines only"
    )
