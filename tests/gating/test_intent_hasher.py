"""
Tests for IntentHasher - deterministic canonical JSON hashing.
"""

import sys
import os
from decimal import Decimal
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from korenet_gating.intent_hasher import IntentHasher


class TestIntentHasher:
    """Tests for IntentHasher"""

    def test_hash_deterministic_same_payload(self):
        """Test that same payload produces same hash"""
        hasher = IntentHasher()
        payload = {"amount": 1000, "currency": "USD", "action": "POST_LEDGER"}
        
        hash1 = hasher.hash_payload(payload)
        hash2 = hasher.hash_payload(payload)
        
        assert hash1 == hash2, "Same payload should produce same hash"

    def test_hash_deterministic_different_key_order(self):
        """Test that different key order produces same hash"""
        hasher = IntentHasher()
        payload1 = {"amount": 1000, "currency": "USD", "action": "POST_LEDGER"}
        payload2 = {"action": "POST_LEDGER", "currency": "USD", "amount": 1000}
        
        hash1 = hasher.hash_payload(payload1)
        hash2 = hasher.hash_payload(payload2)
        
        assert hash1 == hash2, "Different key order should produce same hash"

    def test_hash_different_for_different_payloads(self):
        """Test that different payloads produce different hashes"""
        hasher = IntentHasher()
        payload1 = {"amount": 1000, "currency": "USD"}
        payload2 = {"amount": 2000, "currency": "USD"}
        
        hash1 = hasher.hash_payload(payload1)
        hash2 = hasher.hash_payload(payload2)
        
        assert hash1 != hash2, "Different payloads should produce different hashes"

    def test_hash_handles_decimals(self):
        """Test that Decimal values are handled correctly"""
        hasher = IntentHasher()
        payload = {"amount": Decimal("1000.50"), "currency": "USD"}
        
        hash1 = hasher.hash_payload(payload)
        hash2 = hasher.hash_payload(payload)
        
        assert hash1 == hash2, "Decimal values should produce consistent hash"

    def test_hash_handles_nested_objects(self):
        """Test that nested objects are handled correctly"""
        hasher = IntentHasher()
        payload = {
            "amount": 1000,
            "context": {
                "runId": "RUN-123",
                "koreId": "KORE-456"
            }
        }
        
        hash1 = hasher.hash_payload(payload)
        hash2 = hasher.hash_payload(payload)
        
        assert hash1 == hash2, "Nested objects should produce consistent hash"

    def test_hash_handles_lists(self):
        """Test that lists are handled correctly"""
        hasher = IntentHasher()
        payload = {
            "items": [1, 2, 3],
            "names": ["a", "b", "c"]
        }
        
        hash1 = hasher.hash_payload(payload)
        hash2 = hasher.hash_payload(payload)
        
        assert hash1 == hash2, "Lists should produce consistent hash"

    def test_hash_excludes_none_values(self):
        """Test that None values are excluded"""
        hasher = IntentHasher()
        payload1 = {"amount": 1000, "currency": "USD"}
        payload2 = {"amount": 1000, "currency": "USD", "optional": None}
        
        hash1 = hasher.hash_payload(payload1)
        hash2 = hasher.hash_payload(payload2)
        
        assert hash1 == hash2, "None values should be excluded from hash"

    def test_verify_hash_success(self):
        """Test hash verification success"""
        hasher = IntentHasher()
        payload = {"amount": 1000, "currency": "USD"}
        
        expected_hash = hasher.hash_payload(payload)
        
        assert hasher.verify_hash(payload, expected_hash), "Hash verification should succeed"

    def test_verify_hash_failure(self):
        """Test hash verification failure"""
        hasher = IntentHasher()
        payload = {"amount": 1000, "currency": "USD"}
        
        wrong_hash = "0" * 64
        
        assert not hasher.verify_hash(payload, wrong_hash), "Hash verification should fail"

    def test_canonical_json_sorted_keys(self):
        """Test that canonical JSON has sorted keys"""
        hasher = IntentHasher()
        payload = {"z": 1, "a": 2, "m": 3}
        
        canonical = hasher.canonical_json(payload)
        
        assert canonical == '{"a":2,"m":3,"z":1}', "Keys should be sorted"

    def test_canonical_json_no_whitespace(self):
        """Test that canonical JSON has no whitespace"""
        hasher = IntentHasher()
        payload = {"amount": 1000, "currency": "USD"}
        
        canonical = hasher.canonical_json(payload)
        
        assert " " not in canonical, "Canonical JSON should have no whitespace"
        assert "\n" not in canonical, "Canonical JSON should have no newlines"


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
