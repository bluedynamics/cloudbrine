#!/usr/bin/env python3
"""Check a built Sphinx documentation site before it moves to <repo>.cloudbrine.org.

    python3 check_docs.py HTML_DIR --host HOST --repo REPO

Exits 0 without output when the site is clean. Otherwise exits 1 and prints one line
per finding, `<path relative to HTML_DIR>: <finding>`. A HTML_DIR that is missing, not a
directory or holds no `.html` file is a finding too, `<HTML_DIR>: <reason>`.

Standard library only, so it runs with the system Python in any repository worktree.
"""

import argparse
import re
import sys
from collections.abc import Sequence
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))

from thirdparty import (  # noqa: E402
    FLAG_FONT_URL,
    URL_IN_CSS,
    external_resource_hosts,
    unicode_ranges,
    visible_text,
)

SITE = "https://cloudbrine.org/"
AI_LINE = (
    "Most of the code of the packages, this site and its images were created with AI "
    "assistance and are reviewed and maintained by people."
)
FOOTER_LINKS = {
    "legal notice": f"{SITE}about/#legal-notice",
    "privacy": f"{SITE}about/#privacy",
    "AI note": f"{SITE}about/#ai",
}
OLD_ADDRESS_SUFFIXES = {".html", ".css", ".js", ".txt", ".json", ".webmanifest"}

# Markup that makes the theme's scripts contact a third party when the page loads or
# a reader clicks: stars and forks, icons, the "Copy page" menu, ads.
TRIGGERS = {
    "js-repo-stats": re.compile(r"""class\s*=\s*["'][^"']*\bjs-repo-stats\b""", re.I),
    "<iconify-icon": re.compile(r"<iconify-icon\b", re.I),
    "copy-page-wrapper": re.compile(r"""class\s*=\s*["'][^"']*\bcopy-page-wrapper\b""", re.I),
    "js-copy": re.compile(r"""class\s*=\s*["'][^"']*\bjs-copy\b""", re.I),
    "js-carbon": re.compile(r"""class\s*=\s*["'][^"']*\bjs-carbon\b""", re.I),
}


class _Head(HTMLParser):
    """The canonical link, the link targets and the refresh redirect of a page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.canonical: str | None = None
        self.hrefs: list[str] = []
        self.refresh: str | None = None

    def handle_starttag(self, tag, attrs):
        values = {k: v or "" for k, v in attrs}
        if tag == "link" and "canonical" in values.get("rel", "").lower().split():
            self.canonical = values.get("href", "")
        if tag == "a" and "href" in values:
            self.hrefs.append(values["href"])
        if (
            tag == "meta"
            and values.get("http-equiv", "").strip().lower() == "refresh"
            and "url=" in values.get("content", "").lower()
            and self.refresh is None
        ):
            self.refresh = values["content"]


def _flag_ranges(css_texts: list[str]) -> list[tuple[int, int]]:
    for text in css_texts:
        for rule in re.findall(r"@font-face\s*\{([^}]*)\}", text):
            if FLAG_FONT_URL in rule:
                match = re.search(r"unicode-range\s*:\s*([^;}]+)", rule)
                if match:
                    return unicode_ranges(match.group(1))
    return []


def _css_findings(text: str) -> list[str]:
    findings = []
    for url in sorted(set(URL_IN_CSS.findall(text)) - {FLAG_FONT_URL}):
        host = urlparse(url if "//" in url else "").hostname or url
        findings.append(f"request to third-party host {host} ({url})")
    return findings


def _old_address(repo: str) -> re.Pattern[str]:
    name = re.escape(repo)
    return re.compile(rf"bluedynamics\.github\.io/{name}(?![\w-])|[\"'(]/{name}/")


def _page_findings(text: str, host: str, flags: re.Pattern[str] | None) -> list[str]:
    head = _Head()
    head.feed(text)
    head.close()
    findings = []
    for other in sorted(external_resource_hosts(text, own_host=host)):
        findings.append(f"request to third-party host {other}")
    for name, pattern in TRIGGERS.items():
        if pattern.search(text):
            findings.append(f"markup that triggers third-party requests: {name}")
    if flags and (found := flags.findall(unescape(text))):
        findings.append(f"flag character loads the flag font: U+{ord(found[0]):X}")
    # A redirect page has no theme chrome by design: no canonical, footer or navigation.
    if head.refresh is None:
        canonical = head.canonical
        if canonical is None:
            findings.append("no canonical link")
        elif not canonical.startswith(f"https://{host}/"):
            findings.append(f"canonical link is not on {host}: {canonical}")
        for label, href in FOOTER_LINKS.items():
            if f'href="{href}"' not in text:
                findings.append(f"footer lacks the {label} link {href}")
        if " ".join(AI_LINE.split()) not in " ".join(visible_text(text).split()):
            findings.append("footer lacks the AI line verbatim")
        if not re.search(r"""class\s*=\s*["'][^"']*\bcb-ai-note\b""", text):
            findings.append('footer lacks class="cb-ai-note"')
        if SITE not in head.hrefs:
            findings.append(f"navigation lacks the link to {SITE}")
    for href in sorted(set(head.hrefs)):
        if urlparse(href).path.rsplit("/", 1)[-1] == "ecosystem.html":
            findings.append(f"navigation links to the old ecosystem page {href}")
    return findings


def check(html_dir: Path, host: str, repo: str) -> list[str]:
    """Findings for the built site in html_dir, as `<relative path>: <finding>`."""
    html_dir = Path(html_dir)
    if not html_dir.is_dir():
        return [f"{html_dir}: not a directory"]
    if next(html_dir.rglob("*.html"), None) is None:
        return [f"{html_dir}: no .html file below it, nothing to check"]
    css_files = sorted(html_dir.rglob("*.css"))
    css_texts = [p.read_text(encoding="utf-8", errors="replace") for p in css_files]
    ranges = _flag_ranges(css_texts)
    flags = None
    if ranges:
        flags = re.compile(
            "[" + "".join(f"{re.escape(chr(lo))}-{re.escape(chr(hi))}" for lo, hi in ranges) + "]"
        )
    old = _old_address(repo)
    findings = []
    for path in sorted(p for p in html_dir.rglob("*") if p.is_file()):
        suffix = path.suffix.lower()
        if suffix not in OLD_ADDRESS_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        found = []
        if suffix == ".html":
            found += _page_findings(text, host, flags)
        elif suffix == ".css":
            found += _css_findings(text)
        if match := old.search(text):
            found.append(f"old address {match.group(0)}")
        rel = path.relative_to(html_dir).as_posix()
        findings += [f"{rel}: {item}" for item in found]
    return findings


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("html_dir", type=Path)
    parser.add_argument("--host", required=True, help="e.g. zodb-json-codec.cloudbrine.org")
    parser.add_argument("--repo", required=True, help="e.g. zodb-json-codec")
    args = parser.parse_args(argv)
    findings = check(args.html_dir, args.host, args.repo)
    for finding in findings:
        print(finding)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
