"""KoreNet Treasury Token Control Plane — Flask entrypoint.

Centralized control plane for the Royal Vault USDT release procedure
(ROYAL-VAULT-USDT-RELEASE-V1) and M1-M4 funds classification, per handoff
KORENET-DLT-VAULT-KCM-DEPLOYMENT-001.

Portals (Crypto/CRM/KCM1/KCM2) call these endpoints — release logic is never
duplicated per portal.
"""

from __future__ import annotations

import os
import sys

from flask import Flask, g, jsonify, request

# services/shared on sys.path (repo convention)
_SHARED = os.path.join(os.path.dirname(__file__), "..", "shared")
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)

from adapters import (  # noqa: E402
    ComplianceGate,
    build_bridge_adapter,
    build_ledger_adapter,
    build_vault_adapter,
)
from domain import REQUIRED_DISPLAY_FIELDS  # noqa: E402
from eventing import ControlPlaneEventing  # noqa: E402
from service import ControlPlaneError, TreasuryTokenControlPlane  # noqa: E402
from store import Store  # noqa: E402

app = Flask(__name__)

try:
    from flask_cors import CORS

    # Portal origins call cross-origin; auth is still enforced per-request.
    CORS(app)
except Exception:
    pass

STORE_PATH = os.getenv("CONTROL_PLANE_DB", "data/control-plane.db")
store = Store(STORE_PATH)

_AUTH_REGISTERED = False
try:
    from korenet_auth import register_auth  # noqa: E402

    register_auth(app, service_name="Treasury Token Control Plane")
    _AUTH_REGISTERED = True
except Exception:
    # Auth module unavailable (e.g. stripped test env) — read endpoints still
    # run, but state-changing release endpoints fail closed below unless
    # TREASURY_CP_ALLOW_UNAUTHENTICATED_WRITES=true is explicitly set.
    pass

_ALLOW_UNAUTHENTICATED_WRITES = (
    os.getenv("TREASURY_CP_ALLOW_UNAUTHENTICATED_WRITES", "").lower() == "true"
)


@app.before_request
def _fail_closed_writes():
    if _AUTH_REGISTERED or _ALLOW_UNAUTHENTICATED_WRITES:
        return None
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None
    return (
        jsonify(
            {
                "error": "AUTH_UNAVAILABLE",
                "message": "Authentication module not loaded; write endpoints are "
                "disabled (fail-closed). Deploy behind the platform "
                "ingress or set TREASURY_CP_ALLOW_UNAUTHENTICATED_WRITES=true "
                "for stripped test environments.",
                "correlation_id": _correlation_id(),
            }
        ),
        503,
    )


try:
    from korenet_observability import KoreObservability  # noqa: E402

    KoreObservability(
        service_name="treasury-token-control-plane",
        service_version=os.getenv("SERVICE_VERSION", "1.0.4"),
        # Resolved lazily at probe time (adapters are wired below).
        # Readiness = core service can serve. Vault/bridge adapters are
        # intentionally unconfigured until secrets land (fail-closed release
        # controls); their posture is exposed on /v1/status and enforced at the
        # adapter boundary, so they must not gate pod readiness.
        health_checks={
            "store": lambda: store.healthy(),
        },
    ).init_app(app)
except Exception:
    pass

# -- wiring -------------------------------------------------------------------

try:
    _vault = build_vault_adapter()
except Exception as exc:
    _vault = None
    _VAULT_INIT_ERROR = str(exc)
else:
    _VAULT_INIT_ERROR = None

try:
    _bridge = build_bridge_adapter()
except Exception as exc:
    _bridge = None
    _BRIDGE_INIT_ERROR = str(exc)
else:
    _BRIDGE_INIT_ERROR = None

_ledger = build_ledger_adapter(store)
_eventing = ControlPlaneEventing(store)
try:
    _eventing.start_retry_worker(int(os.getenv("EVENTBUS_RETRY_SECONDS", "30")))
except Exception:
    pass

