"""Offline protocol tests: no estate credentials or runtime calls."""

import importlib.util
import pathlib
import unittest

path = (
    pathlib.Path(__file__).resolve().parents[1]
    / "services/benjii-prime/benjii_mcp_transport.py"
)
spec = importlib.util.spec_from_file_location("benjii_mcp_transport", path)
mcp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mcp)


class BenjiiMcpTests(unittest.TestCase):
    def rpc(self, method, params=None, reads=None):
        return mcp.dispatch_rpc(
            {"jsonrpc": "2.0", "id": "x", "method": method, "params": params or {}},
            reads or {},
        )

    def test_principal_binding(self):
        self.assertFalse(mcp.gateway_principal(None))
        self.assertFalse(
            mcp.gateway_principal(
                {"agent_id": "mcp-sovereign-gateway", "claims": {"sub": "agent:other"}}
            )
        )
        self.assertTrue(
            mcp.gateway_principal(
                {
                    "agent_id": "mcp-sovereign-gateway",
                    "claims": {"sub": "agent:mcp-sovereign-gateway"},
                }
            )
        )

    def test_initialize_and_notifications(self):
        status, result = self.rpc("initialize")
        self.assertEqual(status, 200)
        self.assertEqual(result["result"]["serverInfo"]["name"], "benjii-prime")
        self.assertEqual(
            mcp.dispatch_rpc(
                {"jsonrpc": "2.0", "method": "notifications/initialized"}, {}
            ),
            (202, None),
        )

    def test_allowlist_only(self):
        reads = {
            "benjii_health": lambda: {"ok": True},
            "dispatch": lambda: self.fail("mutation"),
        }
        _, result = self.rpc("tools/list", reads=reads)
        self.assertEqual(
            [t["name"] for t in result["result"]["tools"]], ["benjii_health"]
        )
        _, result = self.rpc("tools/call", {"name": "dispatch"}, reads)
        self.assertIn("error", result)
        _, result = self.rpc("tools/call", {"name": "benjii_health"}, reads)
        self.assertIn("true", result["result"]["content"][0]["text"])

    def test_exact_correlation_and_failed_read(self):
        def unavailable(correlation):
            raise RuntimeError("internal")

        reads = {"benjii_mail_evidence": unavailable}
        _, invalid = self.rpc(
            "tools/call",
            {"name": "benjii_mail_evidence", "arguments": {"correlationId": "wrong"}},
            reads,
        )
        self.assertEqual(invalid["error"]["code"], -32602)
        _, result = self.rpc(
            "tools/call",
            {
                "name": "benjii_mail_evidence",
                "arguments": {"correlationId": "fbd244c6-fcd8-49ae-9356-fb0fd19ad105"},
            },
            reads,
        )
        self.assertTrue(result["result"]["isError"])
        self.assertNotIn("internal", str(result))


if __name__ == "__main__":
    unittest.main()
