import re
from html.parser import HTMLParser
from pathlib import Path

from cloudbrine import all_packages, load_families
from thirdparty import (  # noqa: F401  (re-exported for the tests)
    OWN_HOST,
    URL_IN_CSS,
    external_resource_hosts,
    unicode_ranges,
    visible_text,
)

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


def pages(built_site: Path) -> list[Path]:
    """All HTML files of the built site, sorted."""
    return sorted(built_site.rglob("*.html"))


def section(page: Path, id: str) -> str:
    """Outer HTML of the element with this ID on a built page."""
    return element(page.read_text(), f' id="{id}"')


class _LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.canonical: str | None = None

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "link" and values.get("rel") == "canonical":
            self.canonical = values.get("href")


def canonical(page: Path) -> str | None:
    """Href of the canonical link of a built page."""
    collector = _LinkCollector()
    collector.feed(page.read_text())
    collector.close()
    return collector.canonical


PUBLISHER_NAME = re.compile(r"blue[\s_-]*dynamics", re.IGNORECASE)
REPOSITORY_ADDRESS = re.compile(r"(?:https?://)?(?:github\.com|ghcr\.io)/bluedynamics(?![\w.-])\S*")


def publisher_name_hits(text: str) -> list[str]:
    """Spellings of the old publisher name outside a lower-case repository address."""
    return PUBLISHER_NAME.findall(REPOSITORY_ADDRESS.sub(" ", text))


class _TargetCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.urls: list[str] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        for key in ("href", "src"):
            if values.get(key) is not None:
                self.urls.append(values[key])
        if values.get("id"):
            self.ids.add(values["id"])
        if tag == "a" and values.get("name"):
            self.ids.add(values["name"])


def link_targets(html: str) -> tuple[list[str], set[str]]:
    """The href and src values of a page, and the ids an anchor can point to."""
    collector = _TargetCollector()
    collector.feed(html)
    collector.close()
    return collector.urls, collector.ids
