"""Tier One multi-asset trading control surface."""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from adapters import AdapterError, TierOneUpstreamAdapter
from contracts import ACTIONS, PANELS
import os as _os
import sys as _sys
_shared = _os.path.join(_os.path.dirname(__file__), "..", "shared")
if _shared not in _sys.path:
    _sys.path.insert(0, _shared)
import truth_panel  # noqa: E402

# Canonical payment-truth controls (services/shared), optional import: the
# proposal endpoint is the only path to value action and it is
# BPM_APPROVAL-gated (executed=False). A durable InternalOutcomeDecision
# records each accepted proposal so the "we proposed, BPM owns execution"
# boundary is auditable. This surface never asserts settlement evidence.
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - shared not shipped in image
    _tw = None

_DECISIONS = (
    _tw.DecisionRecorder(
        "tier-one-trading",
        log_path=os.environ.get("TIER_ONE_DECISION_LOG_PATH", "").strip() or None,
        decider="korenet:tier-one-trading",
    )
    if _tw is not None
    else None
)


def _record_proposal_decision(action_key: str, proposal_id: str, correlation_id: str) -> None:
    """Audit-only decision record; never blocks the proposal response."""
    if _DECISIONS is None:
        return
    try:
        _DECISIONS.record(
            scope=f"tier-one-trading:proposal:{proposal_id}",
            decision="accept_for_purpose",
            rule_id=f"tier-one.proposal.{action_key}",
            evidence_ref=f"bpm-proposal:{proposal_id}",
            next_authorised_action="BPM approval before any execution",
        )
    except Exception:  # noqa: BLE001 - audit must not break the API
        pass
from flask import Flask, g, jsonify, render_template, request, session
from workspace_store import (
    ORCHESTRATION_COMMANDS,
    RESOURCE_TYPES,
    WorkspaceConflict,
    WorkspaceError,
    WorkspaceNotFound,
    WorkspaceStore,
)
from operational_fanout import (
    FanoutError,
    publish_decision,
    route_incident,
    validate_fanout_config,
)

LOGGER = logging.getLogger("korenet.tier_one_trading")
ROOT = Path(__file__).resolve().parent
TIER_ONE_WRITE_ROLES = frozenset(
    {
        "admin",
        "superadmin",
        "portal_admin",
        "service",
        "tier_one_operator",
        "trader",
        "risk_operator",
        "custody_operator",
        "settlement_operator",
    }
)
TIER_ONE_READ_ROLES = TIER_ONE_WRITE_ROLES | {"m365_user"}


def _session_lifetime() -> timedelta:
    try:
        hours = int(os.getenv("AUTH_SESSION_LIFETIME_HOURS", "8"))
    except ValueError:
        hours = 8
    if hours < 1 or hours > 24:
        hours = 8
    return timedelta(hours=hours)


def _rbac_allows(user: object, method: str) -> bool:
    if not isinstance(user, dict):
        return False
    raw_roles = user.get("roles") or [user.get("role")]
    if isinstance(raw_roles, str):
        raw_roles = [raw_roles]
    if not isinstance(raw_roles, (list, tuple, set)):
        return False
    roles = {str(role).strip().lower() for role in raw_roles if role}
    required = (
        TIER_ONE_READ_ROLES
        if method in {"GET", "HEAD", "OPTIONS"}
        else TIER_ONE_WRITE_ROLES
    )
    return bool(roles & required)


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


def _causation_id(correlation_id: str) -> str:
    supplied = request.headers.get("X-Causation-ID", "").strip()
    if supplied:
        try:
            return str(uuid.UUID(supplied))
        except ValueError:
            pass
    return correlation_id


def _idempotency_key() -> str:
    value = request.headers.get("Idempotency-Key", "").strip()
    if not value or len(value) > 200:
        raise WorkspaceError("IDEMPOTENCY_KEY_REQUIRED")
    return value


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


