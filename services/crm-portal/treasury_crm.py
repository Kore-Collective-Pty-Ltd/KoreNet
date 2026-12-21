"""KoreNation CRM -> Treasury Token Control Plane beneficiary evidence proxy.

Exposes the CRM-side functions required by handoff
KORENET-DLT-VAULT-KCM-DEPLOYMENT-001: legal customer/beneficiary identity,
KYC/KYB validation records, transaction purpose, wallet binding to customers
and legal entities, sanctions/AML results, and beneficiary/wallet authorization
evidence. The control plane is the system of record; this module only proxies.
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

bp = Blueprint("treasury_crm", __name__, url_prefix="/api/treasury")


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
    return str(identity) if identity else request.headers.get("X-Actor", "crm-portal")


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


# -- legal customer / beneficiary identity ------------------------------------


@bp.post("/beneficiaries")
def register_beneficiary():
    body = request.get_json(silent=True) or {}
    body.setdefault("registered_by", _actor())
    return _handle(lambda: _client().register_beneficiary(body, correlation_id=_cid()))


@bp.get("/beneficiaries/<beneficiary_id>")
def get_beneficiary(beneficiary_id):
    return _handle(
        lambda: _client().get_beneficiary(beneficiary_id, correlation_id=_cid())
    )


# -- KYC / KYB / AML / sanctions / purpose evidence ----------------------------


@bp.post("/beneficiaries/<beneficiary_id>/compliance")
def record_compliance(beneficiary_id):
    body = request.get_json(silent=True) or {}
    body.setdefault("recorded_by", _actor())
    return _handle(
        lambda: _client().record_compliance(beneficiary_id, body, correlation_id=_cid())
    )


# -- wallet binding to customers / legal entities ------------------------------


@bp.post("/beneficiaries/<beneficiary_id>/wallets")
def register_wallet(beneficiary_id):
    body = request.get_json(silent=True) or {}
    body.setdefault("registered_by", _actor())
    return _handle(
        lambda: _client().register_wallet(beneficiary_id, body, correlation_id=_cid())
    )
