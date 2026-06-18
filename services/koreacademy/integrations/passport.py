"""KorePassport sovereign verifiable-credential (VC) bridge.

Bridges an issued KoreAcademy credential record into a W3C-style sovereign
verifiable credential anchored to the KorePassport surface.

Design contract (see ``integrations/__init__.py``):
  * Fail-open: construct cheaply, never raise on import, degrade gracefully
    when the remote KorePassport surface is unreachable.
  * Zero required environment: a fallback dev LICK key is used when no key
    env is configured. Remote anchoring only happens when ``KORE_PASSPORT_URL``
    is set.
  * Every outbound call carries a ``correlationId``.
  * Never store, log, or transmit secrets or PII.

The LICK proof is an HMAC-SHA256 envelope keyed by (in order of precedence):
``KORENET_LICK_HMAC_KEY`` / ``UNIVERSAL_LICK_HMAC_KEY`` / ``KORENET_SIGNING_KEY``,
falling back to a non-secret development key. This mirrors ``app.py``.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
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

    _LOG = KoreSovereignLogger("koreacademy-passport")
except Exception:  # pragma: no cover - degraded environment
    _LOG = None  # type: ignore[assignment]

# --------------------------------------------------------------------------- #
# Constants                                                                     #
# --------------------------------------------------------------------------- #
_ISSUER_DID = "did:kore:academy"
_VC_TYPES = ["VerifiableCredential", "KoreAcademyCredential"]
_PROOF_TYPE = "LickHmac2024"
_HTTP_TIMEOUT_S = 8


def _lick_key() -> bytes:
    """Resolve the LICK HMAC key, mirroring app.py precedence. Falls back to a
    non-secret development key so the adapter works with zero required env."""
    return (
        os.environ.get("KORENET_LICK_HMAC_KEY")
        or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
        or os.environ.get("KORENET_SIGNING_KEY")
        or "koreacademy-dev-lick-key"
    ).encode("utf-8")


def _passport_url() -> Optional[str]:
    url = os.environ.get("KORE_PASSPORT_URL")
    return url.rstrip("/") if url else None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _canonical(payload: Dict[str, Any]) -> str:
    """Deterministic canonical JSON for signing/verification."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _sign(canonical: str) -> str:
    return hmac.new(_lick_key(), canonical.encode("utf-8"), hashlib.sha256).hexdigest()


def _signable_core(vc: Dict[str, Any], created: str, nonce: str) -> Dict[str, Any]:
    """Stable subset of the VC that the LICK proof covers.

    Deliberately excludes runtime / remote-merged fields (``anchored``,
    ``proof`` and any server-added keys) so the proof verifies identically
    before and after remote anchoring."""
    return {
        "id": vc.get("id"),
        "type": vc.get("type"),
        "issuer": vc.get("issuer"),
        "issuanceDate": vc.get("issuanceDate"),
        "credentialSubject": vc.get("credentialSubject"),
        "proofMeta": {"type": _PROOF_TYPE, "created": created, "nonce": nonce},
    }


def _log_info(message: str, **ctx: Any) -> None:
    if _LOG is not None:
        try:
            _LOG.info(message, operation="passport", **ctx)
        except Exception:  # pragma: no cover - logging must never break flow
            pass


def _log_warn(message: str, **ctx: Any) -> None:
    if _LOG is not None:
        try:
            _LOG.warning(message, operation="passport", **ctx)
        except Exception:  # pragma: no cover - logging must never break flow
            pass


