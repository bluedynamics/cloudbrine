#!/usr/bin/env python3
"""Check the external links of a built Sphinx site.

    python3 check_links.py HTML_DIR

Collects every external http(s) target of an `<a href>` in HTML_DIR (anchors dropped,
cloudbrine.org itself and www.cloudbrine.org skipped; subdomains such as
zodb-pgjsonb.cloudbrine.org are external and checked) and requests each with GET,
following redirects. Exits 0 without output when all answer with a status below 400.
Otherwise exits 1 and prints one line per failure, `<url> <status>`. Status 0 means
no answer at all (DNS, connection, TLS or timeout error). A HTML_DIR that is missing,
not a directory or holds no `.html` file fails as well, with the line
`<HTML_DIR>: <reason>` and without any request.

Standard library only, so it runs with the system Python in any repository worktree.
"""

import argparse
import http.client
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from html.parser import HTMLParser
from pathlib import Path
from time import sleep
from urllib.parse import urldefrag, urlparse

USER_AGENT = "cloudbrine-linkcheck"
TIMEOUT = 20
NO_ANSWER = 0
RETRY_AFTER_DEFAULT = 5
RETRY_AFTER_MAX = 60


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hrefs: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            for name, value in attrs:
                if name == "href" and value:
                    self.hrefs.append(value)


def targets(html_dir: Path, own_host: str = "cloudbrine.org") -> set[str]:
    """External http(s) link targets in html_dir, without anchors."""
    skip = {own_host, f"www.{own_host}"}
    found = set()
    for path in sorted(Path(html_dir).rglob("*.html")):
        parser = _Links()
        parser.feed(path.read_text(encoding="utf-8", errors="replace"))
        parser.close()
        for href in parser.hrefs:
            url = urldefrag(href.strip())[0]
            parts = urlparse(url)
            if parts.scheme in ("http", "https") and parts.hostname not in skip:
                found.add(url)
    return found


def _retry_after(value: str | None) -> int:
    try:
        seconds = int(value) if value is not None else RETRY_AFTER_DEFAULT
    except ValueError:
        seconds = RETRY_AFTER_DEFAULT
    return max(0, min(seconds, RETRY_AFTER_MAX))


def _http(url: str) -> int:
    """GET url, follow redirects and return the status, or NO_ANSWER.

    On 429 wait for Retry-After (at most 60 s) before returning, so that a retry by the
    caller happens after the wait.
    """
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.status
    except urllib.error.HTTPError as error:
        if error.code == 429:
            sleep(_retry_after(error.headers.get("Retry-After")))
        return error.code
    except (OSError, ValueError, http.client.HTTPException):
        return NO_ANSWER


def check(urls: Iterable[str], http: Callable[[str], int]) -> list[tuple[str, int]]:
    """The failures among urls as (url, status); 429 is retried once."""
    failures = []
    for url in sorted(urls):
        status = http(url)
        if status == 429:
            status = http(url)
        if not 200 <= status < 400:
            failures.append((url, status))
    return failures


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("html_dir", type=Path)
    args = parser.parse_args(argv)
    html_dir = args.html_dir
    if not html_dir.is_dir():
        print(f"{html_dir}: not a directory")
        return 1
    if next(html_dir.rglob("*.html"), None) is None:
        print(f"{html_dir}: no .html file below it, nothing to check")
        return 1
    failures = check(targets(html_dir), _http)
    for url, status in failures:
        print(f"{url} {status}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
