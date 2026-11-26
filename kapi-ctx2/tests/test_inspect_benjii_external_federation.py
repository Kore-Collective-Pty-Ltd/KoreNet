"""Unit tests for the read-only external Benjii federation inspector."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "Scripts"
    / "inspect_benjii_external_federation.py"
)
spec = importlib.util.spec_from_file_location("benjii_inspector", SCRIPT)
inspector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inspector)


class BenjiiInspectorTests(TestCase):
    def test_http_classification_does_not_claim_federation(self):
        self.assertEqual(inspector.classify_status(200), "HTTP_REACHABLE")
        self.assertEqual(inspector.classify_status(401), "AUTH_REQUIRED_OR_DENIED")
        self.assertEqual(inspector.classify_status(404), "PATH_NOT_FOUND")
        self.assertEqual(inspector.classify_status(503), "UPSTREAM_ERROR")

    def test_named_host_includes_unhyphenated_benjiimirror(self):
        self.assertEqual(inspector.HOSTS[0], "benjiimirror.korenet.cloud")
        self.assertNotIn("benjii-mirror.korenet.cloud", inspector.HOSTS)

    @patch.object(inspector.shutil, "which", return_value="/bin/kubectl")
    @patch.object(inspector.subprocess, "run")
    def test_kubernetes_inventory_redacts_values(self, run, _):
        data = {
            "items": [
                {
                    "kind": "Deployment",
                    "metadata": {"name": "benjii-mirror", "namespace": "default"},
                    "spec": {
                        "template": {
                            "spec": {
                                "containers": [
                                    {
                                        "env": [
                                            {
                                                "name": "KOREAI_ENDPOINT",
                                                "value": "https://private.example",
                                            },
                                            {
                                                "name": "KOREAI_SECRET",
                                                "value": "SUPER_SECRET_NEVER_PRINT",
                                            },
                                        ]
                                    }
                                ]
                            }
                        }
                    },
                }
            ]
        }
        run.return_value = SimpleNamespace(
            returncode=0, stdout=json.dumps(data), stderr=""
        )
        output = inspector.inspect_kubernetes()
        raw = json.dumps(output)
        self.assertEqual(output["status"], "INVENTORIED")
        self.assertIn("KOREAI_ENDPOINT", raw)
        self.assertNotIn("SUPER_SECRET_NEVER_PRINT", raw)
        self.assertNotIn("https://private.example", raw)

    @patch.object(inspector.shutil, "which", return_value=None)
    def test_kubernetes_missing_kubectl_is_not_success(self, _):
        self.assertEqual(inspector.inspect_kubernetes()["status"], "NOT_AVAILABLE")

    @patch.object(
        inspector,
        "probe_dns",
        return_value={"status": "UNRESOLVED", "error_kind": "gaierror"},
    )
    def test_unresolved_dns_is_inconclusive_not_false_federation(self, _):
        output = inspector.report(timeout=1, kubernetes=False)
        self.assertEqual(len(output["endpoints"]), 3)
        self.assertEqual(output["endpoints"][0]["paths"], [])
        self.assertEqual(
            output["original_koreai_general_benjii"]["federation_status"],
            "NOT_VERIFIED",
        )
