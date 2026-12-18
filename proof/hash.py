from __future__ import annotations

from hashlib import sha256, sha512
from typing import Any, Dict, Iterable, List
import hmac
import json
import logging

logger = logging.getLogger(__name__)


def canonical_json(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def sha256_hex(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def sha512_hex(text: str) -> str:
    return sha512(text.encode("utf-8")).hexdigest()


def hmac_sha256_hex(secret: str, text: str) -> str:
    return hmac.new(secret.encode("utf-8"), text.encode("utf-8"), "sha256").hexdigest()


def hash_payload(payload: Dict[str, Any]) -> str:
    return sha256_hex(canonical_json(payload))


def verify_payload_hash(payload: Dict[str, Any], expected_hash: str) -> bool:
    actual = hash_payload(payload)
    if not hmac.compare_digest(actual, expected_hash):
        logger.warning("payload hash verification failed: expected %s, computed %s",
                       expected_hash, actual)
        return False
    return True


def merkle_root(leaves: Iterable[str]) -> str:
    layer: List[str] = [leaf.lower() for leaf in leaves if leaf]
    if not layer:
        return ""

    while len(layer) > 1:
        if len(layer) % 2 == 1:
            layer.append(layer[-1])

        nxt: List[str] = []
        for i in range(0, len(layer), 2):
            nxt.append(sha256_hex(layer[i] + layer[i + 1]))
        layer = nxt

    return layer[0]
