"""Exercise the actual executor build step with an isolated fake ACR CLI."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOW = (
    Path(__file__).resolve().parents[1]
    / ".github/workflows/globalpipelines-image-build.yml"
)


@pytest.mark.parametrize(
    ("mode", "expected_code", "expected_attempts"),
    [
        ("success", 0, 1),
        ("transient", 0, 2),
        ("persistent", 1, 3),
        ("unrelated", 2, 1),
    ],
)
def test_executor_build_retry(tmp_path, mode, expected_code, expected_attempts):
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    step = next(
        item
        for item in workflow["jobs"]["build-only"]["steps"]
        if item.get("name") == "Build runbook executor image in ACR"
    )
    fake = tmp_path / "az"
    fake.write_text(
        """#!/bin/bash
set -eu
echo attempt >> "$ATTEMPTS"
count=$(wc -l < "$ATTEMPTS")
case "$MODE" in
  success) exit 0 ;;
  transient) if [ "$count" -gt 1 ]; then exit 0; fi ;;
  unrelated) echo 'Docker compilation failed' >&2; exit 2 ;;
esac
echo 'failed to get layer sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa: layer does not exist' >&2
exit 1
""",
        encoding="utf-8",
    )
    fake.chmod(0o755)
    sleep = tmp_path / "sleep"
    sleep.write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    sleep.chmod(0o755)
    attempts = tmp_path / "attempts"
    env = dict(
        os.environ,
        PATH=f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        MODE=mode,
        ATTEMPTS=str(attempts),
        RUNNER_TEMP=str(tmp_path),
        ACR_NAME="test-registry",
        SOURCE_SHA="a" * 40,
        EXECUTOR_CONTEXT=str(tmp_path),
    )
    bash = shutil.which("bash")
    assert bash is not None, "POSIX bash is required to exercise the workflow step"
    result = subprocess.run(
        [bash, "-c", step["run"]],
        env=env,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == expected_code, result.stderr
    assert len(attempts.read_text(encoding="utf-8").splitlines()) == expected_attempts
    assert not list(tmp_path.glob("executor-acr-build.*"))
