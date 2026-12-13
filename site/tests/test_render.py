from dataclasses import replace

from cloudbrine import (
    load_status,
    render_family_cards,
    render_package_list,
    render_status,
    site_root,
)
from helpers import FAMILIES, FAMILY, text_of


def test_card_lists_packages_with_role_name_and_links():
    html = render_family_cards(FAMILIES)
    assert html.count('data-family="') == 4
    codec = text_of(html, 'data-package="zodb-json-codec"')
    assert "Codec" in codec and "zodb-json-codec" in codec
    assert 'href="https://bluedynamics.github.io/zodb-json-codec/"' in html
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
        "https://bluedynamics.github.io/zodb-pgjsonb/",
        "https://github.com/bluedynamics/zodb-pgjsonb",
        "https://pypi.org/project/zodb-pgjsonb/",
    ]:
        assert f'href="{url}"' in html, url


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


def test_compact_status_has_versions_only():
    html = render_status(FAMILIES, {}, compact=True)
    assert "Issues" not in html and "Version" in html


def test_site_root_for_dirhtml_documents():
    assert site_root("index") == ""
    assert site_root("database") == "../"
    assert site_root("a/b") == "../../"
    assert site_root("a/index") == "../"
