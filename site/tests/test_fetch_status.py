import json
import urllib.error
import urllib.request
from datetime import datetime, timezone

import fetch_status
from fetch_status import collect, default_http
from helpers import FAMILIES

GRAPHQL = "https://api.github.com/graphql"
NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


class FakeHttp:
    def __init__(self, answers):
        self.answers = answers
        self.calls = []
        self.headers = []

    def __call__(self, method, url, *, headers=None, body=None):
        self.calls.append((method, url))
        self.headers.append((url, headers or {}))
        return self.answers.get(url)


def graphql_answer(issues, prs, missing=()):
    data = {}
    for index in range(12):
        alias = f"r{index}"
        data[alias] = (
            None
            if alias in missing
            else {"issues": {"totalCount": issues}, "pullRequests": {"totalCount": prs}}
        )
    return {"data": data}


def test_versions_from_pypi_and_github_release():
    http = FakeHttp(
        {
            "https://pypi.org/pypi/zodb-pgjsonb/json": {"info": {"version": "1.19.2"}},
            "https://api.github.com/repos/bluedynamics/cloud-vinyl/releases/latest": {
                "tag_name": "v1.3.0"
            },
        }
    )
    result = collect(FAMILIES, http, token=None, now=NOW)
    assert result["generated"] == "2026-12-13T12:00:00Z"
    assert result["packages"]["bluedynamics/zodb-pgjsonb"] == {
        "version": "1.19.2",
        "issues": None,
        "prs": None,
    }
    assert result["packages"]["bluedynamics/cloud-vinyl"]["version"] == "1.3.0"
    assert len(result["packages"]) == 12


def test_version_from_npm_registry():
    http = FakeHttp(
        {NPM_URL: {"name": "@bluedynamics/cdk8s-plone", "version": "0.3.5"}}
    )
    result = collect(FAMILIES, http, token=None, now=NOW)
    assert result["packages"]["bluedynamics/cdk8s-plone"]["version"] == "0.3.5"
    assert ("GET", NPM_URL) in http.calls
    assert not any("pypi.org/pypi/cdk8s-plone" in url for _, url in http.calls)
    assert dict(http.headers)[NPM_URL] == {"User-Agent": "status-fetcher"}


def test_failing_npm_answer_gives_none():
    for answer in (None, {}, {"version": ""}, {"version": 3}, ["0.3.5"]):
        http = FakeHttp({NPM_URL: answer})
        result = collect(FAMILIES, http, token=None, now=NOW)
        assert result["packages"]["bluedynamics/cdk8s-plone"]["version"] is None


def test_without_token_graphql_is_not_called():
    http = FakeHttp({})
    collect(FAMILIES, http, token=None, now=NOW)
    assert not any(url == GRAPHQL for _, url in http.calls)


def test_counts_come_from_one_graphql_request():
    http = FakeHttp({GRAPHQL: graphql_answer(issues=3, prs=1)})
    result = collect(FAMILIES, http, token="t", now=NOW)
    assert [url for _, url in http.calls].count(GRAPHQL) == 1
    assert result["packages"]["bluedynamics/zodb-pgjsonb"]["issues"] == 3
    assert result["packages"]["plone/cookiecutter-zope-instance"]["prs"] == 1


def test_unreadable_repo_does_not_spoil_the_others():
    http = FakeHttp({GRAPHQL: graphql_answer(issues=3, prs=1, missing=("r0",))})
    result = collect(FAMILIES, http, token="t", now=NOW)
    assert result["packages"]["bluedynamics/zodb-pgjsonb"]["issues"] is None
    assert result["packages"]["bluedynamics/zodb-json-codec"]["issues"] == 3


def test_failed_requests_become_none():
    result = collect(FAMILIES, FakeHttp({}), token="t", now=NOW)
    assert all(
        v == {"version": None, "issues": None, "prs": None}
        for v in result["packages"].values()
    )


