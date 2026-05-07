#!/usr/bin/env python3
"""
KoreNet Escrow Webhook Service
Handles escrow smart contract callbacks and events
"""

from flask import Flask, request, jsonify
import logging
import json
import hmac
import hashlib
import os
from datetime import datetime, timezone

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

WEBHOOK_SECRET = os.getenv("ESCROW_WEBHOOK_SECRET", "korenet-escrow-secret-2024")


def verify_signature(payload: bytes, signature: str) -> bool:
    """Verify HMAC signature of webhook payload"""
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
        if signature:
            if not verify_signature(request.data, signature):
                logger.warning("Invalid webhook signature")
                return jsonify({"error": "Invalid signature"}), 401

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

        return jsonify(
            {
                "success": True,
                "escrow_id": escrow_id,
                "status": "release_processed",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    except Exception as e:
        logger.error(f"Error processing escrow release: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/webhook/escrow/lock", methods=["POST"])
def escrow_lock():
    """Handle escrow lock webhook"""
    try:
        signature = request.headers.get("X-Escrow-Signature")
        if signature:
            if not verify_signature(request.data, signature):
                logger.warning("Invalid webhook signature")
                return jsonify({"error": "Invalid signature"}), 401

        data = request.json
        logger.info(f"Escrow lock webhook received: {json.dumps(data)}")

        escrow_id = data.get("escrow_id")
        contract_address = data.get("contract_address")
        amount = data.get("amount")
        currency = data.get("currency")

        logger.info(f"Escrow lock: {escrow_id} - {amount} {currency}")

        return jsonify(
            {
                "success": True,
                "escrow_id": escrow_id,
                "status": "lock_processed",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    except Exception as e:
        logger.error(f"Error processing escrow lock: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/webhook/escrow/dispute", methods=["POST"])
def escrow_dispute():
    """Handle escrow dispute webhook"""
    try:
        signature = request.headers.get("X-Escrow-Signature")
        if signature:
            if not verify_signature(request.data, signature):
                logger.warning("Invalid webhook signature")
                return jsonify({"error": "Invalid signature"}), 401

        data = request.json
        logger.info(f"Escrow dispute webhook received: {json.dumps(data)}")

        escrow_id = data.get("escrow_id")
        dispute_reason = data.get("reason")

        logger.info(f"Escrow dispute: {escrow_id} - {dispute_reason}")

        return jsonify(
            {
                "success": True,
                "escrow_id": escrow_id,
                "status": "dispute_registered",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    except Exception as e:
        logger.error(f"Error processing escrow dispute: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/webhook/escrow/status", methods=["POST"])
def escrow_status():
    """Handle escrow status update webhook"""
    try:
        signature = request.headers.get("X-Escrow-Signature")
        if signature:
            if not verify_signature(request.data, signature):
                logger.warning("Invalid webhook signature")
                return jsonify({"error": "Invalid signature"}), 401

        data = request.json
        logger.info(f"Escrow status webhook received: {json.dumps(data)}")

        escrow_id = data.get("escrow_id")
        status = data.get("status")

        logger.info(f"Escrow status update: {escrow_id} - {status}")

        return jsonify(
            {
                "success": True,
                "escrow_id": escrow_id,
                "status": "status_updated",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    except Exception as e:
        logger.error(f"Error processing escrow status: {e}")
        return jsonify({"error": str(e)}), 500


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if response.content_type and response.content_type.startswith("text/html"):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))
    logger.info(f"Starting KoreNet Escrow Webhook Service on port {port}")
    app.run(host="0.0.0.0", port=port, debug=False)
