"""QU.E.S.T. operator-readiness adapter for KoreAcademy.

Bridges earned KoreAcademy certification credentials to the KoreNet
QU.E.S.T. operator-readiness / quorum programme. The portal awards
verifiable certification credentials (see ``courses.py`` / the credential
record shape ``{course_id, title, track_name, credential, credential_id,
score, issued, lick, email}``); this adapter turns a set of those earned
credential codes into an informational *readiness attestation* that
QU.E.S.T. doctrine uses as an input to operator-readiness gating.

Design contract (see ``integrations/__init__.py``):
  * Fail-open: never raise on import, construct cheaply, degrade gracefully
    when the remote QU.E.S.T. surface is unreachable or unconfigured.
  * Every outbound call and log line carries a ``correlationId``.
  * Never store, log or transmit secrets or PII (the operator email is
    redacted in all structured logs).
  * Configuration is read from environment variables only (``QUEST_URL``).

IMPORTANT: a readiness attestation is *informational* here. It is not a
state-changing payment / runbook operation, so it may be produced fully
offline. It must NEVER claim a live GO-LIVE arming: ``armed_go_live`` is
forced ``False`` on every attestation, including after merging a remote
QU.E.S.T. response.
"""

from __future__ import annotations

import hashlib
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

# Guarded optional dependency: the adapter works fully offline without it.
try:  # pragma: no cover - import guard
    import requests as _requests
except Exception:  # pragma: no cover - import guard
    _requests = None  # type: ignore[assignment]

# Guarded structured logger: korenet_observability pulls in Flask, which may
# not be installed in every environment that merely imports this adapter.
try:  # pragma: no cover - import guard
    from korenet_observability import KoreSovereignLogger  # type: ignore
except Exception:  # pragma: no cover - import guard

    class KoreSovereignLogger:  # type: ignore[no-redef]
        """Minimal fail-open stand-in when observability is unavailable."""

        def __init__(self, *_args: Any, **_kwargs: Any) -> None:
            import logging

            self._inner = logging.getLogger("koreacademy.quest")

        def info(self, message: str, operation: str = "general", **ctx: Any) -> None:
            self._inner.info("%s %s", operation, message)

        def warning(self, message: str, operation: str = "general", **ctx: Any) -> None:
            self._inner.warning("%s %s", operation, message)

        def error(self, message: str, operation: str = "general", **ctx: Any) -> None:
            self._inner.error("%s %s", operation, message)


_SERVICE_NAME = "koreacademy-quest"

# Readiness tiers, ordered weakest to strongest.
TIER_NONE = "NONE"
TIER_ORIENTED = "ORIENTED"
TIER_OPERATOR = "OPERATOR"
TIER_COMMANDER = "COMMANDER"

_HTTP_TIMEOUT_S = 5


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _redact_operator(email: str) -> str:
    """Stable, non-reversible operator reference for logs (never the raw PII)."""
    digest = hashlib.sha256((email or "").strip().lower().encode("utf-8")).hexdigest()
    return f"op-{digest[:12]}"


def _normalize_codes(credential_codes: Optional[List[str]]) -> List[str]:
    """Trim, drop blanks/non-strings and de-duplicate while preserving order."""
    seen: set[str] = set()
    out: List[str] = []
    for raw in credential_codes or []:
        if not isinstance(raw, str):
            continue
        code = raw.strip()
        if not code or code.lower() in seen:
            continue
        seen.add(code.lower())
        out.append(code)
    return out


def _track_of(code: str) -> str:
    """Track key for a credential code (``ssp-201`` -> ``ssp``)."""
    return code.split("-", 1)[0].lower()


def _is_advanced(code: str) -> bool:
    """A credential beyond foundation level (course number >= 200)."""
    tail = code.rsplit("-", 1)[-1]
    digits = "".join(ch for ch in tail if ch.isdigit())
    try:
        return int(digits) >= 200
    except ValueError:
        return False


def _derive_tier(codes: List[str]) -> str:
    """Derive a readiness tier from how many / which credentials are held.

    * COMMANDER: broad mastery - 5+ credentials, or 4+ distinct tracks, or
      3+ advanced (practitioner-level) credentials.
    * OPERATOR: competent breadth - 2+ credentials, 2+ distinct tracks, or
      any advanced credential.
    * ORIENTED: at least one credential earned.
    * NONE: no credentials at all.
    """
    if not codes:
        return TIER_NONE
    tracks = {_track_of(c) for c in codes}
    advanced = sum(1 for c in codes if _is_advanced(c))
    if len(codes) >= 5 or len(tracks) >= 4 or advanced >= 3:
        return TIER_COMMANDER
    if len(codes) >= 2 or len(tracks) >= 2 or advanced >= 1:
        return TIER_OPERATOR
    return TIER_ORIENTED


