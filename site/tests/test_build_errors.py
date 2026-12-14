"""A broken data file or directive stops the build with one clean message."""

import json
import shutil
import subprocess
import sys

import pytest
import yaml
from conftest import SITE


def build_copy(tmp_path, change):
    """Build a copy of the sources after change(source folder); return the result."""
    source = tmp_path / "src"
    shutil.copytree(
        SITE / "sources", source, ignore=shutil.ignore_patterns("__pycache__")
    )
    change(source)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "sphinx",
            "-W",
            "--keep-going",
            "-b",
            "dirhtml",
            "-d",
            str(tmp_path / "doctrees"),
            str(source),
            str(tmp_path / "html"),
        ],
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "TMPDIR": str(tmp_path)},
        timeout=120,
    )
    return result, result.stdout + result.stderr


def assert_clean_failure(tmp_path, result, output):
    assert result.returncode != 0, output
    assert "Traceback" not in output, output
    assert "report" not in output, output  # "To report this error to the developers"
    assert not list(tmp_path.glob("sphinx-err-*.log")), output


def _edit_packages(change):
    def edit(source):
        path = source / "_data/packages.yaml"
        data = yaml.safe_load(path.read_text())
        change(data)
        path.write_text(yaml.safe_dump(data))

    return edit


def _write_status(text):
    def edit(source):
        (source / "_data/status.json").write_text(text)

    return edit


@pytest.mark.parametrize(
    "change, file, entry",
    [
        (
            _edit_packages(lambda d: d["families"][0]["packages"][1].update(role="")),
            "packages.yaml",
            "package zodb-json-codec",
        ),
        (
            _edit_packages(
                lambda d: d["families"][0]["packages"][0].update(repo="no-slash")
            ),
            "packages.yaml",
            "package zodb-pgjsonb",
        ),
        (_write_status("{"), "status.json", "invalid JSON"),
        (_write_status("[]"), "status.json", "object"),
        (
            _write_status(json.dumps({"packages": {"o/r": {"version": 1}}})),
            "status.json",
            "package o/r",
        ),
    ],
    ids=["empty-role", "bad-repo", "invalid-json", "not-an-object", "wrong-type"],
)
def test_a_data_error_stops_the_build_with_one_clean_message(
    tmp_path, change, file, entry
):
    result, output = build_copy(tmp_path, change)
    assert_clean_failure(tmp_path, result, output)
    errors = [line for line in output.splitlines() if "ERROR" in line]
    assert len(errors) == 1, output
    assert f"_data/{file}: " in errors[0] and entry in errors[0], errors


def test_an_unknown_family_id_stops_the_build_and_is_named(tmp_path):
    def add_directive(source):
        page = source / "catalog.md"
        page.write_text(
            page.read_text() + "\n```{cloudbrine-packages} no-such-family\n```\n"
        )

    result, output = build_copy(tmp_path, add_directive)
    assert_clean_failure(tmp_path, result, output)
    assert "no-such-family" in output, output
    assert "catalog.md" in output, output
