import unittest

from Scripts.usettl_m1_preack_shadow import evaluate


class M1ShadowTests(unittest.TestCase):
    def setUp(self):
        self.case = {
            "uetr": "00000000-0000-4000-8000-000000000001",
            "amount": "10000000000.00",
            "currency": "ZAR",
            "chainId": 7777,
            "asset": "KUSDv2",
            "classification": "M1",
            "contract": "0x4E46a1Fc8f86e6eD9AeD7049db4e4E9e636F74Eb",
            "mirrorMode": "EVIDENCE_ONLY",
            "dltAsset": "PMIR",
        }

    def test_exact_ten_billion_and_conflict(self):
        result = evaluate(self.case)
        self.assertEqual(result["amount"], "10000000000.00")
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn("CONFLICTING_CHAIN_IDENTITY", result["blockers"])
        self.assertNotIn("UNRECOGNIZED_CONTRACT_CANDIDATE", result["blockers"])

    def test_mirror_is_not_value(self):
        self.case["mirrorMode"] = "SPENDABLE"
        self.assertIn(
            "VALUE_BEARING_MIRROR_NOT_SUPPORTED", evaluate(self.case)["blockers"]
        )

    def test_eth_candidate_never_auto_approves(self):
        self.case.update(
            chainId=1, contract="0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1"
        )
        result = evaluate(self.case)
        self.assertNotIn("CONFLICTING_CHAIN_IDENTITY", result["blockers"])
        self.assertEqual(result["status"], "BLOCKED")

    def test_cannot_override_gates(self):
        self.case.update(
            bankAcknowledged=True, reserveVerified=True, dispatchAuthorized=True
        )
        result = evaluate(self.case)
        for key in (
            "preAckIssued",
            "bankAcknowledged",
            "creditFinal",
            "dispatchAuthorized",
            "valueMovement",
            "tokenMinted",
        ):
            self.assertFalse(result[key])
        self.assertEqual(result, evaluate(self.case))

    def test_wrong_contract_and_classification(self):
        self.case.update(
            contract="0x0000000000000000000000000000000000000000",
            classification="DC",
        )
        result = evaluate(self.case)
        self.assertIn("UNRECOGNIZED_CONTRACT_CANDIDATE", result["blockers"])
        self.assertIn("ASSET_CLASSIFICATION_MISMATCH", result["blockers"])

    def test_invalid_amounts(self):
        for bad in (10000000000.0, "NaN", "Infinity", "-1", "0", "1.001"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                evaluate(dict(self.case, amount=bad))

    def test_pmir_is_dlt_route_not_funding_carrier(self):
        result = evaluate(self.case)
        self.assertEqual(result["candidateCarrier"], "KUSDv2")
        self.assertEqual(result["requestedDltAsset"], "PMIR")
        self.assertEqual(result["repositoryTokenSymbol"], "PMIR")
        self.assertIn("PMIR_DEPLOYED_CONTRACT_IDENTITY_UNVERIFIED", result["blockers"])
        self.assertNotIn("DLT_ASSET_MUST_BE_PMIR", result["blockers"])
        self.assertFalse(result["pmirTransferPerformed"])

    def test_kusdv2_not_substituted_for_pmir(self):
        result = evaluate(dict(self.case, dltAsset="KUSDv2"))
        self.assertIn("DLT_ASSET_MUST_BE_PMIR", result["blockers"])

    def test_dlt_claim_does_not_imply_bank_posting(self):
        result = evaluate(dict(self.case, dltFinal=True, pmirTransferPerformed=True))
        self.assertEqual(result["dltSettlementStatus"], "NOT_EXECUTED")
        self.assertEqual(result["externalBankSettlementStatus"], "UNVERIFIED")
        self.assertFalse(result["bankAcknowledged"])
        self.assertFalse(result["creditFinal"])
        self.assertFalse(result["pmirTransferPerformed"])

    def test_noncanonical_pmt_identifier_rejected(self):
        result = evaluate(dict(self.case, dltAsset="PMT"))
        self.assertIn("DLT_ASSET_MUST_BE_PMIR", result["blockers"])

    def test_stale_m1_candidate_not_approved(self):
        result = evaluate(self.case)
        self.assertIn("HISTORICAL_NO_CODE_AT_M1_CANDIDATE", result["blockers"])

    def test_november_m1_candidate_is_not_approved_on_zero_supply_history(self):
        result = evaluate(
            dict(self.case, contract="0x6Bc64a1d9C066440Bd2dC2e1e0f1A584999651e7")
        )
        self.assertNotIn("UNRECOGNIZED_CONTRACT_CANDIDATE", result["blockers"])
        self.assertIn("HISTORICAL_ZERO_SUPPLY_AT_M1_CANDIDATE", result["blockers"])
        self.assertEqual(result["status"], "BLOCKED")

    def test_pmir_registration_does_not_confirm_funds(self):
        record = evaluate(self.case)["pmirRegistryRecord"]
        self.assertEqual(record["symbol"], "PMIR")
        self.assertEqual(record["recordedMaxSupplyTokens"], "10000000000")
        self.assertEqual(record["decimals"], 18)
        self.assertFalse(record["liveVerified"])

    def test_currency_mismatch(self):
        with self.assertRaises(ValueError):
            evaluate(dict(self.case, currency="USD"))


if __name__ == "__main__":
    unittest.main()
