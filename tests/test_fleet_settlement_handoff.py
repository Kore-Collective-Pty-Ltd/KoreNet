"""Exercise the shared SDK against a loopback, client-authenticated route only."""
import hashlib
import json
import os
import ssl
import subprocess
import tempfile
import threading
import unittest
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import yaml

from services.shared.treasury_ops_sdk import TreasuryOpsClient
from unified_settlement.native_policy import resolve_native_route

ROOT = Path(__file__).resolve().parents[1]


class Route(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        q = parse_qs(urlsplit(self.path).query)
        self.server.observed.append((self.headers["x-kore-agent-id"], self.connection.version(),
                                     self.headers["X-Correlation-ID"], self.path,
                                     bool(self.headers["x-kore-lick-signature"] and
                                          self.headers["Authorization"] and self.headers["X-Tenant-Id"])))
        result = resolve_native_route(q["rail"][0], settlementMode=q["mode"][0],
                                      policyRevision=q["policyRevision"][0])
        self.send_response(self.server.code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({**result, **self.server.override}).encode())


class FleetTransport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shared = yaml.safe_load((ROOT / "config/fleet/hybrid-shared-contract.option3.yaml").read_text())
        contract = shared["sharedCore"]["settlementHandoff"]
        cls.registry = json.loads((ROOT / contract["registry"]).read_text())
        policy = json.loads((ROOT / contract["policy"]).read_text())
        raw = json.dumps(policy, sort_keys=True, separators=(",", ":"))
        cls.rev = hashlib.sha256(raw.encode()).hexdigest()[:12]
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cert, key = [str(Path(tmp.name) / name) for name in ("cert.pem", "key.pem")]
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost",
                        "-keyout", key, "-out", cert], check=True, capture_output=True)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        ctx.load_verify_locations(cafile=cert)
        ctx.verify_mode = ssl.CERT_REQUIRED
        server = cls.server = HTTPServer(("127.0.0.1", 0), Route)
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
        server.observed = []
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(server.shutdown)
        cls.origin = f"https://localhost:{server.server_port}"
        env = patch.dict(os.environ, KORENET_NATIVE_POLICY=raw, KORENET_TENANT_ID=str(uuid.uuid4()),
                         KORENET_NATIVE_ROUTE_ORIGIN=cls.origin, KORENET_FLEET_CA_FILE=cert,
                         KORENET_FLEET_CERT_FILE=cert, KORENET_FLEET_KEY_FILE=key)
        env.start()
        cls.addClassCleanup(env.stop)

    def setUp(self):
        self.server.code = 200
        self.server.override = {}
        self.server.observed.clear()
        self.corr = str(uuid.uuid4())
        self.client = TreasuryOpsClient(agent_id="fixture", jwt_token="fixture", lick_key="fixture")

    def request(self, **options):
        return self.client.settlement_handoff("STL-local-test", correlation_id=self.corr,
                                              policy_revision=self.rev, **options)

    def test_all_remote_mcp_bindings_inherit_mesh_transport(self):
        manifest = json.loads((ROOT / "infra/mcp-watchdog/agent-mcp-integration.json").read_text())
        core = manifest["sharedCore"]
        self.assertEqual(core["applyToAgents"], "all")
        self.assertEqual(json.loads((ROOT / core["registry"]).read_text()), self.registry)
        mesh = yaml.safe_load((ROOT / "config/fleet/quantum-sovereign-mesh-topology.option3.yaml").read_text())
        mtls = mesh["fleet"]["posture"]["identity"]["mutualTls"]
        self.assertTrue(mtls["enabled"] and mtls["required"])
        self.assertEqual(core["transport"]["minimumTlsVersion"], mtls["minTlsVersion"])
        self.assertTrue(core["transport"]["clientCertRequired"] and core["transport"]["verifyHostname"])
        self.assertFalse(core["transport"]["followRedirects"])
        for name, server in manifest["mcpServers"].items():
            for key in ("url", "healthEndpoint"):
                if key in server:
                    endpoint = urlsplit(server[key])
                    self.assertEqual(endpoint.scheme, "https", name)
                    self.assertTrue(endpoint.hostname and endpoint.username is None, name)

    def test_all_registry_names_with_fixture_credentials(self):
        names = {record["folder"] for record in self.registry["agents"]}
        self.assertEqual(len(names), self.registry["agentCount"])
        self.assertTrue(names)
        for name in sorted(names):
            self.client = TreasuryOpsClient(agent_id=name, jwt_token="fixture", lick_key="fixture")
            self.corr = str(uuid.uuid4())
            result = self.request(mode="slt")
            self.assertEqual(result["reference"], "STL-local-test")
            self.assertEqual(result["settlementMode"], "slt")
            self.assertFalse(result["submitted"] or result["settled"])
            agent, tls, corr, path, signed = self.server.observed[-1]
            self.assertEqual((agent, tls, corr, signed), (name, "TLSv1.3", self.corr, True))
            self.assertNotIn("STL-local-test", path)
        self.assertEqual(len(self.server.observed), len(names))

    def test_default_and_fail_closed(self):
        self.assertEqual(self.request()["settlementMode"], "unified")
        for override in [{"submitted": True}, {"settled": True}, {"revision": "other"},
                         {"scope": "bank"}, {"combination": {}}, {"nextTool": "unknown"}]:
            self.server.override = override
            with self.assertRaisesRegex(ValueError, "ROUTE_MISMATCH"):
                self.request(mode="slt")
        self.server.code = 302
        with self.assertRaisesRegex(RuntimeError, "UNAVAILABLE_302"):
            self.request()

    def test_reject_bad_identity_transport_and_selectors(self):
        with self.assertRaises(ValueError):
            self.request(mode="stl")
        with self.assertRaises(ValueError):
            self.client.settlement_handoff("STL-../test", correlation_id=self.corr, policy_revision=self.rev)
        with patch.dict(os.environ, KORENET_NATIVE_ROUTE_ORIGIN="http://localhost"):
            with self.assertRaises(ValueError):
                self.request()
        with patch.dict(os.environ, KORENET_NATIVE_ROUTE_ORIGIN=self.origin.replace("localhost", "127.0.0.1")):
            with self.assertRaises(ssl.SSLCertVerificationError):
                self.request()
        with patch.dict(os.environ, KORENET_FLEET_CERT_FILE="missing-fixture.pem"):
            with self.assertRaises(OSError):
                self.request()
        self.client.jwt_token = None
        with self.assertRaisesRegex(ValueError, "IDENTITY_REQUIRED"):
            self.request()
        self.assertFalse(self.server.observed)