if _vault is None or _bridge is None:
    # Degraded mode: read endpoints work; release broadcast fails closed at the
    # adapter boundary with a routed error.
    class _Unavailable:
        def __init__(self, err):
            self._err = err

        def __getattr__(self, name):
            from adapters import AdapterError

            def _raise(*a, **k):
                raise AdapterError("ADAPTER_UNAVAILABLE", self._err)

            return _raise

    if _vault is None:
        _vault = _Unavailable(_VAULT_INIT_ERROR or "vault adapter unavailable")
    if _bridge is None:
        _bridge = _Unavailable(_BRIDGE_INIT_ERROR or "bridge adapter unavailable")

cp = TreasuryTokenControlPlane(
    store=store,
    ledger=_ledger,
    vault=_vault,
    bridge=_bridge,
    eventing=_eventing,
    compliance=ComplianceGate(),
)


def _correlation_id() -> str:
    return (
        request.headers.get("X-Correlation-Id")
        or request.headers.get("X-Request-Id")
        or getattr(g, "correlation_id", None)
        or (request.get_json(silent=True) or {}).get("correlation_id", "")
        or __import__("uuid").uuid4().hex
    )


def _error(exc: ControlPlaneError):
    return (
        jsonify(
            {
                "error": exc.code,
                "message": exc.message,
                "correlation_id": _correlation_id(),
            }
        ),
        exc.http_status,
    )


def _actor() -> str:
    auth_user = getattr(g, "_auth_user", None)
    if isinstance(auth_user, dict):
        return str(
            auth_user.get("email")
            or auth_user.get("name")
            or auth_user.get("sub")
            or "authenticated"
        )
    if auth_user:
        return str(auth_user)
    claimed = request.headers.get("X-Actor", "portal")
    return f"unauthenticated:{claimed}"


def _require_authenticated_actor():
    """Approver/rejecter identity must come from the auth layer, never from
    a client-supplied body field or X-Actor header (spoofable)."""
    if _ALLOW_UNAUTHENTICATED_WRITES:
        return None
    if not getattr(g, "_auth_user", None):
        return (
            jsonify(
                {
                    "error": "AUTHENTICATION_REQUIRED",
                    "message": "This action requires an authenticated "
                    "identity; X-Actor/body actor fields are "
                    "not authoritative.",
                    "correlation_id": _correlation_id(),
                }
            ),
            401,
        )
    return None


# ---------------------------------------------------------------------------
# Adapter posture (KoreObservability owns /healthz, /readyz, /metrics)
# ---------------------------------------------------------------------------


def _adapter_health() -> tuple[bool, dict]:
    vault_ok = _VAULT_INIT_ERROR is None
    bridge_ok = _BRIDGE_INIT_ERROR is None
    return vault_ok and bridge_ok, {
        "vault_adapter": "configured" if vault_ok else "unavailable",
        "bridge_adapter": "configured" if bridge_ok else "unavailable",
        "vault_error": _VAULT_INIT_ERROR,
        "bridge_error": _BRIDGE_INIT_ERROR,
    }


@app.get("/v1/status")
def control_plane_status():
    ok, adapters = _adapter_health()
    return jsonify(
        {
            "status": "healthy" if ok else "degraded",
            "service": "treasury-token-control-plane",
            **adapters,
        }
    ), (200 if ok else 503)


@app.get("/internal/component-state/<component>")
def component_state(component):
    """Live component-state provider for SYMBOLIC rollback points.

    ``symbolic.rollback.rollback_system`` fetches ``{base}/{component}`` with a
    Bearer token before creating rollback backups. This endpoint is exempted
    from portal auth via AUTH_BYPASS_PATHS and instead requires the shared
    ``JWT_BEARER`` service credential. It returns real state from the
    authoritative store — never fabricated placeholders.
    """
    expected = os.getenv("JWT_BEARER", "").strip()
    auth = request.headers.get("Authorization", "")
    token = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
    if not expected or token != expected:
        return jsonify({"error": "UNAUTHORIZED"}), 401
    try:
        accounts = store.get_ledger_accounts()
        releases = store.list_requests(limit=200)
        exceptions = store.list_exceptions(state="OPEN", limit=200)
    except Exception as exc:
        cid = _correlation_id()
        _eventing.publish_error(
            "COMPONENT_STATE_READ", str(exc), "INFRASTRUCTURE", cid, retryable=True
        )
        return jsonify({"error": "STATE_UNAVAILABLE"}), 503
    return jsonify(
        {
            "component": component,
            "source": "treasury-token-control-plane",
            "retrieved_at": __import__("datetime")
            .datetime.now(__import__("datetime").timezone.utc)
            .isoformat(),
            "ledger_accounts": accounts,
            "active_releases": [
                r.as_dict() for r in releases if r.state not in ("RELEASED", "REJECTED")
            ],
            "open_exceptions": exceptions,
        }
    )


