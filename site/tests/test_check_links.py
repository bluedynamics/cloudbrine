import http.client

import check_links
from check_links import check, main, targets


def _write(html_dir, name, body):
    path = html_dir / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"<html><body>{body}</body></html>", encoding="utf-8")


def test_targets_skip_own_host_and_anchors(tmp_path):
    _write(
        tmp_path,
        "index.html",
        '<a href="https://cloudbrine.org/about/">own</a>'
        '<a href="https://www.cloudbrine.org/">own www</a>'
        '<a href="/relative/">relative</a>'
        '<a href="#top">anchor</a>'
        '<a href="mailto:info@example.com">mail</a>'
        '<a href="https://example.com/page#section">other</a>'
        '<a href="http://example.org/">plain http</a>'
        '<a href="https://zodb-pgjsonb.cloudbrine.org/how-to/x.html#a">docs</a>',
    )
    _write(tmp_path, "sub/page.html", '<a href="https://example.com/page">dup</a>')
    assert targets(tmp_path) == {
        "https://example.com/page",
        "http://example.org/",
        "https://zodb-pgjsonb.cloudbrine.org/how-to/x.html",
    }


def test_targets_own_host_is_a_parameter(tmp_path):
    _write(tmp_path, "index.html", '<a href="https://example.com/">x</a>')
    assert targets(tmp_path, own_host="example.com") == set()


def test_failures_are_reported():
    answers = {
        "https://a.example/": 200,
        "https://b.example/": 404,
        "https://c.example/": 0,
    }
    failures = check(answers, answers.__getitem__)
    assert sorted(failures) == [("https://b.example/", 404), ("https://c.example/", 0)]


def test_redirect_and_success_codes_are_not_failures():
    assert check(["https://a.example/"], lambda url: 204) == []


def test_429_is_retried_once():
    calls = []

    def http(url):
        calls.append(url)
        return 429 if len(calls) == 1 else 200

    assert check(["https://a.example/"], http) == []
    assert len(calls) == 2

    calls.clear()
    assert check(["https://a.example/"], lambda url: calls.append(url) or 429) == [
        ("https://a.example/", 429)
    ]
    assert len(calls) == 2


def test_main_exit_codes(tmp_path, monkeypatch, capsys):
    _write(tmp_path, "index.html", '<a href="https://good.example/">g</a>')
    monkeypatch.setattr(check_links, "_http", lambda url: 200)
    assert main([str(tmp_path)]) == 0
    assert capsys.readouterr().out == ""

    _write(tmp_path, "two.html", '<a href="https://bad.example/">b</a>')
    monkeypatch.setattr(check_links, "_http", lambda url: 404 if "bad" in url else 200)
    assert main([str(tmp_path)]) == 1
    assert "https://bad.example/ 404" in capsys.readouterr().out


def test_retry_after_is_capped_and_defaults_when_unusable():
    assert check_links._retry_after("3") == 3
    assert check_links._retry_after("3600") == 60
    assert check_links._retry_after(None) == check_links.RETRY_AFTER_DEFAULT
    assert (
        check_links._retry_after("Wed, 21 Oct 2026 07:28:00 GMT")
        == check_links.RETRY_AFTER_DEFAULT
    )


def test_http_reports_a_broken_server_answer_as_no_answer(monkeypatch):
    def broken(request, timeout=None):
        raise http.client.BadStatusLine("garbage")

    monkeypatch.setattr(check_links.urllib.request, "urlopen", broken)
    assert check_links._http("https://a.example/") == check_links.NO_ANSWER


def _no_network(monkeypatch):
    def fail(url):
        raise AssertionError(f"request made: {url}")

    monkeypatch.setattr(check_links, "_http", fail)


def test_missing_html_dir_fails_naming_the_directory(tmp_path, monkeypatch, capsys):
    _no_network(monkeypatch)
    missing = tmp_path / "no-such-build"
    assert main([str(missing)]) == 1
    out = capsys.readouterr().out
    assert str(missing) in out
    assert "not a directory" in out


def test_html_dir_without_html_files_fails_naming_the_directory(tmp_path, monkeypatch, capsys):
    _no_network(monkeypatch)
    _write(tmp_path, "style.css", "body {}")
    assert main([str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert str(tmp_path) in out
    assert "no .html file" in out
