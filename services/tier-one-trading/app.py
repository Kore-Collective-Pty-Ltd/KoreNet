"""Tier One multi-asset trading control surface."""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from adapters import AdapterError, TierOneUpstreamAdapter
from contracts import ACTIONS, PANELS
from flask import Flask, g, jsonify, render_template, request, session
from operational_fanout import (
    FanoutError,
    publish_decision,
    route_incident,
    validate_fanout_config,
)

LOGGER = logging.getLogger("korenet.tier_one_trading")
ROOT = Path(__file__).resolve().parent


def _correlation_id() -> str:
    supplied = request.headers.get("X-Correlation-ID", "").strip()
    if supplied:
        try:
            return str(uuid.UUID(supplied))
        except ValueError:
            pass
    return str(uuid.uuid4())


def _identity() -> str:
    user = getattr(g, "_auth_user", None) or session.get("user") or {}
    if not isinstance(user, dict):
        return "unknown"
    return str(
        user.get("email")
        or user.get("preferred_username")
        or user.get("sub")
        or "unknown"
    )


def _validate_proposal_payload(payload: dict[str, object]) -> dict[str, object]:
    asset = str(payload.get("asset", "")).strip().upper()
    purpose = str(payload.get("purpose", "")).strip()
    amount_text = str(payload.get("amount", "")).strip()
    if not asset or len(asset) > 64 or not purpose or len(purpose) > 500:
        raise ValueError("PROPOSAL_FIELDS_INVALID")
    try:
        amount = Decimal(amount_text)
    except InvalidOperation as error:
        raise ValueError("PROPOSAL_AMOUNT_INVALID") from error
    if amount <= 0 or amount.as_tuple().exponent < -8:
        raise ValueError("PROPOSAL_AMOUNT_INVALID")
    return {"asset": asset, "amount": format(amount, "f"), "purpose": purpose}


def _log_event(
    event_type: str, correlation_id: str, severity: str, **context: object
) -> None:
    LOGGER.info(
        json.dumps(
            {
                "eventType": event_type,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "severity": severity,
                "source": "tier-one-trading",
                **context,
            },
            separators=(",", ":"),
            default=str,
        )
    )


def _route_incident(
    event_type: str,
    message: str,
    correlation_id: str,
    severity: str,
    category: str,
    **context: object,
) -> bool:
    try:
        route_incident(
            event_type=event_type,
            message=message,
            correlation_id=correlation_id,
            severity=severity,
            category=category,
            context=context,
        )
    except FanoutError as error:
        _log_event(
            "tier_one.fanout.failed",
            correlation_id,
            "CRITICAL",
            originalEventType=event_type,
            reason=str(error),
        )
        return False
    return True


