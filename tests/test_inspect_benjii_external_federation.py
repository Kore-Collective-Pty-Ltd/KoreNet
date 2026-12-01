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
        self.assertEqual(len(output["endpoints"]), len(inspector.HOSTS))
        self.assertEqual(output["endpoints"][0]["paths"], [])
        self.assertEqual(output["endpoints"][0]["route_classification"], "NOT_PROBED")
        self.assertEqual(
            output["original_koreai_general_benjii"]["federation_status"],
            "NOT_VERIFIED",
        )


class _FakeResponse:
    def __init__(self, status, content_type):
        self.status = status
        self.headers = {"Content-Type": content_type}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class BenjiiInspectorWildcardTests(TestCase):
    def test_hosts_cover_real_control_plane_and_koreai_routes(self):
        for host in (
            "benjii-prime.korenet.cloud",
            "benjiiprime.korenet.cloud",
            "koreai-integration.korenet.cloud",
            "ai.korenet.cloud",
        ):
            self.assertIn(host, inspector.HOSTS)

    def test_control_host_is_random_under_wildcard_zone(self):
        first, second = inspector.control_host(), inspector.control_host()
        self.assertNotEqual(first, second)
        self.assertTrue(first.endswith(".korenet.cloud"))
        self.assertNotIn(first, inspector.HOSTS)

    def test_route_matching_control_is_unclaimed(self):
        control = [
            {"path": p, "http_status": 400, "result": "OTHER_HTTP_RESPONSE"}
            for p in inspector.PATHS
        ]
        live = [dict(row) for row in control]
        live[1] = {"path": "/health", "http_status": 200, "result": "HTTP_REACHABLE"}
        self.assertEqual(
            inspector.route_classification(control, control),
            "UNCLAIMED_MATCHES_WILDCARD_CONTROL",
        )
        self.assertEqual(
            inspector.route_classification(live, control), "DISTINCT_FROM_CONTROL"
        )
        self.assertEqual(
            inspector.route_classification(live, []), "CONTROL_UNAVAILABLE"
        )

    def test_network_failures_are_inconclusive_not_unclaimed(self):
        failed = [
            {"path": p, "http_status": None, "result": "NETWORK_OR_TLS_ERROR"}
            for p in inspector.PATHS
        ]
        control = [
            {"path": p, "http_status": 400, "result": "OTHER_HTTP_RESPONSE"}
            for p in inspector.PATHS
        ]
        self.assertEqual(
            inspector.route_classification(failed, failed), "CONTROL_UNAVAILABLE"
        )
        self.assertEqual(
            inspector.route_classification(failed, control),
            "INCONCLUSIVE_PROBE_FAILED",
        )

    @patch.object(inspector, "build_opener")
    def test_html_agent_card_is_spa_fallback_not_discovery(self, build_opener):
        build_opener.return_value.open.return_value = _FakeResponse(
            200, "text/html; charset=utf-8"
        )
        row = inspector.probe_http(
            "gadget.korenet.cloud", "/.well-known/agent-card.json", 1
        )
        self.assertEqual(row["result"], "HTML_FALLBACK_NOT_JSON")
        self.assertEqual(row["content_type"], "text/html")

    @patch.object(inspector, "build_opener")
    def test_json_agent_card_is_reachable(self, build_opener):
        build_opener.return_value.open.return_value = _FakeResponse(
            200, "application/json"
        )
        row = inspector.probe_http("x.example", "/.well-known/agent-card.json", 1)
        self.assertEqual(row["result"], "HTTP_REACHABLE")

    @patch.object(
        inspector,
        "probe_dns",
        return_value={"status": "RESOLVED", "address_count": 1},
    )
    @patch.object(inspector, "probe_http")
    def test_report_includes_wildcard_control(self, probe_http, _):
        probe_http.side_effect = lambda host, path, timeout: {
            "path": path,
            "http_status": 400,
            "result": "OTHER_HTTP_RESPONSE",
        }
        output = inspector.report(timeout=1, kubernetes=False)
        self.assertIn("wildcard_control", output)
        self.assertEqual(
            {e["route_classification"] for e in output["endpoints"]},
            {"UNCLAIMED_MATCHES_WILDCARD_CONTROL"},
        )
        self.assertEqual(
            output["original_koreai_general_benjii"]["federation_status"],
            "NOT_VERIFIED",
        )
