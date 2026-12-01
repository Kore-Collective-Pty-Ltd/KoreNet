"""Unit tests for the OMEGA777 Workstream L production validation harness."""

import copy
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "supernode_production_validation.py"
spec = importlib.util.spec_from_file_location("supernode_prod_validation", SCRIPT)
pv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pv)

REGISTRY = pv.registry_validator._load(pv.registry_validator.DEFAULT_REGISTRY)
NOW = datetime(2026, 11, 22, 21, 0, tzinfo=timezone.utc)


def _fetcher(responses=None, default=200, control=400):
    """Offline fetcher: no network. responses maps host -> status."""
    responses = responses or {}
    calls = []

    def fetch(host, path):
        calls.append((host, path))
        status = (
            control
            if host.startswith(pv.CONTROL_LABEL)
            else responses.get(host, default)
        )
        if status is None:
            return {"path": path, "status": None, "error": "TimeoutError: timed out"}
        return {
            "path": path,
            "status": status,
            "bodySha256": f"{host}{path}{status}",
            "tlsVersion": "TLSv1.3",
            "certNotAfter": "2027-02-14T15:40:08Z",
            "certIssuer": "Test CA",
            "hostnameVerified": True,
        }

    fetch.calls = calls
    return fetch


def _node(report, node_id):
    return next(n for n in report["nodes"] if n["id"] == node_id)


