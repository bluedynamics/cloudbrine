import subprocess
import sys

import check_docs
import pytest
from check_docs import check, main
from thirdparty import FLAG_FONT_URL

HOST = "zodb-json-codec.cloudbrine.org"
REPO = "zodb-json-codec"

FOOT = """<div class="sy-foot-copyright">
  <p>© 2026 Klein &amp; Partner KG ·
    <a href="https://cloudbrine.org/about/#legal-notice">Legal notice</a> ·
    <a href="https://cloudbrine.org/about/#privacy">Privacy</a></p>
  <p class="cb-ai-note">Most of the code of the packages, this site and its images were created with AI assistance and are reviewed and maintained by people.
    <a href="https://cloudbrine.org/about/#ai">Details</a></p>
</div>"""

PAGE = """<!DOCTYPE html>
<html><head>
<link rel="canonical" href="https://{host}/{path}">
<link rel="stylesheet" href="_static/theme.css">
{head}
</head><body>
<header><a href="https://cloudbrine.org/">Cloudbrine</a></header>
<main><p>Hello</p>{body}</main>
<footer>{foot}</footer>
</body></html>
"""

CSS = f"""@font-face {{
  font-family: "Flags";
  src: url({FLAG_FONT_URL}) format("woff2");
  unicode-range: U+1F1E6-1F1FF, U+1F3F4;
}}
"""


def _page(path="index.html", head="", body="", foot=FOOT, host=HOST):
    return PAGE.format(host=host, path=path, head=head, body=body, foot=foot)


@pytest.fixture
def docs(tmp_path):
    (tmp_path / "how-to").mkdir()
    (tmp_path / "_static").mkdir()
    (tmp_path / "index.html").write_text(_page())
    (tmp_path / "how-to/page.html").write_text(_page("how-to/page.html"))
    (tmp_path / "_static/theme.css").write_text(CSS)
    return tmp_path


def _write(docs, name, text):
    (docs / name).write_text(text)


def test_clean_build_has_no_findings(docs):
    # The fixture's theme.css holds the flag font URL, which is allowed.
    assert check(docs, HOST, REPO) == []


@pytest.mark.parametrize(
    ("head", "host"),
    [
        (
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">',
            "fonts.googleapis.com",
        ),
        (
            '<script type="module">import mermaid from '
            '"https://cdn.jsdelivr.net/npm/mermaid@11.12.1/dist/mermaid.esm.min.mjs";</script>',
            "cdn.jsdelivr.net",
        ),
    ],
)
def test_foreign_resource_is_reported(docs, head, host):
    _write(docs, "index.html", _page(head=head))
    findings = check(docs, HOST, REPO)
    assert len(findings) == 1
    assert findings[0].startswith("index.html: ")
    assert host in findings[0]


def test_foreign_css_url_is_reported(docs):
    _write(
        docs,
        "_static/theme.css",
        CSS + "a { background: url(https://example.org/x.woff2); }\n",
    )
    findings = check(docs, HOST, REPO)
    assert len(findings) == 1
    assert findings[0].startswith("_static/theme.css: ")
    assert "example.org" in findings[0]


def test_flag_character_on_a_page_is_reported(docs):
    _write(
        docs,
        "how-to/page.html",
        _page("how-to/page.html", body="<p>\U0001f1e6\U0001f1f9</p>"),
    )
    findings = check(docs, HOST, REPO)
    assert len(findings) == 1
    assert findings[0].startswith("how-to/page.html: ")


@pytest.mark.parametrize(
    "markup",
    [
        '<div class="js-repo-stats"></div>',
        '<iconify-icon icon="x"></iconify-icon>',
        '<div class="copy-page-wrapper"></div>',
    ],
)
def test_trigger_markup_is_reported(docs, markup):
    _write(docs, "index.html", _page(body=markup))
    findings = check(docs, HOST, REPO)
    assert len(findings) == 1
    assert findings[0].startswith("index.html: ")


@pytest.mark.parametrize(
    ("name", "text"),
    [
        (
            "index.html",
            '<a href="https://bluedynamics.github.io/zodb-json-codec/x.html">x</a>',
        ),
        ("index.html", '<link rel="alternate" href="/zodb-json-codec/llms.txt">'),
        ("_static/site.webmanifest", '{"start_url": "/zodb-json-codec/"}'),
    ],
)
def test_old_address_is_reported(docs, name, text):
    if name.endswith(".html"):
        text = _page(head=text)
    _write(docs, name, text)
    findings = check(docs, HOST, REPO)
    assert len(findings) == 1
    assert findings[0].startswith(f"{name}: ")


def test_other_github_io_docs_are_allowed(docs):
    _write(
        docs,
        "index.html",
        _page(body='<a href="https://bluedynamics.github.io/zodb-pgjsonb/">x</a>'),
    )
    assert check(docs, HOST, REPO) == []


@pytest.mark.parametrize(
    "canonical",
    [
        "",
        '<link rel="canonical" href="https://bluedynamics.github.io/zodb-json-codec/">',
    ],
)
def test_canonical_is_checked(docs, canonical):
    page = _page()
    page = page.replace(f'<link rel="canonical" href="https://{HOST}/index.html">', canonical)
    _write(docs, "index.html", page)
    findings = check(docs, HOST, REPO)
    assert findings
    assert all(f.startswith("index.html: ") for f in findings)
    assert any("canonical" in f for f in findings)


