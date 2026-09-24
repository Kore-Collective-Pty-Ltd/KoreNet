"""
Intent Hasher for KoreNet Gating
Provides deterministic canonical JSON serialization and SHA256 hashing.
"""

import hashlib
import json
from decimal import Decimal
from typing import Any, Dict


class IntentHasher:
    """
    Generates deterministic intent hashes for gate authorization.
    Uses canonical JSON serialization with sorted keys and stable decimal representation.
    """

    @staticmethod
    def canonical_json(obj: Any) -> str:
        """
        Serialize object to canonical JSON format.
        - Keys are sorted alphabetically
        - No whitespace
        - Decimals are represented as strings to avoid floating point issues
        - None values are excluded
        """
        return json.dumps(
            obj,
            sort_keys=True,
            separators=(',', ':'),
            default=IntentHasher._json_serializer,
            ensure_ascii=True
        )

    @staticmethod
    def _json_serializer(obj: Any) -> Any:
        """Custom JSON serializer for non-standard types"""
        if isinstance(obj, Decimal):
            # Use string representation for decimals to ensure determinism
            return str(obj)
        if hasattr(obj, 'isoformat'):
            # ISO format for datetime objects
            return obj.isoformat()
        if hasattr(obj, '__dict__'):
            # Convert objects to dict, excluding None values
            return {k: v for k, v in obj.__dict__.items() if v is not None}
        raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")

    @staticmethod
    def hash_payload(payload: Dict[str, Any]) -> str:
        """
        Generate SHA256 hash of canonical JSON payload.
        
        Args:
            payload: Dictionary to hash
            
        Returns:
            Hex-encoded SHA256 hash
        """
        # Remove None values from payload
        clean_payload = IntentHasher._remove_none_values(payload)
        
        # Generate canonical JSON
        canonical = IntentHasher.canonical_json(clean_payload)
        
        # Compute SHA256 hash
        hash_bytes = hashlib.sha256(canonical.encode('utf-8')).digest()
        
        return hash_bytes.hex()

    @staticmethod
    def _remove_none_values(obj: Any) -> Any:
        """Recursively remove None values from dictionaries"""
        if isinstance(obj, dict):
            return {
                k: IntentHasher._remove_none_values(v)
                for k, v in obj.items()
                if v is not None
            }
        if isinstance(obj, list):
            return [IntentHasher._remove_none_values(item) for item in obj]
        return obj

    @staticmethod
    def verify_hash(payload: Dict[str, Any], expected_hash: str) -> bool:
        """
        Verify that payload matches expected hash.
        
        Args:
            payload: Dictionary to verify
            expected_hash: Expected hex-encoded SHA256 hash
            
        Returns:
            True if hash matches, False otherwise
        """
        computed_hash = IntentHasher.hash_payload(payload)
        return computed_hash == expected_hash
