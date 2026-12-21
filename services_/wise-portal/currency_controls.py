"""Currency & transfer control surface — omega-777 spec.

Read/validate surface for the per-currency control model defined in the
wise-omega-777 release package:

  * Catalogues — ``transfer`` sourced from Wise ``/currencies``;
    ``balance`` sourced from the Wise profile available-currencies
    endpoint. Cache policy: retain the last successful signed snapshot
    and display its timestamp + source hash. Catalogue reads are
    proxied read-only through the KoreNet API — never cached as truth
    without provenance metadata.
  * Directions — SEND / RECEIVE / HOLD.
  * Per-currency controls — enabled, sendEnabled, receiveEnabled,
    holdEnabled, preferredFundingAccount, royalVaultMapping,
    escrowMapping, minimumAmount, maximumAmount, automaticQuote,
    automaticRoute, preferredRail, allowedAlternativeRails,
    failoverPolicy.
  * Routing — decision inputs and rules (AUTOMATIC default, no silent
    fallback, controlled failover only, preserve economic instruction,
    require healthy certified rail).

Endpoints (all under /api/wise/portal):
  GET  /currency/spec                  — full control contract
  GET  /currency/controls              — stored per-currency overrides
  GET  /currency/controls/<ccy>        — effective controls for a currency
  POST /currency/controls/<ccy>        — validate + stage an override
                                         (governance-flagged, evidence
                                         envelope, no direct provider write)
  GET  /currency/catalogue/<kind>      — catalogue metadata / live proxy
  GET  /routing/spec                   — routing decision inputs + rules
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

import requests  # type: ignore
from flask import Flask, has_request_context, jsonify, request  # type: ignore

DIRECTIONS = ["SEND", "RECEIVE", "HOLD"]

PER_CURRENCY_CONTROLS = [
    "enabled",
    "sendEnabled",
    "receiveEnabled",
    "holdEnabled",
    "preferredFundingAccount",
    "royalVaultMapping",
    "escrowMapping",
    "minimumAmount",
    "maximumAmount",
    "automaticQuote",
    "automaticRoute",
    "preferredRail",
    "allowedAlternativeRails",
    "failoverPolicy",
]

ROUTING_DECISION_INPUTS = [
    "currencyPair",
    "amount",
    "beneficiary",
    "destinationCountry",
    "destinationAccount",
    "availableBalance",
    "corridor",
    "eligibleRails",
    "railHealth",
    "railCertification",
    "costAndFx",
    "deliveryConstraints",
    "configuredPriority",
]

ROUTING_RULES = {
    "default": "AUTOMATIC",
    "silentFallback": False,
    "controlledFailoverOnly": True,
    "preserveEconomicInstruction": True,
    "requireHealthyCertifiedRail": True,
}

CATALOGUES = {
    "transfer": {
        "source": "wise",
        "endpoint": "/currencies",
        "cachePolicy": "retain last successful signed snapshot; "
        "display timestamp and source hash",
    },
    "balance": {
        "source": "wise",
        "endpoint": "profile available-currencies endpoint",
        "cachePolicy": "retain last successful signed snapshot; "
        "display timestamp and source hash",
    },
}

_BOOLEAN_KEYS = {
    "enabled",
    "sendEnabled",
    "receiveEnabled",
    "holdEnabled",
    "automaticQuote",
    "automaticRoute",
}
_AMOUNT_KEYS = {"minimumAmount", "maximumAmount"}
_LIST_KEYS = {"allowedAlternativeRails"}
_CCY_PATTERN = re.compile(r"^[A-Z]{3}$")
_FAILOVER_POLICIES = {"NONE", "CONTROLLED", "MANUAL_ONLY"}

_LOCK = threading.Lock()
_STORE_PATH = os.environ.get(
    "WISE_CURRENCY_CONTROLS_PATH",
    os.path.join(tempfile.gettempdir(), "wise_currency_controls.json"),
)


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _correlation_id() -> str:
    if has_request_context():
        return request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    return str(uuid.uuid4())


def _default_controls() -> Dict[str, Any]:
    return {
        "enabled": True,
        "sendEnabled": True,
        "receiveEnabled": True,
        "holdEnabled": True,
        "preferredFundingAccount": None,
        "royalVaultMapping": None,
        "escrowMapping": None,
        "minimumAmount": None,
        "maximumAmount": None,
        "automaticQuote": True,
        "automaticRoute": True,
        "preferredRail": None,
        "allowedAlternativeRails": [],
        "failoverPolicy": "CONTROLLED",
    }


def _load_store() -> Dict[str, Any]:
    try:
        with open(_STORE_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
            return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_store(data: Dict[str, Any]) -> bool:
    try:
        tmp = _STORE_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True)
        os.replace(tmp, _STORE_PATH)
        return True
    except OSError:
        return False


def _validate_override(body: Dict[str, Any]) -> Dict[str, Any]:
    """Validate an override doc against the control schema. Returns
    {"ok": True, "controls": {...}} or {"ok": False, "errors": [...]} —
    unknown keys are rejected so typos cannot silently no-op."""
    errors, controls = [], {}
    if not body:
        errors.append("at least one control must be supplied")
    for key, val in body.items():
        if key not in PER_CURRENCY_CONTROLS:
            errors.append(f"unknown control {key!r}")
            continue
        if key in _BOOLEAN_KEYS and not isinstance(val, bool):
            errors.append(f"{key} must be boolean")
            continue
        if key in _AMOUNT_KEYS:
            if val is not None and not (
                isinstance(val, (int, float))
                and not isinstance(val, bool)
                and math.isfinite(float(val))
                and val >= 0
            ):
                errors.append(f"{key} must be a finite non-negative number or null")
                continue
        if key in _LIST_KEYS:
            if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
                errors.append(f"{key} must be a list of rail names")
                continue
        if key == "failoverPolicy" and val not in _FAILOVER_POLICIES:
            errors.append(
                f"failoverPolicy must be one of " f"{sorted(_FAILOVER_POLICIES)}"
            )
            continue
        controls[key] = val
    if (
        "minimumAmount" in controls
        and "maximumAmount" in controls
        and controls["minimumAmount"] is not None
        and controls["maximumAmount"] is not None
        and controls["minimumAmount"] > controls["maximumAmount"]
    ):
        errors.append("minimumAmount exceeds maximumAmount")
    if errors:
        return {"ok": False, "errors": errors}
    return {"ok": True, "controls": controls}


def _evidence(action: str, extra: Dict[str, Any] = None) -> Dict[str, Any]:
    env = {
        "correlationId": _correlation_id(),
        "actor": "wise-portal/currency-controls",
        "action": action,
        "at": _utcnow(),
    }
    if extra:
        env.update(extra)
    env["receiptHash"] = (
        "sha256:" + hashlib.sha256(json.dumps(env, sort_keys=True).encode()).hexdigest()
    )
    return env


def _fetch_catalogue(kind: str) -> Dict[str, Any]:
    """Read-only proxy of the Wise catalogue via the KoreNet API. Returns
    provenance metadata; on failure returns the last-known state honestly."""
    meta = CATALOGUES[kind]
    api_base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
    token = os.getenv("KORENET_SERVICE_SECRET", "")
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
        headers["X-KoreNet-Service-Key"] = token
    try:
        resp = requests.get(
            f"{api_base}/api/wise/portal/catalogue/{kind}", headers=headers, timeout=15
        )
        if resp.ok:
            payload = resp.json()
            raw = json.dumps(payload, sort_keys=True).encode()
            return {
                "kind": kind,
                "state": "LIVE",
                "catalogue": payload,
                "provenance": {
                    "source": meta["source"],
                    "fetchedAt": _utcnow(),
                    "sourceHash": "sha256:" + hashlib.sha256(raw).hexdigest(),
                },
            }
    except requests.RequestException:
        pass
    return {
        "kind": kind,
        "state": "UNAVAILABLE",
        "reason": "catalogue upstream unreachable; no signed snapshot "
        "retained in this runtime",
        "provenance": {"source": meta["source"], "fetchedAt": None, "sourceHash": None},
    }


def _validate_transfer_preflight(body: Dict[str, Any]) -> Dict[str, Any]:
    """Validate transfer inputs against stored currency controls.

    This is a non-executing preflight: it validates shape, currency control
    constraints and evidence requirements. It never submits a transfer and it
    never claims rail health/finality without independent evidence.
    """
    errors = []
    violations = []
    ccy = str(body.get("currency") or "").upper().strip()
    if not _CCY_PATTERN.match(ccy):
        errors.append("currency must be an ISO-style three-letter code")
    amount = body.get("amount")
    try:
        amount_value = float(amount)
        if not (amount_value > 0) or amount_value in (float("inf"), float("-inf")):
            errors.append("amount must be a positive finite number")
    except (TypeError, ValueError):
        amount_value = None
        errors.append("amount must be numeric")
    rail = str(body.get("rail") or "").strip()
    if not rail:
        errors.append("rail is required")
    beneficiary = str(body.get("beneficiaryReference") or "").strip()
    if not beneficiary:
        errors.append("beneficiaryReference is required")

    controls = _default_controls()
    override = {}
    if _CCY_PATTERN.match(ccy):
        with _LOCK:
            override = _load_store().get(ccy, {})
        controls = {**controls, **{k: v for k, v in override.items() if not k.startswith("_")}}
        if not controls.get("enabled", False):
            violations.append("currency disabled")
        if not controls.get("sendEnabled", False):
            violations.append("send direction disabled")
        minimum = controls.get("minimumAmount")
        maximum = controls.get("maximumAmount")
        if amount_value is not None and minimum is not None and amount_value < float(minimum):
            violations.append("amount below configured minimum")
        if amount_value is not None and maximum is not None and amount_value > float(maximum):
            violations.append("amount above configured maximum")
        preferred = controls.get("preferredRail")
        if preferred and rail and rail != preferred:
            violations.append("requested rail differs from preferredRail; controlled review required")
        alternatives = controls.get("allowedAlternativeRails") or []
        if preferred and rail and rail != preferred and rail not in alternatives:
            violations.append("requested rail is not an allowed alternative")

    input_valid = not errors
    control_valid = not violations
    return {
        "inputValid": input_valid,
        "controlValid": control_valid,
        "errors": errors,
        "controlViolations": violations,
        "executionEligible": False,
        "executionPath": "governed approved automation only; this portal never executes payments",
        "railVerification": "UNVERIFIED",
        "railVerificationReason": "no live certified rail-health evidence is available to this preflight surface",
        "currency": ccy or None,
        "amount": amount_value,
        "rail": rail or None,
        "effectiveControls": controls,
        "overrideApplied": bool(override),
    }


def register_currency_controls(
    app: Flask, url_prefix: str = "/api/wise/portal"
) -> None:
    if getattr(app, "_currency_controls_registered", False):
        return
    app._currency_controls_registered = True  # type: ignore[attr-defined]

    @app.route(f"{url_prefix}/currency/spec")
    def _currency_spec():
        return jsonify(
            {
                "catalogues": CATALOGUES,
                "directions": DIRECTIONS,
                "perCurrencyControls": PER_CURRENCY_CONTROLS,
                "routingDecisionInputs": ROUTING_DECISION_INPUTS,
                "routingRules": ROUTING_RULES,
                "correlationId": _correlation_id(),
            }
        )

    @app.route(f"{url_prefix}/currency/controls")
    def _currency_controls_all():
        with _LOCK:
            store = _load_store()
        return jsonify(
            {
                "overrides": store,
                "defaults": _default_controls(),
                "correlationId": _correlation_id(),
            }
        )

    @app.route(f"{url_prefix}/currency/controls/<ccy>")
    def _currency_controls_one(ccy: str):
        ccy = ccy.upper()
        if not _CCY_PATTERN.match(ccy):
            return jsonify({"error": "invalid currency code"}), 400
        with _LOCK:
            override = _load_store().get(ccy, {})
        public_override = {k: v for k, v in override.items() if not k.startswith("_")}
        effective = {**_default_controls(), **public_override}
        return jsonify(
            {
                "currency": ccy,
                "controls": effective,
                "override": public_override,
                "correlationId": _correlation_id(),
            }
        )

    @app.route(f"{url_prefix}/currency/controls/<ccy>", methods=["POST"])
    def _currency_controls_set(ccy: str):
        ccy = ccy.upper()
        if not _CCY_PATTERN.match(ccy):
            return jsonify({"error": "invalid currency code"}), 400
        body = request.get_json(silent=True) or {}
        check = _validate_override(body)
        if not check["ok"]:
            return (
                jsonify(
                    {
                        "error": "validation failed",
                        "errors": check["errors"],
                        "evidence": _evidence("reject-override"),
                    }
                ),
                400,
            )
        with _LOCK:
            store = _load_store()
            store[ccy] = {
                **store.get(ccy, {}),
                **check["controls"],
                "_stagedAt": _utcnow(),
                "_correlationId": _correlation_id(),
            }
            saved = _save_store(store)
        if not saved:
            return (
                jsonify(
                    {
                        "error": "staged override persistence failed",
                        "evidence": _evidence("stage-override-persistence-failed", {"currency": ccy}),
                    }
                ),
                500,
            )
        # Staged config is an intent record only. Controls that affect routing
        # (preferredRail, allowedAlternativeRails, failoverPolicy,
        # automaticRoute) take effect via the governed deployment path;
        # production routing reads authoritative config, not this staging file.
        routing_affecting = bool(
            {
                "preferredRail",
                "allowedAlternativeRails",
                "failoverPolicy",
                "automaticRoute",
            }
            & set(check["controls"])
        )
        return (
            jsonify(
                {
                    "currency": ccy,
                    "staged": check["controls"],
                    "routingAffecting": routing_affecting,
                    "governanceRequired": routing_affecting,
                    "evidence": _evidence("stage-override", {"currency": ccy}),
                }
            ),
            202,
        )

    @app.route(f"{url_prefix}/currency/catalogue/<kind>")
    def _currency_catalogue(kind: str):
        if kind not in CATALOGUES:
            return (
                jsonify({"error": "kind must be one of " f"{sorted(CATALOGUES)}"}),
                404,
            )
        return jsonify({**_fetch_catalogue(kind), "correlationId": _correlation_id()})

    @app.route(f"{url_prefix}/transfer/preflight", methods=["POST"])
    def _transfer_preflight():
        body = request.get_json(silent=True) or {}
        result = _validate_transfer_preflight(body)
        status = 200 if result["inputValid"] else 400
        return (
            jsonify(
                {
                    **result,
                    "evidence": _evidence(
                        "transfer-preflight",
                        {
                            "currency": result.get("currency"),
                            "rail": result.get("rail"),
                            "inputValid": result["inputValid"],
                            "controlValid": result["controlValid"],
                        },
                    ),
                }
            ),
            status,
        )

    @app.route(f"{url_prefix}/routing/spec")
    def _routing_spec():
        return jsonify(
            {
                "decisionInputs": ROUTING_DECISION_INPUTS,
                "rules": ROUTING_RULES,
                "correlationId": _correlation_id(),
            }
        )
