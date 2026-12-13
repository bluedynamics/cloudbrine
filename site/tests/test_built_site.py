import re
from html import unescape

import pytest
from cloudbrine import all_packages, display_name
from helpers import (
    ALL_PACKAGE_NAMES,
    FAMILIES,
    REPO,
    canonical,
    element,
    external_resource_hosts,
    pages,
    section,
    text_of,
    visible_text,
)

CLAIMS = REPO / "site/CLAIMS.md"
FAMILY_LINKS = ["database/", "catalog/", "imagescaling/", "deployment/"]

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


def test_no_page_links_to_a_generated_index(built_site):
    assert not (built_site / "genindex").exists()
    for page in pages(built_site):
        html = page.read_text()
        assert "genindex" not in html, page
        assert 'rel="index"' not in html, page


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


def test_landing_sections_in_the_approved_order(built_site):
    html = (built_site / "index.html").read_text()
    ids = ["hero", "ideas", "families", "fits-together", "try-it", "small-things", "status"]
    positions = [html.index(f'id="{i}"') for i in ids]
    assert positions == sorted(positions)


def test_landing_names_every_package(built_site):
    html = (built_site / "index.html").read_text()
    for name in ALL_PACKAGE_NAMES:
        assert name in visible_text(html), name
    assert html.count('data-family="') == 4


def test_landing_has_three_ideas_linked_to_families(built_site):
    ideas = section(built_site / "index.html", "ideas")
    assert len(re.findall(r'class="[^"]*\bcb-idea\b', ideas)) == 3
    for target in FAMILY_LINKS:
        assert f'href="{target}"' in ideas, target


def test_stack_picture_links_all_four_families(built_site):
    stack = section(built_site / "index.html", "fits-together")
    for target in FAMILY_LINKS:
        assert f'href="{target}"' in stack, target


def test_try_it_does_not_overpromise(built_site):
    try_it = section(built_site / "index.html", "try-it")
    text = visible_text(try_it).lower()
    assert "whole stack" not in text and "full stack" not in text
    assert 'href="get-started/"' in try_it


def test_landing_status_is_the_compact_board(built_site):
    status = section(built_site / "index.html", "status")
    assert "Version" in status and "Issues" not in status
    assert 'href="status/"' in status


def test_hero_image_is_served_from_the_site_with_alt_text(built_site):
    img = element((built_site / "index.html").read_text(), 'src="_static/hero.webp"')
    alt = re.search(r'\balt="([^"]*)"', img)
    assert alt and alt.group(1).strip(), img
    assert (built_site / "_static/hero.webp").is_file()


def _plain(text: str) -> str:
    """Text with straight quotes and single spaces, for word-for-word comparison."""
    return " ".join(text.translate(str.maketrans("‘’“”", "''\"\"")).split())


def _claims_rows() -> list[list[str]]:
    """Cells of the table rows of the claims register, without header and separator."""
    rows = [line for line in CLAIMS.read_text().splitlines() if line.startswith("|")]
    return [row.strip().strip("|").split("|") for row in rows[2:]]


def _statement(cell: str) -> str:
    """Statement cell as it reads on the page: link texts and code without markup."""
    return _plain(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell).replace("`", ""))


def test_every_small_thing_is_in_the_claims_register(built_site):
    small_things = section(built_site / "index.html", "small-things")
    items = re.findall(r"<li\b[^>]*>(.*?)</li>", small_things, re.DOTALL)
    assert items
    statements = {_statement(cells[0]) for cells in _claims_rows()}
    for item in items:
        text = _plain(unescape(re.sub(r"<[^>]+>", "", item)))
        assert text in statements, text


def test_every_claim_has_evidence():
    rows = _claims_rows()
    assert rows
    for cells in rows:
        assert len(cells) == 3, cells
        assert cells[2].strip(), cells


def _built_page(cell: str) -> str:
    """Built file of the page a register row names, such as `index.md` (hero)."""
    match = re.match(r"\s*`([a-z-]+)\.md`", cell)
    assert match, cell
    name = match.group(1)
    return "index.html" if name == "index" else f"{name}/index.html"


def _description(html: str) -> str:
    match = re.search(r'<meta name="description" content="([^"]*)"', html)
    assert match, "no page description"
    return unescape(match.group(1))


def _squeezed(text: str) -> str:
    """Text without any whitespace.

    visible_text() puts a space between text nodes, so inline code in a sentence
    reads "( zodb-pgjsonb )"; comparing without whitespace absorbs that.
    """
    return re.sub(r"\s+", "", _plain(text))


def test_every_claim_stands_on_the_page_it_names(built_site):
    rows = _claims_rows()
    assert rows
    missing = []
    for statement, page, _evidence in rows:
        html = (built_site / _built_page(page)).read_text()
        is_description = "(page description)" in page
        text = _description(html) if is_description else visible_text(html)
        if _squeezed(_statement(statement)) not in _squeezed(text):
            missing.append((statement.strip(), page.strip()))
    assert missing == []


