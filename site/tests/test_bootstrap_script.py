import os
import subprocess

from helpers import REPO


def run_bootstrap(tmp_path, stub_exit):
    """Run the script with a stub `uvx` in front of PATH, so nothing is cloned."""
    stub = tmp_path / "uvx"
    stub.write_text(f"#!/bin/sh\nhead -c 2 >/dev/null\nexit {stub_exit}\n")
    stub.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}
    return subprocess.run(
        ["bash", str(REPO / "bootstrap-sources.sh")],
        env=env,
        capture_output=True,
        timeout=30,
    )


def test_bootstrap_exits_zero_when_mxdev_succeeds(tmp_path):
    assert run_bootstrap(tmp_path, 0).returncode == 0


def test_bootstrap_passes_on_the_exit_status_of_mxdev(tmp_path):
    assert run_bootstrap(tmp_path, 3).returncode == 3