class ProductionValidationTests(TestCase):
    def test_static_report_is_never_certified(self):
        report = pv.build_report(REGISTRY)
        self.assertEqual(report["verdict"], "NOT_PRODUCTION_CERTIFIED")
        self.assertEqual(report["hardFailures"], [])

    def test_institutional_acceptance_is_blocked_with_owner(self):
        report = pv.build_report(REGISTRY)
        for node in report["nodes"]:
            acc = node["institutionalAcceptance"]
            self.assertEqual(acc["status"], pv.BLOCKED, node["id"])
            self.assertTrue(acc["owner"] and acc["requirement"], node["id"])
        fnb = _node(report, "SN-BANK-ZA-FNB")["institutionalAcceptance"]
        self.assertEqual(fnb["owner"], "FNB")

    def test_probe_evidence_never_grants_acceptance(self):
        live = pv.run_live_probes(REGISTRY, _fetcher(), NOW)
        report = pv.build_report(REGISTRY, live)
        self.assertTrue(
            all(
                n["institutionalAcceptance"]["status"] == pv.BLOCKED
                for n in report["nodes"]
            )
        )
        self.assertEqual(report["verdict"], "NOT_PRODUCTION_CERTIFIED")

    def test_bank_acceptance_needs_bank_authority(self):
        reg = copy.deepcopy(REGISTRY)
        node = next(n for n in reg["nodes"] if n["id"] == "SN-BANK-ZA-FNB")
        node["evidence"].append(
            {"kind": "PRODUCTION_ACCEPTANCE", "authority": "OPERATOR", "ref": "x"}
        )
        self.assertEqual(pv.institutional_acceptance(node)["status"], pv.BLOCKED)
        node["evidence"] += [
            {"kind": "PRODUCTION_ACCEPTANCE", "authority": "BANK", "ref": "x"},
            {"kind": "INSTITUTION_AGREEMENT", "authority": "BANK", "ref": "x"},
        ]
        self.assertEqual(pv.institutional_acceptance(node)["status"], pv.PASS)

    def test_live_probes_are_get_only_and_scoped_to_registry(self):
        fetch = _fetcher()
        live = pv.run_live_probes(REGISTRY, fetch, NOW)
        hosts = set(pv.registry_hosts(REGISTRY)) | {live["controlHost"]}
        self.assertTrue(all(h in hosts for h, _ in fetch.calls))
        self.assertTrue(live["method"].startswith("HTTPS GET only"))
        report = pv.build_report(REGISTRY, live)
        scope = next(c for c in report["checks"] if c["check"] == "LIVE-PROBE-SCOPE")
        self.assertEqual(scope["result"], pv.PASS)

    def test_out_of_scope_probe_is_a_hard_failure(self):
        live = pv.run_live_probes(REGISTRY, _fetcher(), NOW)
        live["probes"].append({"host": "example.com", "path": "/", "status": 200})
        report = pv.build_report(REGISTRY, live)
        self.assertIn("LIVE-PROBE-SCOPE", [f["check"] for f in report["hardFailures"]])

    def test_catch_all_response_is_not_reachability(self):
        live = pv.run_live_probes(REGISTRY, _fetcher(default=400), NOW)
        report = pv.build_report(REGISTRY, live)
        e2e = _node(report, "SN-CORE-KOREID")["endToEnd"]
        self.assertEqual(e2e["verdict"], pv.CATCH_ALL)
        self.assertEqual(e2e["result"], pv.FAIL)
        self.assertIn("LIVE_HTTP", _node(report, "SN-CORE-KOREID")["registryDrift"])

    def test_unclaimed_host_answering_is_reported_as_drift(self):
        registry = copy.deepcopy(REGISTRY)
        mirror_node = _node(registry, "SN-AI-BENJII-MIRROR")
        mirror_node["status"] = "UNCLAIMED"
        mirror_node["blockers"] = [
            {"owner": "Engineering", "requirement": "Claim the host"}
        ]
        live = pv.run_live_probes(registry, _fetcher(), NOW)
        mirror = _node(pv.build_report(registry, live), "SN-AI-BENJII-MIRROR")
        self.assertIn("UNCLAIMED", mirror["registryDrift"])

    def test_timeouts_fail_end_to_end(self):
        live = pv.run_live_probes(
            REGISTRY, _fetcher({"vaults.korenet.cloud": None}), NOW
        )
        node = _node(pv.build_report(REGISTRY, live), "SN-TREASURY-KOREVAULTS")
        self.assertEqual(node["endToEnd"]["verdict"], pv.FAILED)
        tls = next(c for c in node["security"] if c["check"] == "SEC-TLS")
        self.assertEqual(tls["result"], pv.NOT_RUN)

    def test_expiring_certificate_fails_tls_check(self):
        fetch = _fetcher()

        def expiring(host, path):
            r = fetch(host, path)
            r["certNotAfter"] = "2026-11-30T00:00:00Z"
            return r

        live = pv.run_live_probes(REGISTRY, expiring, NOW)
        node = _node(pv.build_report(REGISTRY, live), "SN-CORE-KOREID")
        tls = next(c for c in node["security"] if c["check"] == "SEC-TLS")
        self.assertEqual(tls["result"], pv.FAIL)

    def test_inline_secret_is_a_hard_failure(self):
        reg = copy.deepcopy(REGISTRY)
        reg["nodes"][0]["notes"] = "client_secret: " + "x" * 32  # synthetic, not a key
        report = pv.build_report(reg)
        self.assertIn(
            "SEC-NO-INLINE-SECRETS", [f["check"] for f in report["hardFailures"]]
        )

    def test_missing_governance_block_is_a_hard_failure(self):
        node = copy.deepcopy(next(n for n in REGISTRY["nodes"] if n.get("agent")))
        node["agent"] = "README.md"
        self.assertEqual(pv._governance_check(node, ROOT)["result"], pv.FAIL)

    def test_external_identity_stays_blocked(self):
        report = pv.build_report(REGISTRY)
        node = _node(report, "SN-AI-GENERAL-BENJII-EXTERNAL")
        ident = next(
            c for c in node["security"] if c["check"] == "SEC-EXTERNAL-IDENTITY"
        )
        self.assertEqual(ident["result"], pv.BLOCKED)
        self.assertEqual(node["certification"], "NOT_CERTIFIED")

    def test_candidate_evidence_validates_against_registry_rules(self):
        live = pv.run_live_probes(REGISTRY, _fetcher(), NOW)
        report = pv.build_report(REGISTRY, live)
        reg = copy.deepcopy(REGISTRY)
        by_id = {n["id"]: n for n in reg["nodes"]}
        for cand in pv.candidate_evidence(report):
            by_id[cand["node"]].setdefault("evidence", []).append(cand["evidence"])
        self.assertEqual(pv.registry_validator.validate(reg), [])

    def test_committed_pack_matches_committed_evidence(self):
        evidence = pv.latest_live_evidence()
        self.assertIsNotNone(evidence)
        live = json.loads(evidence.read_text(encoding="utf-8"))
        stamp = live["observedAt"][:10]
        md = pv.PACK_DIR / f"PRODUCTION-VALIDATION-{stamp}.md"
        self.assertTrue(md.exists())
        self.assertIn("NOT_PRODUCTION_CERTIFIED", md.read_text(encoding="utf-8"))

    def test_inline_secret_in_credential_field_is_detected(self):
        node = {"id": "SN-X", "client_secret": "y" * 32}  # synthetic, not a key
        self.assertEqual(pv._secret_check(node)["result"], pv.FAIL)

    def test_invalid_registry_reports_instead_of_crashing(self):
        reg = copy.deepcopy(REGISTRY)
        reg["nodes"][0]["status"] = "NOT_A_STATUS"
        report = pv.build_report(reg)
        self.assertEqual(report["hardFailures"][0]["check"], "REGISTRY-VALID")
        self.assertEqual(report["summary"], {"nodes": 0})

    def test_transport_failures_are_not_catch_all(self):
        fetch = _fetcher({"koreid.korenet.cloud": None}, control=None)
        live = pv.run_live_probes(REGISTRY, fetch, NOW)
        node = _node(pv.build_report(REGISTRY, live), "SN-CORE-KOREID")
        self.assertEqual(node["endToEnd"]["verdict"], pv.FAILED)
