"""Contract/security tests for one master USETTL policy plane with seven bank terms."""
import copy
import importlib.util
import json
import pathlib
import sys
import unittest
from http.client import HTTPConnection
from threading import Thread
from http.server import ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[1]
SERVICE = ROOT / "services" / "usettl-control-plane"
sys.path.insert(0, str(SERVICE))
from control_plane import USETTLControlPlane, ControlPlaneConfigError
from server import make_handler

PAIRINGS = json.loads((ROOT / "config/onboarding/usettl-five-institution-prepared-pairings.v1.json").read_text())
TERMS = json.loads((ROOT / "config/onboarding/usettl-control-plane-bank-terms.v1.json").read_text())


class MasterControlPlaneTests(unittest.TestCase):
    def setUp(self):
        self.plane = USETTLControlPlane(PAIRINGS, TERMS)

    def request(self, name, op, **extra):
        return self.plane.evaluate({
            "institutionId": name, "operation": op,
            "correlationId": "TEST-1", **extra,
        })

    def test_seven_unique_distinct_terms(self):
        rows = self.plane.list_institutions()["institutions"]
        self.assertEqual(len(rows), 7)
        self.assertEqual(len(set(x["pairingId"] for x in rows)), 7)
        self.assertEqual(len(set(x["institutionId"] for x in rows)), 7)
        self.assertFalse(self.plane.list_institutions()["financialExecutionEnabled"])

    def test_all_financial_actions_fail_closed(self):
        for inst in TERMS["institutions"]:
            for operation in TERMS["financialOperations"]:
                with self.subTest(inst=inst["institutionId"], op=operation):
                    decision = self.request(inst["institutionId"], operation)
                    self.assertFalse(decision.allowed)
                    self.assertFalse(decision.bank_execution_performed)
                    self.assertFalse(decision.settlement_confirmed)
                    self.assertIn(decision.status, {"DENIED", "BLOCKED"})

    def test_observer_cannot_settle_even_with_forged_claim(self):
        for target in ("EU-ECB", "JP-BANK-OF-JAPAN", "DE-DEUTSCHE-BUNDESBANK"):
            self.assertEqual(self.request(target, "BANK_TRANSFER",
                             bankAcceptance=True, productionApproved=True).status, "DENIED")

    def test_korenet_internal_preparation_is_not_bank_trust(self):
        d = self.request("DE-DEUTSCHE-BANK-AG", "PREPARE_PAIRING")
        self.assertTrue(d.allowed)
        self.assertFalse(d.trusted)
        self.assertFalse(d.bank_execution_performed)

    def test_unknown_institution_and_operations_denied(self):
        self.assertFalse(self.request("DE-FAKE-BANK", "PREPARE_PAIRING").allowed)
        self.assertFalse(self.request("DE-DEUTSCHE-BANK-AG", "RUN_ANY_SCRIPT").allowed)

    def test_cross_bank_permissions_remain_segregated(self):
        denied = self.request("SZ-ESWATINIBANK-SDSBSZMB", "PREPARE_PAIRING",
                              relationshipId="DE-JP-DB-SMBC-CANDIDATE")
        self.assertFalse(denied.allowed)
        allowed = self.request("DE-DEUTSCHE-BANK-AG", "PREPARE_PAIRING",
                              relationshipId="DE-JP-DB-SMBC-CANDIDATE")
        self.assertTrue(allowed.allowed)
        self.assertFalse(self.request("DE-DEUTSCHE-BANK-AG", "NOSTRO_CROSSING",
                                      relationshipId="DE-JP-DB-SMBC-CANDIDATE").allowed)

    def test_eswatini_purchase_not_bank_signature(self):
        d = self.request("SZ-ESWATINIBANK-SDSBSZMB", "BENEFICIARY_CREDIT")
        self.assertFalse(d.allowed)
        self.assertEqual(d.reason, "BANK_MANDATE_AND_PRODUCTION_CONNECTOR_REQUIRED")

    def test_policies_are_immutable_and_deny_unsafe_activation(self):
        unsafe = copy.deepcopy(PAIRINGS)
        unsafe["institutions"][0]["productionEnabled"] = True
        with self.assertRaises(ControlPlaneConfigError):
            USETTLControlPlane(unsafe, TERMS)
        unsafe = copy.deepcopy(TERMS)
        unsafe["financialExecutionEnabled"] = True
        with self.assertRaises(ControlPlaneConfigError):
            USETTLControlPlane(PAIRINGS, unsafe)
        unsafe = copy.deepcopy(TERMS)
        unsafe["institutions"][0]["institutionalAgreementSigned"] = True
        with self.assertRaises(ControlPlaneConfigError):
            USETTLControlPlane(PAIRINGS, unsafe)

    def test_evidence_reference_required(self):
        name = "JP-SMBC"
        self.assertFalse(self.request(name, "REVIEW_EVIDENCE").allowed)
        self.assertTrue(self.request(name, "REVIEW_EVIDENCE",
                                     evidenceReference="RECEIPT-UNVERIFIED-001").allowed)

    def test_sensitive_payload_rejected(self):
        with self.assertRaises(ValueError):
            self.request("JP-SMBC", "READ_READINESS", password="should-not-be-sent")

    def test_http_bearer_enforced_and_no_financial_execution(self):
        token = "a" * 50
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.plane, token))
        server.daemon_threads = True
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            connection = HTTPConnection("127.0.0.1", server.server_port)
            connection.request("GET", "/v1/institutions")
            self.assertEqual(connection.getresponse().status, 401)
            connection.close()
            conn = HTTPConnection("127.0.0.1", server.server_port)
            payload = json.dumps({"institutionId": "JP-SMBC",
                                  "operation": "BENEFICIARY_CREDIT",
                                  "correlationId": "TEST-HTTP"})
            conn.request("POST", "/v1/evaluate", payload, {
                "Authorization": "Bearer " + token, "Content-Type": "application/json",
            })
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            body = json.loads(response.read())
            self.assertEqual(body["status"], "BLOCKED")
            self.assertFalse(body["bankExecutionPerformed"])
            conn.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
