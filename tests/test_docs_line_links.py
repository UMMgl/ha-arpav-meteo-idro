# SPDX-License-Identifier: Apache-2.0
"""Line links from the security documentation still point inside the linked files.

The OWASP mapping, the risk assessment and the other security documents link to
lines of the workflows and of the integration (``release.yml#L12-L20``,
``hydro.py#L199``). The workflow links drifted twice when jobs were added; this test
catches a link that points past the end of its file or to blank lines only, and a
line anchor that GitHub would not resolve. It cannot tell whether a link still points
to the intended step: that stays a review item.
"""

import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = sorted((ROOT / "docs" / "security").rglob("*.md"))
CODE = r"(?:\.\./)+[^()#\s]+\.(?:py|ya?ml|toml|json)"
LINK = re.compile(rf"\[([^\]]*)\]\(({CODE})#L(\d+)(?:-L(\d+))?\)")
SYMBOL = re.compile(r"`(\w+)`")
ANY_ANCHOR = re.compile(rf"\]\(({CODE})#([^)]*)\)")
STRICT = re.compile(r"L\d+(?:-L\d+)?")


def label(doc: pathlib.Path, text: str) -> str:
    """Short, stable test id: document and link."""
    return f"{doc.relative_to(ROOT / 'docs' / 'security').as_posix()}: {text}"


def line_links() -> list[tuple[str, pathlib.Path, int, int, str | None]]:
    """Return every line link from the security documentation to a code file.

    The last item is the symbol named by a link text such as ``[`_root`](...)``.
    """
    links = []
    for doc in DOCS:
        for match in LINK.finditer(doc.read_text(encoding="utf-8")):
            target = (doc.parent / match.group(2)).resolve()
            start = int(match.group(3))
            end = int(match.group(4) or start)
            symbol = SYMBOL.fullmatch(match.group(1))
            links.append(
                (
                    label(doc, match.group(0)),
                    target,
                    start,
                    end,
                    symbol and symbol.group(1),
                )
            )
    return links


def test_the_security_documentation_has_line_links():
    """Guard against a pattern that silently matches nothing."""
    links = line_links()
    assert len(links) >= 40
    assert sum(".github" in str(link[1]) for link in links) >= 10


def test_every_anchor_to_a_code_file_is_a_line_anchor():
    """``#L124-999``, ``#l12`` or a heading anchor would escape the range check."""
    wrong = [
        label(doc, match.group(0))
        for doc in DOCS
        for match in ANY_ANCHOR.finditer(doc.read_text(encoding="utf-8"))
        if not STRICT.fullmatch(match.group(2))
    ]
    assert wrong == []


@pytest.mark.parametrize(
    ("link", "target", "start", "end", "symbol"),
    [pytest.param(*entry, id=entry[0]) for entry in line_links()],
)
def test_line_link_points_inside_its_file(link, target, start, end, symbol):
    """The linked range exists, is not only blank lines and holds the named symbol.

    The symbol is checked only when the link text is one, as in ``[`_root`](...)``.
    """
    assert target.is_file(), link
    lines = target.read_text(encoding="utf-8").splitlines()
    assert 1 <= start <= end <= len(lines), (
        f"{link}: {len(lines)} lines in {target.name}"
    )
    assert any(line.strip() for line in lines[start - 1 : end]), (
        f"{link}: blank lines only"
    )
    if symbol:
        assert any(symbol in line for line in lines[start - 1 : end]), (
            f"{link}: `{symbol}` is not in the linked lines"
        )