@pytest.mark.parametrize("family", FAMILIES, ids=lambda f: f.id)
def test_family_page(built_site, family):
    html = (built_site / family.id / "index.html").read_text()
    assert f"<h1>{family.name}" in html
    for package in family.packages:
        item = text_of(html, f'data-package="{package.name}"')
        assert display_name(family, package) in item and package.name in item
    assert section(built_site / family.id / "index.html", "how-the-parts-work-together")


def test_deployment_page_lists_the_plone_packages_as_external(built_site):
    html = (built_site / "deployment" / "index.html").read_text()
    assert "Works with" in html and "plone.github.io/plone.observability" in html


def test_status_page_lists_all_twelve(built_site):
    html = (built_site / "status" / "index.html").read_text()
    assert html.count('data-package="') == 12
    assert "Issues" in html and "PRs" in html


def test_get_started_uses_the_commands_of_the_setup(built_site):
    readme = (REPO / "setups/production-like/README.md").read_text()
    quick_start = re.search(r"## Quick start\s+```bash\n(.*?)```", readme, re.S).group(1)
    commands = [line.split("#")[0].strip() for line in quick_start.splitlines() if line.strip()]
    assert len(commands) >= 4
    text = visible_text((built_site / "get-started" / "index.html").read_text())
    for command in commands:
        assert command in text, command


def test_get_started_says_what_is_not_included(built_site):
    missing = visible_text(section(built_site / "get-started" / "index.html", "not-included"))
    for word in ["Kubernetes", "cloud-vinyl", "S3", "cdk8s-plone"]:
        assert word in missing, word
    text = visible_text((built_site / "get-started" / "index.html").read_text()).lower()
    assert "whole stack" not in text and "full stack" not in text


def test_about_has_publisher_and_legal_sections(built_site):
    page = built_site / "about" / "index.html"
    for anchor in ["legal-notice", "privacy", "licenses", "ai", "trademarks"]:
        assert section(page, anchor), anchor
    text = visible_text(page.read_text())
    for needle in ["Klein & Partner KG", "Kirchgasse 6", "6176 Völs", "FN 252787x", "ATU61269629", "office@kleinundpartner.at"]:
        assert needle in text, needle
    assert "[TODO" not in text and "[verify]" not in text
    assert "Google Fonts" not in text and "jsDelivr" not in text


def test_about_lists_a_license_for_every_package(built_site):
    licenses = visible_text(section(built_site / "about" / "index.html", "licenses"))
    for package in all_packages(FAMILIES):
        assert package.name in licenses and package.license in licenses, package.name
    assert "CC BY-SA 4.0" in licenses and "MIT" in licenses
    assert "Inter" in licenses and "Open Font License" in licenses


def test_get_started_shows_local_addresses_as_code_and_links_the_deployment_family(
    built_site,
):
    page = built_site / "get-started" / "index.html"
    html = page.read_text()
    assert re.search(r"<code[^>]*>(<span[^>]*>)?http://localhost:8080/Plone<", html)
    assert 'href="http://localhost' not in html
    assert 'href="../deployment/"' in section(page, "not-included")


def test_get_started_lists_each_part_it_leaves_out_as_an_item(built_site):
    missing = section(built_site / "get-started" / "index.html", "not-included")
    items = [visible_text(li) for li in re.findall(r"<li\b.*?</li>", missing, re.S)]
    for pattern in [
        r"^No Kubernetes\.",
        r"^No cloud-vinyl\..*\bnginx\b",
        r"^No S3\.",
        r"^No .*\bcdk8s-plone\b",
        r"\bas a process on your host\b",
    ]:
        assert sum(bool(re.search(pattern, item)) for item in items) == 1, (pattern, items)


def test_get_started_table_sits_in_its_labelled_section(built_site):
    assert "<table" in section(built_site / "get-started" / "index.html", "what-runs-where")


def test_about_keeps_out_the_draft_notes_and_the_documentation_sites(built_site):
    text = visible_text((built_site / "about" / "index.html").read_text())
    assert "Documentation sites" not in text
    assert "Nur nötig" not in text and "Entwurf" not in text


def test_footer_links_land_on_sections_with_text(built_site):
    page = built_site / "database" / "index.html"
    about = (built_site / "about" / "index.html").resolve()
    for anchor in ("legal-notice", "privacy", "ai"):
        match = re.search(rf'href="([^"#]*)#{anchor}"', page.read_text())
        assert match, anchor
        assert (page.parent / match.group(1) / "index.html").resolve() == about, anchor
        assert len(visible_text(section(about, anchor))) > 100, anchor


def test_font_license_is_served_and_linked_from_the_licenses(built_site):
    about = built_site / "about" / "index.html"
    ofl = built_site / "_static/fonts/OFL.txt"
    assert ofl.is_file()
    hrefs = re.findall(r'href="([^"]*OFL\.txt)"', section(about, "licenses"))
    assert [(about.parent / href).resolve() for href in hrefs] == [ofl.resolve()]
