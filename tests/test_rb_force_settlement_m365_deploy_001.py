from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "Scripts" / "rb_force_settlement_m365_deploy_001.py"
RUNBOOK_ID = "RB-FORCE-SETTLEMENT-M365-DEPLOY-001"
COMMIT = "a" * 40


def valid_parameters() -> dict[str, object]:
    image_tag = f"force-settlement-{COMMIT[:12]}"
    api_image_tag = f"force-settlement-api-{COMMIT[:12]}"
    return {
        "entraAppId": "806affba-91cf-427b-b5bd-2442e24b4961",
        "callbackUri": "https://forcesettlement.korenet.cloud/auth/callback",
        "registry": "korenetsacr",
        "repository": "koreid-bank-settlement-control",
        "apiRepository": "korenet-api",
        "namespace": "default",
        "deployment": "koreid-bank-settlement-control",
        "container": "koreid-bank-settlement",
        "apiDeployment": "korenet-api",
        "apiContainer": "korenet-api",
        "sourceCommit": COMMIT,
        "imageTag": image_tag,
        "apiImageTag": api_image_tag,
        "migrationRunnerImage": f"korenetsacr.azurecr.io/migration-runner@sha256:{'b' * 64}",
        "executionIntentObject": {
            "runbookId": RUNBOOK_ID,
            "sourceCommit": COMMIT,
            "imageTag": image_tag,
            "apiImageTag": api_image_tag,
            "execute": False,
        },
        "execute": False,
    }


def invoke(parameters: dict[str, object], confirmation: str | None = None) -> subprocess.CompletedProcess[str]:
    environment = {
        **os.environ,
        "KORENET_RUNBOOK_ID": RUNBOOK_ID,
        "KORENET_CONFIRMATION_PHRASE": confirmation
        or f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}",
        "KORENET_CORRELATION_ID": "11111111-1111-4111-8111-111111111111",
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(parameters),
        "PATH": "",
    }
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=REPO_ROOT,
        env=environment,
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )


class ForceSettlementM365DeployRunbookTests(unittest.TestCase):
    def test_rejects_inexact_confirmation_phrase(self) -> None:
        result = invoke(valid_parameters(), "CONFIRM RUNBOOK EXECUTION: WRONG")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Confirmation phrase mismatch", result.stdout)

    def test_rejects_missing_parameter(self) -> None:
        parameters = valid_parameters()
        del parameters["migrationRunnerImage"]
        result = invoke(parameters)
        self.assertEqual(result.returncode, 2)
        self.assertIn("exact runbook schema", result.stdout)

    def test_rejects_tag_not_derived_from_source_commit(self) -> None:
        parameters = valid_parameters()
        parameters["imageTag"] = "force-settlement-stale"
        result = invoke(parameters)
        self.assertEqual(result.returncode, 2)
        self.assertIn("derived from sourceCommit", result.stdout)

    def test_dry_run_is_offline_and_has_no_side_effects(self) -> None:
        result = invoke(valid_parameters())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"mode": "DRY_RUN"', result.stdout)
        self.assertIn(COMMIT, result.stdout)
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("KoreNet.API/Dockerfile", source)
        self.assertIn("KoreIdBankSettlement.Module/Dockerfile", source)
        self.assertIn("sourceCommit is not the current main commit", source)


if __name__ == "__main__":
    unittest.main()
