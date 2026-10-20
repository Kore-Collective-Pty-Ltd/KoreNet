"""Shared LICK-anchored evidence utilities for sovereign orchestrators.

This module is the single source of truth for:

1. LICK HMAC key resolution — byte-identical to
   :func:`korenet_infrastructure.reconciliation.broadcast_reconciliation_orchestrator.resolve_lick_hmac_key`
   and :meth:`MasterGenesisOrchestrator._resolve_hmac_key`.  A signature
   produced here verifies with any signature produced by the master
   orchestrator, and vice-versa.
2. Canonical JSON + SHA-256 root hashing.
3. HMAC-SHA256 LICK signing of ``{"canonical_sha256": ..., "payload": ...}``.
4. Atomic evidence-pack writes (temp-file + ``os.replace``).
5. Fail-closed exception surface.

Every sovereign orchestrator that previously returned a rubber-stamp
``status="COMPLETED"`` dataclass MUST use this module to produce a real
cryptographic attestation over the inputs it was given.  The evidence
pack written to disk is the only durable proof the orchestrator ran,
and the signature over ``(canonical_sha256, payload)`` is the only thing
the master / audit layer cares about.

No stubs.  Missing ``LICK_HMAC_KEY`` raises at resolve time.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


class SovereignEvidenceError(Exception):
    """Fail-closed exception raised from this module.

    Mirrors the ``BroadcastReconciliationError`` surface used by the real
    PR-10 orchestrator so catch blocks in master/composite orchestrators
    can treat the two as interchangeable when composing phases.
    """


# ──────────────────────────────────────────────────────────────────────
# LICK HMAC key resolution — byte-identical to the PR-10 helper.


def resolve_lick_hmac_key(raw: Optional[str]) -> bytes:
    """Canonical LICK HMAC key resolution.

    Accepts ``0x``-prefixed hex, raw hex, or arbitrary UTF-8.  Fail-closed
    on empty / missing key.
    """
    stripped = (raw or "").strip()
    if not stripped:
        raise SovereignEvidenceError("LICK_HMAC_KEY env var is required (fail-closed).")
    if stripped.startswith("0x"):
        try:
            key = bytes.fromhex(stripped[2:])
        except ValueError as exc:
            raise SovereignEvidenceError(
                f"LICK_HMAC_KEY 0x-prefix is not valid hex: {exc}"
            ) from exc
        if not key:
            raise SovereignEvidenceError(
                "LICK_HMAC_KEY 0x-prefix resolves to empty key (fail-closed)."
            )
        return key
    try:
        return bytes.fromhex(stripped)
    except ValueError:
        return stripped.encode("utf-8")


def load_hmac_key_from_env(
    env: Optional[Dict[str, str]] = None,
    var: str = "LICK_HMAC_KEY",
) -> bytes:
    source = env if env is not None else os.environ
    return resolve_lick_hmac_key(source.get(var, ""))


# ──────────────────────────────────────────────────────────────────────
# Canonical JSON + SHA-256 + LICK signing.


def utcnow() -> str:
    """UTC ISO-8601 timestamp, suffix-free."""
    return datetime.now(timezone.utc).isoformat()


def canonical_json(payload: Any) -> str:
    """Sort-keyed, separator-compact JSON — the single canonical
    serialization used across all sovereign orchestrators."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def canonical_sha256(payload: Any) -> str:
    """SHA-256 over the canonical JSON encoding of ``payload``."""
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def lick_sign(hmac_key: bytes, canonical_sha: str, payload: Any) -> str:
    """HMAC-SHA256 over ``{"canonical_sha256": canonical_sha, "payload": payload}``.

    Matches the signature envelope used by the PR-10 broadcast
    reconciliation orchestrator.  Verifiers must hash the same envelope.
    """
    envelope = {"canonical_sha256": canonical_sha, "payload": payload}
    blob = canonical_json(envelope).encode("utf-8")
    return hmac.new(hmac_key, blob, hashlib.sha256).hexdigest()


# ──────────────────────────────────────────────────────────────────────
# Atomic evidence-pack write.

_SLUG_RE = re.compile(r"[^A-Za-z0-9_.-]+")


