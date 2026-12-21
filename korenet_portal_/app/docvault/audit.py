"""Append-only, hash-chained audit log for Doc Vault access and mutations.

Each record links to the previous via sha256(prev_hash + canonical_payload),
optionally HMAC-sealed with ``KORENET_DOCVAULT_AUDIT_KEY``. Tampering with any
prior line breaks the chain. Mirrors the "LICK-signed append-only audit" pattern
used elsewhere in the portal.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
from datetime import datetime, timezone

from app.docvault import config

_LOCK = threading.Lock()
_GENESIS = "0" * 64


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _last_hash() -> str:
    try:
        if not config.AUDIT_LOG.exists():
            return _GENESIS
        last = _GENESIS
        with open(config.AUDIT_LOG, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    last = json.loads(line).get("hash", last)
                except json.JSONDecodeError:
                    continue
        return last
    except OSError:
        return _GENESIS


def _seal(material: str) -> tuple[str, bool]:
    key = os.environ.get(config.AUDIT_KEY_ENV, "").strip()
    if key:
        digest = hmac.new(key.encode(), material.encode(), hashlib.sha256).hexdigest()
        return digest, True
    return hashlib.sha256(material.encode()).hexdigest(), False


def record(event: str, *, audience: str, **fields) -> dict:
    """Append an audit event and return the written record (incl. chain hash)."""
    with _LOCK:
        config.ensure_directories()
        prev = _last_hash()
        payload = {
            "ts": _now(),
            "event": event,
            "audience": audience,
            **fields,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        chain_hash, sealed = _seal(prev + canonical)
        rec = {**payload, "prev": prev, "hash": chain_hash, "hmac_sealed": sealed}
        with open(config.AUDIT_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
        return rec
