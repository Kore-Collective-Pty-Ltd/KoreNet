"""Unit tests for the canonical SuperNode registry validator."""

import copy
import importlib.util
from pathlib import Path
from unittest import TestCase, mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "validate_supernode_registry.py"
spec = importlib.util.spec_from_file_location("supernode_registry", SCRIPT)
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)

REGISTRY = validator._load(validator.DEFAULT_REGISTRY)


def _node(reg, node_id):
    return next(n for n in reg["nodes"] if n["id"] == node_id)


class SuperNodeRegistryTests(TestCase):
    def setUp(self):
        self.reg = copy.deepcopy(REGISTRY)

    def _errors(self):
        return validator.validate(self.reg)

    def _assert_error(self, fragment):
        errors = self._errors()
        self.assertTrue(
            any(fragment in e for e in errors), f"{fragment!r} not in {errors}"
        )

    def test_committed_registry_is_valid(self):
        self.assertEqual(validator.validate(REGISTRY), [])

    def test_every_bank_wiring_node_is_registered(self):
        wiring = validator._load(ROOT / REGISTRY["sources"]["bankWiring"])["nodes"]
        keys = {n.get("wiringKey") for n in REGISTRY["nodes"]}
        self.assertTrue(set(wiring) <= keys)

    def test_registry_only_sa_nodes_do_not_provision_payment_wiring(self):
        wiring = validator._load(ROOT / REGISTRY["sources"]["bankWiring"])["nodes"]
        for node in REGISTRY["nodes"]:
            key = node.get("wiringKey")
            if (
                key
                not in {
                    "discovery",
                    "grindrod",
                    "sasfin",
                    "ubank",
                    "eml-mutual",
                    "stanlib",
                }
                or node["status"] != "CONNECTOR_MISSING"
            ):
                continue
            with self.subTest(node=node["id"]):
                declared = wiring[key]
                self.assertEqual(declared["connector"], "MISSING")
                self.assertEqual(declared["postingConnector"], "NONE")
                self.assertIsNone(declared["subscription"])
                self.assertEqual(declared["ledgerAccounts"], [])
                self.assertEqual(node["capabilities"]["paymentInitiation"], "NONE")
                self.assertEqual(node["capabilities"]["settlementExecution"], "NONE")

    def test_missing_wiring_node_fails(self):
        self.reg["nodes"] = [
            n for n in self.reg["nodes"] if n.get("wiringKey") != "nedbank"
        ]
        self._assert_error("bank wiring node 'nedbank' is not in the registry")

    def test_duplicate_id_fails(self):
        self.reg["nodes"].append(copy.deepcopy(self.reg["nodes"][0]))
        self._assert_error("duplicate id")

    def test_ai_node_cannot_hold_financial_write(self):
        _node(self.reg, "SN-AI-BENJII-PRIME")["capabilities"][
            "ledgerWrite"
        ] = "WRITE_GATED"
        self._assert_error("rule XX.12")

    def test_payment_initiation_forbidden(self):
        caps = dict(_node(self.reg, "SN-BANK-ZA-FNB")["capabilities"])
        caps["paymentInitiation"] = "WRITE_GATED"
        _node(self.reg, "SN-BANK-ZA-FNB")["capabilities"] = caps
        self._assert_error("paymentInitiation/fundMovement")

    def test_self_asserted_certification_fails(self):
        _node(self.reg, "SN-BANK-ZA-FNB")["certification"] = {"status": "CERTIFIED"}
        self._assert_error("may not be self-asserted")

    def test_bank_resident_requires_bank_agreement(self):
        _node(self.reg, "SN-BANK-ZA-FNB")["hosting"] = "BANK_RESIDENT"
        self._assert_error("INSTITUTION_AGREEMENT")

    def test_internal_settlement_evidence_rejected(self):
        _node(self.reg, "SN-TREASURY-KOREVAULTS")["evidence"].append(
            {"kind": "SETTLEMENT_FINALITY", "authority": "INTERNAL", "ref": "ledger"}
        )
        self._assert_error("must be bank-authored")

    def _with_wiring_bic(self, key, bic):
        real_load = validator._load
        wiring_name = Path(REGISTRY["sources"]["bankWiring"]).name

        def fake_load(path):
            data = real_load(path)
            if Path(path).name == wiring_name:
                data = copy.deepcopy(data)
                data["nodes"][key]["bic"] = bic
            return data

        return mock.patch.object(validator, "_load", fake_load)

    def test_undeclared_bic_drift_fails(self):
        with self._with_wiring_bic("bank_zero", "ZERBZAJJ"):
            self._assert_error("drift is not declared")

    def test_declared_bic_drift_passes(self):
        _node(self.reg, "SN-BANK-ZA-BANKZERO")["knownDrift"] = {"wiringBic": "ZERBZAJJ"}
        with self._with_wiring_bic("bank_zero", "ZERBZAJJ"):
            self.assertEqual(self._errors(), [])

    def test_stale_drift_declaration_fails(self):
        _node(self.reg, "SN-BANK-ZA-BANKZERO")["knownDrift"] = {"wiringBic": "ZERBZAJJ"}
        self._assert_error("wiring map now agrees")

    def test_profile_bic_mismatch_fails(self):
        _node(self.reg, "SN-BANK-ZA-TYMEBANK")["institution"]["bic"] = "TYMEZAJJ"
        self._assert_error("disagrees with config/banks/tyme-bank.yaml")

    def test_unverified_external_identity_cannot_be_live(self):
        _node(self.reg, "SN-AI-GENERAL-BENJII-EXTERNAL")["status"] = "LIVE_HTTP"
        self._assert_error("unverified external identity")

    def test_verified_external_identity_needs_fields(self):
        _node(self.reg, "SN-AI-GENERAL-BENJII-EXTERNAL")["externalIdentity"][
            "verified"
        ] = True
        self._assert_error("externalIdentity.verified requires agentId")

    def test_blocked_status_requires_blocker(self):
        _node(self.reg, "SN-BANK-ZA-NEDBANK")["blockers"] = []
        self._assert_error("requires at least one blocker")

    def test_duplicate_host_fails(self):
        _node(self.reg, "SN-AI-BENJII-MIRROR")["host"] = "benjii-prime.korenet.cloud"
        self._assert_error("already claimed")

    def test_wrong_authority_for_kind_fails(self):
        _node(self.reg, "SN-CORE-KOREID")["evidence"].append(
            {"kind": "GOVERNANCE_APPROVAL", "authority": "PUBLIC_PROBE", "ref": "x"}
        )
        self.assertTrue(any("cannot be established" in e for e in self._errors()))

    def test_unknown_evidence_kind_fails(self):
        _node(self.reg, "SN-CORE-KOREID")["evidence"].append(
            {"kind": "VIBES", "authority": "INTERNAL", "ref": "x"}
        )
        self.assertTrue(any("unknown evidence kind" in e for e in self._errors()))

    def test_probe_requires_result(self):
        ev = _node(self.reg, "SN-CORE-KOREID")["evidence"][0]
        ev.pop("result")
        self.assertTrue(any("result OK or FAILED" in e for e in self._errors()))

    def test_live_http_requires_successful_probe(self):
        _node(self.reg, "SN-CORE-KOREID")["evidence"][0]["result"] = "FAILED"
        self.assertTrue(any("successful HTTP_PROBE" in e for e in self._errors()))

    def test_remediation_policy_fails_closed_on_internal_bank_authority(self):
        self.reg["remediationPolicy"]["engineeringEvidenceDimensions"].append(
            "Settlement"
        )
        self._assert_error("uniquely partition")
        self._assert_error("cannot internally authorize bank/federation evidence")

    def test_remediation_policy_cannot_disable_independent_acceptance(self):
        self.reg["remediationPolicy"]["noAutomaticProductionAcceptance"] = False
        self._assert_error("noAutomaticProductionAcceptance must be true")

    def test_remediation_policy_cannot_claim_non_evidence_mode(self):
        self.reg["remediationPolicy"]["mode"] = "AUTO_CERTIFY"
        self._assert_error("mode must be EVIDENCE_ONLY")

    def test_mqsga_policy_requires_canonical_gates_and_seal_verification(self):
        self.reg["remediationPolicy"]["mqsga"]["gates"][0] = "FAKE"
        self._assert_error("canonical 16 MQSGA gates")
        self.reg["remediationPolicy"]["mqsga"]["gates"][0] = "BUILD"
        self.reg["remediationPolicy"]["mqsga"]["requireSealVerification"] = False
        self._assert_error("mqsga.requireSealVerification")

    def test_mqsga_registry_outcome_is_never_self_attested(self):
        _node(self.reg, "SN-CORE-KOREID")["mqsga"] = {
            "status": "ControlsVerified",
            "auditId": "synthetic-or-unverified",
        }
        self._assert_error("MQSGA outcomes cannot be self-asserted")