def create_app(
    *,
    register_security: bool = True,
    workspace_store: WorkspaceStore | None = None,
) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(ROOT / "templates"),
        static_folder=str(ROOT / "static"),
    )
    app.config["JSON_SORT_KEYS"] = False
    app.config["PERMANENT_SESSION_LIFETIME"] = _session_lifetime()
    app.config["SESSION_REFRESH_EACH_REQUEST"] = True
    adapter = TierOneUpstreamAdapter(
        timeout_seconds=float(os.getenv("TIER_ONE_UPSTREAM_TIMEOUT_SECONDS", "5"))
    )
    store = workspace_store or WorkspaceStore()

    if register_security:
        validate_fanout_config()
        from korenet_auth import register_auth

        register_auth(app, service_name="Tier One Trading Platform")

        @app.before_request
        def enforce_tier_one_rbac():
            protected = request.path.startswith(
                "/api/workspace/"
            ) or request.path.startswith("/api/orchestration/") or request.path.startswith(
                "/api/panels/"
            )
            if not protected:
                return None
            user = getattr(g, "_auth_user", None) or session.get("user")
            if _rbac_allows(user, request.method):
                return None
            correlation_id = _correlation_id()
            delivered = _route_incident(
                "tier_one.rbac.rejected",
                "TIER_ONE_ROLE_REQUIRED",
                correlation_id,
                "HIGH",
                "compliance",
                method=request.method,
                path=request.path,
                roles=(user or {}).get("roles", []) if isinstance(user, dict) else [],
            )
            if not delivered:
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
                jsonify(
                    {
                        "error": "TIER_ONE_ROLE_REQUIRED",
                        "correlationId": correlation_id,
                        "requiredRoles": sorted(TIER_ONE_WRITE_ROLES),
                    }
                ),
                403,
            )

    else:
        app.secret_key = "test-only-secret"

    @app.get("/")
    def index():
        return render_template("index.html", panels=PANELS, actions=ACTIONS)

    @app.get("/health")
    @app.get("/healthz")
    def health():
        payload = truth_panel.process_health("tier-one-trading")
        payload.update(
            {
                "financialExecution": False,
                "autonomousMint": False,
                "workspaceWrites": True,
            }
        )
        return jsonify(payload)

    @app.get("/readyz")
    def ready():
        production_required = (
            os.getenv("TIER_ONE_REQUIRE_PERSISTENCE", "false").lower() == "true"
        )
        ready_state = not production_required or store.durable
        return jsonify(
            {
                "ready": ready_state,
                "service": "tier-one-trading",
                "workspace": {
                    "writable": True,
                    "backend": store.backend,
                    "durable": store.durable,
                },
                "eventRouting": {"ready": True if register_security else None},
                "rbac": {
                    "enforced": register_security,
                    "requiredRoles": sorted(
                        TIER_ONE_READ_ROLES
                        if request.method in {"GET", "HEAD", "OPTIONS"}
                        else TIER_ONE_WRITE_ROLES
                    ),
                    "writeRoles": sorted(TIER_ONE_WRITE_ROLES),
                },
                "orchestration": {"commands": ORCHESTRATION_COMMANDS},
                "financialExecution": "approval-gated",
                "configuredPanels": [
                    panel.key
                    for panel in PANELS
                    if os.getenv(panel.environment_variable, "").strip()
                ],
            }
        ), (200 if ready_state else 503)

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
                "workspaceResourceTypes": sorted(RESOURCE_TYPES),
                "orchestrationCommands": ORCHESTRATION_COMMANDS,
                "rbac": {
                    "readRoles": sorted(TIER_ONE_READ_ROLES),
                    "writeRoles": sorted(TIER_ONE_WRITE_ROLES),
                },
            }
        )

    def route_workspace_error(
        error: Exception,
        resource_type: str,
        correlation_id: str,
        causation_id: str,
    ):
        if isinstance(error, WorkspaceNotFound):
            status_code = 404
        elif isinstance(error, WorkspaceConflict):
            status_code = 409
        elif isinstance(error, WorkspaceError):
            status_code = 400
        else:
            status_code = 503
        code = (
            str(error)
            if isinstance(error, WorkspaceError)
            else "WORKSPACE_WRITE_FAILED"
        )
        category = (
            "settlement"
            if resource_type == "settlement-work-items"
            else "infrastructure"
        )
        delivered = _route_incident(
            "tier_one.workspace.failed",
            str(error),
            correlation_id,
            "MEDIUM" if status_code < 500 else "HIGH",
            category,
            resourceType=resource_type,
            method=request.method,
            causationId=causation_id,
        )
        if not delivered:
            status_code = 503
            code = "ERROR_ROUTING_FAILED"
        return jsonify({"error": code, "correlationId": correlation_id}), status_code

    def publish_latest(record_id: str) -> None:
        events = store.audit(record_id)
        if not events:
            raise WorkspaceError("WORKSPACE_AUDIT_EVENT_MISSING")
        event = events[-1]
        publish_decision(
            event_type=event["eventType"],
            correlation_id=event["correlationId"],
            context={
                "recordId": event["recordId"],
                "resourceType": event["resourceType"],
                "version": event["version"],
                "actor": event["actor"],
                "causationId": event["causationId"],
            },
        )

    @app.get("/api/workspace/<resource_type>")
    def list_workspace(resource_type: str):
        correlation_id = _correlation_id()
        causation_id = _causation_id(correlation_id)
        try:
            records = [record.as_dict() for record in store.list(resource_type)]
        except Exception as error:
            return route_workspace_error(
                error, resource_type, correlation_id, causation_id
            )
        return jsonify({"items": records, "correlationId": correlation_id})

    @app.get("/api/workspace/<resource_type>/<record_id>")
    def get_workspace(resource_type: str, record_id: str):
        correlation_id = _correlation_id()
        causation_id = _causation_id(correlation_id)
        try:
            record = store.get(resource_type, record_id)
        except Exception as error:
            return route_workspace_error(
                error, resource_type, correlation_id, causation_id
            )
        return jsonify({**record.as_dict(), "correlationId": correlation_id})

    @app.get("/api/workspace/<resource_type>/<record_id>/audit")
    def audit_workspace(resource_type: str, record_id: str):
        correlation_id = _correlation_id()
        causation_id = _causation_id(correlation_id)
        try:
            store.get(resource_type, record_id)
            events = store.audit(record_id)
        except Exception as error:
            return route_workspace_error(
                error, resource_type, correlation_id, causation_id
            )
        return jsonify({"events": events, "correlationId": correlation_id})

    @app.post("/api/workspace/<resource_type>")
    def create_workspace(resource_type: str):
        correlation_id = _correlation_id()
        causation_id = _causation_id(correlation_id)
        try:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                raise WorkspaceError("WORKSPACE_PAYLOAD_REQUIRED")
            record = store.create(
                resource_type,
                str(payload.get("title", "")),
                payload.get("status", "DRAFT"),
                payload.get("data", {}),
                _identity(),
                correlation_id,
                causation_id,
                _idempotency_key(),
            )
            publish_latest(record.record_id)
        except Exception as error:
            return route_workspace_error(
                error, resource_type, correlation_id, causation_id
            )
        return jsonify({**record.as_dict(), "correlationId": correlation_id}), 201

    @app.patch("/api/workspace/<resource_type>/<record_id>")
    def update_workspace(resource_type: str, record_id: str):
        correlation_id = _correlation_id()
        causation_id = _causation_id(correlation_id)
        try:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict) or not isinstance(
                payload.get("expectedVersion"), int
            ):
                raise WorkspaceError("EXPECTED_VERSION_REQUIRED")
            changes = {
                key: payload[key]
                for key in ("title", "status", "data")
                if key in payload
            }
            if not changes:
                raise WorkspaceError("WORKSPACE_CHANGES_REQUIRED")
            record = store.update(
                resource_type,
                record_id,
                payload["expectedVersion"],
                changes,
                _identity(),
                correlation_id,
                causation_id,
                _idempotency_key(),
            )
            publish_latest(record.record_id)
        except Exception as error:
            return route_workspace_error(
                error, resource_type, correlation_id, causation_id
            )
        return jsonify({**record.as_dict(), "correlationId": correlation_id})

    @app.delete("/api/workspace/<resource_type>/<record_id>")
    def delete_workspace(resource_type: str, record_id: str):
        correlation_id = _correlation_id()
        causation_id = _causation_id(correlation_id)
        try:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict) or not isinstance(
                payload.get("expectedVersion"), int
            ):
                raise WorkspaceError("EXPECTED_VERSION_REQUIRED")
            record = store.delete(
                resource_type,
                record_id,
                payload["expectedVersion"],
                _identity(),
                correlation_id,
                causation_id,
                _idempotency_key(),
            )
            publish_latest(record.record_id)
        except Exception as error:
            return route_workspace_error(
                error, resource_type, correlation_id, causation_id
            )
        return jsonify({**record.as_dict(), "correlationId": correlation_id})

    @app.post("/api/orchestration/<resource_type>/<record_id>/commands/<command>")
    def orchestrate_workspace(resource_type: str, record_id: str, command: str):
        correlation_id = _correlation_id()
        causation_id = _causation_id(correlation_id)
        try:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict) or not isinstance(
                payload.get("expectedVersion"), int
            ):
                raise WorkspaceError("EXPECTED_VERSION_REQUIRED")
            record = store.orchestrate(
                resource_type,
                record_id,
                payload["expectedVersion"],
                command,
                _identity(),
                correlation_id,
                causation_id,
                _idempotency_key(),
            )
            publish_latest(record.record_id)
        except Exception as error:
            return route_workspace_error(
                error, resource_type, correlation_id, causation_id
            )
        return jsonify(
            {
                **record.as_dict(),
                "command": command,
                "correlationId": correlation_id,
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
        _record_proposal_decision(action_key, result["proposalId"], correlation_id)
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
        # Honest truth label: a BPM proposal is an approval request only —
        # no settlement evidence class is asserted by this surface.
        result.setdefault("canonicalEvidenceClass", None)
        return jsonify(result), 202

    # ─────────────── Apex Elite Master Control Plane ────────────────────────
    from apex_elite_control_plane import register_apex_elite  # noqa: E402

    register_apex_elite(app, "trading")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
