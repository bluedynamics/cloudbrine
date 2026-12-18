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


def test_cdk8s_plone_comes_from_npm():
    package = by_name(load_families(DATA))["cdk8s-plone"][1]
    assert package.npm == "@bluedynamics/cdk8s-plone"
    assert package.pypi is None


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
        (
            lambda d: d["families"][0]["packages"][2]["docs_in"][0].pop("url"),
            "zodb-s3blobs.*missing key 'url'",
        ),
        (
            lambda d: d["families"][0]["packages"][2]["docs_in"][0].update(x=1),
            "zodb-s3blobs.*unknown key 'x'",
        ),
        (
            lambda d: d["families"][0]["packages"][2]["docs_in"].append("oops"),
            "zodb-s3blobs.*docs_in.*mapping",
        ),
        (
            lambda d: d["families"][0].update(packages="oops"),
            "database.*packages.*list",
        ),
        (
            lambda d: d["families"][0]["packages"].__setitem__(0, "oops"),
            "database.*mapping",
        ),
        (
            lambda d: d["families"][3]["works_with"].__setitem__(0, "oops"),
            "deployment.*mapping",
        ),
        (lambda d: d["families"].__setitem__(0, "oops"), "families.*mapping"),
        (
            lambda d: d["families"][0]["packages"][0].update(repo=5),
            "zodb-pgjsonb.*repo",
        ),
        (
            lambda d: d["families"][0]["packages"][1].update(role=""),
            "zodb-json-codec.*role",
        ),  # an empty role would make a second main package
        (
            lambda d: d["families"][0]["packages"][1].update(role="  "),
            "zodb-json-codec.*role",
        ),
        (
            lambda d: d["families"][0]["packages"][1].update(role=None),
            "zodb-json-codec.*role",
        ),
        (
            lambda d: d["families"][3]["works_with"][0].update(role=""),
            "plone.observability.*role",
        ),
        (
            lambda d: d["families"][0]["packages"][0].update(
                docs="zodb-pgjsonb.cloudbrine.org/"
            ),
            "zodb-pgjsonb.*docs.*https://",
        ),
        (
            lambda d: d["families"][0]["packages"][0].update(
                docs="http://zodb-pgjsonb.cloudbrine.org/"
            ),
            "zodb-pgjsonb.*docs.*https://",
        ),
        (
            lambda d: d["families"][0]["packages"][2]["docs_in"][0].update(
                url="how-to/configure-s3-blobs.html"
            ),
            "zodb-s3blobs.*docs_in.*https://",
        ),
        (
            lambda d: d["families"][0]["packages"][0].update(npm="@bluedynamics/x"),
            "zodb-pgjsonb.*pypi.*npm",
        ),
        (
            lambda d: d["families"][3]["works_with"][1].update(docs="https://"),
            "cookiecutter-zope-instance.*docs.*https://",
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


@pytest.mark.parametrize(
    "text, needle",
    [
        ("", "families"),
        ("other: 1\n", "families"),
        ("families: oops\n", "families.*list"),
    ],
)
def test_broken_file_structure_is_reported(tmp_path, text, needle):
    broken = tmp_path / "packages.yaml"
    broken.write_text(text)
    with pytest.raises(DataError, match=needle):
        load_families(broken)


def test_errors_name_the_file(tmp_path):
    data = yaml.safe_load(DATA.read_text())
    data["families"][0]["packages"][0].pop("repo")
    broken = tmp_path / "packages.yaml"
    broken.write_text(yaml.safe_dump(data))
    with pytest.raises(DataError) as error:
        load_families(broken)
    assert str(error.value).startswith(f"{broken}: package zodb-pgjsonb: ")


def test_invalid_yaml_is_a_data_error_that_names_the_file(tmp_path):
    broken = tmp_path / "packages.yaml"
    broken.write_text("families: [\n")
    with pytest.raises(DataError, match="packages.yaml.*YAML"):
        load_families(broken)
