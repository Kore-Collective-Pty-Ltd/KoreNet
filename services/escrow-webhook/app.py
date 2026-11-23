#!/usr/bin/env python3
"""
KoreNet Escrow Webhook Service
Handles escrow smart contract callbacks and events
"""

import hashlib
import hmac
import json
import logging
import os
import uuid
from datetime import datetime, timezone

from flask import Flask, jsonify, request

app = Flask(__name__)
import os as _os_ae
import sys as _sys_ae
_shared_ae = _os_ae.path.join(_os_ae.path.dirname(__file__), "..", "shared")
if _shared_ae not in _sys_ae.path:
    _sys_ae.path.insert(0, _shared_ae)

# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "escrow-webhook")
except Exception:  # pragma: no cover
    pass


# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Escrow Webhook")
except Exception:
    pass
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

WEBHOOK_SECRET = os.environ.get("ESCROW_WEBHOOK_SECRET")

# ─── payment-truth contract (PY-ADOPT inline) ─────────────────────────────
# A webhook receipt is a RECEIPT, not a processing outcome. This service
# verifies authenticity and records the event — it performs no posting,
# release, or beneficiary credit. Responses therefore say what actually
# happened (received + recorded) and state plainly what did NOT happen.
# Duplicate deliveries (retries, failover replay) are deduplicated on the
# payload hash so a delayed callback never reports or records twice.

import threading

_DELIVERY_LOCK = threading.Lock()
_SEEN_DELIVERIES = {}


def _delivery_key(escrow_id, event_kind, raw_body):
    """Dedup anchor: escrow id + event kind + exact signed payload."""
    digest = hashlib.sha256(raw_body).hexdigest()
    return f"{escrow_id}:{event_kind}:{digest}"


def _claim_delivery(key):
    with _DELIVERY_LOCK:
        if key in _SEEN_DELIVERIES:
            return False
        _SEEN_DELIVERIES[key] = datetime.now(timezone.utc).isoformat()
        return True


