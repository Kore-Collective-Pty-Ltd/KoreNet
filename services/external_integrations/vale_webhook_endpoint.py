#!/usr/bin/env python3
"""
Vale Webhook Endpoint for KoreNet External Integration Service
Flask endpoint specifically for handling Vale webhooks through Fabric-first architecture
"""

from flask import Flask, request, jsonify
import hmac
import json
import os
import logging
from datetime import datetime, timezone
import asyncio
import threading
from services.external_integrations.fabric_first_external_integration_service import (
    FabricFirstExternalIntegrationService,
)

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global integration service instance
integration_service = None
event_loop = None
event_loop_ready = threading.Event()


def run_event_loop():
    """Run asyncio event loop in separate thread"""
    global event_loop
    event_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(event_loop)
    event_loop_ready.set()
    event_loop.run_forever()


def initialize_integration_service():
    """Initialize the integration service"""
    global integration_service

    try:
        event_loop_ready.wait(timeout=10)
        integration_service = FabricFirstExternalIntegrationService()
        future = asyncio.run_coroutine_threadsafe(integration_service.start(), event_loop)
        future.result(timeout=120)
        logger.info("Integration service initialized")
    except Exception as e:
        logger.error(f"Failed to initialize integration service: {e}")


# Start event loop in separate thread
loop_thread = threading.Thread(target=run_event_loop, daemon=True)
loop_thread.start()

# Initialize integration service
initialize_integration_service()


# ---------------------------------------------------------------------------
# Fail-closed write gate (BYPASS remediation)
#
# ``POST /api/vale/payment`` and ``POST /api/vale/transfer`` initiate REAL
# external payments/transfers through the Vale bridge. They previously had no
# authentication at all — any caller reaching this service could move money.
# Mutating calls now require ``X-Kore-Service-Key`` matching a configured
# fleet service key (same env set as korenet_auth's service-key path). With
# no key configured the gate fails closed.
# ``/webhooks/vale`` is NOT gated here — it authenticates via the provider
# signature verified downstream (fail-closed in WebhookManager).
# ---------------------------------------------------------------------------

_MUTATING_PREFIXES = ("/api/vale/",)
_KEY_ENV_NAMES = (
    "KORENET_SERVICE_SECRET",
    "CRM_API_KEY",
    "CRM_SERVICE_SECRET",
    "PAYROLL_CRM_API_KEY",
)

# Payment-initiation operations (real money movement) require the DEDICATED
# Vale service key — never any of the unrelated shared fleet keys. With
# ``VALE_SERVICE_KEY`` unset the gate fails closed (BYPASS remediation M4).
_PAYMENT_INITIATION_PATHS = ("/api/vale/payment", "/api/vale/transfer")
_VALE_KEY_ENV_NAMES = ("VALE_SERVICE_KEY",)


def _configured_service_keys():
    keys = []
    for name in _KEY_ENV_NAMES:
        value = os.environ.get(name, "").strip()
        if value and value not in keys:
            keys.append(value)
    for part in os.environ.get("CRM_SERVICE_API_KEYS", "").split(","):
        part = part.strip()
        if part and part not in keys:
            keys.append(part)
    return keys


def _configured_vale_keys():
    keys = []
    for name in _VALE_KEY_ENV_NAMES:
        value = os.environ.get(name, "").strip()
        if value and value not in keys:
            keys.append(value)
    return keys


@app.before_request
def _vale_write_gate():
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return None
    if not any(request.path.startswith(p) for p in _MUTATING_PREFIXES):
        return None
    provided = (request.headers.get("X-Kore-Service-Key") or "").strip()

    # Payment/transfer initiation: dedicated VALE_SERVICE_KEY only.
    if any(request.path.startswith(p) for p in _PAYMENT_INITIATION_PATHS):
        vale_keys = _configured_vale_keys()
        if provided and any(
            hmac.compare_digest(provided, k) for k in vale_keys
        ):
            return None
        logger.warning(
            "Vale payment-initiation call blocked: path=%s "
            "vale_service_key_configured=%s",
            request.path,
            bool(vale_keys),
        )
        return (
            jsonify(
                {
                    "error": "forbidden",
                    "code": "vale_payment_requires_dedicated_service_key",
                    "message": (
                        "Payment/transfer initiation requires "
                        "X-Kore-Service-Key matching VALE_SERVICE_KEY."
                    ),
                }
            ),
            403,
        )

    keys = _configured_service_keys()
    if provided and any(hmac.compare_digest(provided, k) for k in keys):
        return None
    logger.warning(
        "Vale mutating call blocked: path=%s configured_service_keys=%d",
        request.path,
        len(keys),
    )
    return (
        jsonify(
            {
                "error": "forbidden",
                "code": "vale_write_requires_service_key",
                "message": (
                    "Mutating calls require X-Kore-Service-Key "
                    "matching a configured fleet service key."
                ),
            }
        ),
        403,
    )


