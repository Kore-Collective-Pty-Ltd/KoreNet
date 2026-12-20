import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "configure", Path(__file__).parents[1] / "scripts/configure-secretless-oauth.py"
)
configure = importlib.util.module_from_spec(spec)
spec.loader.exec_module(configure)


class FederationTests(unittest.TestCase):
    def run_plan(self, apply=False, active_tenant=None, state=None):
        state = (
            state
            if state is not None
            else {
                "credentials": [],
                "redirects": ["https://existing.example/cb"],
                "calls": [],
            }
        )

        def az(*args):
            state["calls"].append(args)
            if args[:2] == ("account", "show"):
                return {
                    "tenantId": (
                        active_tenant
                        if len(args) == 2 and active_tenant
                        else configure.TENANT
                    )
                }
            if args[:2] == ("aks", "show"):
                return {
                    "oidcIssuerProfile": {"issuerUrl": "https://oidc.example/aks/"},
                    "securityProfile": {"workloadIdentity": {"enabled": True}},
                }
            if args[:3] == ("ad", "app", "show"):
                return {
                    "id": "app-object-id",
                    "web": {"redirectUris": state["redirects"]},
                }
            if args[:4] == ("ad", "app", "federated-credential", "list"):
                return state["credentials"]
            if args[:4] == ("ad", "app", "federated-credential", "create"):
                state["credentials"].append(json.loads(Path(args[-1][1:]).read_text()))
                return state["credentials"][-1]
            if args[:3] == ("ad", "app", "update"):
                state["redirects"] = list(args[args.index("--web-redirect-uris") + 1 :])
                return None
            raise AssertionError(args)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "config.json"
            argv = [
                "configure",
                "--subscription",
                "sub",
                "--aks-resource-group",
                "rg",
                "--aks-name",
                "aks",
                "--redirect-uri",
                "https://chatgpt.com/connector/oauth/exact",
                "--output-config",
                str(output),
            ]
            if apply:
                argv.append("--apply")
            with (
                patch.object(configure, "az", side_effect=az),
                patch("sys.argv", argv),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                configure.main()
            config = json.loads(output.read_text())
            self.assertEqual(config["metadata"]["namespace"], "korenet-copilot")
        return state

    def test_default_only_plans(self):
        state = self.run_plan()
        self.assertFalse(
            any("create" in call or "update" in call for call in state["calls"])
        )

    def test_apply_is_idempotent_and_preserves_existing_callbacks(self):
        state = self.run_plan(apply=True)
        self.run_plan(apply=True, state=state)
        self.assertEqual(len(state["credentials"]), 1)
        self.assertEqual(state["credentials"][0]["subject"], configure.SUBJECT)
        self.assertIn("https://existing.example/cb", state["redirects"])
        self.assertIn(
            "https://mcp-sovereign.korenet.cloud/auth/callback", state["redirects"]
        )
        self.assertFalse(
            any(
                "role" in call or "reset" in call or "secret" in call
                for call in state["calls"]
            )
        )

    def test_wrong_active_tenant_fails_before_app_mutation(self):
        with self.assertRaisesRegex(RuntimeError, "Active Azure CLI tenant"):
            self.run_plan(apply=True, active_tenant="wrong-tenant")


if __name__ == "__main__":
    unittest.main()
