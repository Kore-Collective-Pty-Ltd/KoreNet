"""KoreLedger (ULL) / KoreChain anchoring for issued KoreAcademy credentials.

Anchors an issued academy credential record into the sovereign provenance
chain (source -> ULL anchor -> ledger proof) to produce a tamper-evident
proof that the credential was genuinely issued by KoreAcademy.

Design contract (mirrors ``integrations/passport.py``):
  * Fail-open: this is education evidence, not a payment op. Constructs
    cheaply, never raises on import, and degrades gracefully when the remote
    KoreChain surface is unreachable or unconfigured.
  * Zero required environment: a non-secret development LICK key is used when
    no key env is configured. Remote double-anchoring only happens when
    ``KORECHAIN_URL`` is set.
  * Every outbound call / event carries a ``correlationId``.
  * Never store, log, or transmit secrets or PII. The subject email is bound
    into the proof only as an irreversible SHA-256 digest.

The LICK proof is an HMAC-SHA256 envelope keyed by (in order of precedence):
``KORENET_LICK_HMAC_KEY`` / ``UNIVERSAL_LICK_HMAC_KEY`` / ``KORENET_SIGNING_KEY``,
falling back to a non-secret development key. This mirrors ``app.py``.

Determinism: the same ``credential_record`` always yields the same
``anchor_id`` and the same ``lick`` (the signed core excludes timestamps and
any remote-merged fields).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

# ``requests`` is a hard dependency of the repo, but guard the import so this
# module never raises at import time on a degraded environment (fail-open).
try:  # pragma: no cover - exercised implicitly
    import requests as _requests
except Exception:  # pragma: no cover - degraded environment
    _requests = None  # type: ignore[assignment]

# Structured JSON logger (guarded import - observability is best-effort).
try:  # pragma: no cover - exercised implicitly
    from korenet_observability import KoreSovereignLogger  # type: ignore

    _LOG = KoreSovereignLogger("koreacademy-anchor")
except Exception:  # pragma: no cover - degraded environment
    _LOG = None  # type: ignore[assignment]

__all__ = [
    "anchor_credential",
    "verify_anchor",
    "get_provenance",
    "anchor_status",
]

# --------------------------------------------------------------------------- #
# Constants                                                                     #
# --------------------------------------------------------------------------- #
_ANCHOR_TYPE = "KoreAcademyCredentialAnchor"
_ANCHOR_PREFIX = "KA-ANCHOR-"
_ULL_NS = "ull:kore:academy"
_HTTP_TIMEOUT_S = 8
# W26 credential scrub: no literal dev key committed. Dev mode must supply
# KOREACADEMY_DEV_LICK_KEY explicitly; production uses the LICK env chain.
_DEV_KEY = os.environ.get("KOREACADEMY_DEV_LICK_KEY")

# Retained map of issued anchors so the proof can be re-verified and the
# provenance chain reconstructed. Keyed by ``anchor_id``. Holds no PII.
_LOCK = threading.Lock()
_ANCHORS: Dict[str, Dict[str, Any]] = {}


# --------------------------------------------------------------------------- #
# Key + helpers                                                                 #
# --------------------------------------------------------------------------- #
def _lick_env_key() -> Optional[str]:
    """Return the configured LICK key env value, or ``None`` if only the dev
    fallback is available."""
    return (
        os.environ.get("KORENET_LICK_HMAC_KEY")
        or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
        or os.environ.get("KORENET_SIGNING_KEY")
    )


def _lick_key() -> bytes:
    """Resolve the LICK HMAC key, mirroring app.py precedence. Fail closed:
    raises when neither a real LICK key nor an explicit dev key is configured."""
    key = _lick_env_key() or _DEV_KEY
    if not key:
        raise RuntimeError(
            "LICK HMAC key not configured — set KORENET_LICK_HMAC_KEY / "
            "UNIVERSAL_LICK_HMAC_KEY / KORENET_SIGNING_KEY (or "
            "KOREACADEMY_DEV_LICK_KEY for local dev). No literal fallback (W26)."
        )
    return key.encode("utf-8")


def _korechain_url() -> Optional[str]:
    url = os.environ.get("KORECHAIN_URL")
    return url.rstrip("/") if url else None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _canonical(payload: Dict[str, Any]) -> str:
    """Deterministic canonical JSON for signing/verification."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _sign(canonical: str) -> str:
    return hmac.new(_lick_key(), canonical.encode("utf-8"), hashlib.sha256).hexdigest()


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _subject_hash(email: Any) -> Optional[str]:
    """Bind the subject identity into the proof without retaining PII."""
    if not email:
        return None
    return _sha256_hex(str(email).strip().lower())