# ---------------------------------------------------------------------------
# Vault release endpoints (spec: api_contracts.endpoints)
# ---------------------------------------------------------------------------


@app.post("/v1/vault/releases")
def create_release():
    payload = request.get_json(silent=True) or {}
    try:
        req = cp.create_release(payload)
        # Auto-advance through validation; result state tells the caller where
        # the request now sits (AWAITING_APPROVAL or a failure state).
        req = cp.advance_to_approval(req.request_id)
    except ControlPlaneError as exc:
        return _error(exc)
    except Exception as exc:
        cid = _correlation_id()
        _eventing.publish_error(
            "CONTROL_PLANE_ERROR", str(exc), "INFRASTRUCTURE", cid, retryable=False
        )
        return (
            jsonify(
                {
                    "error": "INTERNAL",
                    "message": "Internal error",
                    "correlation_id": cid,
                }
            ),
            500,
        )
    return jsonify(req.as_dict()), 201


@app.get("/v1/vault/releases")
def list_releases():
    state = request.args.get("state")
    return jsonify([r.as_dict() for r in cp.list_releases(state)])


@app.get("/v1/vault/releases/<request_id>")
def get_release(request_id):
    try:
        return jsonify(cp.get_release(request_id).as_dict())
    except ControlPlaneError as exc:
        return _error(exc)


@app.get("/v1/vault/releases/<request_id>/audit")
def release_audit(request_id):
    try:
        cp.get_release(request_id)
    except ControlPlaneError as exc:
        return _error(exc)
    return jsonify({"request_id": request_id, "events": cp.audit_trail(request_id)})


@app.post("/v1/vault/releases/<request_id>/approve")
def approve_release(request_id):
    denied = _require_authenticated_actor()
    if denied:
        return denied
    body = request.get_json(silent=True) or {}
    approval_type = body.get("approval_type")
    approver = (
        body.get("approver") if _ALLOW_UNAUTHENTICATED_WRITES else None
    ) or _actor()
    role = body.get("role", "approver")
    decision = body.get("decision", "approve")
    reason = body.get("reason")
    if not approval_type:
        return (
            jsonify(
                {
                    "error": "MISSING_APPROVAL_TYPE",
                    "message": "approval_type is required",
                    "correlation_id": _correlation_id(),
                }
            ),
            422,
        )
    try:
        req = cp.record_approval(
            request_id,
            approval_type,
            approver,
            role,
            decision,
            reason,
            _correlation_id(),
        )
    except ControlPlaneError as exc:
        return _error(exc)
    return jsonify(req.as_dict())


@app.post("/v1/vault/releases/<request_id>/reject")
def reject_release(request_id):
    denied = _require_authenticated_actor()
    if denied:
        return denied
    body = request.get_json(silent=True) or {}
    reason = body.get("reason", "rejected via API")
    actor = (body.get("actor") if _ALLOW_UNAUTHENTICATED_WRITES else None) or _actor()
    try:
        req = cp.reject_release(request_id, actor, reason, _correlation_id())
    except ControlPlaneError as exc:
        return _error(exc)
    return jsonify(req.as_dict())


@app.post("/v1/vault/releases/<request_id>/broadcast")
def broadcast_release(request_id):
    try:
        req = cp.broadcast_release(request_id, _correlation_id())
    except ControlPlaneError as exc:
        return _error(exc)
    except Exception as exc:
        cid = _correlation_id()
        _eventing.publish_error(
            "BROADCAST_INTERNAL",
            str(exc),
            "PAYMENT",
            cid,
            request_id=request_id,
            retryable=True,
        )
        return (
            jsonify(
                {
                    "error": "INTERNAL",
                    "message": "Broadcast failed",
                    "correlation_id": cid,
                }
            ),
            500,
        )
    return jsonify(req.as_dict())