@app.route("/webhooks/vale", methods=["POST"])
def vale_webhook():
    """Webhook endpoint for Vale notifications"""

    try:
        # Get webhook data
        webhook_data = request.get_json()

        if not webhook_data:
            return jsonify({"error": "No webhook data provided"}), 400

        # Add request headers to webhook data for signature verification
        webhook_data["signature"] = request.headers.get("X-Vale-Signature", "")
        webhook_data["timestamp"] = request.headers.get("X-Vale-Timestamp", "")

        logger.info(
            f"Received Vale webhook: {webhook_data.get('event_type', 'unknown')}"
        )

        # Process webhook through integration service
        if integration_service and event_loop:
            # Schedule webhook processing in the event loop
            future = asyncio.run_coroutine_threadsafe(
                integration_service.handle_webhook("vale_bridge", webhook_data),
                event_loop,
            )

            # Wait for result with timeout
            result = future.result(timeout=30)

            if result.get("success"):
                return (
                    jsonify(
                        {
                            "status": "success",
                            "message": "Vale webhook processed successfully",
                            "event_type": result.get("event_type"),
                            "transaction_id": result.get("transaction_id"),
                            "processed": result.get("processed", True),
                        }
                    ),
                    200,
                )
            else:
                return (
                    jsonify(
                        {
                            "status": "error",
                            "message": "Failed to process Vale webhook",
                            "error": result.get("error", "Unknown error"),
                        }
                    ),
                    500,
                )
        else:
            return (
                jsonify(
                    {"status": "error", "message": "Integration service not available"}
                ),
                503,
            )

    except Exception as e:
        logger.error(f"Vale webhook processing error: {str(e)}")
        return (
            jsonify(
                {"status": "error", "message": "Internal server error", "error": str(e)}
            ),
            500,
        )


