import re

import yaml
from helpers import REPO

REQUIREMENTS_IN = REPO / "site/requirements.in"
REQUIREMENTS_TXT = REPO / "site/requirements.txt"
WORKFLOW = REPO / ".github/workflows/site.yaml"
PINNED = re.compile(r"[A-Za-z0-9._-]+(\[[^\]]+\])?==[^\s;]+(\s*;.+)?")


def _requirements(path) -> list[str]:
    """Requirement lines of a pip requirements file, without comments."""
    lines = []
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            lines.append(line)
    return lines


def _name(requirement: str) -> str:
    """Normalized project name of a requirement line."""
    name = re.match(r"[A-Za-z0-9._-]+", requirement).group(0)
    return re.sub(r"[-_.]+", "-", name).lower()


def test_every_installed_requirement_is_pinned():
    lines = _requirements(REQUIREMENTS_TXT)
    assert lines
    assert [line for line in lines if not PINNED.fullmatch(line)] == []


def test_every_direct_dependency_is_pinned_in_the_compiled_file():
    direct = {_name(line) for line in _requirements(REQUIREMENTS_IN)}
    assert {"sphinx", "shibuya", "myst-parser", "pyyaml", "pytest"} <= direct
    pinned = {_name(line) for line in _requirements(REQUIREMENTS_TXT)}
    assert direct <= pinned


def test_the_workflow_installs_the_compiled_file():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    runs = [step.get("run", "") for step in workflow["jobs"]["build"]["steps"]]
    assert sum("-r site/requirements.txt" in run for run in runs) == 1