def create_app(*, register_security: bool = True) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(ROOT / "templates"),
        static_folder=str(ROOT / "static"),
    )
    app.config["JSON_SORT_KEYS"] = False
    adapter = TierOneUpstreamAdapter(
        timeout_seconds=float(os.getenv("TIER_ONE_UPSTREAM_TIMEOUT_SECONDS", "5"))
    )

    if register_security:
        validate_fanout_config()
        from korenet_auth import register_auth

        register_auth(app, service_name="Tier One Trading Platform")
    else:
        app.secret_key = "test-only-secret"

    @app.get("/")
    def index():
        return render_template("index.html", panels=PANELS, actions=ACTIONS)

    @app.get("/health")
    def health():
        return jsonify(
            {
                "status": "healthy",
                "service": "tier-one-trading",
                "financialExecution": False,
                "autonomousMint": False,
            }
        )

    @app.get("/readyz")
    def ready():
        return jsonify(
            {
                "ready": True,
                "service": "tier-one-trading",
                "configuredPanels": [
                    panel.key
                    for panel in PANELS
                    if os.getenv(panel.environment_variable, "").strip()
                ],
            }
        )

    @app.get("/identityz")
    def identity():
        return jsonify(
            {
                "product": "tier-one-trading",
                "label": "Tier One Trading Platform",
                "host": "trading.korenet.cloud",
                "koreTradeXHost": "koretradex.korenet.cloud",
                "financialExecution": False,
            }
        )

    @app.get("/api/panels")
    def panel_contracts():
        return jsonify(
            {
                "panels": [
                    {"key": panel.key, "label": panel.label} for panel in PANELS
                ],
                "actions": [
                    {
                        "key": action.key,
                        "label": action.label,
                        "approvalMode": action.approval_mode,
                        "financial": action.financial,
                        "autonomous": action.autonomous,
                    }
                    for action in ACTIONS
                ],
            }
        )

    @app.get("/api/panels/<panel_key>")
    def read_panel(panel_key: str):
        correlation_id = _correlation_id()
        try:
            result = adapter.read_panel(panel_key, correlation_id)
        except AdapterError as error:
            _log_event(
                "tier_one.panel.rejected",
                correlation_id,
                "MEDIUM",
                panel=panel_key,
                reason=str(error),
            )
            if not _route_incident(
                "tier_one.panel.rejected",
                str(error),
                correlation_id,
                "MEDIUM",
                "compliance",
                panel=panel_key,
            ):
                return (
                    jsonify(
                        {
                            "error": "INCIDENT_ROUTING_FAILED",
                            "correlationId": correlation_id,
                        }
                    ),
                    503,
                )
            return jsonify({"error": str(error), "correlationId": correlation_id}), 404
        status_code = 200 if result.status == "AVAILABLE" else 503
        _log_event(
            "tier_one.panel.read",
            correlation_id,
            "LOW" if status_code == 200 else "MEDIUM",
            panel=panel_key,
            status=result.status,
            reason=result.reason,
        )
        if status_code == 503 and not _route_incident(
            "tier_one.panel.unavailable",
            result.reason or "UPSTREAM_UNAVAILABLE",
            correlation_id,
            "HIGH",
            "infrastructure",
            panel=panel_key,
        ):
            return (
                jsonify(
                    {
                        "error": "INCIDENT_ROUTING_FAILED",
                        "correlationId": correlation_id,
                    }
                ),
                503,
            )
        return (
            jsonify({**result.as_dict(), "correlationId": correlation_id}),
            status_code,
        )

    @app.post("/api/proposals/<action_key>")
    def create_proposal(action_key: str):
        correlation_id = _correlation_id()
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or not payload:
            _log_event(
                "tier_one.proposal.rejected",
                correlation_id,
                "MEDIUM",
                action=action_key,
                reason="PAYLOAD_REQUIRED",
            )
            if not _route_incident(
                "tier_one.proposal.rejected",
                "PAYLOAD_REQUIRED",
                correlation_id,
                "MEDIUM",
                "compliance",
                action=action_key,
            ):
                return (
                    jsonify(
                        {
                            "error": "INCIDENT_ROUTING_FAILED",
                            "correlationId": correlation_id,
                        }
                    ),
                    503,
                )
            return (
                jsonify({"error": "PAYLOAD_REQUIRED", "correlationId": correlation_id}),
                400,
            )
        try:
            validated_payload = _validate_proposal_payload(payload)
        except ValueError as error:
            _log_event(
                "tier_one.proposal.rejected",
                correlation_id,
                "MEDIUM",
                action=action_key,
                reason=str(error),
            )
            if not _route_incident(
                "tier_one.proposal.rejected",
                str(error),
                correlation_id,
                "MEDIUM",
                "compliance",
                action=action_key,
            ):
                return (
                    jsonify(
                        {
                            "error": "INCIDENT_ROUTING_FAILED",
                            "correlationId": correlation_id,
                        }
                    ),
                    503,
                )
            return jsonify({"error": str(error), "correlationId": correlation_id}), 400
        try:
            result = adapter.create_proposal(
                action_key,
                validated_payload,
                correlation_id,
                _identity(),
            )
        except AdapterError as error:
            _log_event(
                "tier_one.proposal.failed",
                correlation_id,
                "HIGH",
                action=action_key,
                reason=str(error),
            )
            if not _route_incident(
                "tier_one.proposal.failed",
                str(error),
                correlation_id,
                "HIGH",
                "infrastructure",
                action=action_key,
            ):
                return (
                    jsonify(
                        {
                            "error": "INCIDENT_ROUTING_FAILED",
                            "correlationId": correlation_id,
                        }
                    ),
                    503,
                )
            return jsonify({"error": str(error), "correlationId": correlation_id}), 503
        _log_event(
            "tier_one.proposal.created",
            correlation_id,
            "HIGH",
            action=action_key,
            proposalId=result["proposalId"],
            executed=False,
        )
        try:
            publish_decision(
                event_type="tier_one.proposal.created",
                correlation_id=correlation_id,
                context={
                    "action": action_key,
                    "proposalId": result["proposalId"],
                    "requestedBy": _identity(),
                    "executed": False,
                },
            )
        except FanoutError as error:
            _log_event(
                "tier_one.fanout.failed",
                correlation_id,
                "CRITICAL",
                originalEventType="tier_one.proposal.created",
                reason=str(error),
            )
            return (
                jsonify(
                    {"error": "DECISION_AUDIT_FAILED", "correlationId": correlation_id}
                ),
                503,
            )
        return jsonify(result), 202

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
