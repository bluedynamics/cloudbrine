import json
import re
from dataclasses import replace
from types import SimpleNamespace

import pytest
from cloudbrine import (
    DataError,
    FamiliesDirective,
    LicensesDirective,
    PackagesDirective,
    StatusDirective,
    all_packages,
    load_status,
    render_family_cards,
    render_licenses,
    render_package_list,
    render_status,
    site_root,
)
from helpers import DATA, FAMILIES, FAMILY, element, text_of


def test_card_lists_packages_with_role_name_and_links():
    html = render_family_cards(FAMILIES)
    assert html.count('data-family="') == 4
    codec = text_of(html, 'data-package="zodb-json-codec"')
    assert "Codec" in codec and "zodb-json-codec" in codec
    assert 'href="https://zodb-json-codec.cloudbrine.org/"' in html
    assert 'href="database/"' in html
    assert 'href="../database/"' in render_family_cards(FAMILIES, root="../")
    assert "Works with" in text_of(html, 'data-family="deployment"')


def test_card_main_package_shows_last_word_of_family_name():
    html = render_family_cards(FAMILIES)
    assert text_of(html, 'data-package="zodb-pgjsonb"').startswith("Database")
    assert "About Cloudbrine Database" in text_of(html, 'data-family="database"')


def test_package_list_links_docs_github_and_pypi():
    html = render_package_list(FAMILY["database"])
    main = text_of(html, 'data-package="zodb-pgjsonb"')
    assert "Cloudbrine Database" in main and "zodb-pgjsonb" in main
    for url in [
        "https://zodb-pgjsonb.cloudbrine.org/",
        "https://github.com/bluedynamics/zodb-pgjsonb",
        "https://pypi.org/project/zodb-pgjsonb/",
    ]:
        assert f'href="{url}"' in html, url


def test_package_with_npm_links_npm_and_not_pypi():
    html = render_package_list(FAMILY["deployment"])
    cdk = text_of(html, 'data-package="cdk8s-plone"')
    assert "npm" in cdk.split()
    assert 'href="https://www.npmjs.com/package/@bluedynamics/cdk8s-plone"' in html
    assert "pypi.org/project/cdk8s-plone" not in html
    assert "PyPI" not in cdk


def test_package_without_own_docs_links_sibling_docs_and_readme():
    html = render_package_list(FAMILY["database"])
    s3 = text_of(html, 'data-package="zodb-s3blobs"')
    assert "Cloudbrine Database S3 Blobs" in s3 and "zodb-s3blobs" in s3
    assert "how-to/configure-s3-blobs.html" in html
    assert "https://github.com/bluedynamics/zodb-s3blobs#readme" in html


def test_cloud_vinyl_keeps_its_name():
    html = render_package_list(FAMILY["deployment"])
    vinyl = text_of(html, 'data-package="cloud-vinyl"')
    assert "cloud-vinyl" in vinyl and "Cache" in vinyl
    assert "Cloudbrine Deployment Cache" not in html


def test_works_with_is_marked_external():
    html = render_package_list(FAMILY["deployment"])
    assert "Works with" in html
    assert "https://plone.github.io/plone.observability/" in html
    assert "Cloudbrine" not in text_of(html, 'data-package="plone.observability"')


def test_values_are_escaped():
    family = replace(FAMILY["catalog"], tagline="Fast & <small>")
    html = render_family_cards([family])
    assert "Fast &amp; &lt;small&gt;" in html and "<small>" not in html


def test_status_shows_na_for_missing_values():
    status = {
        "generated": "2026-12-13T12:00:00Z",
        "packages": {
            "bluedynamics/zodb-pgjsonb": {"version": "1.19.2", "issues": 3, "prs": None}
        },
    }
    html = render_status(FAMILIES, status)
    row = text_of(html, 'data-package="zodb-pgjsonb"')
    assert "1.19.2" in row and "3" in row.split() and "n/a" in row
    assert "n/a" in text_of(html, 'data-package="plone.pgcatalog"')
    assert html.count("data-package=") == 12
    assert "2026-12-13" in html
    assert 'href="https://github.com/bluedynamics/zodb-pgjsonb/issues"' in html


def test_status_shows_zero_as_zero():
    status = {
        "packages": {
            "bluedynamics/zodb-pgjsonb": {"version": "1.0", "issues": 0, "prs": 0}
        }
    }
    row = text_of(render_status(FAMILIES, status), 'data-package="zodb-pgjsonb"')
    assert row.split()[-2:] == ["0", "0"]
    assert "n/a" not in row


