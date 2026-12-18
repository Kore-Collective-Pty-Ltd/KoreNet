import json
import tempfile
import unittest
from pathlib import Path

from Scripts.collect_runtime_receipts import (
    assess_deployment_receipt,
    evaluate_receipt,
    extract_digest,
    infer_commit_from_tag,
    load_deployment_receipt_evidence,
    matching_build_receipts,
    pods_for_workload,
    split_image,
)


def workload(image="registry.example/app@sha256:" + "1" * 64, replicas=2):
    return {
        "metadata": {"uid": "workload-uid"},
        "spec": {
            "replicas": replicas,
            "selector": {"matchLabels": {"app": "app"}},
            "template": {"spec": {"containers": [{"name": "app", "image": image}]}},
        },
        "status": {
            "readyReplicas": replicas,
            "updatedReplicas": replicas,
            "availableReplicas": replicas,
        },
    }


def pod(digest="sha256:" + "1" * 64, ready=True):
    return {
        "metadata": {"name": "app-0", "uid": "pod-uid"},
        "status": {
            "phase": "Running",
            "startTime": "2026-01-01T00:00:00Z",
            "containerStatuses": [
                {
                    "name": "app",
                    "ready": ready,
                    "restartCount": 0,
                    "imageID": f"docker-pullable://registry.example/app@{digest}",
                }
            ],
        },
    }