def _credential_id(record: Dict[str, Any]) -> str:
    """Resolve the credential id. Falls back to a deterministic id derived from
    the record's stable fields so determinism holds even when ``credential_id``
    is absent."""
    cid = record.get("credential_id")
    if cid:
        return str(cid)
    seed = "|".join(
        str(record.get(k, ""))
        for k in ("email", "course_id", "title", "score", "issued", "lick")
    )
    return "KA-" + _sha256_hex(seed)[:16].upper()


def _anchor_id(credential_id: str) -> str:
    """Deterministic anchor id derived solely from the credential id."""
    return _ANCHOR_PREFIX + _sha256_hex("anchor|" + credential_id)[:24].upper()


def _ull_ref(credential_id: str) -> str:
    """Deterministic ULL anchor reference for the credential."""
    return f"{_ULL_NS}:{_sha256_hex('ull|' + credential_id)[:32]}"


def _signing_core(
    record: Dict[str, Any], anchor_id: str, ull_ref: str
) -> Dict[str, Any]:
    """Stable subset the LICK proof covers. Deliberately excludes timestamps
    and any remote-merged fields so the proof verifies identically before and
    after remote anchoring, and is identical across repeated calls."""
    return {
        "anchorId": anchor_id,
        "type": _ANCHOR_TYPE,
        "credentialId": _credential_id(record),
        "ullRef": ull_ref,
        "credential": {
            "title": record.get("title"),
            "courseId": record.get("course_id"),
            "track": record.get("track_name"),
            "credential": record.get("credential"),
            "score": record.get("score"),
            "issued": record.get("issued"),
            "credentialLick": record.get("lick"),
            "subjectHash": _subject_hash(record.get("email")),
        },
    }


def _log_info(message: str, **ctx: Any) -> None:
    if _LOG is not None:
        try:
            _LOG.info(message, operation="anchor", **ctx)
        except Exception:  # pragma: no cover - logging must never break flow
            pass


def _log_warn(message: str, **ctx: Any) -> None:
    if _LOG is not None:
        try:
            _LOG.warning(message, operation="anchor", **ctx)
        except Exception:  # pragma: no cover - logging must never break flow
            pass


def _emit_chain_event(event_type: str, **payload: Any) -> None:
    """Publish a chain event (korenet-chain-events) when a logger is available.
    Best-effort: never raises."""
    if _LOG is None:
        return
    try:
        _LOG.chain_event(event_type, topic="chain", **payload)
    except Exception:  # pragma: no cover - events must never break flow
        pass


