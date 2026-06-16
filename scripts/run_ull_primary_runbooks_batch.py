#!/usr/bin/env python3
"""Execute the three primary ULL runbooks (deploy, banking integrate, validator deploy)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

PRIMARY = [
    "RB-ULL-DEPLOY-001",
    "RB-ULL-BANKING-INTEGRATE-001",
    "RB-ULL-VALIDATOR-DEPLOY-001",
]


def main() -> int:
    repo = Path(__file__).resolve().parents[1]
    script = repo / "Scripts" / "execute_ull_runbook_dispatch.py"
    dry_run = os.getenv("ULL_BATCH_DRY_RUN", "true").lower() not in {"0", "false", "no"}
    parameters = json.dumps({"dryRun": dry_run, "batch": "primary-three"})
    results = []

    for runbook_id in PRIMARY:
        correlation_id = str(uuid.uuid4())
        confirmation = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
        env = {
            **os.environ,
            "REPO_ROOT": str(repo),
            "KORENET_RUNBOOK_ID": runbook_id,
            "KORENET_CORRELATION_ID": correlation_id,
            "KORENET_CONFIRMATION_PHRASE": confirmation,
            "KORENET_RUNBOOK_PARAMETERS": parameters,
            "KORENET_SOVEREIGN_EVIDENCE_DIR": str(
                repo / "deployments" / "sovereign_evidence"
            ),
        }
        proc = subprocess.run(
            [sys.executable, str(script)],
            cwd=str(repo),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        results.append(
            {
                "runbookId": runbook_id,
                "correlationId": correlation_id,
                "exitCode": proc.returncode,
                "stdoutTail": proc.stdout[-2000:],
                "stderrTail": proc.stderr[-1000:],
            }
        )
        if proc.returncode != 0:
            print(json.dumps({"batch": "failed", "results": results}, indent=2))
            return proc.returncode

    print(json.dumps({"batch": "completed", "dryRun": dry_run, "results": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
