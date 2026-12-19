import json
import tempfile
import unittest
from pathlib import Path

from Scripts.collect_runtime_receipts import (
    assess_deployment_receipt,
    evaluate_receipt,
    extract_digest,
    infer_commit_from_tag,
    load_build_receipts,
    load_deployment_receipt_evidence,
    load_supplemental_evidence,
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

    def test_enriched_build_catalog_flattens_artifact_provenance(self):
        digest = "sha256:" + "c" * 64
        commit = "a" * 40
        with tempfile.TemporaryDirectory() as tmp:
            receipt_path = Path(tmp) / "crm-build.json"
            receipt_path.write_text(
                json.dumps(
                    {
                        "schemaVersion": "omega777.build-artifacts/v1",
                        "site": "crm",
                        "status": "BUILD_ARTIFACTS_RESOLVED",
                        "correlationId": "korenet777-103",
                        "registry": "korenetsacr.azurecr.io",
                        "buildId": "103",
                        "commitSha": commit,
                        "resolutionTimestampUtc": "2026-01-01T00:00:00Z",
                        "artifactDigests": [
                            {
                                "site": "crm",
                                "repo": "crm-portal",
                                "digest": digest,
                                "tags": ["7.7.7"],
                                "image": f"korenetsacr.azurecr.io/crm-portal@{digest}",
                                "buildId": "103",
                                "commitSha": commit,
                                "resolutionTimestampUtc": "2026-01-01T00:00:01Z",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            rows = load_build_receipts(Path(tmp))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["buildId"], "103")
        self.assertEqual(row["commitSha"], commit)
        self.assertEqual(row["workflowRunId"], "103")
        self.assertEqual(row["sourceSha"], commit)
        self.assertEqual(row["resolutionTimestampUtc"], "2026-01-01T00:00:01Z")
        matches = matching_build_receipts(
            rows, f"korenetsacr.azurecr.io/crm-portal@{digest}"
        )
        self.assertEqual(matches, [row])

    def test_legacy_build_catalog_is_consumed_without_inventing_provenance(self):
        digest = "sha256:" + "d" * 64
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "crm-build.json").write_text(
                json.dumps(
                    {
                        "site": "crm",
                        "correlationId": "korenet777-103",
                        "status": "BUILD_ARTIFACTS_RESOLVED",
                        "productionMutation": False,
                        "artifactDigests": [
                            {"site": "crm", "repo": "crm-portal", "digest": digest, "tags": []}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            rows = load_build_receipts(Path(tmp))
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["buildId"])
        self.assertIsNone(rows[0]["commitSha"])
        self.assertEqual(rows[0]["digest"], digest)

    def test_evaluate_receipt_uses_canonical_build_id_and_commit_fields(self):
        digest = "sha256:" + "1" * 64
        commit = "f" * 40
        target = {
            "serviceName": "CRM",
            "namespace": "default",
            "kind": "deployment",
            "name": "crm",
            "container": "app",
        }
        image = f"registry.example/app@{digest}"
        build_receipt = {
            "digest": digest,
            "image": image,
            "buildId": "104",
            "commitSha": commit,
            "resolutionTimestampUtc": "2026-01-01T00:30:00Z",
        }
        result = evaluate_receipt(
            target,
            workload(image),
            None,
            [pod(digest), pod(digest)],
            [build_receipt],
            "2026-01-02T00:00:00Z",
            "corr",
            {"status": "NOT_CHECKED", "reason": "HTTP probe disabled"},
        )
        self.assertEqual(result["buildId"], "104")
        self.assertEqual(result["commitSha"], commit)
        self.assertEqual(result["evidenceSource"]["buildReceipt"], build_receipt)

    def test_mutating_execution_receipt_wins_over_logical_site_readback(self):
        digest = "sha256:" + "2" * 64

        def receipt(site, mutating):
            return {
                "receiptType": "DEPLOYMENT_EXECUTION",
                "site": site,
                "deploymentName": "cardportal",
                "namespace": "default",
                "kind": "deployment",
                "correlationId": "corr",
                "buildId": "103",
                "commitSha": "b" * 40,
                "image": f"registry.example/cardportal@{digest}",
                "imageDigest": digest,
                "deployedImageDigest": digest,
                "containers": [
                    {
                        "name": "cardportal",
                        "image": f"registry.example/cardportal@{digest}",
                        "imageDigest": digest,
                    }
                ],
                "deploymentTimestampUtc": "2026-01-01T01:00:00Z",
                "rolloutStatus": "VERIFIED" if not mutating else "ROLLOUT_COMPLETE",
                "productionMutation": mutating,
                "deploymentExecutionId": f"{site}-execution",
            }

        with tempfile.TemporaryDirectory() as tmp:
            for site, mutating in (("KCM2", False), ("CARD", True)):
                artifact_dir = Path(tmp) / site.lower()
                artifact_dir.mkdir()
                (artifact_dir / "execution.json").write_text(
                    json.dumps(receipt(site, mutating)), encoding="utf-8"
                )
            evidence = load_deployment_receipt_evidence(Path(tmp))
        target = {
            "serviceName": "KCM2",
            "namespace": "default",
            "kind": "deployment",
            "name": "cardportal",
            "container": "cardportal",
        }
        assessment = assess_deployment_receipt(
            target,
            f"registry.example/cardportal@{digest}",
            evidence,
            expected_digest=digest,
        )
        self.assertEqual(assessment["status"], "PASS_CURRENT")
        self.assertEqual(assessment["executionReceipt"]["site"], "CARD")

    def test_structured_execution_receipt_populates_runtime_provenance(self):
        digest = "sha256:" + "1" * 64
        commit = "b" * 40
        execution_receipt = {
            "schemaVersion": "omega777.deployment-execution/v1",
            "receiptType": "DEPLOYMENT_EXECUTION",
            "site": "CRM",
            "serviceName": "crm",
            "deploymentName": "crm",
            "namespace": "default",
            "kind": "deployment",
            "workloadRef": "default/deployment/crm",
            "correlationId": "deploy-corr",
            "buildId": "103",
            "commitSha": commit,
            "image": f"registry.example/app@{digest}",
            "imageDigest": digest,
            "deployedImageDigest": digest,
            "containers": [
                {"name": "app", "image": f"registry.example/app@{digest}", "imageDigest": digest}
            ],
            "deploymentExecutedAtUtc": "2026-01-01T01:00:00Z",
            "deploymentTimestampUtc": "2026-01-01T01:00:00Z",
            "rolloutStatus": "ROLLOUT_COMPLETE",
            "status": "ROLLOUT_COMPLETE",
            "productionMutation": True,
            "deploymentExecutionId": "103:DeployCRM:default/deployment/crm",
            "approval": {
                "approvalStageName": "ProductionDeployApproval",
                "approvalRunId": "103",
                "executionStageName": "DeployCRM",
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "default-deploy-crm-execution-receipt.json").write_text(
                json.dumps(execution_receipt), encoding="utf-8"
            )
            evidence = load_deployment_receipt_evidence(Path(tmp))
        target = {
            "serviceName": "CRM",
            "namespace": "default",
            "kind": "deployment",
            "name": "crm",
            "container": "app",
        }
        live_image = f"registry.example/app@{digest}"
        assessment = assess_deployment_receipt(
            target, live_image, evidence, expected_digest=digest
        )
        self.assertEqual(assessment["status"], "PASS_CURRENT")
        self.assertEqual(assessment["deploymentTimestampUtc"], "2026-01-01T01:00:00Z")
        result = evaluate_receipt(
            target,
            workload(live_image),
            None,
            [pod(digest), pod(digest)],
            [],
            "2026-01-02T00:00:00Z",
            "corr",
            {"status": "NOT_CHECKED", "reason": "HTTP probe disabled"},
            deployment_receipt=assessment,
        )
        self.assertEqual(result["buildId"], "103")
        self.assertEqual(result["commitSha"], commit)
        self.assertEqual(result["deploymentTimestampUtc"], "2026-01-01T01:00:00Z")
        self.assertEqual(
            result["deploymentExecutionId"], "103:DeployCRM:default/deployment/crm"
        )
        self.assertNotIn(
            "deployment receipt is current but shallow: immutable deployment id, timestamp, and artifact digest are not recorded by the pipeline receipt",
            result["evidenceIssues"],
        )


class SupplementalEvidenceTests(unittest.TestCase):
    EXEC_RECEIPT = None

    def _target(self):
        return {
            "serviceName": "CRM",
            "namespace": "default",
            "kind": "deployment",
            "name": "crm",
            "container": "app",
        }

    def _supplemental(self, readback="PASS", sync="PASS", rollback="PASS"):
        return {
            "receiptType": "GO_LIVE_SUPPLEMENTAL_EVIDENCE",
            "serviceName": "CRM",
            "authenticatedReadback": {"status": readback},
            "crossSystemSync": {"status": sync},
            "rollbackVerification": {"status": rollback},
        }

    def _evidence(self, digest, commit):
        execution_receipt = {
            "schemaVersion": "omega777.deployment-execution/v1",
            "receiptType": "DEPLOYMENT_EXECUTION",
            "site": "CRM",
            "serviceName": "crm",
            "namespace": "default",
            "kind": "deployment",
            "workloadRef": "default/deployment/crm",
            "buildId": "129",
            "commitSha": commit,
            "deployedImageDigest": digest,
            "deploymentTimestampUtc": "2026-01-01T01:00:00Z",
            "status": "ROLLOUT_COMPLETE",
            "deploymentExecutionId": "129:DeployCRM:default/deployment/crm",
        }
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "default-deploy-crm-execution-receipt.json").write_text(
                json.dumps(execution_receipt), encoding="utf-8"
            )
            yield load_deployment_receipt_evidence(Path(tmp))

    def test_load_supplemental_evidence_keys_by_service(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "crm-supplemental.json").write_text(
                json.dumps(self._supplemental()), encoding="utf-8"
            )
            (Path(tmp) / "other.json").write_text("{}", encoding="utf-8")
            ev = load_supplemental_evidence(Path(tmp))
        self.assertIn("CRM", ev)
        self.assertEqual(ev["CRM"]["authenticatedReadback"]["status"], "PASS")

    def _evaluate(self, supplemental):
        digest = "sha256:" + "a" * 64
        commit = "b" * 40
        evidence = next(self._evidence(digest, commit))
        target = self._target()
        live_image = f"registry.example/app@{digest}"
        assessment = assess_deployment_receipt(
            target, live_image, evidence, expected_digest=digest
        )
        return evaluate_receipt(
            target,
            workload(live_image),
            None,
            [pod(digest), pod(digest)],
            [],
            "2026-01-02T00:00:00Z",
            "corr",
            {"status": "NOT_CHECKED", "reason": "HTTP probe disabled"},
            deployment_receipt=assessment,
            supplemental=supplemental,
        )

    def test_verified_when_all_evidence_classes_proven(self):
        result = self._evaluate(self._supplemental())
        self.assertEqual(result["verificationStatus"], "VERIFIED")
        self.assertNotIn(
            "authenticated production readback not performed by read-only collector",
            result["evidenceIssues"],
        )
        sup = result["evidenceSource"]["supplementalEvidence"]
        self.assertEqual(sup["crossSystemSync"]["status"], "PASS")
        self.assertEqual(sup["rollbackVerification"]["status"], "PASS")

    def test_stays_partially_verified_without_readback(self):
        result = self._evaluate(self._supplemental(readback="FAIL"))
        self.assertEqual(result["verificationStatus"], "PARTIALLY_VERIFIED")
        self.assertIn(
            "authenticated production readback not performed by read-only collector",
            result["evidenceIssues"],
        )

    def test_no_supplemental_stays_partially_verified(self):
        result = self._evaluate(None)
        self.assertEqual(result["verificationStatus"], "PARTIALLY_VERIFIED")


if __name__ == "__main__":
    unittest.main()
