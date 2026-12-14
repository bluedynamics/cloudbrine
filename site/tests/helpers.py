import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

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


OWN_HOST = "cloudbrine.org"
RESOURCE_TAGS = frozenset(
    {"script", "img", "iframe", "source", "video", "audio", "embed", "track"}
)
RESOURCE_RELS = frozenset(
    {
        "stylesheet",
        "preload",
        "modulepreload",
        "preconnect",
        "dns-prefetch",
        "prefetch",
        "icon",
        "apple-touch-icon",
        "manifest",
    }
)
URL_IN_SCRIPT = re.compile(r"https?://[^\s\"'()<>\\]+", re.IGNORECASE)
URL_IN_CSS = re.compile(
    r"""(?:url\(\s*["']?|@import\s+["']?)((?:https?:)?//[^)"'\s;]+)""", re.IGNORECASE
)


def pages(built_site: Path) -> list[Path]:
    """All HTML files of the built site, sorted."""
    return sorted(built_site.rglob("*.html"))


def section(page: Path, id: str) -> str:
    """Outer HTML of the element with this ID on a built page."""
    return element(page.read_text(), f' id="{id}"')


class _TextCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skipping = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skipping += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skipping:
            self.skipping -= 1

    def handle_data(self, data):
        if not self.skipping:
            self.parts.append(data)


def visible_text(html: str) -> str:
    """Text nodes of the HTML without script and style content and attributes."""
    collector = _TextCollector()
    collector.feed(html)
    collector.close()
    return " ".join(" ".join(collector.parts).split())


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


class _ResourceCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.urls: list[str] = []
        self.code_tag: str | None = None

    def _add_srcset(self, value: str) -> None:
        for candidate in value.split(","):
            if candidate.strip():
                self.urls.append(candidate.split()[0])

    def handle_starttag(self, tag, attrs):
        values = {k: v or "" for k, v in attrs}
        if tag in RESOURCE_TAGS and "src" in values:
            self.urls.append(values["src"])
        if tag in ("img", "source") and "srcset" in values:
            self._add_srcset(values["srcset"])
        if tag == "input" and values.get("type", "").lower() == "image":
            self.urls.append(values.get("src", ""))
        if tag == "video" and "poster" in values:
            self.urls.append(values["poster"])
        if tag == "object" and "data" in values:
            self.urls.append(values["data"])
        if tag == "image":
            self.urls.extend(values.get(k, "") for k in ("href", "xlink:href"))
        if tag == "link":
            rels = set(values.get("rel", "").lower().split())
            if RESOURCE_RELS & rels:
                self.urls.append(values.get("href", ""))
            if "imagesrcset" in values:
                self._add_srcset(values["imagesrcset"])
        if "style" in values:
            self.urls.extend(URL_IN_CSS.findall(values["style"]))
            self.urls.extend(URL_IN_SCRIPT.findall(values["style"]))
        if tag in ("script", "style"):
            self.code_tag = tag

    def handle_endtag(self, tag):
        if tag == self.code_tag:
            self.code_tag = None

    def handle_data(self, data):
        if self.code_tag == "script":
            self.urls.extend(URL_IN_SCRIPT.findall(data.replace("\\/", "/")))
        elif self.code_tag == "style":
            self.urls.extend(URL_IN_CSS.findall(data))
            self.urls.extend(URL_IN_SCRIPT.findall(data))


def external_resource_hosts(html: str) -> set[str]:
    """Hosts, other than cloudbrine.org, that opening the page would contact."""
    collector = _ResourceCollector()
    collector.feed(html)
    collector.close()
    hosts = set()
    for url in collector.urls:
        host = urlparse(url if "//" in url else "").hostname
        if host and host != OWN_HOST:
            hosts.add(host)
    return hosts


def unicode_ranges(value: str) -> list[tuple[int, int]]:
    """Code point spans of a CSS unicode-range value such as U+1F1E6-1F1FF,U+4??."""
    ranges = []
    for part in value.split(","):
        match = re.fullmatch(r"U\+([0-9A-F?]{1,6})(?:-([0-9A-F]{1,6}))?", part.strip().upper())
        if not match:
            raise ValueError(f"not a unicode-range: {part!r}")
        start, end = match.groups()
        if "?" in start:
            ranges.append((int(start.replace("?", "0"), 16), int(start.replace("?", "F"), 16)))
        else:
            ranges.append((int(start, 16), int(end or start, 16)))
    return ranges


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
