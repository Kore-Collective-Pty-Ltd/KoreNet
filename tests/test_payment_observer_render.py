import unittest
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
            ("payments_url", "https://fixture.invalid/mcp"),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                render({**self.config, key: value})
