from html.parser import HTMLParser
from pathlib import Path

from cloudbrine import all_packages, load_families

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "site/sources/_data/packages.yaml"

FAMILIES = load_families(DATA)
FAMILY = {f.id: f for f in FAMILIES}
ALL_PACKAGE_NAMES = tuple(p.name for p in all_packages(FAMILIES))


class _Collector(HTMLParser):
    """Capture the first element whose start tag contains a marker."""

    def __init__(self, marker: str) -> None:
        super().__init__(convert_charrefs=True)
        self.marker = marker
        self.tag: str | None = None
        self.depth = 0
        self.done = False
        self.raw: list[str] = []
        self.texts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if self.done:
            return
        raw = self.get_starttag_text()
        if self.tag is None:
            if self.marker not in raw:
                return
            self.tag = tag
        self.raw.append(raw)
        if tag == self.tag:
            self.depth += 1

    def handle_startendtag(self, tag, attrs):
        if self.tag is not None and not self.done:
            self.raw.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if self.tag is None or self.done:
            return
        self.raw.append(f"</{tag}>")
        if tag == self.tag:
            self.depth -= 1
            self.done = self.depth == 0

    def handle_data(self, data):
        if self.tag is not None and not self.done:
            self.raw.append(data)
            if data.strip():
                self.texts.append(" ".join(data.split()))


def _collect(html: str, marker: str) -> _Collector:
    collector = _Collector(marker)
    collector.feed(html)
    if collector.tag is None:
        raise AssertionError(f"no element with {marker!r} in the HTML")
    return collector


def element(html: str, marker: str) -> str:
    """Outer HTML of the first element whose start tag contains marker."""
    return "".join(_collect(html, marker).raw)


def text_of(html: str, marker: str) -> str:
    """Visible text of that element, text nodes joined by single spaces."""
    return " ".join(_collect(html, marker).texts)
