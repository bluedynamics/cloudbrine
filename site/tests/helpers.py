from html.parser import HTMLParser
from pathlib import Path

from cloudbrine import all_packages, load_families

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "site/sources/_data/packages.yaml"

FAMILIES = load_families(DATA)
FAMILY = {f.id: f for f in FAMILIES}
ALL_PACKAGE_NAMES = tuple(p.name for p in all_packages(FAMILIES))


VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "wbr"}
)


class _Collector(HTMLParser):
    """Find the first element whose start tag contains a marker.

    Keeps the source offsets of the element (to slice the original HTML) and the
    decoded text nodes.
    """

    def __init__(self, source: str, marker: str) -> None:
        super().__init__(convert_charrefs=True)
        self.source = source
        self.marker = marker
        self.line_starts = [0]
        for line in source.splitlines(keepends=True):
            self.line_starts.append(self.line_starts[-1] + len(line))
        self.tag: str | None = None
        self.start = 0
        self.end: int | None = None
        self.depth = 0
        self.texts: list[str] = []

    def _offset(self) -> int:
        line, column = self.getpos()
        return self.line_starts[line - 1] + column

    def _open(self, tag: str, closes_itself: bool) -> None:
        raw = self.get_starttag_text()
        if self.tag is None:
            if self.marker not in raw:
                return
            self.tag = tag
            self.start = self._offset()
            if closes_itself or tag in VOID_TAGS:
                self.end = self.start + len(raw)
                return
        if tag == self.tag and self.end is None:
            self.depth += 1

    def handle_starttag(self, tag, attrs):
        if self.end is None:
            self._open(tag, False)

    def handle_startendtag(self, tag, attrs):
        if self.end is None and self.tag is None:
            self._open(tag, True)

    def handle_endtag(self, tag):
        if self.tag is None or self.end is not None or tag != self.tag:
            return
        self.depth -= 1
        if self.depth == 0:
            self.end = self.source.index(">", self._offset()) + 1

    def handle_data(self, data):
        if self.tag is not None and self.end is None and data.strip():
            self.texts.append(" ".join(data.split()))


def _collect(html: str, marker: str) -> _Collector:
    collector = _Collector(html, marker)
    collector.feed(html)
    collector.close()
    if collector.tag is None:
        raise AssertionError(f"no element with {marker!r} in the HTML")
    return collector


def element(html: str, marker: str) -> str:
    """Outer HTML of the first element whose start tag contains marker (source)."""
    collector = _collect(html, marker)
    return html[collector.start : collector.end]


def text_of(html: str, marker: str) -> str:
    """Visible text of that element, text nodes joined by single spaces."""
    return " ".join(_collect(html, marker).texts)
