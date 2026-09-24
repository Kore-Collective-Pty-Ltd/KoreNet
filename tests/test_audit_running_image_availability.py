import importlib.util
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "image_audit",
    Path(__file__).resolve().parents[1] / "Scripts/audit_running_image_availability.py",
)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)

REGISTRY = "korenetsacr.azurecr.io"
DIGEST = "sha256:" + "a" * 64


def pod(namespace="default"):
    return {
        "metadata": {"namespace": namespace, "name": "bank-one"},
        "spec": {
            "containers": [
                {"name": "app", "image": f"{REGISTRY}/bank-onboarding:7.7.7"},
                {"name": "sidecar", "image": f"{REGISTRY}/mesh/sidecar@{DIGEST}"},
            ]
        },
        "status": {
            "phase": "Running",
            "containerStatuses": [
                {
                    "name": name,
                    "ready": True,
                    "state": {"running": {"startedAt": "now"}},
                    "imageID": f"{REGISTRY}/admin-portal@{DIGEST}",
                }
                for name in ("sidecar", "app")
            ],
        },
    }


class ImageAvailabilityTests(unittest.TestCase):
    def test_alias_uses_requested_repository_and_matches_container_name(self):
        usage, unknown = audit.collect_usage({"items": [pod()]}, REGISTRY)
        self.assertFalse(unknown)
        self.assertEqual(
            set(usage), {("bank-onboarding", DIGEST), ("mesh/sidecar", DIGEST)}
        )
        self.assertEqual(usage[("bank-onboarding", DIGEST)][0]["container"], "app")

    def test_candidate_matching_includes_namespace(self):
        usage, _ = audit.collect_usage(
            {"items": [pod(), pod("other")]}, REGISTRY, {"default/bank-one"}
        )
        self.assertEqual(
            {ref["pod"] for refs in usage.values() for ref in refs},
            {"default/bank-one"},
        )

    def test_not_running_and_not_ready_are_excluded(self):
        item = pod()
        item["status"]["containerStatuses"][0]["ready"] = False
        item["status"]["containerStatuses"][1]["state"] = {"waiting": {}}
        self.assertEqual(audit.collect_usage({"items": [item]}, REGISTRY), ({}, []))

    def test_malformed_runtime_digest_is_unknown(self):
        item = pod()
        item["status"]["containerStatuses"][0]["imageID"] = "unavailable"
        _, unknown = audit.collect_usage({"items": [item]}, REGISTRY)
        self.assertEqual(len(unknown), 1)

    def test_summary_deduplicates_pods_across_repositories(self):
        results = [{"status": "not_found", "containers": [{"pod": "default/one"}]}] * 2
        self.assertEqual(
            audit.summarize(results, [])["distinctPodsWithNotFoundManifest"], 1
        )

    def test_auth_404_is_unknown_not_a_missing_manifest(self):
        error = urllib.error.HTTPError(
            "https://example/oauth2/token", 404, "missing", {}, None
        )
        with patch.object(audit.urllib.request, "urlopen", side_effect=error):
            result = audit.check_manifest(
                REGISTRY, "test-only", ("bank-onboarding", DIGEST)
            )
        self.assertEqual(result["status"], "unknown")


if __name__ == "__main__":
    unittest.main()
