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
import sys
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

# Canonical payment-truth dedupe: durable (JSONL + OS lockfile) when
# ESCROW_DEDUPE_PATH is set, in-memory otherwise. Same escrow+kind resubmitted
# with a DIFFERENT signed payload is a mutation attempt — DedupeConflict,
# fail closed with 409, never silently re-recorded.
try:
    import payment_truth as _pt
except ImportError:  # pragma: no cover - dev checkout layout fallback
    _pt_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "shared")
    )
    if _pt_dir not in sys.path:
        sys.path.insert(0, _pt_dir)
    try:
        import payment_truth as _pt  # type: ignore[no-redef]
    except ImportError:
        _pt = None

_DEDUPE_PATH = os.environ.get("ESCROW_DEDUPE_PATH", "").strip()
_dedupe_lock = threading.Lock()
_dedupe = None
_dedupe_failed = False


class _FallbackDedupe:
    """In-memory stand-in used ONLY when services/shared is not shipped in the
    image. Mirrors PaymentDedupe semantics exactly: same (payment_id,
    instruction_hash) => duplicate; same payment_id under a different hash =>
    conflict. Volatile — deployments that ship services/shared get the durable
    JsonlDedupeStore instead (set ESCROW_DEDUPE_PATH for cross-restart
    durability)."""

    class _Conflict(Exception):
        pass

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_pid = {}

    def check(self, payment_id, instruction_hash, *, channel="webhook"):
        pid = str(payment_id or "").strip()
        ih = str(instruction_hash or "").strip().lower()
        if not pid or not ih:
            raise RuntimeError("payment_id and instruction_hash are required")
        with self._lock:
            prior = self._by_pid.get(pid)
            if prior is not None and prior != ih:
                raise self._Conflict(
                    f"payment {pid!r} resubmitted with a different payload"
                )
            duplicate = prior is not None
            self._by_pid[pid] = ih
        return type(
            "Res", (), {"duplicate": duplicate, "attempts": 2 if duplicate else 1}
        )()


def _get_dedupe():
    """Lazily build the dedupe guard. Canonical PaymentDedupe when
    services/shared is importable; identical-semantics in-memory fallback
    otherwise (the image does not ship services/shared)."""
    global _dedupe, _dedupe_failed
    if _dedupe is not None or _dedupe_failed:
        return _dedupe
    with _dedupe_lock:
        if _dedupe is not None or _dedupe_failed:
            return _dedupe
        if _pt is not None:
            try:
                if _DEDUPE_PATH:
                    store = _pt.JsonlDedupeStore(_DEDUPE_PATH)
                else:
                    store = _pt.InMemoryDedupeStore()
                _dedupe = _pt.PaymentDedupe(store)
                return _dedupe
            except Exception as exc:  # noqa: BLE001
                logger.error(f"dedupe store unavailable, using fallback: {exc}")
        _dedupe = _FallbackDedupe()
        if _pt is None:
            logger.warning(
                "services/shared/payment_truth not importable — using "
                "in-memory dedupe fallback (ship services/shared and set "
                "ESCROW_DEDUPE_PATH for durable dedupe)"
            )
        return _dedupe


def _delivery_key(escrow_id, event_kind, raw_body):
    """Dedupe anchor: escrow id + event kind scopes the payment identity;
    the exact signed payload is the instruction hash."""
    digest = hashlib.sha256(raw_body).hexdigest()
    return f"escrow:{escrow_id}:{event_kind}", digest


def _claim_delivery(escrow_id, event_kind, raw_body):
    """Returns (claimed, conflict). claimed=False => exact replay (ignore);
    conflict=True => same identity, mutated payload (refuse)."""
    dedupe = _get_dedupe()
    if dedupe is None:
        return False, True
    payment_id, ihash = _delivery_key(escrow_id, event_kind, raw_body)
    try:
        res = dedupe.check(payment_id, ihash, channel="webhook")
    except Exception as exc:  # DedupeConflict / fallback conflict / store error
        name = type(exc).__name__.lower()
        if "conflict" in name or "different" in str(exc):
            return False, True
        logger.error(f"dedupe check failed (fail-closed): {exc}")
        return False, True
    return not res.duplicate, False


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

        claimed, conflict = _claim_delivery(escrow_id, "release", request.data)
        if conflict:
            return jsonify(
                {
                    "success": False,
                    "escrow_id": escrow_id,
                    "status": "conflict_refused",
                    "error": "same escrow release re-submitted with a different "
                    "signed payload — mutation refused (fail-closed)",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ), 409
        if not claimed:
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

        claimed, conflict = _claim_delivery(escrow_id, "lock", request.data)
        if conflict:
            return jsonify(
                {
                    "success": False,
                    "escrow_id": escrow_id,
                    "status": "conflict_refused",
                    "error": "same escrow lock re-submitted with a different "
                    "signed payload — mutation refused (fail-closed)",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ), 409
        if not claimed:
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

        claimed, conflict = _claim_delivery(escrow_id, "dispute", request.data)
        if conflict:
            return jsonify(
                {
                    "success": False,
                    "escrow_id": escrow_id,
                    "status": "conflict_refused",
                    "error": "same escrow dispute re-submitted with a different "
                    "signed payload — mutation refused (fail-closed)",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ), 409
        if not claimed:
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

        claimed, conflict = _claim_delivery(escrow_id, "status", request.data)
        if conflict:
            return jsonify(
                {
                    "success": False,
                    "escrow_id": escrow_id,
                    "status": "conflict_refused",
                    "error": "same escrow status re-submitted with a different "
                    "signed payload — mutation refused (fail-closed)",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ), 409
        if not claimed:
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
