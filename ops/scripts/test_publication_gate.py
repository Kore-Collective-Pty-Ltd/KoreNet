#!/usr/bin/env python3
"""Unit tests for ops/scripts/publication_gate.py.

Network probes are patched out; the gate logic, evidence handling, program
activation defaults and receipt construction are exercised end to end.
Run: python ops/scripts/test_publication_gate.py
"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publication_gate as pg  # noqa: E402


MANIFEST = {
    "publicationId": "TEST-PUB-001",
    "environment": "PRODUCTION",
    "targets": [
        {"name": "Cards", "host": "card.korenet.cloud", "role": "CARD_CONTROL_AUTHORITY"},
        {"name": "KCM1", "host": "kcm1.korenet.cloud", "role": "PRESENTATION"},
    ],
    "releaseChecklists": [
        {"id": "PUB-01", "name": "Artifact", "required": True,
         "checks": ["SOURCE_COMMIT_RECORDED", "BUILD_ID_RECORDED"]},
        {"id": "PUB-02", "name": "Health", "required": True,
         "checks": ["CARD_DNS_PASS", "CARD_TCP_443_PASS", "CARD_TLS_PASS",
                    "CARD_HTTP_APP_HEALTH_PASS",
                    "KCM1_DNS_PASS", "KCM1_TCP_443_PASS", "KCM1_TLS_PASS",
                    "KCM1_HTTP_APP_HEALTH_PASS",
                    "HOSTNAME_ROUTING_CORRECT_WITH_SHARED_IP_IF_APPLICABLE"]},
        {"id": "PUB-03", "name": "Security", "required": True,
         "checks": ["ENTRA_IDENTITY_PASS"]},
    ],
    "cardProgramActivationChecklist": {
        "defaultUnverifiedProgramState": "PROGRAM_DISABLED",
        "requiredChecks": ["LEGAL_ISSUER_IDENTIFIED", "KORELEDGER_POSTING_VERIFIED"],
    },
    "vaultAndFundingChecklist": {
        "requiredChecks": ["FUNDING_SOURCE_ID_PRESENT"],
    },
    "finalPublicationGate": {
        "requiredReceiptFields": ["releaseId", "sourceCommit", "buildId", "receiptId",
                                  "auditId", "correlationId", "timestamp", "actor",
                                  "verificationOutcome", "rollbackReference"],
        "finalStates": ["GO_LIVE_ACTIVE", "GO_LIVE_PLATFORM_ONLY_PROGRAMS_DISABLED", "NO_GO"],
        "neverInventMissingEvidence": True,
    },
    "knownProgramExceptions": [
        {"program": "GBC-AG-CARDS",
         "state": "PROGRAM_DISABLED_PENDING_EXTERNAL_EVIDENCE",
         "reason": "missing bank acknowledgement"},
    ],
}


def fake_ok(*_args, **_kwargs):
    return pg.result(pg.PASS, "ok", "fake")


def fake_fail(*_args, **_kwargs):
    return pg.result(pg.FAIL, "boom", "fake")


class GateTestBase(unittest.TestCase):
    def setUp(self):
        self._patches = {
            "check_dns": fake_ok,
            "check_tcp_443": fake_ok,
            "check_tls": fake_ok,
            "check_http_health": fake_ok,
            "check_hostname_routing": fake_ok,
            "check_source_commit": fake_ok,
        }
        self._saved = {}
        for name, fn in self._patches.items():
            self._saved[name] = getattr(pg, name)
            setattr(pg, name, fn)
        self._tmp = tempfile.TemporaryDirectory()
        self.manifest_path = os.path.join(self._tmp.name, "manifest.json")
        with open(self.manifest_path, "w") as fh:
            json.dump(MANIFEST, fh)

    def tearDown(self):
        for name, fn in self._saved.items():
            setattr(pg, name, fn)
        self._tmp.cleanup()

    def write_evidence(self, data):
        path = os.path.join(self._tmp.name, "evidence.json")
        with open(path, "w") as fh:
            json.dump(data, fh)
        return path

    def run_gate(self, evidence=None):
        ev_path = self.write_evidence(evidence) if evidence is not None else None
        return pg.evaluate(self.manifest_path, ev_path, "tester", self._tmp.name)


class TestPublicationGate(GateTestBase):
    def test_no_evidence_is_no_go_and_never_invents(self):
        out = self.run_gate()
        self.assertEqual(out["finalState"], "NO_GO")
        pub03 = next(c for c in out["checklists"] if c["id"] == "PUB-03")
        self.assertEqual(pub03["checks"]["ENTRA_IDENTITY_PASS"]["status"], pg.NOT_MEASURED)
        self.assertEqual(pub03["verdict"], pg.FAIL)

    def test_full_evidence_publication_pass_program_active(self):
        evidence = {
            "receipt": {"buildId": "b1", "rollbackReference": "rb1"},
            "checks": {
                "BUILD_ID_RECORDED": {"status": "PASS", "source": "ado"},
                "ENTRA_IDENTITY_PASS": {"status": "PASS", "source": "entra"},
            },
            "programs": {
                "NEW-PROG": {
                    "checks": {
                        "LEGAL_ISSUER_IDENTIFIED": {"status": "PASS"},
                        "KORELEDGER_POSTING_VERIFIED": {"status": "PASS"},
                    },
                    "vaultFunding": {
                        "FUNDING_SOURCE_ID_PRESENT": {"status": "PASS"},
                    },
                },
            },
        }
        out = self.run_gate(evidence)
        self.assertEqual(out["softwarePublication"], "PASS")
        self.assertEqual(out["programs"]["NEW-PROG"]["state"], "PROGRAM_ACTIVE")
        self.assertEqual(
            out["programs"]["GBC-AG-CARDS"]["state"],
            "PROGRAM_DISABLED_PENDING_EXTERNAL_EVIDENCE",
        )
        # mixed active/disabled programs -> not all active -> platform-only state
        self.assertEqual(out["finalState"], "GO_LIVE_PLATFORM_ONLY_PROGRAMS_DISABLED")

    def test_all_programs_active_is_go_live_active(self):
        evidence = {
            "checks": {
                "BUILD_ID_RECORDED": {"status": "PASS"},
                "ENTRA_IDENTITY_PASS": {"status": "PASS"},
            },
            "programs": {
                "P1": {
                    "checks": {
                        "LEGAL_ISSUER_IDENTIFIED": {"status": "PASS"},
                        "KORELEDGER_POSTING_VERIFIED": {"status": "PASS"},
                    },
                    "vaultFunding": {"FUNDING_SOURCE_ID_PRESENT": {"status": "PASS"}},
                },
            },
        }
        # drop the pinned exception for this scenario
        manifest = dict(MANIFEST)
        manifest["knownProgramExceptions"] = []
        with open(self.manifest_path, "w") as fh:
            json.dump(manifest, fh)
        out = self.run_gate(evidence)
        self.assertEqual(out["finalState"], "GO_LIVE_ACTIVE")

    def test_evidence_fail_blocks(self):
        evidence = {"checks": {
            "BUILD_ID_RECORDED": {"status": "PASS"},
            "ENTRA_IDENTITY_PASS": {"status": "FAIL", "detail": "ca policy drift"},
        }}
        out = self.run_gate(evidence)
        self.assertEqual(out["finalState"], "NO_GO")

    def test_network_failure_blocks_publication(self):
        setattr(pg, "check_dns", fake_fail)
        out = self.run_gate()
        self.assertEqual(out["finalState"], "NO_GO")
        pub02 = next(c for c in out["checklists"] if c["id"] == "PUB-02")
        self.assertEqual(pub02["verdict"], pg.FAIL)

    def test_receipt_fields_and_missing_flagging(self):
        evidence = {"checks": {
            "BUILD_ID_RECORDED": {"status": "PASS"},
            "ENTRA_IDENTITY_PASS": {"status": "PASS"},
        }}
        out = self.run_gate(evidence)
        receipt = out["receipt"]
        for field in MANIFEST["finalPublicationGate"]["requiredReceiptFields"]:
            self.assertIn(field, receipt)
        self.assertEqual(receipt["releaseId"], "TEST-PUB-001")
        self.assertEqual(receipt["actor"], "tester")
        self.assertEqual(receipt["verificationOutcome"], out["finalState"])
        # buildId/rollbackReference were not supplied -> flagged, not invented
        self.assertIn("buildId", out["missingReceiptFields"])
        self.assertIn("rollbackReference", out["missingReceiptFields"])


class TestEmitTemplate(unittest.TestCase):
    def test_template_covers_all_nonlive_checks_and_programs(self):
        skel = pg.emit_template(MANIFEST)
        # live checks excluded
        for cid in ("CARD_DNS_PASS", "CARD_TCP_443_PASS", "CARD_TLS_PASS",
                    "CARD_HTTP_APP_HEALTH_PASS", "SOURCE_COMMIT_RECORDED",
                    "HOSTNAME_ROUTING_CORRECT_WITH_SHARED_IP_IF_APPLICABLE"):
            self.assertNotIn(cid, skel["checks"])
        # evidence-required checks included
        self.assertIn("ENTRA_IDENTITY_PASS", skel["checks"])
        self.assertIn("BUILD_ID_RECORDED", skel["checks"])
        # pinned program gets full activation + vault funding skeleton
        prog = skel["programs"]["GBC-AG-CARDS"]
        self.assertIn("LEGAL_ISSUER_IDENTIFIED", prog["checks"])
        self.assertIn("FUNDING_SOURCE_ID_PRESENT", prog["vaultFunding"])
        # every record starts empty -- nothing can pass on a blank template
        for rec in skel["checks"].values():
            self.assertEqual(rec["status"], "")
        for field in ("releaseId", "buildId", "imageDigest",
                      "deploymentRunId", "rollbackReference"):
            self.assertIn(field, skel["receipt"])

    def test_blank_template_evaluates_no_go(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            mpath = os.path.join(tmp.name, "m.json")
            epath = os.path.join(tmp.name, "e.json")
            with open(mpath, "w") as fh:
                json.dump(MANIFEST, fh)
            with open(epath, "w") as fh:
                json.dump(pg.emit_template(MANIFEST), fh)
            saved = {}
            for name in ("check_dns", "check_tcp_443", "check_tls",
                         "check_http_health", "check_hostname_routing",
                         "check_source_commit"):
                saved[name] = getattr(pg, name)
                setattr(pg, name, fake_fail)
            try:
                out = pg.evaluate(mpath, epath, "tester", tmp.name)
            finally:
                for name, fn in saved.items():
                    setattr(pg, name, fn)
            self.assertEqual(out["finalState"], "NO_GO")
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