class QuestClient:
    """Links earned KoreAcademy credentials to QU.E.S.T. operator readiness.

    When ``QUEST_URL`` is set (and ``requests`` is importable) the client POSTs
    the locally-derived attestation to the QU.E.S.T. surface and merges the
    response; otherwise it returns the locally-derived attestation tagged
    ``{"source": "derived"}``. Either way the result is informational and
    never asserts a live GO-LIVE arming.
    """

    def __init__(self, quest_url: Optional[str] = None) -> None:
        configured = quest_url if quest_url is not None else os.getenv("QUEST_URL")
        self._quest_url = (configured or "").strip().rstrip("/")
        self._log = KoreSovereignLogger(_SERVICE_NAME)
        self._lock = threading.Lock()
        # Last attestation per operator (email -> attestation dict). In-memory
        # only; this is informational readiness state, never a secrets/PII store.
        self._attestations: Dict[str, Dict[str, Any]] = {}

    @property
    def endpoint_set(self) -> bool:
        return bool(self._quest_url)

    @property
    def configured(self) -> bool:
        """True when the adapter can actually reach a remote QU.E.S.T. surface."""
        return bool(self._quest_url) and _requests is not None

    def attest_operator_readiness(
        self,
        email: str,
        credential_codes: List[str],
        *,
        correlation_id: Optional[str] = None,
    ) -> dict:
        """Produce a readiness attestation for an operator from their credentials."""
        cid = correlation_id or uuid.uuid4().hex
        operator = (email or "").strip()
        codes = _normalize_codes(credential_codes)
        tier = _derive_tier(codes)

        attestation: Dict[str, Any] = {
            "operator": operator,
            "credentials": codes,
            "readiness_tier": tier,
            "attested_at": _now_iso(),
            "correlationId": cid,
            # Informational only - never a live GO-LIVE arming.
            "armed_go_live": False,
        }

        result = self._maybe_post(attestation, cid)
        # Defensive: a remote response must never flip this adapter into
        # claiming a live arming.
        result["armed_go_live"] = False

        with self._lock:
            if operator:
                self._attestations[operator.lower()] = result

        self._log.info(
            "operator readiness attested",
            operation="attest_operator_readiness",
            correlationId=cid,
            operator_ref=_redact_operator(operator),
            credential_count=len(codes),
            readiness_tier=result.get("readiness_tier"),
            source=result.get("source"),
        )
        return result

    def readiness_status(self, email: str) -> dict:
        """Last attestation for the operator, or ``{"readiness_tier": "NONE"}``."""
        operator = (email or "").strip().lower()
        with self._lock:
            existing = self._attestations.get(operator)
        if existing is not None:
            return dict(existing)
        return {"readiness_tier": TIER_NONE}

    def _maybe_post(self, attestation: Dict[str, Any], cid: str) -> Dict[str, Any]:
        """POST to QU.E.S.T. and merge the response, or fall back to derived."""
        if not self._quest_url or _requests is None:
            return {**attestation, "source": "derived"}

        url = f"{self._quest_url}/api/v1/quest/operator-readiness"
        try:
            resp = _requests.post(
                url,
                json=attestation,
                headers={
                    "Content-Type": "application/json",
                    "X-Correlation-Id": cid,
                },
                timeout=_HTTP_TIMEOUT_S,
            )
            resp.raise_for_status()
            body = resp.json()
            if not isinstance(body, dict):
                raise ValueError("QU.E.S.T. response was not a JSON object")
            return {**attestation, **body, "source": "quest"}
        except Exception as exc:  # fail-open: degrade to the derived attestation
            self._log.warning(
                "QU.E.S.T. attestation POST failed; using derived attestation",
                operation="attest_operator_readiness",
                correlationId=cid,
                error_type=type(exc).__name__,
            )
            return {**attestation, "source": "derived", "remote_error": True}


# --------------------------------------------------------------------------- #
# Module singleton + status                                                    #
# --------------------------------------------------------------------------- #

_CLIENT: Optional[QuestClient] = None
_CLIENT_LOCK = threading.Lock()


def get_quest_client() -> QuestClient:
    """Return the process-wide :class:`QuestClient` singleton."""
    global _CLIENT
    if _CLIENT is None:
        with _CLIENT_LOCK:
            if _CLIENT is None:
                _CLIENT = QuestClient()
    return _CLIENT


def quest_status() -> dict:
    """Lightweight adapter status for health surfaces."""
    client = get_quest_client()
    return {
        "configured": client.configured,
        "endpoint_set": client.endpoint_set,
    }


__all__ = [
    "QuestClient",
    "get_quest_client",
    "quest_status",
    "TIER_NONE",
    "TIER_ORIENTED",
    "TIER_OPERATOR",
    "TIER_COMMANDER",
]
