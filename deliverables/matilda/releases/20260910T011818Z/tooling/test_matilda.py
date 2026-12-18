import hashlib
import hmac
import json
import unittest

import matilda_console as console


class ConsoleTests(unittest.TestCase):
    def test_requested_eur_vaults_and_tokens_are_not_booked(self):
        state = console.initial_state()
        self.assertEqual(state["requestedAllocation"]["vaultA"]["currency"], "EUR")
        self.assertEqual(state["requestedAllocation"]["vaultB"]["currency"], "EUR")
        self.assertIsNone(state["requestedAllocation"]["vaultA"]["fundedBalance"])
        self.assertEqual(state["requestedAllocation"]["tokens"][0]["quantity"], "10000")
        self.assertEqual(len(console.validate_state(state)), 15)

    def test_all_references_do_not_grant_authority(self):
        state = console.initial_state()
        state["evidence"] = {name: "EVID-REVIEW-001" for name, _ in console.STEPS}
        self.assertEqual(console.validate_state(state), [])
        self.assertFalse(state["productionAuthorized"])
        state["execute"] = True
        with self.assertRaises(ValueError):
            console.validate_state(state)

    def test_rejects_secret_values(self):
        state = console.initial_state()
        state["evidence"]["identity"] = "Bearer not-a-real-token"
        with self.assertRaises(ValueError):
            console.validate_state(state)

    def test_signing_base_matches_repository_contract(self):
        payload = {"tenant": "matilda", "environment": "sandbox", "eventType": "onboarding.evidence",
                   "documentSha256": hashlib.sha256(b"public-test-evidence").hexdigest()}
        key = bytes(range(32))
        timestamp = "2026-09-10T12:00:00.000Z"
        nonce = "ab" * 16
        base = timestamp + "." + nonce + "." + json.dumps(payload, sort_keys=True, separators=(",", ":"))
        expected = hmac.new(key, base.encode(), hashlib.sha256).hexdigest()
        self.assertEqual(console.lick_signature(payload, key, timestamp, nonce), expected)
        payload["environment"] = "production"
        with self.assertRaises(ValueError):
            console.lick_signature(payload, key, timestamp, nonce)

    def test_financial_payload_rejected(self):
        with self.assertRaises(ValueError):
            console.canonical({"execute": True, "amount": "10000000000"})


if __name__ == "__main__":
    unittest.main()