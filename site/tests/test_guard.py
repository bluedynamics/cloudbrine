import pytest
from helpers import external_resource_hosts, section


@pytest.mark.parametrize(
    "html, host",
    [
        ("<style>@font-face{src:url(//g.example/x.woff2)}</style>", "g.example"),
        ('<style>@font-face{src:url("//g2.example/x.woff2")}</style>', "g2.example"),
        ('<div style="background:url(//i.example/x.png)"></div>', "i.example"),
        ("<style>a{background:url(HTTPS://K.example/x.png)}</style>", "k.example"),
        ('<style>@import "//imp.example/a.css";</style>', "imp.example"),
        ("<style>@import url(//imp2.example/a.css);</style>", "imp2.example"),
        ('<style>@import "https://imp3.example/a.css";</style>', "imp3.example"),
        ('<script src="https://s.example/a.js"></script>', "s.example"),
        ('<img src="//i.example/a.png">', "i.example"),
        ('<img srcset="a.png 1x, https://set.example/b.png 2x">', "set.example"),
        ('<video poster="https://p.example/a.png"></video>', "p.example"),
        ('<object data="https://o.example/a.swf"></object>', "o.example"),
        ('<embed src="https://e.example/a.swf">', "e.example"),
        ('<video><track src="https://t.example/a.vtt"></video>', "t.example"),
        ('<input type="image" src="https://in.example/a.png">', "in.example"),
        ('<svg><image href="https://svg.example/a.png"/></svg>', "svg.example"),
        ('<svg><image xlink:href="https://xl.example/a.png"/></svg>', "xl.example"),
        ('<link rel="preload" imagesrcset="https://is.example/a.png 1x" as="image">', "is.example"),
        ('<link rel="Stylesheet" href="https://css.example/a.css">', "css.example"),
        ('<link rel="prefetch" href="https://pf.example/a">', "pf.example"),
        ("<script>var u = 'https://js.example/a.js';</script>", "js.example"),
        (r"<script>var u = 'https:\/\/x.example\/a.js';</script>", "x.example"),
    ],
)
def test_foreign_resource_is_reported(html, host):
    assert external_resource_hosts(html) == {host}


@pytest.mark.parametrize(
    "html",
    [
        '<img src="_static/a.png"><link rel="stylesheet" href="../_static/a.css">',
        '<img src="https://cloudbrine.org/a.png">',
        '<a href="https://other.example/page">other</a>',
        "<script>// see //comment.example/x\nvar a = 1;</script>",
        '<input type="text" src="https://in.example/a.png">',
        "<style>@font-face{src:url(_static/fonts/a.woff2)}</style>",
    ],
)
def test_harmless_markup_is_not_reported(html):
    assert external_resource_hosts(html) == set()


def test_section_skips_a_data_attribute_with_the_same_value(tmp_path):
    page = tmp_path / "page.html"
    page.write_text(
        '<div data-id="ideas"><p>wrong</p></div><section id="ideas"><p>right</p></section>'
    )
    assert section(page, "ideas") == '<section id="ideas"><p>right</p></section>'


def test_section_raises_for_a_missing_id(tmp_path):
    page = tmp_path / "page.html"
    page.write_text('<section id="other"></section>')
    with pytest.raises(AssertionError):
        section(page, "ideas")