class RuntimeReceiptTests(unittest.TestCase):
    def test_extract_digest_and_split_image(self):
        digest = "sha256:" + "a" * 64
        image = f"korenetsacr.azurecr.io/korenet/ncd-portal:e9d343cc@{digest}"
        self.assertEqual(extract_digest(image), digest)
        parts = split_image(image)
        self.assertEqual(parts["registry"], "korenetsacr.azurecr.io")
        self.assertEqual(parts["repositoryPath"], "korenet/ncd-portal")
        self.assertEqual(parts["tag"], "e9d343cc")
        self.assertEqual(parts["digest"], digest)

    def test_matching_build_receipts_match_repository_not_tag_or_digest(self):
        digest = "sha256:" + "b" * 64
        receipt = {
            "digest": digest,
            "image": f"korenetsacr.azurecr.io/crm-portal@{digest}",
            "timestampUtc": "2026-01-01T00:00:00Z",
        }
        matches = matching_build_receipts(
            [receipt], "korenetsacr.azurecr.io/crm-portal:source"
        )
        self.assertEqual(matches, [receipt])

    def test_evaluate_receipt_is_partial_with_zero_drift_and_full_readiness(self):
        target = {
            "serviceName": "CRM",
            "namespace": "default",
            "kind": "deployment",
            "name": "crm",
            "container": "app",
        }
        result = evaluate_receipt(
            target,
            workload(),
            None,
            [pod(), pod()],
            [],
            "2026-01-02T00:00:00Z",
            "corr",
            {"status": "NOT_CHECKED", "reason": "HTTP probe disabled"},
        )
        self.assertEqual(result["artifactDigest"], "sha256:" + "1" * 64)
        self.assertEqual(result["runtimeDigest"], "sha256:" + "1" * 64)
        self.assertEqual(result["sourceRuntimeDrift"], 0)
        self.assertEqual(result["healthStatus"], "PASS")
        self.assertEqual(result["readinessStatus"], "PASS")
        self.assertEqual(result["verificationStatus"], "PARTIALLY_VERIFIED")
        self.assertIsNone(result["deploymentTimestampUtc"])

    def test_evaluate_receipt_fails_on_digest_mismatch(self):
        target = {
            "serviceName": "CRM",
            "namespace": "default",
            "kind": "deployment",
            "name": "crm",
            "container": "app",
        }
        result = evaluate_receipt(
            target,
            workload(),
            None,
            [pod("sha256:" + "2" * 64), pod("sha256:" + "2" * 64)],
            [],
            "2026-01-02T00:00:00Z",
            "corr",
        )
        self.assertEqual(result["sourceRuntimeDrift"], 1)
        self.assertEqual(result["verificationStatus"], "FAILED")

    def test_missing_workload_is_blocked(self):
        target = {
            "serviceName": "Missing",
            "namespace": "default",
            "kind": "deployment",
            "name": "missing",
            "container": "app",
        }
        result = evaluate_receipt(
            target, None, "not found", [], [], "2026-01-02T00:00:00Z", "corr"
        )
        self.assertEqual(result["verificationStatus"], "BLOCKED")
        self.assertEqual(result["healthStatus"], "NOT_VERIFIED")

    def test_non_hex_tag_does_not_produce_commit(self):
        self.assertIsNone(
            infer_commit_from_tag("korenetsacr.azurecr.io/korenet/cards-portal:3.0.0")
        )

    def test_deployment_pod_selection_excludes_same_label_cronjob_pods(self):
        wl = {"metadata": {"uid": "deploy-uid"}}
        rs = {"metadata": {"uid": "rs-uid", "ownerReferences": [{"uid": "deploy-uid"}]}}
        owned = {
            "metadata": {"name": "app-abc", "ownerReferences": [{"uid": "rs-uid"}]}
        }
        cron = {
            "metadata": {
                "name": "app-cron-123",
                "ownerReferences": [{"uid": "job-uid"}],
            }
        }
        self.assertEqual(
            pods_for_workload(wl, "deployment", [owned, cron], [rs]), [owned]
        )

    def test_statefulset_pod_selection_uses_direct_owner_reference(self):
        wl = {"metadata": {"uid": "sts-uid"}}
        owned = {"metadata": {"name": "app-0", "ownerReferences": [{"uid": "sts-uid"}]}}
        other = {
            "metadata": {"name": "app-job", "ownerReferences": [{"uid": "job-uid"}]}
        }
        self.assertEqual(
            pods_for_workload(wl, "statefulset", [owned, other], []), [owned]
        )

    def test_deployment_receipt_evidence_matches_current_captured_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact_dir = Path(tmp) / "crm-deployment-receipt"
            artifact_dir.mkdir()
            (artifact_dir / "crm-deployment-receipt.json").write_text(
                json.dumps(
                    {
                        "site": "CRM",
                        "status": "ROLLOUT_COMPLETE",
                        "host": "crm.example",
                        "correlationId": "corr",
                        "healthPass": True,
                    }
                ),
                encoding="utf-8",
            )
            captured = workload("registry.example/app:one")
            captured["kind"] = "Deployment"
            captured["metadata"].update({"namespace": "default", "name": "crm"})
            (artifact_dir / "default-crm.json").write_text(
                json.dumps(captured), encoding="utf-8"
            )
            evidence = load_deployment_receipt_evidence(Path(tmp))
            target = {
                "serviceName": "CRM",
                "namespace": "default",
                "kind": "Deployment",
                "name": "crm",
                "container": "app",
            }
            assessment = assess_deployment_receipt(
                target, "registry.example/app:one", evidence
            )
            self.assertEqual(assessment["status"], "PASS_CURRENT")
            self.assertEqual(assessment["correlationId"], "corr")

    def test_deployment_receipt_evidence_marks_changed_image_stale(self):
        target = {
            "serviceName": "CRM",
            "namespace": "default",
            "kind": "Deployment",
            "name": "workload-uid",
            "container": "app",
        }
        evidence = {
            "CRM": {
                "receipt": {"site": "CRM", "status": "ROLLOUT_COMPLETE"},
                "receiptPath": "receipt.json",
                "capturedWorkloads": {
                    "default/deployment/workload-uid": {
                        "path": "workload.json",
                        "workload": workload("registry.example/app:old"),
                    }
                },
            }
        }
        assessment = assess_deployment_receipt(
            target, "registry.example/app:new", evidence
        )
        self.assertEqual(assessment["status"], "STALE")


if __name__ == "__main__":
    unittest.main()