@app.route("/webhooks/vale/health", methods=["GET"])
def vale_webhook_health():
    """Health check endpoint for Vale webhook"""

    return (
        jsonify(
            {
                "status": "healthy",
                "service": "Vale Webhook Endpoint",
                "version": "1.0.0",
                "integration_service_status": (
                    "available" if integration_service else "unavailable"
                ),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ),
        200,
    )


@app.route("/health", methods=["GET"])
@app.route("/health/live", methods=["GET"])
def live_health():
    """Liveness health endpoint for container/runtime monitoring."""

    return (
        jsonify(
            {
                "status": "healthy",
                "service": "external-integrations",
                "integration_service_status": (
                    "available" if integration_service else "unavailable"
                ),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ),
        200,
    )


@app.route("/health/ready", methods=["GET"])
def readiness_health():
    """Readiness endpoint that reflects integration service initialization."""

    if integration_service and event_loop:
        return (
            jsonify(
                {
                    "status": "ready",
                    "service": "external-integrations",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ),
            200,
        )

    return (
        jsonify(
            {
                "status": "not_ready",
                "service": "external-integrations",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ),
        503,
    )


@app.route("/api/vale/payment", methods=["POST"])
def vale_payment_api():
    """API endpoint for Vale payments"""

    try:
        payment_data = request.get_json()

        if not payment_data:
            return jsonify({"error": "No payment data provided"}), 400

        # Validate required fields
        required_fields = ["amount", "currency"]
        missing_fields = [
            field for field in required_fields if field not in payment_data
        ]

        if missing_fields:
            return (
                jsonify(
                    {
                        "error": "Missing required fields",
                        "missing_fields": missing_fields,
                    }
                ),
                400,
            )

        logger.info(
            f"Processing Vale payment: ${payment_data.get('amount')} {payment_data.get('currency')}"
        )

        # Process payment through integration service
        if integration_service and event_loop:
            future = asyncio.run_coroutine_threadsafe(
                integration_service.vale_payment(payment_data), event_loop
            )

            result = future.result(timeout=60)

            return jsonify(result), 200 if result.get("success") else 400
        else:
            return (
                jsonify(
                    {"success": False, "error": "Integration service not available"}
                ),
                503,
            )

    except Exception as e:
        logger.error(f"Vale payment API error: {str(e)}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/vale/transfer", methods=["POST"])
def vale_transfer_api():
    """API endpoint for Vale transfers"""

    try:
        transfer_data = request.get_json()

        if not transfer_data:
            return jsonify({"error": "No transfer data provided"}), 400

        # Validate required fields
        required_fields = ["amount", "currency", "recipient_name", "recipient_account"]
        missing_fields = [
            field for field in required_fields if field not in transfer_data
        ]

        if missing_fields:
            return (
                jsonify(
                    {
                        "error": "Missing required fields",
                        "missing_fields": missing_fields,
                    }
                ),
                400,
            )

        logger.info(
            f"Processing Vale transfer: ${transfer_data.get('amount')} {transfer_data.get('currency')} to {transfer_data.get('recipient_name')}"
        )

        # Process transfer through integration service
        if integration_service and event_loop:
            future = asyncio.run_coroutine_threadsafe(
                integration_service.vale_transfer(transfer_data), event_loop
            )

            result = future.result(timeout=60)

            return jsonify(result), 200 if result.get("success") else 400
        else:
            return (
                jsonify(
                    {"success": False, "error": "Integration service not available"}
                ),
                503,
            )

    except Exception as e:
        logger.error(f"Vale transfer API error: {str(e)}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/vale/transaction/<transaction_id>", methods=["GET"])
def vale_transaction_status(transaction_id):
    """Get Vale transaction status"""

    try:
        logger.info(f"Getting Vale transaction status: {transaction_id}")

        if integration_service and event_loop:
            future = asyncio.run_coroutine_threadsafe(
                integration_service.get_vale_transaction_status(transaction_id),
                event_loop,
            )

            result = future.result(timeout=30)

            return jsonify(result), 200
        else:
            return jsonify({"error": "Integration service not available"}), 503

    except Exception as e:
        logger.error(f"Vale transaction status error: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/vale/liquidity/verify", methods=["POST"])
def vale_liquidity_verify_api():
    """Verified-liquidity quote.

    Returns whatever verified balance/availability the provider can evidence.
    When the provider exposes no balance surface the response is a structured
    unavailable result — never a fabricated figure.
    """

    try:
        query = request.get_json() or {}
        currency = query.get("currency")
        amount = query.get("amount")

        if not currency or amount is None:
            return (
                jsonify(
                    {
                        "error": "Missing required fields",
                        "missing_fields": [f for f in ("currency", "amount") if f not in query],
                    }
                ),
                400,
            )

        if not (integration_service and event_loop):
            return (
                jsonify(
                    {"available": False, "verifiedAmount": 0, "currency": currency,
                     "reason": "Integration service not available"}
                ),
                503,
            )

        future = asyncio.run_coroutine_threadsafe(
            integration_service.get_provider_status(), event_loop
        )
        status = future.result(timeout=30) or {}

        vale = status.get("vale_bridge") or status.get("vale") or {}
        verified_amount = vale.get("verifiedBalance") or vale.get("availableBalance")
        if verified_amount is None:
            return (
                jsonify(
                    {
                        "available": False,
                        "verifiedAmount": 0,
                        "currency": currency,
                        "reason": "provider exposes no verified balance surface",
                    }
                ),
                200,
            )

        verified_amount = float(verified_amount)
        return (
            jsonify(
                {
                    "available": verified_amount >= float(amount),
                    "verifiedAmount": verified_amount,
                    "currency": currency,
                    "accountRef": vale.get("accountRef"),
                    "evidenceRef": vale.get("evidenceRef"),
                    "verifiedAtUtc": vale.get("verifiedAtUtc"),
                }
            ),
            200,
        )

    except Exception as e:
        logger.error(f"Vale liquidity verify error: {str(e)}")
        return jsonify({"available": False, "verifiedAmount": 0, "error": str(e)}), 500


@app.route("/api/vale/reservations/<reservation_ref>/release", methods=["POST"])
def vale_reservation_release_api(reservation_ref):
    """Release a liquidity reservation through the bridge.

    Routed through the same external-transaction pipeline (type=release) so the
    provider's own release semantics apply; a provider refusal is returned as-is.
    """

    try:
        payload = request.get_json() or {}
        if not (integration_service and event_loop):
            return jsonify({"success": False, "error": "Integration service not available"}), 503

        release_data = {
            "type": "release",
            "reservationRef": reservation_ref,
            "reason": payload.get("reason"),
            "correlationId": payload.get("correlationId"),
        }

        future = asyncio.run_coroutine_threadsafe(
            integration_service.process_external_transaction("vale_bridge", release_data),
            event_loop,
        )
        result = future.result(timeout=60)

        return jsonify(result), 200 if result.get("success") else 400

    except Exception as e:
        logger.error(f"Vale reservation release error: {str(e)}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/external/health", methods=["GET"])
def external_integration_health():
    """Health check for entire external integration service"""

    try:
        if integration_service and event_loop:
            future = asyncio.run_coroutine_threadsafe(
                integration_service.health_check(), event_loop
            )

            health_status = future.result(timeout=30)

            return jsonify(health_status), 200
        else:
            return (
                jsonify(
                    {
                        "service": "External Integration Service",
                        "status": "unavailable",
                        "error": "Integration service not initialized",
                    }
                ),
                503,
            )

    except Exception as e:
        logger.error(f"Health check error: {str(e)}")
        return (
            jsonify(
                {
                    "service": "External Integration Service",
                    "status": "error",
                    "error": str(e),
                }
            ),
            500,
        )


@app.route("/api/external/providers", methods=["GET"])
def get_provider_status():
    """Get status of all external providers"""

    try:
        if integration_service and event_loop:
            future = asyncio.run_coroutine_threadsafe(
                integration_service.get_provider_status(), event_loop
            )

            provider_status = future.result(timeout=30)

            return jsonify(provider_status), 200
        else:
            return jsonify({"error": "Integration service not available"}), 503

    except Exception as e:
        logger.error(f"Provider status error: {str(e)}")
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    debug = os.environ.get("DEBUG", "false").lower() == "true"

    logger.info(f"Starting Vale webhook endpoint on port {port}")

    app.run(host="0.0.0.0", port=port, debug=debug, threaded=True)