@pytest.mark.parametrize(
    "missing",
    [
        '<a href="https://cloudbrine.org/about/#legal-notice">Legal notice</a>',
        '<a href="https://cloudbrine.org/about/#privacy">Privacy</a>',
        '<a href="https://cloudbrine.org/about/#ai">Details</a>',
        ' class="cb-ai-note"',
    ],
)
def test_footer_is_checked(docs, missing):
    assert missing in FOOT
    _write(docs, "index.html", _page(foot=FOOT.replace(missing, "")))
    findings = check(docs, HOST, REPO)
    assert len(findings) >= 1
    assert all(f.startswith("index.html: ") for f in findings)


@pytest.mark.parametrize(
    "href",
    [
        "https://bluedynamics.github.io/zodb-pgjsonb/ecosystem.html",
        "https://zodb-pgjsonb.cloudbrine.org/ecosystem.html",
        "ecosystem.html",
        "../ecosystem.html",
    ],
)
def test_ecosystem_link_is_reported(docs, href):
    _write(docs, "index.html", _page(body=f'<a href="{href}">Ecosystem</a>'))
    assert check(docs, HOST, REPO) == [
        f"index.html: navigation links to the old ecosystem page {href}"
    ]


def test_missing_site_link_is_reported(docs):
    page = _page().replace('<a href="https://cloudbrine.org/">Cloudbrine</a>', "")
    _write(docs, "index.html", page)
    assert check(docs, HOST, REPO) == [
        "index.html: navigation lacks the link to https://cloudbrine.org/"
    ]


def test_reworded_ai_line_is_reported(docs):
    foot = FOOT.replace("were created with AI assistance", "were made with some AI help")
    _write(docs, "index.html", _page(foot=foot))
    assert check(docs, HOST, REPO) == ["index.html: footer lacks the AI line verbatim"]


def test_wrapped_ai_line_is_accepted(docs):
    foot = FOOT.replace("this site and", "this site\n    and")
    _write(docs, "index.html", _page(foot=foot))
    assert check(docs, HOST, REPO) == []


STUB = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Moved to cloudbrine.org</title>
<link rel="canonical" href="https://cloudbrine.org/status/">
<meta http-equiv="refresh" content="0; url=https://cloudbrine.org/status/">
</head>
<body>
<p>The package overview moved to <a href="https://cloudbrine.org/status/">cloudbrine.org/status/</a>.</p>
</body>
</html>
"""


def test_redirect_page_skips_the_page_chrome_checks(docs):
    _write(docs, "ecosystem.html", STUB)
    assert check(docs, HOST, REPO) == []


def test_generated_redirect_page_is_accepted(docs):
    (docs / "old").mkdir()
    _write(
        docs,
        "old/page.html",
        '<html><head><meta http-equiv="Refresh" content="0; URL=../how-to/page.html"></head></html>',
    )
    assert check(docs, HOST, REPO) == []


def test_redirect_page_still_reports_third_party(docs):
    stub = STUB.replace(
        "</head>",
        '<script src="https://cdn.jsdelivr.net/npm/x.js"></script>\n</head>',
    )
    _write(docs, "ecosystem.html", stub)
    assert check(docs, HOST, REPO) == [
        "ecosystem.html: request to third-party host cdn.jsdelivr.net"
    ]


def test_redirect_page_still_reports_the_old_address(docs):
    stub = STUB.replace(
        'content="0; url=https://cloudbrine.org/status/"',
        'content="0; url=https://bluedynamics.github.io/zodb-json-codec/x.html"',
    )
    _write(docs, "ecosystem.html", stub)
    assert check(docs, HOST, REPO) == [
        "ecosystem.html: old address bluedynamics.github.io/zodb-json-codec"
    ]


def test_refresh_without_url_is_not_a_redirect(docs):
    page = _page(head='<meta http-equiv="refresh" content="30">', foot="")
    _write(docs, "index.html", page)
    assert check(docs, HOST, REPO) == [
        "index.html: footer lacks the legal notice link https://cloudbrine.org/about/#legal-notice",
        "index.html: footer lacks the privacy link https://cloudbrine.org/about/#privacy",
        "index.html: footer lacks the AI note link https://cloudbrine.org/about/#ai",
        "index.html: footer lacks the AI line verbatim",
        'index.html: footer lacks class="cb-ai-note"',
    ]


def test_main_exit_codes(docs, capsys):
    argv = [str(docs), "--host", HOST, "--repo", REPO]
    assert main(argv) == 0
    assert capsys.readouterr().out == ""
    _write(docs, "index.html", _page(body='<div class="js-repo-stats"></div>'))
    assert main(argv) == 1
    assert "index.html: " in capsys.readouterr().out


def test_script_runs_with_the_system_python(docs):
    result = subprocess.run(
        [
            sys.executable,
            check_docs.__file__,
            str(docs),
            "--host",
            HOST,
            "--repo",
            REPO,
        ],
        capture_output=True,
        text=True,
    )
    assert (result.returncode, result.stdout) == (0, "")


def test_missing_html_dir_fails_naming_the_directory(tmp_path, capsys):
    missing = tmp_path / "no-such-build"
    assert main([str(missing), "--host", HOST, "--repo", REPO]) == 1
    out = capsys.readouterr().out
    assert str(missing) in out
    assert "not a directory" in out


def test_html_dir_without_html_files_fails_naming_the_directory(tmp_path, capsys):
    (tmp_path / "_static").mkdir()
    (tmp_path / "_static/theme.css").write_text(CSS)
    assert main([str(tmp_path), "--host", HOST, "--repo", REPO]) == 1
    out = capsys.readouterr().out
    assert str(tmp_path) in out
    assert "no .html file" in out