def test_strict_fails_when_no_version_at_all(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(fetch_status, "default_http", FakeHttp({}))
    out = tmp_path / "status.json"
    assert fetch_status.main(["--out", str(out), "--strict"]) == 1
    assert not out.exists()


ONE_PYPI = {"https://pypi.org/pypi/zodb-pgjsonb/json": {"info": {"version": "1.19.2"}}}
ONE_RELEASE = {
    "https://api.github.com/repos/bluedynamics/cloud-vinyl/releases/latest": {
        "tag_name": "v1.3.0"
    }
}
NPM_URL = "https://registry.npmjs.org/@bluedynamics/cdk8s-plone/latest"
ONE_NPM = {NPM_URL: {"version": "0.3.5"}}
ONE_VERSION = {**ONE_PYPI, **ONE_NPM, **ONE_RELEASE}


def test_strict_fails_when_pypi_returns_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(
        fetch_status, "default_http", FakeHttp({**ONE_NPM, **ONE_RELEASE})
    )
    out = tmp_path / "status.json"
    assert fetch_status.main(["--out", str(out), "--strict"]) == 1
    assert not out.exists()
    assert "no version from PyPI (--strict)" in capsys.readouterr().err


def test_strict_fails_when_releases_return_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(fetch_status, "default_http", FakeHttp({**ONE_PYPI, **ONE_NPM}))
    out = tmp_path / "status.json"
    assert fetch_status.main(["--out", str(out), "--strict"]) == 1
    assert not out.exists()
    assert "no version from GitHub releases (--strict)" in capsys.readouterr().err


def test_strict_fails_when_npm_returns_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(
        fetch_status, "default_http", FakeHttp({**ONE_PYPI, **ONE_RELEASE})
    )
    out = tmp_path / "status.json"
    assert fetch_status.main(["--out", str(out), "--strict"]) == 1
    assert not out.exists()
    assert "no version from npm (--strict)" in capsys.readouterr().err


def test_strict_passes_when_one_package_is_missing(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(fetch_status, "default_http", FakeHttp(ONE_VERSION))
    out = tmp_path / "status.json"
    assert fetch_status.main(["--out", str(out), "--strict"]) == 0
    assert out.exists()


def test_strict_fails_when_a_token_is_set_and_no_count_came_back(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.setattr(fetch_status, "default_http", FakeHttp(ONE_VERSION))
    out = tmp_path / "status.json"
    assert fetch_status.main(["--out", str(out), "--strict"]) == 1
    assert not out.exists()
    assert "no count" in capsys.readouterr().err
    monkeypatch.delenv("GITHUB_TOKEN")
    assert fetch_status.main(["--out", str(out), "--strict"]) == 0
    assert out.exists()


def test_not_strict_writes_partial_data(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(fetch_status, "default_http", FakeHttp({}))
    out = tmp_path / "status.json"
    assert fetch_status.main(["--out", str(out)]) == 0
    assert len(json.loads(out.read_text())["packages"]) == 12
    assert "versions 0/12, counts 0/12" in capsys.readouterr().out


def _authorization_per_request(http):
    return [(url, headers.get("Authorization")) for url, headers in http.headers]


def test_token_goes_to_github_only():
    http = FakeHttp({})
    collect(FAMILIES, http, token="secret", now=NOW)
    seen = _authorization_per_request(http)
    pypi = [auth for url, auth in seen if url.startswith("https://pypi.org/")]
    github = [auth for url, auth in seen if url.startswith("https://api.github.com/")]
    assert pypi and github
    assert all(auth is None for auth in pypi)
    assert all(auth == "Bearer secret" for auth in github)


def test_no_authorization_header_without_token():
    http = FakeHttp({})
    collect(FAMILIES, http, token=None, now=NOW)
    assert http.headers
    assert all(auth is None for _, auth in _authorization_per_request(http))


def test_user_agent_is_fixed_on_every_request():
    http = FakeHttp({})
    collect(FAMILIES, http, token="secret", now=NOW)
    assert all(h.get("User-Agent") == "status-fetcher" for _, h in http.headers)


def test_release_tag_without_v_is_kept():
    http = FakeHttp(
        {
            "https://api.github.com/repos/bluedynamics/cloud-vinyl/releases/latest": {
                "tag_name": "3.2.0"
            },
        }
    )
    result = collect(FAMILIES, http, token=None, now=NOW)
    assert result["packages"]["bluedynamics/cloud-vinyl"]["version"] == "3.2.0"


def test_graphql_data_none_gives_none_counts_but_keeps_versions():
    http = FakeHttp(
        {
            GRAPHQL: {"data": None, "errors": [{"message": "boom"}]},
            "https://pypi.org/pypi/zodb-pgjsonb/json": {"info": {"version": "1.19.2"}},
        }
    )
    result = collect(FAMILIES, http, token="t", now=NOW)
    assert all(v["issues"] is None and v["prs"] is None for v in result["packages"].values())
    assert result["packages"]["bluedynamics/zodb-pgjsonb"]["version"] == "1.19.2"


def test_graphql_answer_none_gives_none_counts():
    result = collect(FAMILIES, FakeHttp({GRAPHQL: None}), token="t", now=NOW)
    assert all(v["issues"] is None for v in result["packages"].values())


class _Response:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.payload


def test_default_http_returns_none_when_request_fails(monkeypatch):
    def boom(request, timeout):
        raise OSError("down")

    monkeypatch.setattr(fetch_status._OPENER, "open", boom)
    assert default_http("GET", "https://pypi.org/pypi/x/json") is None


def test_default_http_returns_none_for_non_json(monkeypatch):
    monkeypatch.setattr(
        fetch_status._OPENER, "open", lambda request, timeout: _Response(b"<html>")
    )
    assert default_http("GET", "https://pypi.org/pypi/x/json") is None


def test_default_http_parses_json_and_sends_body(monkeypatch):
    sent = {}

    def fake(request, timeout):
        sent["request"] = request
        sent["timeout"] = timeout
        return _Response(b'{"ok": 1}')

    monkeypatch.setattr(fetch_status._OPENER, "open", fake)
    answer = default_http(
        "POST", "https://api.github.com/graphql", headers={"X": "y"}, body={"query": "q"}
    )
    assert answer == {"ok": 1}
    assert sent["timeout"] == 10
    assert json.loads(sent["request"].data) == {"query": "q"}
    assert sent["request"].get_header("Content-type") == "application/json"


def test_default_http_refuses_non_https(monkeypatch):
    def boom(request, timeout):
        raise AssertionError("must not open")

    monkeypatch.setattr(fetch_status._OPENER, "open", boom)
    assert default_http("GET", "file:///etc/passwd") is None


def _redirect(new_url):
    handler = fetch_status._SameHostRedirect()
    request = urllib.request.Request(
        "https://api.github.com/repos/old/name/releases/latest",
        headers={"Authorization": "Bearer secret"},
    )
    return handler.redirect_request(
        request, None, 301, "Moved", {"Location": new_url}, new_url
    )


def test_redirect_on_same_host_is_followed_with_header():
    new_url = "https://api.github.com/repositories/1/releases/latest"
    follow = _redirect(new_url)
    assert follow.full_url == new_url
    assert follow.get_header("Authorization") == "Bearer secret"


def test_redirect_to_another_host_is_not_followed():
    assert _redirect("https://example.org/steal") is None


def test_redirect_to_http_on_same_host_is_not_followed():
    assert _redirect("http://api.github.com/repositories/1") is None


def test_malformed_version_answers_become_none():
    http = FakeHttp(
        {
            "https://pypi.org/pypi/zodb-pgjsonb/json": ["not", "a", "dict"],
            "https://pypi.org/pypi/zodb-json-codec/json": {"nope": 1},
            "https://api.github.com/repos/bluedynamics/cloud-vinyl/releases/latest": {
                "name": "no tag"
            },
        }
    )
    result = collect(FAMILIES, http, token=None, now=NOW)
    assert result["packages"]["bluedynamics/zodb-pgjsonb"]["version"] is None
    assert result["packages"]["bluedynamics/zodb-json-codec"]["version"] is None
    assert result["packages"]["bluedynamics/cloud-vinyl"]["version"] is None


def test_graphql_errors_next_to_partial_data_keep_the_good_counts():
    answer = graphql_answer(issues=3, prs=1, missing=("r0",))
    answer["errors"] = [{"message": "Could not resolve to a Repository"}]
    result = collect(FAMILIES, FakeHttp({GRAPHQL: answer}), token="t", now=NOW)
    assert result["packages"]["bluedynamics/zodb-pgjsonb"]["issues"] is None
    assert result["packages"]["bluedynamics/zodb-json-codec"]["issues"] == 3


def test_strict_passes_when_all_three_sources_answer(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(fetch_status, "default_http", FakeHttp(ONE_VERSION))
    out = tmp_path / "status.json"
    assert fetch_status.main(["--out", str(out), "--strict"]) == 0
    assert out.exists()