# --------------------------------------------------------------------------- #
# Public API                                                                    #
# --------------------------------------------------------------------------- #
def anchor_credential(
    credential_record: dict,
    *,
    correlation_id: Optional[str] = None,
) -> dict:
    """Anchor an issued KoreAcademy credential to the ULL (and, when wired,
    double-anchor to a remote KoreChain).

    Returns a dict describing the anchor. ``anchored`` is ``True`` only when a
    remote KoreChain accepted the receipt; otherwise a local ULL anchor is
    produced (``anchored=False``, ``double_anchor=False``) and a chain event is
    emitted via the sovereign logger when available. Fail-open: any remote
    failure degrades to the local anchor rather than raising.
    """
    record = credential_record or {}
    cid = correlation_id or uuid.uuid4().hex

    credential_id = _credential_id(record)
    anchor_id = _anchor_id(credential_id)
    ull_ref = _ull_ref(credential_id)

    core = _signing_core(record, anchor_id, ull_ref)
    lick = _sign(_canonical(core))

    anchor: Dict[str, Any] = {
        "anchor_id": anchor_id,
        "ull_ref": ull_ref,
        "chain_ref": None,
        "lick": lick,
        "anchored_at": _now_iso(),
        "anchored": False,
        "double_anchor": False,
    }

    endpoint = _korechain_url()
    if endpoint and _requests is not None:
        receipt = {
            "type": "DoubleAnchorReceipt",
            "anchorId": anchor_id,
            "credentialId": credential_id,
            "ullRef": ull_ref,
            "lick": lick,
            "core": core,
            "correlationId": cid,
        }
        try:
            resp = _requests.post(
                f"{endpoint}/api/v1/chain/anchors",
                data=_canonical(receipt),
                headers={
                    "Content-Type": "application/json",
                    "X-Kore-LICK-Signature": lick,
                    "X-Correlation-Id": cid,
                    "correlationId": cid,
                },
                timeout=_HTTP_TIMEOUT_S,
            )
            resp.raise_for_status()
            remote = resp.json() if resp.content else {}
            if isinstance(remote, dict):
                # Merge remote fields without clobbering our authoritative
                # local proof (anchor_id / ull_ref / lick).
                for key, value in remote.items():
                    if key not in ("anchor_id", "ull_ref", "lick"):
                        anchor[key] = value
            anchor["chain_ref"] = (
                anchor.get("chain_ref")
                or remote.get("chain_ref")
                or (f"chain:kore:{_sha256_hex('chain|' + anchor_id)[:32]}")
            )
            anchor["anchored"] = True
            anchor["double_anchor"] = True
            _log_info(
                "Credential double-anchored to KoreChain",
                correlationId=cid,
                anchorId=anchor_id,
                anchored=True,
            )
        except Exception as exc:  # fail-open: degrade to local ULL anchor
            anchor["chain_ref"] = None
            anchor["anchored"] = False
            anchor["double_anchor"] = False
            _log_warn(
                f"KoreChain anchoring failed, retaining local ULL anchor: {exc}",
                correlationId=cid,
                anchorId=anchor_id,
                anchored=False,
            )
            _emit_chain_event(
                "academy.credential.anchor.local",
                anchorId=anchor_id,
                credentialId=credential_id,
                ullRef=ull_ref,
                correlationId=cid,
            )
    else:
        _emit_chain_event(
            "academy.credential.anchor.local",
            anchorId=anchor_id,
            credentialId=credential_id,
            ullRef=ull_ref,
            correlationId=cid,
        )
        _log_info(
            "Credential anchored locally to ULL (no KoreChain configured)",
            correlationId=cid,
            anchorId=anchor_id,
            anchored=False,
        )

    with _LOCK:
        _ANCHORS[anchor_id] = {
            "core": core,
            "lick": lick,
            "credential_id": credential_id,
            "ull_ref": ull_ref,
            "chain_ref": anchor["chain_ref"],
            "anchored": anchor["anchored"],
            "double_anchor": anchor["double_anchor"],
            "anchored_at": anchor["anchored_at"],
        }

    return anchor


def verify_anchor(anchor_id: str) -> dict:
    """Recompute the LICK proof over the retained anchor and report validity.

    Returns ``{"valid": bool, "reason": str}``."""
    if not anchor_id:
        return {"valid": False, "reason": "missing anchor_id"}

    with _LOCK:
        entry = _ANCHORS.get(anchor_id)
        snapshot = dict(entry) if entry else None

    if snapshot is None:
        return {"valid": False, "reason": "unknown anchor"}

    core = snapshot.get("core")
    stored_lick = snapshot.get("lick")
    if not isinstance(core, dict) or not stored_lick:
        return {"valid": False, "reason": "incomplete anchor"}

    expected = _sign(_canonical(core))
    if hmac.compare_digest(expected, str(stored_lick)):
        return {"valid": True, "reason": "ok"}
    return {"valid": False, "reason": "signature mismatch"}


def get_provenance(anchor_id: str) -> dict:
    """Return the sovereign provenance chain (source -> ULL anchor -> ledger
    proof) for a retained anchor, or ``{"found": False}`` if unknown."""
    with _LOCK:
        entry = _ANCHORS.get(anchor_id)
        snapshot = dict(entry) if entry else None

    if snapshot is None:
        return {"found": False}

    chain_ref = snapshot.get("chain_ref")
    ledger_proof = None
    if chain_ref:
        ledger_proof = {
            "chainRef": chain_ref,
            "anchored": snapshot.get("anchored", False),
            "doubleAnchor": snapshot.get("double_anchor", False),
        }

    return {
        "source": {
            "type": _ANCHOR_TYPE,
            "credentialId": snapshot.get("credential_id"),
            "anchorId": anchor_id,
        },
        "ull_anchor": {
            "ullRef": snapshot.get("ull_ref"),
            "lick": snapshot.get("lick"),
            "anchoredAt": snapshot.get("anchored_at"),
        },
        "ledger_proof": ledger_proof,
    }


def anchor_status() -> dict:
    """Lightweight readiness probe.

    ``keyed`` reflects whether a real LICK key env is configured (vs the dev
    fallback); ``chain_configured`` reflects whether remote double-anchoring is
    wired via ``KORECHAIN_URL``; ``anchors`` is the count of retained anchors.
    """
    with _LOCK:
        count = len(_ANCHORS)
    return {
        "keyed": _lick_env_key() is not None,
        "chain_configured": _korechain_url() is not None,
        "anchors": count,
    }
