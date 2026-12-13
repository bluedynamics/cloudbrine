import re

from helpers import canonical, external_resource_hosts, pages, visible_text

CONTENT_PAGES = (
    "index.html",
    *(
        f"{name}/index.html"
        for name in (
            "database",
            "catalog",
            "imagescaling",
            "deployment",
            "get-started",
            "status",
            "about",
        )
    ),
)



def test_no_page_loads_third_party_resources(built_site):
    offenders = {
        p.relative_to(built_site): external_resource_hosts(p.read_text())
        for p in pages(built_site)
    }
    assert {k: v for k, v in offenders.items() if v} == {}


def test_css_references_no_foreign_host_except_the_flag_font(built_site):
    hosts = set()
    for css in built_site.rglob("*.css"):
        hosts |= set(re.findall(r"url\(\s*[\"']?(?:https?:)?//([^/)\"']+)", css.read_text()))
        assert "@import" not in css.read_text(), css
    assert hosts <= {"cdn.jsdelivr.net"}  # only the theme's flag font


def test_inter_is_served_from_the_site(built_site):
    assert (built_site / "_static/fonts/inter-latin-wght-normal.woff2").stat().st_size == 48368
    assert "SIL Open Font License" in (built_site / "_static/fonts/OFL.txt").read_text()
    assert 'url("_static/fonts/inter-latin-wght-normal.woff2")' in (
        built_site / "index.html"
    ).read_text()
    assert 'url("../_static/fonts/inter-latin-wght-normal.woff2")' in (
        built_site / "about" / "index.html"
    ).read_text()


def test_no_flag_emoji_that_would_trigger_the_flag_font(built_site):
    for page in pages(built_site):
        assert not re.search("[\U0001f1e6-\U0001f1ff]", page.read_text()), page


def test_no_markup_that_makes_the_theme_script_call_out(built_site):
    for page in pages(built_site):
        html = page.read_text()
        assert "js-repo-stats" not in html, page  # api.github.com
        assert "<iconify-icon" not in html, page  # api.iconify.design


def test_footer_on_every_page(built_site):
    for page in pages(built_site):
        html = page.read_text()
        assert "Klein &amp; Partner KG" in html, page
        assert 'class="cb-ai-note"' in html, page
        assert "#legal-notice" in html and "#privacy" in html and "#ai" in html, page
        assert 'href="##' not in html, page


def test_bluedynamics_is_not_in_visible_text(built_site):
    for page in pages(built_site):
        assert "BlueDynamics" not in visible_text(page.read_text()), page


def test_canonical_points_to_the_domain(built_site):
    assert canonical(built_site / "index.html") == "https://cloudbrine.org/"
    assert canonical(built_site / "about" / "index.html") == "https://cloudbrine.org/about/"


def test_all_content_pages_are_built(built_site):
    built = {str(p.relative_to(built_site)) for p in pages(built_site)}
    assert set(CONTENT_PAGES) <= built


def test_footer_links_resolve_relative_to_each_page(built_site):
    expected = {"index.html": "about/", "about/index.html": "", "database/index.html": "../about/"}
    for name, prefix in expected.items():
        html = (built_site / name).read_text()
        for anchor in ("legal-notice", "privacy", "ai"):
            assert f'href="{prefix}#{anchor}"' in html, (name, anchor)
    for page in pages(built_site):
        assert (
            "Plone and the Plone logo are registered trademarks of the Plone Foundation."
            in page.read_text()
        ), page


def test_every_page_links_the_apple_touch_icon(built_site):
    icon = built_site / "_static/apple-touch-icon.png"
    assert icon.is_file()
    for page in pages(built_site):
        match = re.search(r'<link rel="apple-touch-icon" href="([^"]*)"', page.read_text())
        assert match, page
        assert (page.parent / match.group(1)).resolve() == icon.resolve(), page


def test_navigation_links_resolve_relative_to_each_page(built_site):
    assert 'href="../database/"' in (built_site / "about" / "index.html").read_text()
    assert 'href="database/"' in (built_site / "index.html").read_text()
