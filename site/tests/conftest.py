import subprocess
import sys
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parents[1]

for directory in (SITE / "sources/_ext", SITE / "scripts"):
    sys.path.insert(0, str(directory))


@pytest.fixture(scope="session")
def built_site(tmp_path_factory) -> Path:
    """Build the site once per test session and return the HTML output folder."""
    work = tmp_path_factory.mktemp("site-build")
    html = work / "html"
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
            str(work / "doctrees"),
            str(SITE / "sources"),
            str(html),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        pytest.fail(f"sphinx-build failed:\n{result.stdout}\n{result.stderr}", pytrace=False)
    return html
