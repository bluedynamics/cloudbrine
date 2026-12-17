"""Checks shared by the site tests and the documentation checker.

Standard library only: check_docs.py runs with the system Python in the worktrees
of other repositories.
"""

import re
from html.parser import HTMLParser
from urllib.parse import urlparse

# The theme's flag font. Browsers fetch it only for a character in its unicode-range.
FLAG_FONT_URL = (
    "https://cdn.jsdelivr.net/npm/country-flag-emoji-polyfill@0.1/dist/TwemojiCountryFlags.woff2"
)

OWN_HOST = "cloudbrine.org"
RESOURCE_TAGS = frozenset({"script", "img", "iframe", "source", "video", "audio", "embed", "track"})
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


def external_resource_hosts(html: str, own_host: str = OWN_HOST) -> set[str]:
    """Hosts, other than own_host, that opening the page would contact."""
    collector = _ResourceCollector()
    collector.feed(html)
    collector.close()
    hosts = set()
    for url in collector.urls:
        host = urlparse(url if "//" in url else "").hostname
        if host and host != own_host:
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