@app.post("/v1/vault/releases/<request_id>/reconcile")
def reconcile_release(request_id):
    try:
        req = cp.reconcile_release(request_id, _correlation_id())
    except ControlPlaneError as exc:
        return _error(exc)
    except Exception as exc:
        cid = _correlation_id()
        _eventing.publish_error(
            "RECONCILE_INTERNAL",
            str(exc),
            "SETTLEMENT",
            cid,
            request_id=request_id,
            retryable=True,
        )
        return (
            jsonify(
                {
                    "error": "INTERNAL",
                    "message": "Reconciliation failed",
                    "correlation_id": cid,
                }
            ),
            500,
        )
    return jsonify(req.as_dict())


# ---------------------------------------------------------------------------
# Funds aggregates (M1-M4) — read-only
# ---------------------------------------------------------------------------


@app.get("/v1/funds/aggregates")
def funds_aggregates():
    rows = cp.funds_aggregates()
    # Guarantee every required display field is present on every row.
    for row in rows:
        for f in REQUIRED_DISPLAY_FIELDS:
            row.setdefault(f, None)
    return jsonify(
        {"aggregates": rows, "classifications": [r["classification"] for r in rows]}
    )


@app.get("/v1/funds/aggregates/<classification>")
def funds_aggregate_one(classification):
    cls = classification.upper()
    if cls not in ("M1", "M2", "M3", "M4"):
        return (
            jsonify(
                {
                    "error": "UNKNOWN_CLASSIFICATION",
                    "message": f"{classification} is not M1-M4",
                    "correlation_id": _correlation_id(),
                }
            ),
            404,
        )
    rows = cp.funds_aggregates(cls)
    if not rows:
        return (
            jsonify(
                {
                    "error": "NOT_FOUND",
                    "classification": cls,
                    "correlation_id": _correlation_id(),
                }
            ),
            404,
        )
    row = rows[0]
    for f in REQUIRED_DISPLAY_FIELDS:
        row.setdefault(f, None)
    return jsonify(row)


# ---------------------------------------------------------------------------
# Reconciliation exceptions — read-only
# ---------------------------------------------------------------------------


@app.get("/v1/reconciliation/exceptions")
def reconciliation_exceptions():
    state = request.args.get("state", "OPEN")
    return jsonify({"exceptions": store.list_exceptions(state)})


# ---------------------------------------------------------------------------
# Beneficiary / wallet / compliance evidence (CRM write path)
# ---------------------------------------------------------------------------


@app.post("/v1/beneficiaries")
def register_beneficiary():
    body = request.get_json(silent=True) or {}
    try:
        return jsonify(cp.register_beneficiary(body, _correlation_id())), 201
    except ControlPlaneError as exc:
        return _error(exc)


@app.get("/v1/beneficiaries/<beneficiary_id>")
def get_beneficiary(beneficiary_id):
    ben = store.get_beneficiary(beneficiary_id)
    if ben is None:
        return jsonify({"error": "NOT_FOUND", "correlation_id": _correlation_id()}), 404
    ben["wallets"] = store.wallets_for_beneficiary(beneficiary_id)
    return jsonify(ben)


@app.post("/v1/beneficiaries/<beneficiary_id>/wallets")
def register_wallet(beneficiary_id):
    body = request.get_json(silent=True) or {}
    body["beneficiary_id"] = beneficiary_id
    try:
        return jsonify(cp.register_wallet(body, _correlation_id())), 201
    except ControlPlaneError as exc:
        return _error(exc)


@app.post("/v1/beneficiaries/<beneficiary_id>/compliance")
def record_compliance(beneficiary_id):
    body = request.get_json(silent=True) or {}
    try:
        return jsonify(
            cp.record_compliance_result(beneficiary_id, body, _correlation_id())
        )
    except ControlPlaneError as exc:
        return _error(exc)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
