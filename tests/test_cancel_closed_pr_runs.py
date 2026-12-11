"""Exercise the shell-quoted jq selection in the closed-PR cleanup workflow."""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOW = (
    Path(__file__).resolve().parents[1]
    / ".github/workflows/cancel-closed-pr-runs.yml"
)


@pytest.mark.parametrize(
    ("merged", "expected"), [("true", ["3"]), ("false", ["1", "2", "3"])]
)
def test_closed_pr_cleanup_preserves_merged_general_ci(merged, expected):
    if not shutil.which("jq") or not shutil.which("bash"):
        pytest.skip("requires jq and bash as used by the workflow")
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    script = workflow["jobs"]["cancel-branch-runs"]["steps"][0]["run"]
    match = re.search(r"--jq\s+(.*?)\)\n\s*for id in \$ids;", script, re.S)
    assert match, "could not find the workflow's jq argument"
    runs = {
        "workflow_runs": [
            {
                "id": 1,
                "head_branch": "feature",
                "path": ".github/workflows/ci.yml@refs/pull/1/merge",
                "name": "Renamed CI",
            },
            {"id": 2, "head_branch": "feature", "path": None, "name": "CI"},
            {
                "id": 3,
                "head_branch": "feature",
                "path": ".github/workflows/other.yml",
                "name": "Other",
            },
            {"id": 4, "head_branch": "main", "name": "Other"},
            {"id": 99, "head_branch": "feature", "name": "Cleanup"},
        ]
    }
    result = subprocess.run(
        [shutil.which("bash"), "-c", "jq -r " + match.group(1)],
        input=json.dumps(runs),
        text=True,
        capture_output=True,
        check=True,
        env={
            **os.environ,
            "HEAD_REF": "feature",
            "CURRENT_RUN_ID": "99",
            "PR_MERGED": merged,
        },
    )
    assert result.stdout.splitlines() == expected
