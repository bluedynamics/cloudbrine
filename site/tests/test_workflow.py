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
