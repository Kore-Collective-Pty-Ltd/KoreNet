"""Benjii Prime runtime — Sovereign Quantum Global Audit (SQGA) plane.

The SQGA is KoreNet's fleet-wide, append-only, quantum-resistant audit plane
(NEXUS Quantum Sovereign Mesh Fabric). Benjii Prime is its audit authority: every
authoritative decision, policy outcome, approval, break-glass change, execution,
and error is written to the SQGA *before* it is treated as authoritative.

Each SQGA entry binds:
  * the record's ``record_hash`` (the hash-chained audit record),
  * a **LICK-HMAC signature** over that hash (``X-Kore-LICK`` scheme:
    HMAC-SHA256 over ``timestamp . nonce . record_hash``), keyed from Key Vault
    (``KORENET_LICK_HMAC_KEY`` / ``LICK_KEY_<AGENT>``), and
  * the **KoreChain anchor** — a GENESIS-07 hash-chained ledger block whose
    ``block_hash`` proves the record's inclusion and ordering.

Fail-closed (NO_SILENT_FAILURES): if an authoritative record cannot be LICK-signed
or KoreChain-anchored, :class:`SqgaError` is raised and the action that produced it
is refused — no unauditable authoritative act proceeds. This is the real audit
plane, not a local-only hash chain: it is quantum-resistant (LICK-HMAC over Key
Vault material) and anchored to the sovereign ledger.
"""

from __future__ import annotations

import os
import secrets
import threading
from datetime import datetime, timezone
from typing import Any, Mapping, Optional, Tuple

import koreid
from korechain import KoreChain, KoreChainError
from quest_security import QuestConfig, QuestValidator

__all__ = ["SqgaError", "SqgaPlane", "build_sqga_plane"]


class SqgaError(Exception):
    """Raised when an authoritative record cannot be signed/anchored."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SqgaPlane:
    """LICK-signing + KoreChain-anchoring audit authority.

    ``authority_kore_id`` is the KoreID under which anchors are written; it MUST
    be valid (ENFORCE_KOREID). ``lick_key`` is the HMAC key resolved from Key
    Vault; without it the plane cannot sign and — when ``require`` is set — every
    authoritative append is refused.
    """

    def __init__(
        self,
        *,
        authority_kore_id: str,
        lick_key: Optional[str],
        korechain: KoreChain,
        agent_id: str = "benjii-prime",
        validator: Optional[QuestValidator] = None,
        require: bool = True,
    ) -> None:
        if not authority_kore_id or not koreid.is_valid(str(authority_kore_id)):
            raise SqgaError(
                f"SQGA authority KoreID is missing/invalid: {authority_kore_id!r}"
            )
        if require and not lick_key:
            raise SqgaError(
                "SQGA requires a LICK-HMAC key (KORENET_LICK_HMAC_KEY) — "
                "refusing to run an unsigned audit plane in enforced mode"
            )
        self._authority = authority_kore_id
        self._lick_key = lick_key
        self._chain = korechain
        self._agent_id = agent_id
        self._validator = validator or QuestValidator(QuestConfig.from_env())
        self._require = require
        self._lock = threading.RLock()

    @property
    def enforced(self) -> bool:
        return self._require

    def sign_and_anchor(
        self, record_hash: str, context: Mapping[str, Any]
    ) -> Tuple[
        Optional[str], Optional[str], Optional[str], Optional[int], Optional[str]
    ]:
        """Return ``(signature, timestamp, nonce, chain_index, chain_block_hash)``.

        Fail-closed: raises :class:`SqgaError` if signing/anchoring fails while the
        plane is enforced. When not enforced (dev), a missing key yields ``None``
        signature but the KoreChain anchor is still attempted.
        """
        with self._lock:
            signature: Optional[str] = None
            timestamp: Optional[str] = None
            nonce: Optional[str] = None
            if self._lick_key:
                timestamp = _now_iso()
                nonce = secrets.token_hex(16)
                try:
                    signature = self._validator.sign_lick(
                        self._lick_key, timestamp, nonce, record_hash.encode("utf-8")
                    )
                except Exception as exc:  # noqa: BLE001 - fail-closed
                    raise SqgaError(f"SQGA LICK signing failed: {exc}") from exc
            elif self._require:
                raise SqgaError("SQGA enforced but no LICK key available to sign")

            try:
                block = self._chain.append(
                    self._authority,
                    {
                        "recordHash": record_hash,
                        "lickSignature": signature,
                        "lickTimestamp": timestamp,
                        "lickNonce": nonce,
                        "context": dict(context),
                    },
                )
            except KoreChainError as exc:
                raise SqgaError(f"SQGA KoreChain anchoring failed: {exc}") from exc
            except Exception as exc:  # noqa: BLE001 - fail-closed
                raise SqgaError(f"SQGA anchoring error: {exc}") from exc
            return signature, timestamp, nonce, block.index, block.block_hash

    def verify(
        self,
        record_hash: str,
        signature: Optional[str],
        timestamp: Optional[str],
        nonce: Optional[str],
    ) -> bool:
        """Recompute the LICK-HMAC and compare (tamper check for a single record)."""
        if not self._lick_key or not signature or not timestamp or not nonce:
            return signature is None and not self._require
        try:
            expected = self._validator.sign_lick(
                self._lick_key, timestamp, nonce, record_hash.encode("utf-8")
            )
        except Exception:  # noqa: BLE001
            return False
        return secrets.compare_digest(expected, signature)

    def chain_head(self) -> Optional[Mapping[str, Any]]:
        try:
            head = self._chain.head()
        except Exception:  # noqa: BLE001 - empty chain / not initialised
            return None
        return {"index": head.index, "blockHash": head.block_hash}

    def chain_valid(self) -> bool:
        try:
            return bool(self._chain.validate())
        except Exception:  # noqa: BLE001
            return False


def build_sqga_plane(
    *,
    authority_kore_id: str,
    korechain: KoreChain,
    agent_id: str = "benjii-prime",
    require: Optional[bool] = None,
) -> Optional[SqgaPlane]:
    """Construct the SQGA plane from environment.

    LICK key resolved from ``KORENET_LICK_HMAC_KEY`` / ``LICK_KEY_<AGENT>``
    (Key Vault backed). In production (``RUNTIME_ENV=production``) the plane is
    ENFORCED (fail-closed) unless ``SQGA_ENFORCE=false`` is set explicitly.
    Returns ``None`` only when SQGA is neither configured nor required (dev with
    no key and not enforced).
    """
    env = (os.getenv("RUNTIME_ENV") or "dev").strip().lower()
    enforce = (
        require
        if require is not None
        else (
            os.getenv("SQGA_ENFORCE", "true" if env == "production" else "false")
            .strip()
            .lower()
            == "true"
        )
    )
    safe = "".join(c if c.isalnum() else "_" for c in agent_id).upper()
    lick_key = (
        os.getenv(f"LICK_KEY_{safe}") or os.getenv("KORENET_LICK_HMAC_KEY") or None
    )
    if not enforce and not lick_key:
        return None
    return SqgaPlane(
        authority_kore_id=authority_kore_id,
        lick_key=lick_key,
        korechain=korechain,
        agent_id=agent_id,
        require=enforce,
    )
