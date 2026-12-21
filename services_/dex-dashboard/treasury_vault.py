"""Crypto portal (dex-dashboard) -> Treasury Token Control Plane proxy.

Exposes the authorized Royal Vault USDT release workflow functions in the
Crypto portal per handoff KORENET-DLT-VAULT-KCM-DEPLOYMENT-001. All release
logic lives in the control plane; this module only proxies with auth context
and correlation-id propagation. Operator private-key access does not exist —
signing is performed inside KoreVault behind the control plane.
"""

import os
import sys

from flask import Blueprint, g, jsonify, request

_SHARED = os.path.join(os.path.dirname(__file__), "..", "shared")
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)

from treasury_control_plane_client import (  # noqa: E402
    TreasuryControlPlaneClient,
    TreasuryControlPlaneError,
)

bp = Blueprint("treasury_vault", __name__, url_prefix="/api/treasury")


def _client() -> TreasuryControlPlaneClient:
    return TreasuryControlPlaneClient()


def _cid() -> str:
    return (
        request.headers.get("X-Correlation-Id")
        or getattr(g, "correlation_id", None)
        or ""
    )


def _actor() -> str:
    identity = getattr(g, "identity", None) or getattr(g, "user", None)
    return (
        str(identity) if identity else request.headers.get("X-Actor", "crypto-portal")
    )


def _handle(fn):
    try:
        return jsonify(fn())
    except TreasuryControlPlaneError as exc:
        status = exc.status if 400 <= exc.status < 600 else 502
        return (
            jsonify(
                {
                    "error": exc.code,
                    "message": exc.message,
                    "correlation_id": exc.correlation_id or _cid(),
                }
            ),
            status,
        )
    except Exception as exc:
        return (
            jsonify(
                {
                    "error": "CONTROL_PLANE_UNAVAILABLE",
                    "message": str(exc),
                    "correlation_id": _cid(),
                }
            ),
            502,
        )


@bp.get("/vault/releases")
def list_releases():
    return _handle(
        lambda: _client().list_releases(
            state=request.args.get("state"), correlation_id=_cid()
        )
    )


@bp.post("/vault/releases")
def create_release():
    body = request.get_json(silent=True) or {}
    body.setdefault("requested_by", _actor())
    body.setdefault("correlation_id", _cid())
    return _handle(lambda: _client().create_release(body, correlation_id=_cid()))


@bp.get("/vault/releases/<request_id>")
def get_release(request_id):
    return _handle(lambda: _client().get_release(request_id, correlation_id=_cid()))


@bp.post("/vault/releases/<request_id>/approve")
def approve_release(request_id):
    body = request.get_json(silent=True) or {}
    body.setdefault("approver", _actor())
    return _handle(
        lambda: _client().approve_release(
            request_id,
            approval_type=body.get("approval_type", ""),
            approver=body["approver"],
            role=body.get("role", "approver"),
            decision=body.get("decision", "approve"),
            reason=body.get("reason"),
            correlation_id=_cid(),
        )
    )


@bp.post("/vault/releases/<request_id>/reject")
def reject_release(request_id):
    body = request.get_json(silent=True) or {}
    return _handle(
        lambda: _client().reject_release(
            request_id,
            _actor(),
            body.get("reason", "rejected via crypto portal"),
            correlation_id=_cid(),
        )
    )


@bp.post("/vault/releases/<request_id>/broadcast")
def broadcast_release(request_id):
    return _handle(
        lambda: _client().broadcast_release(request_id, correlation_id=_cid())
    )


@bp.post("/vault/releases/<request_id>/reconcile")
def reconcile_release(request_id):
    return _handle(
        lambda: _client().reconcile_release(request_id, correlation_id=_cid())
    )


@bp.get("/vault/balances")
def vault_balances():
    """Verified Royal Vault USDT balances + reconciliation status (read model)."""
    return _handle(lambda: _client().funds_aggregates(correlation_id=_cid()))


@bp.get("/reconciliation/status")
def reconciliation_status():
    def _go():
        client = _client()
        return {
            "exceptions": client.reconciliation_exceptions(correlation_id=_cid()),
            "aggregates": client.funds_aggregates(correlation_id=_cid()),
        }

    return _handle(_go)
