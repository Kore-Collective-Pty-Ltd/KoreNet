import unittest
from pathlib import Path

import yaml
from uuid import uuid4

from Scripts.render_payment_observer import render


class PaymentObserverRenderTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "payments_image": "korenetsacr.azurecr.io/mcp/payments@sha256:" + "a" * 64,
            "gateway_image": "korenetsacr.azurecr.io/mcp/sovereign-gateway@sha256:" + "b" * 64,
            "payments_client_id": str(uuid4()),
            "api_scope": "api://" + str(uuid4()) + "/transfers.read",
            "payments_url": "https://fixture.korenet-copilot.svc.cluster.local/mcp",
            "api_url": "https://fixture.korenet.svc.cluster.local",
        }

    def test_preserves_limits_and_binds_identical_audiences(self):
        observer, gateway = render(self.config)
        env = []
        for doc in (observer, gateway):
            spec = doc["spec"]
            self.assertEqual(spec["replicas"], 2)
            self.assertEqual(spec["strategy"]["rollingUpdate"]["maxUnavailable"], 0)
            container = spec["template"]["spec"]["containers"][0]
            env.append({e["name"]: e.get("value") for e in container["env"]})
        self.assertNotIn("KORENET_API_BEARER", env[0])
        self.assertEqual(env[0]["KORENET_API_BASE_URL"], self.config["api_url"])
        self.assertEqual(env[0]["KORENET_API_INTERNAL_URL"], self.config["api_url"])
        self.assertEqual(env[0]["KORENET_USE_CLUSTER_INTERNAL"], "false")
        self.assertEqual(env[0]["PAYMENTS_MCP_CLIENT_ID"], env[1]["PAYMENTS_MCP_CLIENT_ID"])
        self.assertEqual(env[0]["PAYMENTS_GATEWAY_CLIENT_ID"], env[1]["ENTRA_CLIENT_ID"])
        self.assertEqual(env[0]["ENTRA_TENANT_ID"], env[1]["ENTRA_TENANT_ID"])
        self.assertEqual(env[1]["FLEET_MCP_PAYMENTS_URL"], self.config["payments_url"])

    def test_rejects_unpinned_images_confused_audiences_and_wrong_routes(self):
        for key, value in [
            ("payments_image", self.config["gateway_image"]),
            ("gateway_image", "latest"),
            ("api_scope", "api://" + self.config["payments_client_id"] + "/transfers.read"),
            ("api_scope", "api://fixture/transfers.write"),
            ("api_url", "http://fixture.korenet.cloud"),
            ("api_url", "https://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080"),
            ("payments_url", "https://fixture.invalid/mcp"),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                render({**self.config, key: value})

    def test_base_manifest_uses_shared_tls_origin_without_legacy_bearer(self):
        root = Path(__file__).resolve().parents[1] / "deploy/k8s"
        with (root / "mcp-payments/deployment.yaml").open() as f:
            observer = next(d for d in yaml.safe_load_all(f) if d["kind"] == "Deployment")
        env = {item["name"]: item for item in observer["spec"]["template"]["spec"]["containers"][0]["env"]}
        ref = env["KORENET_API_BASE_URL"]["valueFrom"]["configMapKeyRef"]
        with (root / "configmaps/mcp-config.yaml").open() as f:
            common = next(d for d in yaml.safe_load_all(f) if d and d["metadata"]["name"] == ref["name"])
        self.assertTrue(common["data"][ref["key"]].startswith("https://"))
        self.assertNotIn("KORENET_API_BEARER", env)
        self.assertEqual(env["KORENET_API_INTERNAL_URL"]["value"], "$(KORENET_API_BASE_URL)")
        self.assertEqual(env["KORENET_USE_CLUSTER_INTERNAL"]["value"], "false")

    def test_versioned_read_paths_share_execution_ingress(self):
        root = Path(__file__).resolve().parents[1]
        path = root / "Infrastructure/k8s/ingress/api-sovereign-csharp-routes.yaml"
        ingress = yaml.safe_load(path.read_text(encoding="utf-8"))
        routes = [p for rule in ingress["spec"]["rules"] if rule["host"] == "api.korenet.cloud"
                  for p in rule["http"]["paths"] if p["path"] == "/api/v1/payment"]
        self.assertEqual(len(routes), 1)
        self.assertEqual(routes[0]["pathType"], "Prefix")
        self.assertEqual(routes[0]["backend"]["service"]["name"], "korenet-korenet-api")
        controller = root / "KoreNet.API/Controllers/PostSettlementEvidenceReadController.cs"
        code = controller.read_text(encoding="utf-8")
        for suffix in ("{koreId}/read-access", "{koreId}/status", "{koreId}/history",
                       "{koreId}/evidences", "search/uetr/{uetr}"):
            self.assertIn('[HttpGet("/api/v1/payment/observer/' + suffix + '")]', code)
            self.assertIn('[HttpGet("' + suffix + '")]', code)
        self.assertIn('[Authorize(Policy = "TransfersRead")]', code)
        self.assertNotIn("[AllowAnonymous]", code)

    def test_observer_entra_authentication_is_isolated_to_scoped_reads(self):
        root = Path(__file__).resolve().parents[1]
        controller = (root / "KoreNet.API/Controllers/PostSettlementEvidenceReadController.cs").read_text(encoding="utf-8")
        program = (root / "KoreNet.API/Program.cs").read_text(encoding="utf-8")
        self.assertIn('AuthenticationSchemes = "Bearer," + KoreNet.API.Authorization.PaymentObserverAuthorization.Scheme', controller)
        self.assertIn('.AddJwtBearer(KoreNet.API.Authorization.PaymentObserverAuthorization.Scheme', program)
        self.assertIn('builder.Configuration["PAYMENTS_OBSERVER_CLIENT_ID"]', program)
        self.assertIn('options.AddPolicy("TransfersRead", p => p.RequireClaim("permission", "transfers.read"))', program)
