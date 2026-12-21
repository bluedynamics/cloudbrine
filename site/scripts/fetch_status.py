"""Fetch released versions and open issue/PR counts for the status board.

Run before the Sphinx build. Writes ``sources/_data/status.json``.
"""

import argparse
import http.client
import json
import os
import sys
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SITE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SITE / "sources/_ext"))

from cloudbrine import Family, all_packages, load_families  # noqa: E402

Http = Callable[..., Any]

GITHUB_API = "https://api.github.com/"
GRAPHQL = GITHUB_API + "graphql"
USER_AGENT = "status-fetcher"
TIMEOUT = 10


class _SameHostRedirect(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only to the same host over https.

    urllib copies every header, the token included, onto the redirected
    request whatever the new host is. Refusing other targets keeps the token
    on the host it was meant for.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlsplit(req.full_url), urllib.parse.urlsplit(newurl)
        if new.scheme != "https" or new.netloc != old.netloc:
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SameHostRedirect)


def default_http(method, url, *, headers=None, body=None):
    """Send one request and return the parsed JSON, or None on any failure."""
    if not url.startswith("https://"):
        return None
    all_headers = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        all_headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        url, data=data, headers=all_headers, method=method
    )
    try:
        with _OPENER.open(request, timeout=TIMEOUT) as response:
            return json.loads(response.read())
    except (OSError, ValueError, http.client.HTTPException):
        return None


def _headers(url: str, token: str | None) -> dict[str, str]:
    headers = {"User-Agent": USER_AGENT}
    if token and url.startswith(GITHUB_API):
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _get(http: Http, url: str, token: str | None) -> Any:
    return http("GET", url, headers=_headers(url, token))


def _source(package) -> str:
    if package.pypi:
        return "PyPI"
    if package.npm:
        return "npm"
    return "GitHub releases"


def _version(package, http: Http, token: str | None) -> str | None:
    if package.pypi:
        answer = _get(http, f"https://pypi.org/pypi/{package.pypi}/json", token)
        key = ("info", "version")
    elif package.npm:
        answer = _get(http, f"https://registry.npmjs.org/{package.npm}/latest", token)
        key = ("version",)
    else:
        answer = _get(http, f"{GITHUB_API}repos/{package.repo}/releases/latest", token)
        key = ("tag_name",)
    for part in key:
        if not isinstance(answer, dict):
            return None
        answer = answer.get(part)
    if not isinstance(answer, str) or not answer:
        return None
    return answer.removeprefix("v")


def _query(packages) -> str:
    fields = []
    for index, package in enumerate(packages):
        owner, name = package.repo.split("/", 1)
        fields.append(
            f"r{index}: repository(owner: {json.dumps(owner)}, name: {json.dumps(name)}) "
            "{ issues(states: OPEN) { totalCount } "
            "pullRequests(states: OPEN) { totalCount } }"
        )
    return "query { " + " ".join(fields) + " }"


def _total(node: Any, key: str) -> int | None:
    if not isinstance(node, dict):
        return None
    connection = node.get(key)
    if not isinstance(connection, dict):
        return None
    count = connection.get("totalCount")
    return count if isinstance(count, int) else None


def _counts(packages, http: Http, token: str | None) -> list[tuple[Any, Any]]:
    """Open (issues, prs) per package; (None, None) where unknown."""
    unknown = [(None, None)] * len(packages)
    if not token:
        return unknown
    answer = http(
        "POST",
        GRAPHQL,
        headers=_headers(GRAPHQL, token),
        body={"query": _query(packages)},
    )
    data = answer.get("data") if isinstance(answer, dict) else None
    if not isinstance(data, dict):
        return unknown
    return [
        (_total(data.get(f"r{i}"), "issues"), _total(data.get(f"r{i}"), "pullRequests"))
        for i in range(len(packages))
    ]


def collect(
    families: Sequence[Family], http: Http, token: str | None, now: datetime
) -> dict:
    packages = all_packages(families)
    counts = _counts(packages, http, token)
    result = {}
    for package, (issues, prs) in zip(packages, counts):
        result[package.repo] = {
            "version": _version(package, http, token),
            "issues": issues,
            "prs": prs,
        }
    return {
        "generated": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "packages": result,
    }


def _parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=SITE / "sources/_data/packages.yaml")
    parser.add_argument("--out", type=Path, default=SITE / "sources/_data/status.json")
    parser.add_argument(
        "--strict",
        action="store_true",
        help=(
            "fail if no version could be found, if a source (PyPI, npm, GitHub releases) "
            "brought no version although it has packages, "
            "or if no count could be found although a token is set"
        ),
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse(argv)
    token = os.environ.get("GITHUB_TOKEN") or None
    families = load_families(args.data)
    status = collect(families, default_http, token, datetime.now(timezone.utc))
    entries = list(status["packages"].values())
    total = len(entries)
    versions = sum(e["version"] is not None for e in entries)
    counts = sum(e["issues"] is not None and e["prs"] is not None for e in entries)
    if args.strict and versions == 0:
        print("no version could be fetched (--strict)", file=sys.stderr)
        return 1
    if args.strict:
        for name in ("PyPI", "npm", "GitHub releases"):
            answers = [
                e["version"]
                for package, e in zip(all_packages(families), entries)
                if _source(package) == name
            ]
            if answers and all(version is None for version in answers):
                print(f"no version from {name} (--strict)", file=sys.stderr)
                return 1
    if args.strict and token and counts == 0:
        print("no count could be fetched although a token is set (--strict)", file=sys.stderr)
        return 1
    args.out.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    print(f"versions {versions}/{total}, counts {counts}/{total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