def _receipt(event_kind, escrow_id, **extra):
    """Truthful receipt: the event was authenticated and recorded. Nothing
    else was done — posting and beneficiary credit are separate facts that
    this service does not produce."""
    return {
        "success": True,
        "escrow_id": escrow_id,
        "event": event_kind,
        "status": "received_and_recorded",
        "signatureVerified": True,
        "facts": {
            "signature": {"status": "VERIFIED"},
            "recording": {"status": "RECORDED"},
            "posting": {"status": "NOT_PERFORMED_BY_THIS_SERVICE"},
            "beneficiaryCredit": {"status": "NOT_EVIDENCED"},
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **extra,
    }


def verify_signature(payload: bytes, signature: str) -> bool:
    """Verify HMAC signature of webhook payload"""
    if not WEBHOOK_SECRET:
        logger.error(
            "ESCROW_WEBHOOK_SECRET environment variable must be set — no insecure default permitted."
        )
        return False
    try:
        expected_signature = hmac.new(
            WEBHOOK_SECRET.encode(), payload, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(signature, expected_signature)
    except Exception as e:
        logger.error(f"Signature verification error: {e}")
        return False


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint"""
    return jsonify(
        {
            "status": "healthy",
            "service": "korenet-escrow-webhook",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.route("/ready", methods=["GET"])
def ready():
    """Readiness check endpoint"""
    return jsonify(
        {
            "status": "ready",
            "service": "korenet-escrow-webhook",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.route("/webhook/escrow/release", methods=["POST"])
def escrow_release():
    """Handle escrow release webhook"""
    try:
        signature = request.headers.get("X-Escrow-Signature")
        if not signature or not verify_signature(request.data, signature):
            logger.warning("Missing or invalid webhook signature")
            return jsonify({"error": "Missing or invalid signature"}), 401

        data = request.json
        logger.info(f"Escrow release webhook received: {json.dumps(data)}")

        escrow_id = data.get("escrow_id")
        contract_address = data.get("contract_address")
        amount = data.get("amount")
        currency = data.get("currency")
        beneficiary = data.get("beneficiary")

        logger.info(
            f"Escrow release: {escrow_id} - {amount} {currency} to {beneficiary}"
        )

        key = _delivery_key(escrow_id, "release", request.data)
        if not _claim_delivery(key):
            return jsonify(
                {
                    "success": True,
                    "escrow_id": escrow_id,
                    "status": "duplicate_ignored",
                    "duplicate": True,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ), 200

        return jsonify(_receipt("release", escrow_id))

    except Exception as e:
        logger.error(f"Error processing escrow release: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/webhook/escrow/lock", methods=["POST"])
def escrow_lock():
    """Handle escrow lock webhook"""
    try:
        signature = request.headers.get("X-Escrow-Signature")
        if not signature or not verify_signature(request.data, signature):
            logger.warning("Missing or invalid webhook signature")
            return jsonify({"error": "Missing or invalid signature"}), 401

        data = request.json
        logger.info(f"Escrow lock webhook received: {json.dumps(data)}")

        escrow_id = data.get("escrow_id")
        contract_address = data.get("contract_address")
        amount = data.get("amount")
        currency = data.get("currency")

        logger.info(f"Escrow lock: {escrow_id} - {amount} {currency}")

        key = _delivery_key(escrow_id, "lock", request.data)
        if not _claim_delivery(key):
            return jsonify(
                {
                    "success": True,
                    "escrow_id": escrow_id,
                    "status": "duplicate_ignored",
                    "duplicate": True,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ), 200

        return jsonify(_receipt("lock", escrow_id))

    except Exception as e:
        logger.error(f"Error processing escrow lock: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/webhook/escrow/dispute", methods=["POST"])
def escrow_dispute():
    """Handle escrow dispute webhook"""
    try:
        signature = request.headers.get("X-Escrow-Signature")
        if not signature or not verify_signature(request.data, signature):
            logger.warning("Missing or invalid webhook signature")
            return jsonify({"error": "Missing or invalid signature"}), 401

        data = request.json
        logger.info(f"Escrow dispute webhook received: {json.dumps(data)}")

        escrow_id = data.get("escrow_id")
        dispute_reason = data.get("reason")

        logger.info(f"Escrow dispute: {escrow_id} - {dispute_reason}")

        key = _delivery_key(escrow_id, "dispute", request.data)
        if not _claim_delivery(key):
            return jsonify(
                {
                    "success": True,
                    "escrow_id": escrow_id,
                    "status": "duplicate_ignored",
                    "duplicate": True,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ), 200

        return jsonify(_receipt("dispute", escrow_id))

    except Exception as e:
        logger.error(f"Error processing escrow dispute: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/webhook/escrow/status", methods=["POST"])
def escrow_status():
    """Handle escrow status update webhook"""
    try:
        signature = request.headers.get("X-Escrow-Signature")
        if not signature or not verify_signature(request.data, signature):
            logger.warning("Missing or invalid webhook signature")
            return jsonify({"error": "Missing or invalid signature"}), 401

        data = request.json
        logger.info(f"Escrow status webhook received: {json.dumps(data)}")

        escrow_id = data.get("escrow_id")
        status = data.get("status")

        logger.info(f"Escrow status update: {escrow_id} - {status}")

        key = _delivery_key(escrow_id, "status", request.data)
        if not _claim_delivery(key):
            return jsonify(
                {
                    "success": True,
                    "escrow_id": escrow_id,
                    "status": "duplicate_ignored",
                    "duplicate": True,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ), 200

        return jsonify(_receipt("status", escrow_id, reportedStatus=status))

    except Exception as e:
        logger.error(f"Error processing escrow status: {e}")
        return jsonify({"error": str(e)}), 500


@app.before_request
def _before_req():
    from flask import g
    from flask import request as _req

    g.request_id = _req.headers.get("X-Request-ID") or str(uuid.uuid4())
    if not _req.path.startswith("/health"):
        app.logger.info(
            "request method=%s path=%s rid=%s",
            _req.method,
            _req.path,
            g.request_id,
        )


@app.after_request
def add_security_headers(response):
    from flask import g

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https:; "
        "font-src 'self' data:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self';"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=(), interest-cohort=()"
    )
    response.headers["X-Request-ID"] = getattr(g, "request_id", "")
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))
    logger.info(f"Starting KoreNet Escrow Webhook Service on port {port}")
    app.run(host="0.0.0.0", port=port, debug=False)
