import pytest
import yaml
from cloudbrine import DataError, all_packages, display_name, load_families, paired_name
from helpers import DATA


def by_name(families):
    return {p.name: (f, p) for f in families for p in f.packages}


def test_real_data_shape():
    families = load_families(DATA)
    assert [f.id for f in families] == [
        "database",
        "catalog",
        "imagescaling",
        "deployment",
    ]
    assert sum(len(f.packages) for f in families) == 10
    assert [p.name for p in families[3].works_with] == [
        "plone.observability",
        "cookiecutter-zope-instance",
    ]
    assert len(all_packages(families)) == 12
    assert all_packages(families)[0].name == "zodb-pgjsonb"


def test_names_follow_the_rule():
    pk = by_name(load_families(DATA))
    assert display_name(*pk["zodb-pgjsonb"]) == "Cloudbrine Database"
    assert display_name(*pk["zodb-json-codec"]) == "Cloudbrine Database Codec"
    assert display_name(*pk["cdk8s-plone"]) == "Cloudbrine Deployment CDK8s"
    assert display_name(*pk["cloud-vinyl"]) == "cloud-vinyl"
    assert paired_name(*pk["zodb-pgjsonb"]) == "Cloudbrine Database (zodb-pgjsonb)"
    assert (
        paired_name(*pk["zodb-json-codec"])
        == "Cloudbrine Database Codec (zodb-json-codec)"
    )
    assert paired_name(*pk["cloud-vinyl"]) == "cloud-vinyl"


def test_deployment_has_no_main_package():
    deployment = load_families(DATA)[3]
    assert all(p.role for p in deployment.packages)


@pytest.mark.parametrize(
    "mutate, needle",
    [
        (lambda d: d["families"][0]["packages"][0].pop("repo"), "zodb-pgjsonb"),
        (
            lambda d: d["families"][0]["packages"][1].pop("role"),
            "database",
        ),  # two main packages
        (
            lambda d: d["families"][1]["packages"][0].update(name="zodb-pgjsonb"),
            "zodb-pgjsonb",
        ),  # duplicate name
        (
            lambda d: d["families"][0]["packages"][0].update(repo="no-slash"),
            "zodb-pgjsonb",
        ),
        (
            lambda d: d["families"][0]["packages"][0].update(colour="red"),
            "colour",
        ),  # unknown key
        (
            lambda d: d["families"][3]["packages"][1].pop("role"),
            "cloud-vinyl",
        ),  # own_name without role
        (lambda d: d["families"][0]["packages"][0].pop("license"), "zodb-pgjsonb"),
        (
            lambda d: d["families"][3]["works_with"][0].update(role="Probes"),
            "plone.observability",
        ),
    ],
)
def test_broken_entries_are_named(tmp_path, mutate, needle):
    data = yaml.safe_load(DATA.read_text())
    mutate(data)
    broken = tmp_path / "packages.yaml"
    broken.write_text(yaml.safe_dump(data))
    with pytest.raises(DataError, match=needle):
        load_families(broken)