def test_status_without_file_renders(tmp_path):
    assert load_status(tmp_path / "missing.json") == {}
    assert "n/a" in render_status(FAMILIES, {})


@pytest.mark.parametrize(
    "text, needle",
    [
        ("{", "invalid JSON"),
        ("[]", "object"),
        ('{"generated": 5}', "generated"),
        ('{"packages": []}', "packages"),
        ('{"packages": {"o/r": "1.0"}}', "o/r"),
        ('{"packages": {"o/r": {"version": 1}}}', "o/r.*version"),
        ('{"packages": {"o/r": {"issues": "3"}}}', "o/r.*issues"),
        ('{"packages": {"o/r": {"prs": true}}}', "o/r.*prs"),
    ],
)
def test_malformed_status_is_a_data_error_that_names_the_file(tmp_path, text, needle):
    broken = tmp_path / "status.json"
    broken.write_text(text)
    with pytest.raises(DataError, match=needle) as error:
        load_status(broken)
    assert str(error.value).startswith(f"{broken}: ")


def test_status_with_nulls_and_counts_loads(tmp_path):
    path = tmp_path / "status.json"
    status = {
        "generated": "2026-12-13T12:00:00Z",
        "packages": {"o/r": {"version": None, "issues": 0, "prs": 2}},
    }
    path.write_text(json.dumps(status))
    assert load_status(path) == status


def test_compact_status_has_versions_only():
    html = render_status(FAMILIES, {}, compact=True)
    assert "Issues" not in html and "Version" in html


def test_missing_version_carries_the_na_marker_on_both_boards():
    missing = {"version": None, "issues": 1, "prs": 2}
    present = {"version": "1.0", "issues": 1, "prs": 2}
    status = {
        "packages": {
            "bluedynamics/zodb-pgjsonb": missing,
            "bluedynamics/plone-pgcatalog": present,
        }
    }
    for compact in (False, True):
        html = render_status(FAMILIES, status, compact=compact)
        row = element(html, 'data-package="zodb-pgjsonb"')
        assert '<td class="cb-na">n/a</td>' in row, compact
        assert row.count("cb-na") == 1, compact
        assert "cb-na" not in element(html, 'data-package="plone.pgcatalog"'), compact


def _table_classes(html: str) -> set[str]:
    return set(re.search(r'<table class="([^"]*)"', html).group(1).split())


def test_full_and_compact_board_carry_their_own_class():
    full = render_status(FAMILIES, {})
    compact = render_status(FAMILIES, {}, compact=True)
    assert _table_classes(full) == {"cb-status", "cb-status-full"}
    assert _table_classes(compact) == {"cb-status", "cb-status-compact"}


def test_package_list_carries_its_own_class_and_the_card_list_does_not():
    for family in FAMILIES:
        html = render_package_list(family)
        assert element(html, 'class="cb-package-list"') == html, family.id
    assert "cb-package-list" not in render_family_cards(FAMILIES)


def test_site_root_for_dirhtml_documents():
    assert site_root("index") == ""
    assert site_root("database") == "../"
    assert site_root("a/b") == "../../"
    assert site_root("a/index") == "../"


def test_card_works_with_is_one_line_of_linked_names():
    html = render_family_cards(FAMILIES)
    line = element(html, 'class="cb-works-with"')
    assert line.startswith('<p class="cb-works-with">Works with: ')
    assert (
        '<a href="https://plone.github.io/plone.observability/" '
        'data-package="plone.observability">'
        '<code class="cb-package-name">plone.observability</code></a>, '
    ) in line
    assert 'data-package="cookiecutter-zope-instance"' in line
    assert "<ul" not in line and "Docs" not in line


def test_card_works_with_falls_back_to_github():
    deployment = FAMILY["deployment"]
    bare = replace(deployment.works_with[0], docs=None)
    html = render_family_cards([replace(deployment, works_with=(bare,))])
    assert 'href="https://github.com/plone/plone.observability"' in html


