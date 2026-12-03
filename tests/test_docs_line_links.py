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
# "`A`, `B` and `C` in [a.py](...#L10-L12), [b.py](...#L7)": the symbols named before
# a link, or before the list of links it belongs to
NAMED_BEFORE = re.compile(
    r"((?:`\w+`(?:, | and ))*`\w+`) in (?:\[[^\]]*\]\([^)\s]*\), )*$"
)
ANY_ANCHOR = re.compile(rf"\]\(({CODE})#([^)]*)\)")
STRICT = re.compile(r"L\d+(?:-L\d+)?")


def label(doc: pathlib.Path, text: str) -> str:
    """Short, stable test id: document and link."""
    return f"{doc.relative_to(ROOT / 'docs' / 'security').as_posix()}: {text}"


def line_links() -> list[tuple[str, pathlib.Path, int, int, tuple[str, ...]]]:
    """Return every line link from the security documentation to a code file.

    The last item holds the symbols the link names: its text, as in ``[`_root`](...)``,
    or the code names just before it, as in a TO_REDACT in diagnostics.py link.
    """
    links = []
    for doc in DOCS:
        text = doc.read_text(encoding="utf-8")
        for match in LINK.finditer(text):
            target = (doc.parent / match.group(2)).resolve()
            start = int(match.group(3))
            end = int(match.group(4) or start)
            # a link whose text is a symbol names its own target; otherwise the
            # names before the link or its list apply
            own = SYMBOL.fullmatch(match.group(1))
            before = NAMED_BEFORE.search(
                text[max(0, match.start() - 1000) : match.start()]
            )
            if own:
                symbols = [own.group(1)]
            elif before:
                symbols = SYMBOL.findall(before.group(1))
            else:
                symbols = []
            links.append(
                (
                    label(doc, match.group(0)),
                    target,
                    start,
                    end,
                    tuple(symbols),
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
    ("link", "target", "start", "end", "symbols"),
    [pytest.param(*entry, id=entry[0]) for entry in line_links()],
)
def test_line_link_points_inside_its_file(link, target, start, end, symbols):
    """The linked range exists, is not only blank lines and holds the named symbols.

    Symbols are checked when the link text is one, as in ``[`_root`](...)``, or when
    code names in backticks come just before it, followed by the word in.
    """
    assert target.is_file(), link
    lines = target.read_text(encoding="utf-8").splitlines()
    assert 1 <= start <= end <= len(lines), (
        f"{link}: {len(lines)} lines in {target.name}"
    )
    assert any(line.strip() for line in lines[start - 1 : end]), (
        f"{link}: blank lines only"
    )
    linked = lines[start - 1 : end]
    missing = [name for name in symbols if not any(name in line for line in linked)]
    assert missing == [], f"{link}: {missing} not in the linked lines"