class PassportClient:
    """Bridges issued KoreAcademy credentials into KorePassport sovereign VCs.

    The client is cheap to construct and holds no secrets. Remote anchoring is
    attempted only when ``KORE_PASSPORT_URL`` is configured; otherwise (or on
    any failure) it returns the locally-signed VC with ``anchored = false``.
    """

    def __init__(self) -> None:
        self._endpoint = _passport_url()

    # --------------------------------------------------------------------- #
    # Public API                                                            #
    # --------------------------------------------------------------------- #
    def issue_passport_credential(
        self,
        holder: dict,
        credential_record: dict,
        *,
        correlation_id: Optional[str] = None,
    ) -> dict:
        """Build a W3C-style verifiable credential envelope from an issued
        academy credential record and (optionally) anchor it to KorePassport.

        Returns the VC dict. ``anchored`` reflects whether remote anchoring
        succeeded; on any remote failure the locally-signed VC is returned
        with ``{"anchored": false}`` (fail-open)."""
        holder = holder or {}
        credential_record = credential_record or {}
        cid = correlation_id or uuid.uuid4().hex

        holder_id = (
            holder.get("id")
            or holder.get("kore_id")
            or holder.get("did")
            or holder.get("email")
            or "did:kore:holder:unknown"
        )
        holder_name = holder.get("name") or holder.get("display_name")

        credential_id = credential_record.get("credential_id") or (
            "KA-" + uuid.uuid4().hex[:16].upper()
        )

        subject: Dict[str, Any] = {
            "id": holder_id,
            "credential": credential_record.get("credential"),
            "credentialId": credential_id,
            "track": credential_record.get("track_name"),
            "score": credential_record.get("score"),
        }
        if holder_name:
            subject["holder"] = holder_name
        if credential_record.get("title"):
            subject["title"] = credential_record.get("title")
        if credential_record.get("course_id"):
            subject["courseId"] = credential_record.get("course_id")

        vc: Dict[str, Any] = {
            "@context": [
                "https://www.w3.org/2018/credentials/v1",
                "https://schema.kore.cloud/academy/v1",
            ],
            "id": f"urn:kore:academy:vc:{credential_id}",
            "type": list(_VC_TYPES),
            "issuer": _ISSUER_DID,
            "issuanceDate": _now_iso(),
            "credentialSubject": subject,
            "correlationId": cid,
            "anchored": False,
        }

        # LICK proof over the stable signable core (see _signable_core).
        created = _now_iso()
        nonce = uuid.uuid4().hex
        signature = _sign(_canonical(_signable_core(vc, created, nonce)))
        vc["proof"] = {
            "type": _PROOF_TYPE,
            "created": created,
            "nonce": nonce,
            "verificationMethod": f"{_ISSUER_DID}#lick",
            "proofPurpose": "assertionMethod",
            "jws": signature,
        }

        endpoint = self._endpoint
        if not endpoint or _requests is None:
            _log_info(
                "KorePassport VC signed locally (no endpoint configured)",
                correlationId=cid,
                credentialId=credential_id,
                anchored=False,
            )
            return vc

        try:
            timestamp = _now_iso()
            resp = _requests.post(
                f"{endpoint}/api/v1/passport/credentials",
                data=_canonical(vc),
                headers={
                    "Content-Type": "application/json",
                    "X-Kore-LICK-Signature": signature,
                    "X-Kore-LICK-Timestamp": timestamp,
                    "X-Kore-LICK-Nonce": nonce,
                    "X-Correlation-Id": cid,
                    "correlationId": cid,
                },
                timeout=_HTTP_TIMEOUT_S,
            )
            resp.raise_for_status()
            remote = resp.json() if resp.content else {}
            if isinstance(remote, dict):
                vc.update(remote)
            vc["anchored"] = True
            _log_info(
                "KorePassport VC anchored",
                correlationId=cid,
                credentialId=credential_id,
                anchored=True,
            )
            return vc
        except Exception as exc:  # fail-open: return locally-signed VC
            _log_warn(
                f"KorePassport anchoring failed, returning local VC: {exc}",
                correlationId=cid,
                credentialId=credential_id,
                anchored=False,
            )
            vc["anchored"] = False
            return vc

    def verify(self, vc: dict) -> dict:
        """Recompute the LICK proof for a VC and report validity.

        Returns ``{"valid": bool, "reason": str}``."""
        if not isinstance(vc, dict):
            return {"valid": False, "reason": "vc is not a dict"}

        proof = vc.get("proof")
        if not isinstance(proof, dict):
            return {"valid": False, "reason": "missing proof"}

        if proof.get("type") != _PROOF_TYPE:
            return {"valid": False, "reason": "unsupported proof type"}

        signature = proof.get("jws")
        created = proof.get("created")
        nonce = proof.get("nonce")
        if not signature or not created or not nonce:
            return {"valid": False, "reason": "incomplete proof"}

        # Recompute over the same stable core covered at issue time, so the
        # proof verifies identically before and after remote anchoring.
        expected = _sign(_canonical(_signable_core(vc, created, nonce)))

        if hmac.compare_digest(expected, str(signature)):
            return {"valid": True, "reason": "ok"}
        return {"valid": False, "reason": "signature mismatch"}


# --------------------------------------------------------------------------- #
# Module-level singleton + helpers                                             #
# --------------------------------------------------------------------------- #
_CLIENT: Optional[PassportClient] = None


def get_passport_client() -> PassportClient:
    """Return the process-wide singleton PassportClient."""
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = PassportClient()
    return _CLIENT


def passport_status() -> dict:
    """Lightweight readiness probe. ``configured`` is always true (the adapter
    works with zero required env via the dev key); ``endpoint_set`` reflects
    whether remote anchoring is wired via ``KORE_PASSPORT_URL``."""
    endpoint_set = _passport_url() is not None
    return {
        "configured": _requests is not None,
        "endpoint_set": endpoint_set,
    }