def test_package_names_are_code_and_product_names_are_spans():
    html = render_package_list(FAMILY["database"])
    row = element(html, 'data-package="zodb-pgjsonb"')
    assert '<code class="cb-package-name">zodb-pgjsonb</code>' in row
    assert '<span class="cb-product-name">Cloudbrine Database</span>' in row
    vinyl = element(
        render_package_list(FAMILY["deployment"]), 'data-package="cloud-vinyl"'
    )
    assert "cb-product-name" not in vinyl
    assert '<code class="cb-package-name">cloud-vinyl</code>' in vinyl
    observability = element(
        render_package_list(FAMILY["deployment"]), 'data-package="plone.observability"'
    )
    assert "cb-product-name" not in observability
    status_row = element(render_status(FAMILIES, {}), 'data-package="zodb-pgjsonb"')
    assert '<span class="cb-product-name">Cloudbrine Database</span>' in status_row
    assert '<code class="cb-package-name">zodb-pgjsonb</code>' in status_row


def test_status_group_header_scope_is_rowgroup():
    html = render_status(FAMILIES, {})
    assert 'scope="rowgroup"' in html and "colgroup" not in html


def test_status_works_with_rows_have_their_own_tbody():
    html = render_status(FAMILIES, {})
    assert html.count("cb-status-works-with") == 1
    body = element(html, 'data-status-works-with="deployment"')
    assert body.startswith('<tbody class="cb-status-works-with"')
    assert text_of(html, 'data-status-works-with="deployment"').startswith("Works with")
    assert body.count("data-package=") == 2
    assert 'data-package="plone.observability"' not in element(
        html, 'data-status-family="deployment"'
    )
    assert html.count("data-package=") == 12
    assert html.index('data-status-works-with="deployment"') > html.index(
        'data-status-family="deployment"'
    )


def test_package_list_escapes_summaries():
    package = replace(FAMILY["catalog"].packages[0], summary="A & <b>")
    html = render_package_list(replace(FAMILY["catalog"], packages=(package,)))
    assert "A &amp; &lt;b&gt;" in html and "<b>" not in html


def test_status_escapes_family_name_and_version():
    family = replace(FAMILY["catalog"], name="Klein & <Co>")
    status = {"packages": {"bluedynamics/plone-pgcatalog": {"version": "1<&"}}}
    html = render_status([family], status)
    assert "Klein &amp; &lt;Co&gt;" in html and "<Co>" not in html
    assert "1&lt;&amp;" in html and "1<&" not in html


def test_attribute_values_are_escaped():
    package = replace(FAMILY["catalog"].packages[0], name='a"&b', repo='o/r"&x')
    family = replace(FAMILY["catalog"], packages=(package,))
    for html in (
        render_family_cards([family]),
        render_package_list(family),
        render_status([family], {}),
    ):
        assert 'data-package="a&quot;&amp;b"' in html
        assert 'a"&b' not in html
    assert "https://github.com/o/r&quot;&amp;x" in render_package_list(family)


def test_licenses_have_one_row_per_package_with_name_link_and_license():
    html = render_licenses(FAMILIES)
    assert element(html, 'class="cb-licenses"') == html
    assert len(all_packages(FAMILIES)) == 12
    assert html.count("data-package=") == 12
    for package in all_packages(FAMILIES):
        row = element(html, f'data-package="{package.name}"')
        assert (
            f'<a href="https://github.com/{package.repo}">'
            f'<code class="cb-package-name">{package.name}</code></a>'
        ) in row, package.name
        assert f"<td>{package.license}</td>" in row, package.name
    assert "Cloudbrine" not in html


def test_licenses_escape_the_license_text():
    package = replace(FAMILY["catalog"].packages[0], license="GPL & <later>")
    html = render_licenses([replace(FAMILY["catalog"], packages=(package,))])
    assert "<td>GPL &amp; &lt;later&gt;</td>" in html and "<later>" not in html


def _directive(cls):
    noted = []
    env = SimpleNamespace(
        srcdir=DATA.parent.parent,
        note_dependency=noted.append,
        docname="index",
    )
    directive = type("Fake", (cls,), {"env": env})
    instance = object.__new__(directive)
    instance.arguments = ["database"]
    instance.options = {}
    return instance, noted


def test_only_the_status_directive_depends_on_status_json():
    for cls, expected in [
        (FamiliesDirective, ["packages.yaml"]),
        (PackagesDirective, ["packages.yaml"]),
        (StatusDirective, ["packages.yaml", "status.json"]),
        (LicensesDirective, ["packages.yaml"]),
    ]:
        directive, noted = _directive(cls)
        directive.run()
        assert [n.rsplit("/", 1)[1] for n in noted] == expected, cls
