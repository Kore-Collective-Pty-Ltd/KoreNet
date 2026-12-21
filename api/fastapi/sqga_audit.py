"""Shared SQGA (Sovereign Quantum Global Audit) emitter for KoreNet FastAPI endpoints.

SQGA is the fleet-wide, append-only audit plane on the NEXUS Quantum Sovereign Mesh
Fabric. Every authoritative API action is written here (a LICK-signed intent envelope +
canonical SHA-256, KoreChain-rooted at GENESIS-07) BEFORE it is treated as authoritative.

SQGA **records and proves** — it never lifts a gate. FAIL-CLOSED (MACHINE LAW): the entry
is ALWAYS emitted (records-and-proves); when no LICK key is present the entry is marked
``signed=False`` so the act is visibly unauditable rather than silently trusted. The
on-chain anchor is honestly marked ``PENDING-KORECHAIN-ANCHOR`` until a KoreChain anchor
client is wired to this service (no fabricated anchor). ``sqga_audit`` never raises.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

GENESIS_ROOT = "GENESIS-07"
FABRIC = "nexus-quantum-sovereign-mesh-fabric"

_sqga_log = logging.getLogger("korenet.sqga")
if not _sqga_log.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _sqga_log.addHandler(_handler)
    _sqga_log.setLevel(logging.INFO)
    _sqga_log.propagate = False


def lick_key() -> Optional[bytes]:
    """Resolve the LICK-HMAC signing key from the environment (Key Vault-injected)."""
    for env in ("KORE_LICK_HMAC_KEY", "LICK_HMAC_KEY", "UNIVERSAL_LICK_HMAC_KEY"):
        val = (os.getenv(env) or "").strip()
        if val:
            return val.encode("utf-8")
    return None


def sqga_signing_active() -> bool:
    """True when SQGA entries can be LICK-signed (a signing key is present)."""
    return lick_key() is not None


def _korechain_anchor(
    canonical_sha256: str, lick_sig: str, operation: str
) -> Dict[str, Any]:
    """Attempt a real on-chain anchor via the KoreChain anchor service (opt-in).

    Only fires when ``KORECHAIN_ANCHOR_URL`` is set. Guarded + fail-closed: a short-
    timeout POST of the signed digest; on ANY failure (unset URL, unreachable, bad
    response) the anchor stays ``PENDING-KORECHAIN-ANCHOR`` and is NEVER fabricated.
    Never raises. Returns the anchor fields to merge into the SQGA entry.
    """
    url = (os.getenv("KORECHAIN_ANCHOR_URL") or "").strip()
    if not url:
        return {"anchorState": "PENDING-KORECHAIN-ANCHOR"}
    import urllib.request

    payload = json.dumps(
        {
            "canonicalSha256": canonical_sha256,
            "lickSignatureHex": lick_sig,
            "operation": operation,
            "chainRoot": GENESIS_ROOT,
        }
    ).encode("utf-8")
    try:
        req = urllib.request.Request(
            url,
            data=payload,
            method="POST",
            headers={"content-type": "application/json", "accept": "application/json"},
        )
        with urllib.request.urlopen(
            req, timeout=2.5
        ) as resp:  # noqa: S310 - operator-set URL
            raw = resp.read().decode("utf-8", "replace")
        data = json.loads(raw) if raw else {}
        block_hash = None
        index = None
        if isinstance(data, dict):
            index = data.get("index")
            block_hash = data.get("blockHash") or data.get("block_hash")
        if block_hash:
            return {
                "anchorState": "ANCHORED",
                "anchorIndex": index,
                "anchorBlockHash": block_hash,
            }
        return {
            "anchorState": "PENDING-KORECHAIN-ANCHOR",
            "anchorError": "no blockHash in KoreChain response",
        }
    except Exception as exc:  # noqa: BLE001 - fail-closed: never fabricate an anchor
        return {
            "anchorState": "PENDING-KORECHAIN-ANCHOR",
            "anchorError": str(exc)[:160],
        }


def sqga_audit(
    service: str,
    operation: str,
    params: Optional[Dict[str, Any]],
    gate_outcome: str,
) -> Dict[str, Any]:
    """Write an authoritative action to the SQGA audit plane (fail-closed).

    Builds a signed intent envelope (correlationId/causationId/tenantId/actorKoreId/
    target/gateOutcome), LICK-HMAC signs it, computes the canonical SHA-256, and emits
    the durable structured record. Never raises and never lifts a gate; the on-chain
    anchor is honestly marked pending (no fabricated anchor).

    ``params`` may be any request payload dict (or None); ``actorKoreId``/``tenantId``
    are lifted from it when present. ``gate_outcome`` records the gate result, e.g.
    ``"REFUSED_BACKEND_NOT_WIRED"`` or ``"PROPOSED"``.
    """
    correlation_id = str(uuid.uuid4())
    actor = None
    tenant = "UNKNOWN"
    if isinstance(params, dict):
        actor = params.get("koreId") or params.get("actorKoreId")
        tenant = params.get("tenantId") or tenant
    envelope = {
        "plane": "SQGA",
        "fabric": FABRIC,
        "service": service,
        "operation": operation,
        "target": operation,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "tenantId": tenant,
        "actorKoreId": actor,
        "gateOutcome": gate_outcome,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    canonical = json.dumps(envelope, sort_keys=True, separators=(",", ":"))
    canonical_sha256 = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    key = lick_key()
    if key is not None:
        lick_sig = hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
        signed = True
    else:
        lick_sig = ""
        signed = False
    entry = {
        **envelope,
        "canonicalSha256": canonical_sha256,
        "lickSignatureHex": lick_sig,
        "signed": signed,
        "chainRoot": GENESIS_ROOT,
        **_korechain_anchor(canonical_sha256, lick_sig, operation),
    }
    try:
        _sqga_log.info(json.dumps({"sqga_entry": entry}))
    except Exception:  # noqa: BLE001 - the record must never break the request path
        pass
    return entry
