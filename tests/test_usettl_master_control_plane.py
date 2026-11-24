"""Contract/security tests for one master USETTL policy plane with ten institution-specific pairing terms."""
import copy
import importlib.util
import json
import pathlib
import tempfile
import sys
import unittest
from datetime import datetime, timedelta, timezone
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

    def test_ten_unique_distinct_terms(self):
        rows = self.plane.list_institutions()["institutions"]
        self.assertEqual(len(rows), 10)
        self.assertEqual(len(set(x["pairingId"] for x in rows)), 10)
        self.assertEqual(len(set(x["institutionId"] for x in rows)), 10)
        self.assertEqual(self.plane.list_institutions()["financialExecutionPolicy"], "PER_PAIRING_ONLY")
        self.assertFalse(self.plane.list_institutions()["memberRegistryConnected"])
        self.assertTrue(all(row["financialExecutionEnabled"] is False
                            for row in self.plane.list_institutions()["institutions"]))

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
        for target in ("EU-ECB", "JP-BANK-OF-JAPAN", "DE-DEUTSCHE-BUNDESBANK",
                       "INT-IMF", "INT-WORLD-BANK-GROUP", "INT-BIS"):
            self.assertEqual(self.request(target, "BANK_TRANSFER",
                             bankAcceptance=True, productionApproved=True).status, "DENIED")

    def test_imf_world_bank_bis_only_have_proposed_read_only_scopes(self):
        for target in ("INT-IMF", "INT-WORLD-BANK-GROUP", "INT-BIS"):
            policy = next(p for p in TERMS["institutions"] if p["institutionId"] == target)
            pairing = next(p for p in PAIRINGS["institutions"] if p["institutionId"] == target)
            with self.subTest(target=target):
                self.assertEqual(policy["role"], "OBSERVER_CANDIDATE")
                self.assertEqual(policy["financialCandidateOperations"], [])
                self.assertIs(policy["institutionalAgreementSigned"], False)
                self.assertIs(policy["financialExecutionEnabled"], False)
                self.assertEqual(pairing["bankAcceptanceStatus"], "NOT_VERIFIED")
                self.assertIs(pairing["productionEnabled"], False)
                self.assertIs(pairing["paymentDispatchEnabled"], False)
                self.assertEqual(self.request(target, "BANK_TRANSFER",
                                 pairingId=pairing["pairingId"]).status, "DENIED")
                preparation = self.request(target, "PREPARE_PAIRING")
                self.assertTrue(preparation.allowed)
                self.assertFalse(preparation.trusted)
                self.assertFalse(preparation.bank_execution_performed)

    def test_multilateral_draft_does_not_authorise_existing_ksscp_members(self):
        plane = USETTLControlPlane(PAIRINGS, TERMS, self._synthetic_ksscp_export())
        decision = plane.evaluate({
            "institutionId": "GB-EXISTING-EXAMPLE",
            "pairingId": "KSSCP-ACTIVE-EXAMPLE-001",
            "operation": "BANK_TRANSFER",
            "correlationId": "IMF-BIS-REGRESSION",
        })
        self.assertEqual(decision.status, "DELEGATE_TO_EXISTING_KSSCP")
        self.assertFalse(decision.allowed)

    def test_korenet_internal_preparation_is_not_bank_trust(self):
        d = self.request("DE-DEUTSCHE-BANK-AG", "PREPARE_PAIRING")
        self.assertTrue(d.allowed)
        self.assertFalse(d.trusted)
        self.assertFalse(d.bank_execution_performed)

    def test_unknown_institution_and_operations_denied(self):
        self.assertFalse(self.request("DE-FAKE-BANK", "PREPARE_PAIRING").allowed)
        self.assertFalse(self.request("DE-DEUTSCHE-BANK-AG", "RUN_ANY_SCRIPT").allowed)
        self.assertFalse(self.request("DE-DEUTSCHE-BANK-AG", "BANK_TRANSFER", pairingId="UNKNOWN").allowed)

    def test_cross_bank_permissions_remain_segregated(self):
        denied = self.request("SZ-ESWATINIBANK-SDSBSZMB", "PREPARE_PAIRING",
                              relationshipId="DE-JP-DB-SMBC-CANDIDATE")
        self.assertFalse(denied.allowed)
        allowed = self.request("DE-DEUTSCHE-BANK-AG", "PREPARE_PAIRING",
                              relationshipId="DE-JP-DB-SMBC-CANDIDATE")
        self.assertTrue(allowed.allowed)
        self.assertFalse(self.request("DE-DEUTSCHE-BANK-AG", "NOSTRO_CROSSING",
                                      relationshipId="DE-JP-DB-SMBC-CANDIDATE").allowed)

    def test_no_unscoped_bank_wide_financial_hold(self):
        # Requiring exact pairing ID preserves any independently authorised
        # legacy bank pairing for the same institution.
        decision = self.request("DE-DEUTSCHE-BANK-AG", "BANK_TRANSFER")
        self.assertEqual(decision.reason, "EXACT_PAIRING_ID_REQUIRED")
        self.assertEqual(decision.scope_disposition, "UNSCOPED_NOT_A_GLOBAL_ROUTE_HOLD")
        self.assertFalse(decision.allowed)

    def test_eswatini_purchase_not_bank_signature(self):
        d = self.request("SZ-ESWATINIBANK-SDSBSZMB", "BENEFICIARY_CREDIT",
                         pairingId="USETTL-PREP-SZ-ESWATINIBANK-20261124")
        self.assertFalse(d.allowed)
        self.assertEqual(d.reason, "PREPARED_PAIRING_NOT_BANK_AUTHORIZED")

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
                                  "pairingId": "USETTL-PREP-JP-SMBC-20261124",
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


    def _synthetic_ksscp_export(self):
        now = datetime.now(timezone.utc)
        return {
            "schemaVersion": "1.0.0",
            "source": "KSSCP_TRUST_REGISTRY_EXPORT",
            "issuedAt": (now - timedelta(minutes=1)).isoformat(),
            "expiresAt": (now + timedelta(minutes=20)).isoformat(),
            "members": [
                {"institutionId": "GB-EXISTING-EXAMPLE",
                 "name": "Fixture existing bank only",
                 "pairingId": "KSSCP-ACTIVE-EXAMPLE-001", "status": "ACTIVE"},
                {"institutionId": "DE-DEUTSCHE-BANK-AG",
                 "name": "Fixture distinct Deutsche pairing only",
                 "pairingId": "KSSCP-ACTIVE-DE-EXAMPLE", "status": "ACTIVE"},
                {"institutionId": "GB-SUSPENDED-EXAMPLE",
                 "name": "Fixture suspended bank only",
                 "pairingId": "KSSCP-SUSPENDED-EXAMPLE", "status": "SUSPENDED"},
            ],
        }

    def test_all_existing_members_discovered_without_global_disabling(self):
        plane = USETTLControlPlane(PAIRINGS, TERMS, self._synthetic_ksscp_export())
        snapshot = plane.list_institutions()
        self.assertEqual(snapshot["preparedPairingCount"], 10)
        self.assertEqual(snapshot["memberCountFromKsscpExport"], 3)
        self.assertEqual(len(snapshot["institutions"]), 13)
        self.assertEqual(snapshot["globalFinancialExecutionOverride"], "NONE")
        self.assertFalse(snapshot["bankExecutionSupportedByThisService"])
        decision = plane.evaluate({"institutionId": "GB-EXISTING-EXAMPLE",
                                   "pairingId": "KSSCP-ACTIVE-EXAMPLE-001",
                                   "operation": "BANK_TRANSFER",
                                   "correlationId": "CASE-1"})
        self.assertEqual(decision.status, "DELEGATE_TO_EXISTING_KSSCP")
        self.assertEqual(decision.scope_disposition,
                         "EXISTING_PAIRING_UNCHANGED_NO_NEW_AUTHORIZATION")
        self.assertFalse(decision.allowed)
        self.assertFalse(decision.trusted)
        self.assertFalse(decision.bank_execution_performed)

    def test_same_bank_existing_pairing_is_not_disabled_by_new_draft(self):
        plane = USETTLControlPlane(PAIRINGS, TERMS, self._synthetic_ksscp_export())
        existing = plane.evaluate({"institutionId": "DE-DEUTSCHE-BANK-AG",
                                   "pairingId": "KSSCP-ACTIVE-DE-EXAMPLE",
                                   "operation": "BANK_TRANSFER", "correlationId": "C1"})
        draft = plane.evaluate({"institutionId": "DE-DEUTSCHE-BANK-AG",
                                "pairingId": "USETTL-PREP-DE-DB-20261124",
                                "operation": "BANK_TRANSFER", "correlationId": "C2"})
        self.assertEqual(existing.status, "DELEGATE_TO_EXISTING_KSSCP")
        self.assertEqual(draft.status, "BLOCKED")
        self.assertFalse(draft.allowed)

    def test_suspended_existing_pairing_is_denied(self):
        plane = USETTLControlPlane(PAIRINGS, TERMS, self._synthetic_ksscp_export())
        denied = plane.evaluate({"institutionId": "GB-SUSPENDED-EXAMPLE",
                                 "pairingId": "KSSCP-SUSPENDED-EXAMPLE",
                                 "operation": "BANK_TRANSFER", "correlationId": "CASE-2"})
        self.assertEqual(denied.status, "DENIED")
        self.assertEqual(denied.reason, "EXISTING_PAIRING_NOT_ACTIVE")

    def test_cannot_replace_protected_pairing_with_claimed_member(self):
        export = self._synthetic_ksscp_export()
        export["members"][0]["pairingId"] = "USETTL-PREP-DE-DB-20261124"
        with self.assertRaises(ControlPlaneConfigError):
            USETTLControlPlane(PAIRINGS, TERMS, export)

    def test_stale_and_generic_bank_directory_not_accepted_as_members(self):
        export = self._synthetic_ksscp_export()
        export["source"] = "GENERAL_BANK_CATALOGUE"
        with self.assertRaises(ControlPlaneConfigError):
            USETTLControlPlane(PAIRINGS, TERMS, export)
        export = self._synthetic_ksscp_export()
        export["expiresAt"] = "2020-01-01T00:00:00Z"
        with self.assertRaises(ControlPlaneConfigError):
            USETTLControlPlane(PAIRINGS, TERMS, export)

    def test_member_export_hot_reload_and_expiry_are_fail_closed(self):
        export = self._synthetic_ksscp_export()
        with tempfile.TemporaryDirectory() as dirname:
            folder = pathlib.Path(dirname)
            pairings = folder / "pairings.json"
            terms = folder / "terms.json"
            members = folder / "members.json"
            pairings.write_text(json.dumps(PAIRINGS))
            terms.write_text(json.dumps(TERMS))
            members.write_text(json.dumps(export))
            supplier = lambda: USETTLControlPlane.from_files(pairings, terms, members)
            token = "r" * 48
            server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(supplier, token))
            server.daemon_threads = True
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def snapshot():
                conn = HTTPConnection("127.0.0.1", server.server_port)
                conn.request("GET", "/v1/institutions",
                             headers={"Authorization": "Bearer " + token})
                response = conn.getresponse()
                code = response.status
                body = json.loads(response.read())
                conn.close()
                return code, body

            try:
                code, first = snapshot()
                self.assertEqual(code, 200)
                self.assertEqual(first["memberCountFromKsscpExport"], 3)
                export["members"].append({
                    "institutionId": "CA-NEW-EXISTING",
                    "name": "Fixture new authorised pairing",
                    "pairingId": "KSSCP-CANADA-EXAMPLE",
                    "status": "ACTIVE",
                })
                members.write_text(json.dumps(export))
                code, updated = snapshot()
                self.assertEqual(code, 200)
                self.assertEqual(updated["memberCountFromKsscpExport"], 4)
                self.assertNotEqual(first["policyDigest"], updated["policyDigest"])
                export["expiresAt"] = "2020-01-01T00:00:00Z"
                members.write_text(json.dumps(export))
                code, stale = snapshot()
                self.assertEqual(code, 503)
                self.assertEqual(stale["error"], "MEMBERSHIP_REGISTRY_UNAVAILABLE")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)

    def test_no_global_payment_switch_in_terms(self):
        self.assertNotIn("financialExecutionEnabled", TERMS)
        self.assertEqual(TERMS["financialExecutionPolicy"], "PER_INSTITUTION_PAIRING")
        self.assertEqual(TERMS["scope"], "PREPARED_PAIRINGS_ONLY")
        self.assertEqual(TERMS["coverageScope"], "ALL_CANONICAL_USETTL_KSSCP_MEMBERS")
        self.assertFalse(any(p["financialExecutionEnabled"] for p in TERMS["institutions"]))


if __name__ == "__main__":
    unittest.main()