def _sanitise(slug: str) -> str:
    """Conservative sanitiser — refuses path traversal + strips separators.

    Fail-closed on anything that escapes the orchestrator's evidence
    directory.  The slug is used directly as part of the output filename
    so it MUST NOT contain any path-navigation characters.
    """
    if not slug:
        raise SovereignEvidenceError("evidence slug is empty (fail-closed).")
    if "/" in slug or "\\" in slug or ".." in slug or slug.startswith("."):
        raise SovereignEvidenceError(
            f"evidence slug {slug!r} contains path separators (fail-closed)."
        )
    cleaned = _SLUG_RE.sub("_", slug).strip("_")
    if not cleaned:
        raise SovereignEvidenceError(
            f"evidence slug {slug!r} sanitised to empty (fail-closed)."
        )
    return cleaned


def evidence_dir(
    env: Optional[Dict[str, str]] = None,
    default: str = "/home/ubuntu/repos/KoreNet/deployments/sovereign_evidence",
) -> Path:
    """Resolve (and create) the sovereign evidence directory.

    Resolution order, first writable wins:
      1. ``KORENET_SOVEREIGN_EVIDENCE_DIR`` (production: a mounted volume).
      2. ``default`` (the dev workstation path).
      3. ``<tempdir>/korenet_sovereign_evidence`` — always writable.

    The function is import-safe under a non-root container user: the dev
    ``default`` (``/home/ubuntu/...``) is not creatable as uid 1000, so we
    fall back to a writable temp dir rather than raising ``PermissionError``
    at module import and aborting the whole API boot (the sovereign mesh
    router is mounted at import time).
    """
    source = env if env is not None else os.environ
    candidates = []
    configured = source.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "").strip()
    if configured:
        candidates.append(Path(configured))
    if default:
        candidates.append(Path(default))
    candidates.append(Path(tempfile.gettempdir()) / "korenet_sovereign_evidence")
    last_exc: Optional[OSError] = None
    for p in candidates:
        try:
            p.mkdir(parents=True, exist_ok=True)
            return p
        except OSError as exc:
            last_exc = exc
            continue
    # Should be unreachable (tempdir is writable); fail-closed if it is not.
    raise SovereignEvidenceError(
        f"no writable evidence directory among {candidates!r}: {last_exc}"
    )


def write_evidence_pack(
    target_dir: Path,
    slug: str,
    payload: Dict[str, Any],
    canonical_sha: str,
    signature: str,
) -> Path:
    """Atomically write ``{slug}-{canonical_sha[:12]}.json`` to ``target_dir``.

    The pack contains the full payload plus the canonical hash and LICK
    signature so the evidence stands alone when replayed.  Atomic write
    uses ``tempfile.mkstemp`` + ``os.replace`` to survive crashes / full
    disks / concurrent writers.
    """
    target_dir.mkdir(parents=True, exist_ok=True)
    safe = _sanitise(slug)
    out = target_dir / f"{safe}-{canonical_sha[:12]}.json"
    envelope = {
        "canonical_sha256": canonical_sha,
        "lick_signature_hex": signature,
        "evidence": payload,
    }
    fd, tmp = tempfile.mkstemp(prefix=f".{safe}.", dir=str(target_dir))
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(envelope, f, sort_keys=True, indent=2, default=str)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, out)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return out


# ──────────────────────────────────────────────────────────────────────
# Convenience helper used by every rewritten orchestrator.


def seal_phase(
    hmac_key: bytes,
    evidence_root: Path,
    slug: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    """Seal ``payload`` under LICK and persist the evidence pack.

    Returns a dict with:

    * ``canonical_sha256`` — hex root hash,
    * ``lick_signature_hex`` — HMAC-SHA256,
    * ``evidence_path`` — absolute path to the durable evidence pack,
    * ``sealed_at`` — UTC ISO timestamp.

    The same payload passed in is hashed as-is; callers are expected to
    provide a deterministic, already-serialisable dict (no live objects,
    no lambdas).  ``default=str`` in canonical_json catches stragglers
    but callers should not rely on it.
    """
    canonical_sha = canonical_sha256(payload)
    signature = lick_sign(hmac_key, canonical_sha, payload)
    path = write_evidence_pack(evidence_root, slug, payload, canonical_sha, signature)
    return {
        "canonical_sha256": canonical_sha,
        "lick_signature_hex": signature,
        "evidence_path": str(path),
        "sealed_at": utcnow(),
    }
