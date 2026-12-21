"""Offline checks for the control-plane policy, FastAPI and member routing."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api import unified_settlement_router as api
from unified_settlement import korenet_wiring
from unified_settlement.native_policy import NativePolicyError, resolve_native_route

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "config/native-settlement/native-routing.json"
BASE = "/api/unified-settlement"


class NativePolicyTests(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(SOURCE.read_text())
        self.raw = json.dumps(self.doc, sort_keys=True, separators=(",", ":"))
        env = patch.dict(os.environ, KORENET_NATIVE_POLICY=self.raw)
        env.start()
        self.addCleanup(env.stop)
        app = FastAPI()
        app.include_router(api.unified_settlement_router)
        self.client = TestClient(app)

    def test_namespace_projections(self):
        suffix = hashlib.sha256(self.raw.encode()).hexdigest()[:12]
        for file, ns in [
            ("deploy/k8s/mcp-sovereign-gateway/deployment.yaml", "korenet-copilot"),
            (
                "Infrastructure/k8s/korenet-infrastructure-fastapi-default.yaml",
                "default",
            ),
            ("Infrastructure/k8s/korenet-infrastructure-fastapi.yaml", "korenet"),
        ]:
            docs = list(yaml.safe_load_all((ROOT / file).read_text()))
            cm = next(d for d in docs if d and d["kind"] == "ConfigMap")
            dep = next(d for d in docs if d and d["kind"] == "Deployment")
            self.assertEqual(dep["metadata"]["namespace"], ns)
            self.assertEqual(cm["metadata"]["namespace"], ns)
            self.assertIs(cm["immutable"], True)
            self.assertEqual(cm["data"], {"policy.json": self.raw})
            self.assertEqual(cm["metadata"]["name"], "korenet-native-routing-" + suffix)
            env = dep["spec"]["template"]["spec"]["containers"][0]["env"]
            refs = [
                e["valueFrom"]["configMapKeyRef"]
                for e in env
                if e["name"] == "KORENET_NATIVE_POLICY"
            ]
            self.assertEqual(
                refs,
                [
                    {
                        "key": "policy.json",
                        "name": cm["metadata"]["name"],
                        "optional": False,
                    }
                ],
            )

    def test_handoff_is_not_a_bank_dispatch(self):
        with patch.object(
            api, "_engine_instance", side_effect=AssertionError("engine invoked")
        ):
            for rail in [
                "usettl",
                "USettle",
                "Unified Settlement",
                "Universal-Settlement",
                "unified",
            ]:
                result = self.client.post(
                    BASE + "/example/select-route", json={"rail": rail}
                )
                self.assertEqual(result.status_code, 200)
                self.assertEqual(
                    result.json()["combination"], self.doc["allowedCombinations"][0]
                )
                self.assertFalse(result.json()["submitted"])
                self.assertFalse(result.json()["settled"])
            check = self.client.get(BASE + "/native-route", params={"rail": "usettl"})
            self.assertEqual(
                check.json()["revision"],
                hashlib.sha256(self.raw.encode()).hexdigest()[:12],
            )
            self.assertEqual(
                self.client.get(
                    BASE + "/native-route?rail=USETTL&mode=slt"
                ).status_code,
                422,
            )
            for endpoint in ("/orchestrate", "/ingest", "/example/submit"):
                response = self.client.post(
                    BASE + endpoint, json={"rail": "USETTL", "submit": True}
                )
                self.assertEqual(response.status_code, 409)

    def test_conflicts_never_reach_engine(self):
        with patch.object(
            api, "_engine_instance", side_effect=AssertionError("bank fallback")
        ):
            for extra in [
                {"network": "SWIFT"},
                {"engine": "USETTL"},
                {"policyRevision": "old"},
                {"mode": "slt"},
                {"settlementMode": "dlt-broadcast"},
                {"rail": "SWIFT"},
            ]:
                res = self.client.post(
                    BASE + "/test/select-route?rail=USETTL", json=extra
                )
                self.assertEqual(res.status_code, 422)
            self.assertEqual(
                self.client.post(
                    BASE + "/test/select-route?rail=USETTL&bridge_id=x"
                ).status_code,
                422,
            )
            self.assertEqual(
                self.client.post(BASE + "/test/select-route?rail=UNKNOWN").status_code,
                422,
            )

    def test_deny_bad_or_absent_policy(self):
        for value in ("", "{", "{}", '{"version":1}', "null"):
            os.environ["KORENET_NATIVE_POLICY"] = value
            with self.assertRaisesRegex(NativePolicyError, "INVALID"):
                resolve_native_route("usettl")
        self.doc["definitions"][0]["aliases"].append("SWIFT")
        os.environ["KORENET_NATIVE_POLICY"] = json.dumps(self.doc)
        with self.assertRaisesRegex(NativePolicyError, "INVALID"):
            resolve_native_route("usettl")

    def test_allowlist_is_exact(self):
        self.doc["allowedCombinations"][0]["mode"] = "slt"
        os.environ["KORENET_NATIVE_POLICY"] = json.dumps(self.doc)
        self.assertEqual(
            resolve_native_route("usettl", settlementMode="slt")["combination"]["mode"],
            "slt",
        )
        with self.assertRaisesRegex(NativePolicyError, "DENIED"):
            resolve_native_route("usettl")
        self.doc["definitions"][2]["enabled"] = False
        os.environ["KORENET_NATIVE_POLICY"] = json.dumps(self.doc)
        with self.assertRaisesRegex(NativePolicyError, "DISABLED"):
            resolve_native_route("usettl", settlementMode="slt")

    def test_no_swift_default_for_unknown_member_routes(self):
        members = [
            {"bic": "TESTZZ00", "routes": routes}
            for routes in (None, [], ["USETTL"], ["EFT"])
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "roots.json"
            path.write_text(json.dumps({"members": members}))
            with patch.object(korenet_wiring, "_MEMBER_ROOTS_PATH", str(path)):
                self.assertEqual(
                    [r.routes for r in korenet_wiring._member_bank_roots()], [["EFT"]]
                )
