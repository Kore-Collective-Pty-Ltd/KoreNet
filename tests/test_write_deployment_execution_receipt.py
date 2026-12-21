import json
import os
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from Scripts.write_deployment_execution_receipt import build_receipt


class DeploymentExecutionReceiptWriterTests(unittest.TestCase):
    def test_receipt_records_execution_provenance_and_primary_digest(self):
        digest = "sha256:" + "e" * 64
        workload = {
            "kind": "Deployment",
            "metadata": {"namespace": "default", "name": "cardportal"},
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "african-ai-sidecar",
                                "image": "registry.example/sidecar@sha256:" + "f" * 64,
                            },
                            {
                                "name": "cardportal",
                                "image": f"registry.example/cardportal@{digest}",
                            },
                        ]
                    }
                }
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "default-cardportal.json"
            snapshot.write_text(json.dumps(workload), encoding="utf-8")
            args = Namespace(
                workload_json=snapshot,
                output=Path(tmp) / "receipt.json",
                site="CARD",
                namespace="default",
                kind="deploy",
                name="cardportal",
                correlation_id="korenet777-103",
                service_name=None,
                rollout_status="ROLLOUT_COMPLETE",
                readback_only=False,
                no_resolve_acr=True,
            )
            env = {
                "BUILD_BUILDID": "103",
                "BUILD_SOURCEVERSION": "c" * 40,
                "SYSTEM_STAGENAME": "DeployCard",
                "SYSTEM_STAGEATTEMPT": "1",
                "SYSTEM_JOBNAME": "Card",
                "SYSTEM_JOBID": "job-1",
            }
            with patch.dict(os.environ, env, clear=False):
                receipt = build_receipt(args)

        self.assertEqual(receipt["receiptType"], "DEPLOYMENT_EXECUTION")
        self.assertEqual(receipt["kind"], "deployment")
        self.assertEqual(receipt["buildId"], "103")
        self.assertEqual(receipt["commitSha"], "c" * 40)
        self.assertEqual(receipt["imageDigest"], digest)
        self.assertEqual(receipt["deployedImageDigest"], digest)
        self.assertEqual(receipt["deploymentTimestampUtc"], receipt["deploymentExecutedAtUtc"])
        self.assertEqual(receipt["rolloutStatus"], "ROLLOUT_COMPLETE")
        self.assertTrue(receipt["productionMutation"])
        self.assertEqual(receipt["approval"]["approvalStageName"], "ProductionDeployApproval")
        self.assertEqual(receipt["approval"]["approvalRunId"], "103")
        self.assertEqual(receipt["pipeline"]["stageName"], "DeployCard")
        self.assertEqual(len(receipt["evidence"]["workloadSnapshotSha256"]), 64)


if __name__ == "__main__":
    unittest.main()
