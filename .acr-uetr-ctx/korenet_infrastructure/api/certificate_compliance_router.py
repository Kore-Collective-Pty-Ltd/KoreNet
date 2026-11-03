"""Certificate compliance endpoints — read-only license-activation gating view.

Surfaces the KoreNet Live Certificate Registry enforcement engine over HTTP:

* ``GET  /api/v1/korenet/certificates/compliance``        — full compliance report (read-only, no events)
* ``GET  /api/v1/korenet/certificates/compliance/{entity}`` — single-entity view (read-only, no events)
* ``POST /api/v1/korenet/certificates/enforce``           — run enforcement pass (emits events, auth-gated)

The GET routes are pure reads: they compute the report with a no-op publisher so
that polling never spams the EventBus. The POST route runs the real enforcement
pass, routing every blocker to its mapped Service Bus topic / Teams channel.
No route performs any financial or state-changing execution.
"""

from typing import Any, Callable, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from korenet_infrastructure.services.certificate_registry import (
    CertificateRegistryError,
    CertificateRegistryValidator,
)

certificate_compliance_router = APIRouter(
    prefix="/api/v1/korenet/certificates", tags=["Certificate Compliance"]
)

_require_auth: Optional[Callable[..., Any]] = None


def bind_certificate_auth_dependency(require_auth: Callable[..., Any]) -> None:
    """Called from app.py so the enforcement route stays authenticated."""
    global _require_auth
    _require_auth = require_auth


def _auth_deps() -> list:
    return [Depends(_require_auth)] if _require_auth is not None else []


def _noop_publish(_topic: str, _payload: dict) -> None:
    """Publisher used for read-only status queries — emits nothing."""


@certificate_compliance_router.get("/compliance")
async def get_compliance():
    """Full certificate-compliance report across every entity license and addon."""
    try:
        report = CertificateRegistryValidator.load(publish_fn=_noop_publish).validate()
    except CertificateRegistryError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return report.to_dict()


@certificate_compliance_router.get("/compliance/{entity}")
async def get_compliance_for_entity(entity: str):
    """Compliance report filtered to a single entity (e.g. BANK_A)."""
    try:
        report = CertificateRegistryValidator.load(publish_fn=_noop_publish).validate()
    except CertificateRegistryError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    data = report.to_dict()
    licenses = [lic for lic in data["licenses"] if lic["entity"] == entity]
    if not licenses:
        raise HTTPException(status_code=404, detail=f"entity {entity} not found")
    data["licenses"] = licenses
    data["allCompliant"] = all(lic["activationAllowed"] for lic in licenses)
    return data


@certificate_compliance_router.post("/enforce", dependencies=_auth_deps())
async def enforce_compliance(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
):
    """Run a full enforcement pass — emits certificate/compliance/vault events."""
    try:
        report = CertificateRegistryValidator.load(
            correlation_id=correlation_id
        ).validate()
    except CertificateRegistryError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return report.to_dict()
