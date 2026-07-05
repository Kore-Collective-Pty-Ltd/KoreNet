"""OneKore unified sovereign identity (KoreID) bridge for the KoreAcademy portal.

This adapter maps a KoreAcademy portal user (the ``session['user']`` dict
produced by ``korenet_auth`` -- ``{sub, name, email, roles, auth_method}``) onto
the OneKore unified sovereign identity, the platform-wide KoreID.

Design contract (see ``integrations/__init__.py``):
  * No hard dependency on the OneKore service being reachable. The client
    constructs cheaply, never raises on import, and degrades gracefully: when
    ``ONEKORE_URL`` (or ``KOREID_URL``) is not configured -- or the remote call
    fails -- it DERIVES a stable, deterministic KoreID from the email instead
    of failing.
  * Every outbound call and log entry carries a ``correlationId``.
  * Never store, log, or transmit secrets or PII. Only the email domain
    category is reasoned about for logging; raw emails are never logged.
  * Configuration is read from environment variables only.

Environment variables:
  ONEKORE_URL / KOREID_URL   Base URL of the OneKore identity service. When set,
                             ``resolve_identity`` / ``link_credential`` call it
                             over HTTP. When unset, the adapter runs offline and
                             derives identities deterministically.
  ONEKORE_TIMEOUT            Per-request timeout in seconds (default 5).
"""

from __future__ import annotations

import hashlib
import os
import threading
from typing import Any, Dict, Optional

# Guarded ``requests`` import. The adapter must import with zero env and no
# optional deps. ``requests`` is the only network dependency; when it is
# unavailable we behave as if offline (derive locally) rather than raising.
try:  # pragma: no cover - exercised implicitly by import smoke test
    import requests as _requests  # type: ignore
except Exception:  # pragma: no cover - requests should normally be present
    _requests = None  # type: ignore

# Guarded sovereign logger import. korenet_observability lives one directory up
# (services/koreacademy/). Import defensively so the adapter never fails to
# import in a bare environment.
try:  # pragma: no cover - depends on sys.path wiring of the host portal
    from korenet_observability import KoreSovereignLogger  # type: ignore

    _LOG: Any = KoreSovereignLogger("koreacademy.onekore")
except Exception:  # pragma: no cover - fall back to a no-op logger
    _LOG = None


# OneKore groups personas into coarse role families. These are inferred from the
# portal roles and email when the remote service is not consulted.
_ROLE_FAMILIES = ("TEC", "ADM", "GOV", "OPS")
_DEFAULT_ROLE_FAMILY = "OPS"

_ADM_ROLE_TOKENS = ("admin", "superadmin", "portal_admin", "owner")
_GOV_ROLE_TOKENS = ("compliance", "legal", "auditor", "governance", "regulator")
_TEC_ROLE_TOKENS = ("engineer", "developer", "devops", "sre", "architect", "tech")

_ADM_EMAIL_TOKENS = ("admin", "ceo", "cfo", "director", "exec")
_GOV_EMAIL_TOKENS = ("compliance", "legal", "audit", "governance", "risk")
_TEC_EMAIL_TOKENS = ("eng", "dev", "ops-tech", "sre", "platform")


