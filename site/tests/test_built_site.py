import re
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest
from cloudbrine import all_packages, display_name
from helpers import (
    ALL_PACKAGE_NAMES,
    FAMILIES,
    OWN_HOST,
    REPO,
    URL_IN_CSS,
    VOID_TAGS,
    canonical,
    element,
    external_resource_hosts,
    link_targets,
    pages,
    publisher_name_hits,
    section,
    text_of,
    unicode_ranges,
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


# The theme's flag font. Browsers fetch it only for a character in its unicode-range.
FLAG_FONT_URL = (
    "https://cdn.jsdelivr.net/npm/country-flag-emoji-polyfill@0.1/dist/"
    "TwemojiCountryFlags.woff2"
)


def test_the_only_foreign_url_in_css_is_the_flag_font(built_site):
    urls = set()
    for css in built_site.rglob("*.css"):
        text = css.read_text()
        assert "@import" not in text, css
        urls |= set(URL_IN_CSS.findall(text))
    assert urls == {FLAG_FONT_URL}


def _flag_font_ranges(built_site) -> list[tuple[int, int]]:
    """The unicode-range of the @font-face rule that loads the flag font."""
    for css in built_site.rglob("*.css"):
        for rule in re.findall(r"@font-face\s*\{([^}]*)\}", css.read_text()):
            if FLAG_FONT_URL in rule:
                match = re.search(r"unicode-range\s*:\s*([^;}]+)", rule)
                assert match, rule  # without a range every page would load the font
                return unicode_ranges(match.group(1))
    raise AssertionError("no @font-face rule loads the flag font")


def test_no_page_holds_a_character_that_loads_the_flag_font(built_site):
    ranges = _flag_font_ranges(built_site)
    assert (0x1F3F4, 0x1F3F4) in ranges  # the black flag, outside the regional letters
    characters = re.compile(
        "[" + "".join(f"{re.escape(chr(lo))}-{re.escape(chr(hi))}" for lo, hi in ranges) + "]"
    )
    for page in pages(built_site):
        assert characters.findall(unescape(page.read_text())) == [], page


# Foreign hosts in the built scripts, and the markup that makes a browser contact each.
# A host missing here fails the test: read the new script before you add it.
SCRIPT_HOSTS = {
    # shibuya.js fetches stars and forks for a `js-repo-stats` element: the sidebar
    # repo-stats.html, filled from the theme options github_url or gitlab_url.
    "api.github.com": "js-repo-stats",
    "gitlab.com": "js-repo-stats",
    # shibuya.js loads the icons of every <iconify-icon> element: nav_links and social
    # links with an icon, the repo stats, the language switch, the "Copy page" menu.
    "api.iconify.design": "<iconify-icon",
    "api.simplesvg.com": "<iconify-icon",
    "api.unisvg.com": "<iconify-icon",
    # shibuya.js imports turndown from esm.sh when the "Copy page" button (`js-copy`)
    # is clicked; copy-page-button.html renders it with the theme option show_ai_links
    # and a link to the page source.
    "esm.sh": "js-copy",
    # shibuya.js adds the Carbon ads script for a `js-carbon` element. The sidebar
    # carbon-ads.html (theme options carbon_ads_code and carbon_ads_placement) writes
    # the script tag itself, which test_no_page_loads_third_party_resources sees.
    "cdn.carbonads.com": "js-carbon",
    # Never requested: license comments (shibuya.js, clipboard.min.js), source
    # comments (searchtools.js, english-stemmer.js) and SVG namespace URIs.
    "github.com": None,
    "clipboardjs.com": None,
    "developer.mozilla.org": None,
    "snowballstem.org": None,
    "www.w3.org": None,
}
HOST_IN_SCRIPT = re.compile(
    r"""(?:https?:|(?<=["'`]))//([a-z0-9-]+(?:\.[a-z0-9-]+)+)""", re.IGNORECASE
)


def test_scripts_know_only_the_listed_foreign_hosts(built_site):
    hosts = set()
    for script in built_site.rglob("*.js"):
        if script.name == "searchindex.js":
            continue  # the search data of the pages, no code
        hosts |= {h.lower() for h in HOST_IN_SCRIPT.findall(script.read_text())}
    assert "api.github.com" in hosts  # the pattern still finds the theme's hosts
    assert hosts - set(SCRIPT_HOSTS) == set()


def test_inter_is_served_from_the_site(built_site):
    assert (built_site / "_static/fonts/inter-latin-wght-normal.woff2").stat().st_size == 48368
    assert "SIL Open Font License" in (built_site / "_static/fonts/OFL.txt").read_text()
    assert 'url("_static/fonts/inter-latin-wght-normal.woff2")' in (
        built_site / "index.html"
    ).read_text()
    assert 'url("../_static/fonts/inter-latin-wght-normal.woff2")' in (
        built_site / "about" / "index.html"
    ).read_text()


def test_no_markup_that_makes_the_theme_script_call_out(built_site):
    triggers = {trigger for trigger in SCRIPT_HOSTS.values() if trigger}
    assert triggers == {"js-repo-stats", "<iconify-icon", "js-copy", "js-carbon"}
    for page in pages(built_site):
        html = page.read_text()
        assert [t for t in sorted(triggers) if t in html] == [], page


def test_footer_on_every_page(built_site):
    for page in pages(built_site):
        html = page.read_text()
        assert "Klein &amp; Partner KG" in html, page
        assert 'class="cb-ai-note"' in html, page
        assert "#legal-notice" in html and "#privacy" in html and "#ai" in html, page
        assert 'href="##' not in html, page


def test_the_old_publisher_name_stands_only_in_repository_addresses(built_site):
    for page in pages(built_site):
        assert publisher_name_hits(visible_text(page.read_text())) == [], page


def _resolve(built_site: Path, page: Path, url: str) -> tuple[Path, str] | None:
    """Built file and fragment an internal link points to; None for other sites."""
    parts = urlsplit(url)
    if parts.scheme and parts.scheme not in ("http", "https"):
        return None  # mailto: and the like
    path = unquote(parts.path)
    if parts.scheme or parts.netloc:
        if parts.hostname != OWN_HOST:
            return None
        target = built_site / path.lstrip("/")
    elif path.startswith("/"):
        target = built_site / path.lstrip("/")
    elif path:
        target = page.parent / path
    else:
        target = page
    if path.endswith("/") or target.is_dir():
        target = target / "index.html"
    return target.resolve(), unquote(parts.fragment)


def test_every_internal_link_resolves_with_its_anchor(built_site):
    root = built_site.resolve()
    ids = {page.resolve(): link_targets(page.read_text())[1] for page in pages(built_site)}
    broken = []
    checked = 0
    for page in pages(built_site):
        for url in link_targets(page.read_text())[0]:
            resolved = _resolve(built_site, page, url)
            if resolved is None:
                continue
            target, fragment = resolved
            checked += 1
            if not target.is_relative_to(root) or not target.is_file():
                broken.append((str(page.relative_to(built_site)), url))
            elif fragment and fragment not in ids.get(target, set()):
                broken.append((str(page.relative_to(built_site)), url))
    assert checked > 100
    assert broken == []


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


# The pages whose every sentence must stand in the register. About holds the legal
# texts and is left out.
REGISTERED_PAGES = tuple(p for p in CONTENT_PAGES if p != "about/index.html")

# Sentences and list items that state nothing about the packages or the setups.
NOT_STATEMENTS = {
    "index.html": {
        "Get started See how it fits together",  # the two hero buttons
        "Database Catalog",  # the tags under the first idea
        "Imagescaling Database S3 Blobs",  # the tags under the second idea
        "The labels link to the family pages.",
        "Get started has the remaining steps.",
        "See the status page for the full board.",
    },
}

# Rendered by the cloudbrine directives from packages.yaml and status.json; the
# register lists the summaries and taglines on their own rows.
DIRECTIVE_OUTPUT = frozenset(
    {"cb-families", "cb-package-list", "cb-status", "cb-status-updated", "cb-licenses"}
)
BLOCKS = frozenset({"p", "li", "figcaption", "dt", "dd", "blockquote", "caption"})
SKIPPED_TAGS = frozenset({"pre", "table", "script", "style", "h1", "h2", "h3", "h4", "h5", "h6"})
SKIPPED_CLASSES = DIRECTIVE_OUTPUT | {"highlight", "headerlink"}


class _ProseCollector(HTMLParser):
    """Text of each paragraph and list item in the article of a built page.

    Headings, code, tables and directive output are skipped. Text outside any
    paragraph or list item, as raw HTML can put it, counts as a block of its own.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, bool]] = []  # (tag, skipped)
        self.blocks: list[list[str]] = []
        self.texts: list[str] = []

    def handle_starttag(self, tag, attrs):
        classes = set((dict(attrs).get("class") or "").split())
        if not self.stack:
            if tag == "article" and "yue" in classes:
                self.stack.append((tag, False))
            return
        if tag in VOID_TAGS:
            return
        skipped = self.stack[-1][1] or tag in SKIPPED_TAGS or bool(classes & SKIPPED_CLASSES)
        self.stack.append((tag, skipped))
        if tag in BLOCKS and not skipped:
            self.blocks.append([])

    def handle_endtag(self, tag):
        if not self.stack or tag in VOID_TAGS:
            return
        while self.stack:
            open_tag, skipped = self.stack.pop()
            if open_tag in BLOCKS and not skipped:
                self._emit(self.blocks.pop())
            if open_tag == tag:
                break

    def handle_data(self, data):
        if not self.stack or self.stack[-1][1]:
            return
        if self.blocks:
            self.blocks[-1].append(data)
        else:
            self._emit([data])

    def _emit(self, parts: list[str]) -> None:
        text = " ".join(" ".join(parts).split())
        if text:
            self.texts.append(text)


def _sentences(page: Path) -> list[str]:
    collector = _ProseCollector()
    collector.feed(page.read_text())
    collector.close()
    sentences = []
    for text in collector.texts:
        sentences.extend(re.split(r"(?<=[.!?])\s+", _plain(text)))
    return sentences


def _registered(page: str, *, description: bool) -> list[str]:
    """Squeezed statements of the register rows for one built page."""
    return [
        _squeezed(_statement(statement))
        for statement, row_page, _ in _claims_rows()
        if _built_page(row_page) == page and ("(page description)" in row_page) == description
    ]


@pytest.mark.parametrize("page", REGISTERED_PAGES)
def test_every_sentence_on_the_page_stands_in_the_register(built_site, page):
    statements = _registered(page, description=False)
    exempt = {_squeezed(s) for s in NOT_STATEMENTS.get(page, ())}
    sentences = _sentences(built_site / page)
    assert sentences
    assert exempt <= {_squeezed(s) for s in sentences}  # no stale exemption
    unregistered = [
        sentence
        for sentence in sentences
        if _squeezed(sentence) not in exempt
        and not any(_squeezed(sentence) in statement for statement in statements)
    ]
    assert unregistered == []


@pytest.mark.parametrize("page", REGISTERED_PAGES)
def test_the_page_description_stands_in_the_register(built_site, page):
    description = _squeezed(_description((built_site / page).read_text()))
    assert description in _registered(page, description=True)


def test_landing_and_get_started_show_the_same_clone_command(built_site):
    def clone_lines(page):
        text = visible_text((built_site / page).read_text())
        return re.findall(r"git clone \S+", text)

    assert clone_lines("index.html") == clone_lines("get-started/index.html")
    assert clone_lines("index.html") == [
        "git clone https://github.com/bluedynamics/cloudbrine.git"
    ]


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
    assert re.search(r"<code[^>]*>(<span[^>]*>)?http://localhost:8080/<", html)
    assert "localhost:8080/Plone" not in html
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
