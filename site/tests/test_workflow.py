import re

import yaml
from helpers import REPO, visible_text

WORKFLOW = REPO / ".github/workflows/site.yaml"


def load_workflow():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    # PyYAML reads the key `on` as True.
    return workflow, workflow.get("on", workflow.get(True))


def test_schedule_matches_what_the_status_page_says(built_site):
    _, triggers = load_workflow()
    assert [entry["cron"] for entry in triggers["schedule"]] == ["17 */6 * * *"]
    page = (built_site / "status" / "index.html").read_text()
    assert "rebuilt every six hours" in visible_text(page)


ON_MAIN = "github.ref == 'refs/heads/main'"


def test_pull_requests_build_and_only_main_deploys():
    workflow, triggers = load_workflow()
    assert "pull_request" in triggers
    deploy = workflow["jobs"]["deploy"]
    assert deploy["if"] == ON_MAIN
    assert deploy["needs"] == "build"
    upload = [
        s
        for s in workflow["jobs"]["build"]["steps"]
        if "upload-pages-artifact" in s.get("uses", "")
    ]
    assert len(upload) == 1
    assert upload[0]["if"] == ON_MAIN


def test_only_the_deploy_job_may_write():
    workflow, _ = load_workflow()
    assert workflow["permissions"] == {"contents": "read"}
    assert "permissions" not in workflow["jobs"]["build"]
    assert workflow["jobs"]["deploy"]["permissions"] == {
        "pages": "write",
        "id-token": "write",
    }


# Paths outside site/ that the pages or the tests read. A change to one of them
# must start the workflow, or the next scheduled run is the first to see it.
READ_OUTSIDE_SITE = {
    "artwork/**",
    "bootstrap-sources.sh",
    "setups/production-like/**",
    ".github/workflows/site.yaml",
}


def _covered(path: str, patterns: list[str]) -> bool:
    for pattern in patterns:
        if pattern.endswith("/**") and path.startswith(pattern[:-2]):
            return True
        if path == pattern:
            return True
    return False


def _repo_paths_read_by_the_tests() -> set[str]:
    """Paths the test modules open below the repository root (REPO plus a string)."""
    found = set()
    for module in (REPO / "site/tests").glob("*.py"):
        found |= set(re.findall(r'REPO\s*/\s*"([^"]+)"', module.read_text()))
    return found


def test_push_and_pull_request_watch_the_same_paths():
    _, triggers = load_workflow()
    push, pull_request = triggers["push"]["paths"], triggers["pull_request"]["paths"]
    assert push == pull_request
    assert "site/**" in push
    assert READ_OUTSIDE_SITE <= set(push)


def test_every_path_the_tests_read_starts_the_workflow():
    _, triggers = load_workflow()
    paths = triggers["push"]["paths"]
    read = _repo_paths_read_by_the_tests()
    assert "setups/production-like/README.md" in read
    assert [p for p in sorted(read) if not _covered(p, paths)] == []


def _build_steps() -> list[dict]:
    workflow, _ = load_workflow()
    return workflow["jobs"]["build"]["steps"]


def _step_index(steps: list[dict], needle: str) -> int:
    """Index of the one step whose `run` or `uses` contains needle."""
    hits = [
        i
        for i, step in enumerate(steps)
        if needle in step.get("run", "") or needle in step.get("uses", "")
    ]
    assert len(hits) == 1, (needle, hits)
    return hits[0]


def test_the_status_fetch_runs_strict():
    steps = _build_steps()
    fetch = steps[_step_index(steps, "fetch_status.py")]
    assert "--strict" in fetch["run"].split()


def test_fetch_prose_test_build_and_upload_run_in_this_order():
    steps = _build_steps()
    order = [
        _step_index(steps, needle)
        for needle in (
            "fetch_status.py",
            "check-prose.sh",
            "pytest",
            "sphinx-build",
            "upload-pages-artifact",
        )
    ]
    assert order == sorted(order)
    assert len(set(order)) == len(order)