def _truthy(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _endpoint() -> str:
    """Resolve the configured OneKore base URL (ONEKORE_URL or KOREID_URL)."""
    for name in ("ONEKORE_URL", "KOREID_URL"):
        value = os.environ.get(name, "").strip()
        if value:
            return value.rstrip("/")
    return ""


def _timeout() -> float:
    raw = os.environ.get("ONEKORE_TIMEOUT", "").strip()
    try:
        parsed = float(raw)
        if parsed > 0:
            return parsed
    except (TypeError, ValueError):
        pass
    return 5.0


def _log_info(
    message: str, operation: str, correlation_id: Optional[str], **ctx: Any
) -> None:
    if _LOG is None:
        return
    try:
        _LOG.info(message, operation=operation, correlationId=correlation_id, **ctx)
    except Exception:
        pass


def _log_warning(
    message: str, operation: str, correlation_id: Optional[str], **ctx: Any
) -> None:
    if _LOG is None:
        return
    try:
        _LOG.warning(message, operation=operation, correlationId=correlation_id, **ctx)
    except Exception:
        pass


def _email_category(email: str) -> str:
    """Return a non-PII descriptor of the email (domain only) for safe logging."""
    if not email or "@" not in email:
        return "anonymous"
    domain = email.rsplit("@", 1)[-1].lower()
    return domain or "anonymous"


def _derive_kore_id(email: str) -> str:
    """Deterministically derive a stable KoreID from an email address.

    Produces ``"K-" + first 16 hex chars of sha256(normalized email)``. This is
    stable across processes and replicas without any shared state, so the same
    user always maps to the same KoreID even when OneKore is offline.
    """
    normalized = (email or "").strip().lower()
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return "K-" + digest[:16]


def _infer_role_family(email: str, roles: Optional[Any]) -> str:
    """Infer the OneKore role family (TEC/ADM/GOV/OPS) from roles + email."""
    role_tokens = set()
    if isinstance(roles, (list, tuple, set)):
        role_tokens = {str(r).strip().lower() for r in roles if str(r).strip()}
    elif isinstance(roles, str) and roles.strip():
        role_tokens = {roles.strip().lower()}

    def _matches(tokens: tuple, haystack: set) -> bool:
        return any(any(t in h for h in haystack) for t in tokens)

    if _matches(_ADM_ROLE_TOKENS, role_tokens):
        return "ADM"
    if _matches(_GOV_ROLE_TOKENS, role_tokens):
        return "GOV"
    if _matches(_TEC_ROLE_TOKENS, role_tokens):
        return "TEC"

    local = (email or "").split("@", 1)[0].lower()
    if any(token in local for token in _ADM_EMAIL_TOKENS):
        return "ADM"
    if any(token in local for token in _GOV_EMAIL_TOKENS):
        return "GOV"
    if any(token in local for token in _TEC_EMAIL_TOKENS):
        return "TEC"

    return _DEFAULT_ROLE_FAMILY


def _derive_persona(email: str, role_family: str) -> str:
    """Derive a human-friendly persona label for the identity."""
    local = (email or "").split("@", 1)[0]
    base = local.replace(".", " ").replace("_", " ").replace("-", " ").strip()
    persona = base.title() if base else "Sovereign User"
    return f"{persona} [{role_family}]"


def _coerce_resolved(
    payload: Any, *, email: str, roles: Optional[Any]
) -> Dict[str, Any]:
    """Normalize a remote OneKore response into the public identity contract."""
    if not isinstance(payload, dict):
        payload = {}
    role_family = str(
        payload.get("role_family") or _infer_role_family(email, roles)
    ).upper()
    if role_family not in _ROLE_FAMILIES:
        role_family = _DEFAULT_ROLE_FAMILY
    kore_id = str(payload.get("kore_id") or _derive_kore_id(email))
    persona = str(payload.get("persona") or _derive_persona(email, role_family))
    return {
        "kore_id": kore_id,
        "persona": persona,
        "role_family": role_family,
        "email": email,
        "source": "onekore",
    }


def _derived_identity(email: str, roles: Optional[Any]) -> Dict[str, Any]:
    role_family = _infer_role_family(email, roles)
    return {
        "kore_id": _derive_kore_id(email),
        "persona": _derive_persona(email, role_family),
        "role_family": role_family,
        "email": email,
        "source": "derived",
    }


class OneKoreClient:
    """Thin, fail-open bridge to the OneKore unified sovereign identity (KoreID).

    When configured (``ONEKORE_URL`` / ``KOREID_URL``) the client resolves and
    links identities over HTTP. Otherwise -- or whenever a remote call fails --
    it degrades to deterministic local derivation so the portal keeps working.
    """

    def __init__(self, endpoint: Optional[str] = None, timeout: Optional[float] = None):
        self._endpoint = (endpoint if endpoint is not None else _endpoint()).rstrip("/")
        self._timeout = timeout if timeout is not None else _timeout()

    @property
    def endpoint(self) -> str:
        return self._endpoint

    @property
    def configured(self) -> bool:
        return bool(self._endpoint) and _requests is not None

    def resolve_identity(
        self,
        email: str,
        claims: Optional[Dict[str, Any]] = None,
        *,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Resolve a portal email to its OneKore identity.

        Returns a dict with keys ``kore_id``, ``persona``, ``role_family``,
        ``email`` and ``source`` (``"onekore"`` when answered by the remote
        service, ``"derived"`` when computed locally).
        """
        email = (email or "").strip()
        roles = None
        if isinstance(claims, dict):
            roles = claims.get("roles")

        if not self.configured:
            _log_info(
                "OneKore offline - deriving KoreID locally",
                "resolve_identity",
                correlation_id,
                domain=_email_category(email),
            )
            return _derived_identity(email, roles)

        body = {
            "email": email,
            "claims": claims or {},
            "correlationId": correlation_id,
        }
        headers = {"Content-Type": "application/json"}
        if correlation_id:
            headers["X-Correlation-Id"] = correlation_id
        try:
            resp = _requests.post(  # type: ignore[union-attr]
                f"{self._endpoint}/v1/identity/resolve",
                json=body,
                headers=headers,
                timeout=self._timeout,
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"OneKore resolve HTTP {resp.status_code}")
            resolved = _coerce_resolved(resp.json(), email=email, roles=roles)
            _log_info(
                "OneKore identity resolved",
                "resolve_identity",
                correlation_id,
                domain=_email_category(email),
                role_family=resolved["role_family"],
            )
            return resolved
        except Exception as exc:
            _log_warning(
                f"OneKore resolve failed, deriving locally: {exc}",
                "resolve_identity",
                correlation_id,
                domain=_email_category(email),
            )
            return _derived_identity(email, roles)

    def link_credential(
        self,
        kore_id: str,
        credential_record: Dict[str, Any],
        *,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Link a credential record to a KoreID in OneKore.

        Returns ``{"linked": bool, "kore_id": ...}``. When the service is not
        configured (offline) returns ``{"linked": False, "reason": "offline"}``.
        """
        kore_id = (kore_id or "").strip()

        if not self.configured:
            _log_info(
                "OneKore offline - credential link skipped",
                "link_credential",
                correlation_id,
                kore_id=kore_id,
            )
            return {"linked": False, "kore_id": kore_id, "reason": "offline"}

        body = {
            "kore_id": kore_id,
            "credential": credential_record or {},
            "correlationId": correlation_id,
        }
        headers = {"Content-Type": "application/json"}
        if correlation_id:
            headers["X-Correlation-Id"] = correlation_id
        try:
            resp = _requests.post(  # type: ignore[union-attr]
                f"{self._endpoint}/v1/identity/{kore_id}/credentials",
                json=body,
                headers=headers,
                timeout=self._timeout,
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"OneKore link HTTP {resp.status_code}")
            _log_info(
                "OneKore credential linked",
                "link_credential",
                correlation_id,
                kore_id=kore_id,
            )
            return {"linked": True, "kore_id": kore_id}
        except Exception as exc:
            _log_warning(
                f"OneKore credential link failed: {exc}",
                "link_credential",
                correlation_id,
                kore_id=kore_id,
            )
            return {"linked": False, "kore_id": kore_id, "reason": "error"}


# Singleton accessor.
_CLIENT_LOCK = threading.Lock()
_CLIENT: Optional[OneKoreClient] = None


def get_onekore_client() -> OneKoreClient:
    """Return the process-wide singleton ``OneKoreClient``."""
    global _CLIENT
    if _CLIENT is None:
        with _CLIENT_LOCK:
            if _CLIENT is None:
                _CLIENT = OneKoreClient()
    return _CLIENT


def onekore_status() -> Dict[str, Any]:
    """Return a lightweight status descriptor for health/observability surfaces."""
    endpoint = _endpoint()
    return {
        "configured": bool(endpoint) and _requests is not None,
        "endpoint_set": bool(endpoint),
    }


__all__ = [
    "OneKoreClient",
    "get_onekore_client",
    "onekore_status",
]
