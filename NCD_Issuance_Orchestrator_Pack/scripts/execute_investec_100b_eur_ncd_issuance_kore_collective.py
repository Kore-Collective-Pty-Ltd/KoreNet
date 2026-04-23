#!/usr/bin/env python3
"""
Investec EUR 100B NCD Issuance in favour of Kore Collective (GBCC-gated).
=========================================================================

Wires the end-to-end NCD issuance instruction flow for:

    Move EUR 100,000,000,000 onto Investec Bank Limited's balance sheet
    in return for an NCD in favour of Kore Collective (Pty) Ltd at 5.00%
    fixed coupon for 5 years, immediately puttable or callable by Holder.

This script is intentionally DRY-RUN BY DEFAULT and FAIL-CLOSED. It
produces the instruction pack artifacts (payload, KRPT trigger, LICK-
signed envelope, evidence manifest) but does not dispatch anything to
the NCD Issuance Orchestrator Logic App unless BOTH of the following
are true in the runtime environment:

    1. Feature flag ``INVESTEC_100B_EUR_NCD_ISSUANCE_KORE_COLLECTIVE_LIVE``
       is set to a truthy value (``1``, ``true``, ``yes``).
    2. ``GBCC_ISSUANCE_AUTHORIZATION_TOKEN`` is set to a non-empty value
       issued by GBCC operational authority for this specific record id
       (``KORE-NCD-INVESTEC-100B-EUR``).

With either missing, the script performs a dry-run: it builds and LICK-
signs the instruction pack, writes evidence under
``$KORENET_EVIDENCE_ROOT/investec_100b_eur_ncd_kore_collective_<ts>/``
(defaults to ``$HOME/korenet_evidence/...``), and exits with a clearly
tagged ``DRY_RUN`` status. No HTTPS call is made in that path.

Handover
--------

GBCC operator flow once Investec counterparty confirmation and signatory
authorization are in place:

    export INVESTEC_100B_EUR_NCD_ISSUANCE_KORE_COLLECTIVE_LIVE=true
    export GBCC_ISSUANCE_AUTHORIZATION_TOKEN="<token issued by GBCC>"
    export KORE_LICK_HMAC_KEY="<KV: koreconfigsa/KORE-LICK-HMAC-KEY>"
    export JWT_BEARER="<KoreNet prod JWT for Logic App caller identity>"
    python NCD_Issuance_Orchestrator_Pack/scripts/\
execute_investec_100b_eur_ncd_issuance_kore_collective.py --live

Usage
-----

    # Default: dry-run (no network calls, no funds movement).
    python execute_investec_100b_eur_ncd_issuance_kore_collective.py

    # Explicit dry-run (same effect as default).
    python execute_investec_100b_eur_ncd_issuance_kore_collective.py --dry-run

    # Live dispatch (still fails closed unless both env vars above are set).
    python execute_investec_100b_eur_ncd_issuance_kore_collective.py --live

Exit codes
----------

    0   Success (dry-run or live dispatch).
    2   GBCC gate closed: ``--live`` requested but flag/token missing.
    3   Local policy validation failed against the NCD Issuance Pack policy.
    4   Live dispatch attempted and the Logic App returned a non-2xx
        (or the attempt raised a network/runtime error).
    5   ``--live`` requested with the GBCC gate open but neither
        ``KORE_LICK_HMAC_KEY`` nor ``LICK_HMAC_SECRET`` is set, so the
        envelope would be dispatched unsigned. Fails closed before any
        network call.

Event bus fan-out
-----------------

Every state transition (``DRY_RUN``, ``GATE_CLOSED``, ``POLICY_FAIL``,
``LICK_SECRET_MISSING``, ``LIVE``, ``LIVE_FAILED``) is published to the
korenet Service Bus topics ``gbcc-events``, ``settlement-events``, and
``control-plane-events`` via :mod:`ncd_event_publisher`. Teams channels
for GBCC, Treasury Ops, and Ops are subscribed to those topics and will
render an adaptive card with "Log call with GBCC / Ops / Treasury Ops"
actions. The fan-out is fail-soft: a publish failure is recorded in the
evidence manifest (``eventBus.deliveries``) but does NOT change the
orchestrator's exit code.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from ncd_event_publisher import PublishOutcome, publish_ncd_event

try:
    import requests
except ImportError:  # pragma: no cover - requests is in requirements.txt
    requests = None  # type: ignore[assignment]

try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML is in requirements.txt
    yaml = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Constants and paths
# ---------------------------------------------------------------------------

RECORD_ID = "KORE-NCD-INVESTEC-100B-EUR"
FEATURE_FLAG_ENV = "INVESTEC_100B_EUR_NCD_ISSUANCE_KORE_COLLECTIVE_LIVE"
GBCC_TOKEN_ENV = "GBCC_ISSUANCE_AUTHORIZATION_TOKEN"
LOGIC_APP_ENDPOINT_ENV = "NCD_ISSUANCE_LOGIC_APP_ENDPOINT"

PACK_ROOT = Path(__file__).resolve().parent.parent
PAYLOAD_PATH = (
    PACK_ROOT
    / "examples"
    / "payloads"
    / "example-investec-100b-eur-kore-collective.json"
)
KRPT_PATH = (
    PACK_ROOT / "examples" / "krpt" / "trigger-investec-100b-eur-kore-collective.json"
)
TERM_SHEET_PATH = PACK_ROOT / "config" / "investec-100b-eur-kore-collective.yaml"
POLICY_PATH = PACK_ROOT / "policy" / "ncd" / "policy.yaml"
PRODUCTION_CONFIG_PATH = PACK_ROOT / "config" / "production.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("investec-100b-eur-ncd")


# ---------------------------------------------------------------------------
# GBCC gate
# ---------------------------------------------------------------------------

TRUTHY = {"1", "true", "TRUE", "True", "yes", "YES", "on", "ON"}


@dataclass
class GateDecision:
    live_allowed: bool
    flag_set: bool
    token_present: bool
    reason: str


def evaluate_gbcc_gate() -> GateDecision:
    """Evaluate the GBCC gate purely from environment state."""
    flag_val = os.environ.get(FEATURE_FLAG_ENV, "")
    token_val = os.environ.get(GBCC_TOKEN_ENV, "")
    flag_set = flag_val in TRUTHY
    token_present = bool(token_val and token_val.strip())

    if flag_set and token_present:
        return GateDecision(True, True, True, "GBCC gate OPEN")
    parts = []
    if not flag_set:
        parts.append(f"{FEATURE_FLAG_ENV} not truthy")
    if not token_present:
        parts.append(f"{GBCC_TOKEN_ENV} not present")
    return GateDecision(
        False, flag_set, token_present, "GBCC gate CLOSED: " + ", ".join(parts)
    )


# ---------------------------------------------------------------------------
# Payload loading and policy validation
# ---------------------------------------------------------------------------


def _load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _load_yaml(path: Path) -> Dict[str, Any]:
    if yaml is None:
        raise RuntimeError("PyYAML not installed; cannot parse " + str(path))
    with path.open("r", encoding="utf-8") as fh:
        docs = [d for d in yaml.safe_load_all(fh) if d is not None]
    if not docs:
        return {}
    return docs[0]


_CURRENCY_WORDS = {
    "EUR": "Euros",
    "USD": "United States Dollars",
    "GBP": "Pounds Sterling",
    "ZAR": "South African Rand",
}

_UNITS = [
    "Zero",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
    "Thirteen",
    "Fourteen",
    "Fifteen",
    "Sixteen",
    "Seventeen",
    "Eighteen",
    "Nineteen",
]
_TENS = [
    "",
    "",
    "Twenty",
    "Thirty",
    "Forty",
    "Fifty",
    "Sixty",
    "Seventy",
    "Eighty",
    "Ninety",
]


def _int_to_words_under_thousand(n: int) -> str:
    if not 0 <= n < 1000:
        raise ValueError(f"_int_to_words_under_thousand expects 0 <= n < 1000, got {n}")
    if n < 20:
        return _UNITS[n]
    if n < 100:
        tens, ones = divmod(n, 10)
        return _TENS[tens] + (f" {_UNITS[ones]}" if ones else "")
    hundreds, rem = divmod(n, 100)
    head = f"{_UNITS[hundreds]} Hundred"
    return head + (f" {_int_to_words_under_thousand(rem)}" if rem else "")


def _int_to_words(n: int) -> str:
    if n < 0:
        raise ValueError(f"_int_to_words does not support negative amounts: {n}")
    if n == 0:
        return "Zero"
    # Covers values up to (10^15 - 1); larger amounts fall back to digits.
    if n >= 1_000_000_000_000_000:
        return f"{n:,}"
    scales = [
        (1_000_000_000_000, "Trillion"),
        (1_000_000_000, "Billion"),
        (1_000_000, "Million"),
        (1_000, "Thousand"),
    ]
    parts = []
    remainder = n
    for scale, word in scales:
        count, remainder = divmod(remainder, scale)
        if count:
            parts.append(f"{_int_to_words_under_thousand(count)} {word}")
    if remainder:
        parts.append(_int_to_words_under_thousand(remainder))
    return " ".join(parts)


def _format_amount(amount: int, currency: str) -> str:
    currency_word = _CURRENCY_WORDS.get(currency, currency)
    amount_words = _int_to_words(amount)
    return f"{currency} {amount:,} ({amount_words} {currency_word})"


def build_payload(now: datetime) -> Dict[str, Any]:
    """Load the template payload and fill in issue/maturity dates."""
    payload = _load_json(PAYLOAD_PATH)
    issue_date = now.date().isoformat()
    maturity = (now + timedelta(days=int(payload["TENOR_DAYS"]))).date().isoformat()
    payload["ISSUE_DATE"] = issue_date
    payload["MATURITY_DATE"] = maturity
    if not payload.get("PRINCIPAL_AMOUNT_FORMATTED"):
        payload["PRINCIPAL_AMOUNT_FORMATTED"] = _format_amount(
            int(payload["TOTAL_PROGRAM_AMOUNT"]), payload["ISSUING_CURRENCY"]
        )
    return payload


def validate_against_policy(payload: Dict[str, Any]) -> None:
    """Local policy check mirroring NCD Issuance Pack policy.yaml.

    Keeps the orchestrator fail-closed even if the server-side Logic App
    policy endpoint is unreachable during dry-run.
    """
    policy = _load_yaml(POLICY_PATH)
    ncd = policy["ncd"]
    isin_cfg = policy["isin"]
    curr_cfg = policy["currency"]
    fund_cfg = policy["funding"]
    deliv_cfg = policy["delivery"]

    errors = []

    if payload["ISIN_MODE"] not in isin_cfg["allowedModes"]:
        errors.append(
            f"ISIN_MODE {payload['ISIN_MODE']} not in {isin_cfg['allowedModes']}"
        )
    if payload["ISSUING_CURRENCY"] not in curr_cfg["issuingAllowed"]:
        errors.append(
            f"ISSUING_CURRENCY {payload['ISSUING_CURRENCY']} not allowed "
            f"(allowed: {curr_cfg['issuingAllowed']})"
        )
    if payload["CALLABLE_CURRENCY"] not in curr_cfg["callableAllowed"]:
        errors.append(
            f"CALLABLE_CURRENCY {payload['CALLABLE_CURRENCY']} not allowed "
            f"(allowed: {curr_cfg['callableAllowed']})"
        )
    if (
        payload["FX_REFERENCE_RATE_SOURCE"]
        not in curr_cfg["fx"]["allowedReferenceRates"]
    ):
        errors.append(
            "FX_REFERENCE_RATE_SOURCE not in "
            f"{curr_cfg['fx']['allowedReferenceRates']}"
        )
    if payload["FUNDING_RAIL"] not in fund_cfg["allowedRails"]:
        errors.append(f"FUNDING_RAIL not in {fund_cfg['allowedRails']}")
    if payload["DELIVERY_METHOD"] not in deliv_cfg["allowedMethods"]:
        errors.append(f"DELIVERY_METHOD not in {deliv_cfg['allowedMethods']}")

    supp_n = int(payload.get("SUPPLEMENTARY_CERT_COUNT", 0))
    if supp_n and not (
        ncd["supplementaryCertCountMin"] <= supp_n <= ncd["supplementaryCertCountMax"]
    ):
        errors.append(
            "SUPPLEMENTARY_CERT_COUNT out of bounds: "
            f"{supp_n} not in [{ncd['supplementaryCertCountMin']},"
            f"{ncd['supplementaryCertCountMax']}]"
        )

    for cond in payload.get("SUSPENSIVE_CONDITIONS_ALLOWED", []):
        if cond in policy["suspensiveConditions"]["excluded"]:
            errors.append(
                f"Suspensive condition {cond} is explicitly excluded by policy"
            )

    if int(payload["FIRST_TRANCHE_AMOUNT"]) <= 0:
        errors.append("FIRST_TRANCHE_AMOUNT must be positive")
    if int(payload["TOTAL_PROGRAM_AMOUNT"]) < int(payload["FIRST_TRANCHE_AMOUNT"]):
        errors.append("TOTAL_PROGRAM_AMOUNT < FIRST_TRANCHE_AMOUNT")
    if int(payload["TENOR_DAYS"]) <= 0:
        errors.append("TENOR_DAYS must be positive")

    # Sanity: the holder's call/put right in this record implies
    # IMMEDIATE_CALLABLE_PERCENTAGE == 100.
    if (
        payload.get("IMMEDIATELY_CALLABLE_BY_HOLDER")
        and int(payload["IMMEDIATE_CALLABLE_PERCENTAGE"]) != 100
    ):
        errors.append(
            "IMMEDIATELY_CALLABLE_BY_HOLDER=true requires "
            "IMMEDIATE_CALLABLE_PERCENTAGE=100"
        )

    if errors:
        raise ValueError("NCD policy validation failed:\n  - " + "\n  - ".join(errors))


# ---------------------------------------------------------------------------
# LICK signing
# ---------------------------------------------------------------------------


def lick_sign(body: str, secret: str) -> Tuple[str, str]:
    ts = str(int(time.time()))
    msg = f"{body}{ts}".encode()
    sig = hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()
    return ts, sig


def _resolve_lick_secret() -> str:
    return (
        os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_SECRET") or ""
    )


def build_headers(body_str: str, correlation_id: str, token: str) -> Dict[str, str]:
    lick_secret = _resolve_lick_secret()
    headers = {
        "Content-Type": "application/json",
        "x-correlation-id": correlation_id,
        "x-record-id": RECORD_ID,
        "idempotency-key": str(uuid.uuid4()),
        "x-krpt-route": "ncd-issuance-orchestrator",
    }
    if token:
        headers["x-gbcc-authorization"] = token
    if lick_secret:
        ts, sig = lick_sign(body_str, lick_secret)
        headers.update({"x-lick-ts": ts, "x-lick-sig": sig})
    jwt_bearer = os.environ.get("JWT_BEARER")
    if jwt_bearer:
        headers["Authorization"] = f"Bearer {jwt_bearer}"
    return headers


# ---------------------------------------------------------------------------
# Evidence pack
# ---------------------------------------------------------------------------


def evidence_root(generated_at: Optional[datetime] = None) -> Path:
    base = os.environ.get("KORENET_EVIDENCE_ROOT") or str(
        Path.home() / "korenet_evidence"
    )
    stamp = (generated_at or datetime.now(timezone.utc)).strftime("%Y%m%d_%H%M%S")
    out = Path(base) / f"investec_100b_eur_ncd_kore_collective_{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    return out


def _summarise_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Extract the subset of the payload that is safe + useful for event
    envelopes and Teams adaptive cards."""
    return {
        "issuer": payload.get("ISSUER_NAME") or payload.get("ISSUER_BIC"),
        "holder": payload.get("PRIMARY_BENEFICIARY_NAME"),
        "currency": payload.get("ISSUING_CURRENCY"),
        "notional": payload.get("TOTAL_PROGRAM_AMOUNT"),
        "principalFormatted": payload.get("PRINCIPAL_AMOUNT_FORMATTED"),
        "couponPct": payload.get("COUPON_RATE_PCT"),
        "tenorDays": payload.get("TENOR_DAYS"),
        "issueDate": payload.get("ISSUE_DATE"),
        "maturityDate": payload.get("MATURITY_DATE"),
        "immediatelyCallableByHolder": payload.get("IMMEDIATELY_CALLABLE_BY_HOLDER"),
        "immediatelyPuttable": payload.get("IMMEDIATELY_PUTTABLE"),
        "fundingRail": payload.get("FUNDING_RAIL"),
        "deliveryMethod": payload.get("DELIVERY_METHOD"),
    }


def emit_event(
    *,
    mode: str,
    payload: Dict[str, Any],
    correlation_id: str,
    evidence_path: Path,
    gate_reason: str,
    extras: Optional[Dict[str, Any]] = None,
) -> PublishOutcome:
    """Publish an NCD lifecycle event to the korenet Service Bus topics.

    Fail-soft: any publish-side error is logged inside the publisher and
    surfaced via the returned :class:`PublishOutcome`, never raised.
    """
    return publish_ncd_event(
        mode=mode,
        record_id=RECORD_ID,
        correlation_id=correlation_id,
        payload_summary=_summarise_payload(payload),
        evidence_path=str(evidence_path),
        gate_reason=gate_reason,
        extras=extras,
    )


def write_evidence(
    out_dir: Path,
    *,
    mode: str,
    payload: Dict[str, Any],
    krpt: Dict[str, Any],
    gate: GateDecision,
    correlation_id: str,
    logic_app_endpoint: Optional[str],
    response: Optional[Dict[str, Any]],
    generated_at: Optional[datetime] = None,
    event_outcome: Optional[PublishOutcome] = None,
) -> Path:
    stamp = (generated_at or datetime.now(timezone.utc)).isoformat()
    manifest = {
        "recordId": RECORD_ID,
        "mode": mode,
        "correlationId": correlation_id,
        "generatedAt": stamp,
        "gbccGate": {
            "flagEnv": FEATURE_FLAG_ENV,
            "flagSet": gate.flag_set,
            "tokenEnv": GBCC_TOKEN_ENV,
            "tokenPresent": gate.token_present,
            "liveAllowed": gate.live_allowed,
            "reason": gate.reason,
        },
        "logicAppEndpoint": logic_app_endpoint,
        "noFundsMovement": True,
        "response": response,
        "eventBus": (
            event_outcome.to_dict()
            if event_outcome is not None
            else {"enabled": False, "reason": "not-published", "deliveries": []}
        ),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (out_dir / "payload.json").write_text(json.dumps(payload, indent=2))
    (out_dir / "krpt_trigger.json").write_text(json.dumps(krpt, indent=2))
    return out_dir


# ---------------------------------------------------------------------------
# Live dispatch
# ---------------------------------------------------------------------------


def resolve_logic_app_endpoint() -> Optional[str]:
    env = os.environ.get(LOGIC_APP_ENDPOINT_ENV)
    if env:
        return env
    if PRODUCTION_CONFIG_PATH.exists():
        cfg = _load_json(PRODUCTION_CONFIG_PATH)
        la = cfg.get("logicApp") or {}
        return la.get("manualInvokeEndpoint") or la.get("endpoint")
    return None


def dispatch_live(
    payload: Dict[str, Any],
    krpt: Dict[str, Any],
    correlation_id: str,
    token: str,
) -> Tuple[int, Dict[str, Any], str]:
    if requests is None:
        raise RuntimeError("requests library not available; cannot dispatch live")
    endpoint = resolve_logic_app_endpoint()
    if not endpoint:
        raise RuntimeError(
            "No Logic App endpoint resolved "
            f"(set {LOGIC_APP_ENDPOINT_ENV} or populate {PRODUCTION_CONFIG_PATH})"
        )
    envelope = {"krpt": krpt, "payload": payload}
    body = json.dumps(envelope, separators=(",", ":"))
    headers = build_headers(body, correlation_id, token)
    logger.info("Dispatching live NCD issuance instruction to %s", endpoint)
    resp = requests.post(endpoint, data=body, headers=headers, timeout=60)
    try:
        resp_json = resp.json()
    except ValueError:
        resp_json = {"raw": resp.text}
    return resp.status_code, resp_json, endpoint


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Investec EUR 100B NCD issuance in favour of Kore Collective "
            "(GBCC-gated, dry-run by default)."
        )
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_true",
        help="Force dry-run (default).",
    )
    group.add_argument(
        "--live",
        dest="live",
        action="store_true",
        help=(
            "Attempt live dispatch. Still fails closed unless the GBCC "
            "feature flag and authorization token are both set."
        ),
    )
    args = parser.parse_args(argv)

    now = datetime.now(timezone.utc)
    correlation_id = (
        f"{RECORD_ID}-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"
    )
    out_dir = evidence_root(now)

    payload = build_payload(now)
    krpt = _load_json(KRPT_PATH)

    try:
        validate_against_policy(payload)
    except ValueError as exc:
        logger.error("Policy validation failed: %s", exc)
        outcome = emit_event(
            mode="POLICY_FAIL",
            payload=payload,
            correlation_id=correlation_id,
            evidence_path=out_dir,
            gate_reason="policy validation failed",
            extras={"error": str(exc)},
        )
        write_evidence(
            out_dir,
            mode="POLICY_FAIL",
            payload=payload,
            krpt=krpt,
            gate=evaluate_gbcc_gate(),
            correlation_id=correlation_id,
            logic_app_endpoint=None,
            response={"error": str(exc)},
            generated_at=now,
            event_outcome=outcome,
        )
        return 3

    gate = evaluate_gbcc_gate()
    # argparse's mutually exclusive group already ensures --live and --dry-run
    # cannot both be true, so `args.live` is sufficient.
    requested_live = args.live

    if not requested_live:
        logger.info("DRY-RUN mode. %s", gate.reason)
        logger.info("Correlation id: %s", correlation_id)
        outcome = emit_event(
            mode="DRY_RUN",
            payload=payload,
            correlation_id=correlation_id,
            evidence_path=out_dir,
            gate_reason=gate.reason,
        )
        write_evidence(
            out_dir,
            mode="DRY_RUN",
            payload=payload,
            krpt=krpt,
            gate=gate,
            correlation_id=correlation_id,
            logic_app_endpoint=resolve_logic_app_endpoint(),
            response=None,
            generated_at=now,
            event_outcome=outcome,
        )
        logger.info("Evidence written to %s", out_dir)
        return 0

    if not gate.live_allowed:
        logger.error("Live dispatch refused: %s", gate.reason)
        outcome = emit_event(
            mode="GATE_CLOSED",
            payload=payload,
            correlation_id=correlation_id,
            evidence_path=out_dir,
            gate_reason=gate.reason,
        )
        write_evidence(
            out_dir,
            mode="GATE_CLOSED",
            payload=payload,
            krpt=krpt,
            gate=gate,
            correlation_id=correlation_id,
            logic_app_endpoint=resolve_logic_app_endpoint(),
            response=None,
            generated_at=now,
            event_outcome=outcome,
        )
        return 2

    # Defense-in-depth LICK pre-flight: once the GBCC gate is open and we are
    # about to dispatch live, refuse to send an unsigned envelope. Follow the
    # same evidence-writing pattern as the other failure paths so the audit
    # trail records the abort rather than a bare traceback.
    lick_secret = (
        os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_SECRET") or ""
    )
    if not lick_secret:
        reason = (
            "Live dispatch requires LICK HMAC signing. Set "
            "KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET before re-running with --live."
        )
        logger.error(reason)
        outcome = emit_event(
            mode="LICK_SECRET_MISSING",
            payload=payload,
            correlation_id=correlation_id,
            evidence_path=out_dir,
            gate_reason=reason,
        )
        write_evidence(
            out_dir,
            mode="LICK_SECRET_MISSING",
            payload=payload,
            krpt=krpt,
            gate=gate,
            correlation_id=correlation_id,
            logic_app_endpoint=resolve_logic_app_endpoint(),
            response={"error": reason},
            generated_at=now,
            event_outcome=outcome,
        )
        return 5

    token = os.environ[GBCC_TOKEN_ENV]
    try:
        status, resp_json, endpoint = dispatch_live(
            payload, krpt, correlation_id, token
        )
    except Exception as exc:
        logger.error("Live dispatch failed with exception: %s", exc)
        outcome = emit_event(
            mode="LIVE_FAILED",
            payload=payload,
            correlation_id=correlation_id,
            evidence_path=out_dir,
            gate_reason=gate.reason,
            extras={"error": str(exc)},
        )
        write_evidence(
            out_dir,
            mode="LIVE_FAILED",
            payload=payload,
            krpt=krpt,
            gate=gate,
            correlation_id=correlation_id,
            logic_app_endpoint=resolve_logic_app_endpoint(),
            response={"error": str(exc)},
            generated_at=now,
            event_outcome=outcome,
        )
        return 4
    logger.info("Logic App response: HTTP %s", status)
    mode = "LIVE" if 200 <= status < 300 else "LIVE_FAILED"
    outcome = emit_event(
        mode=mode,
        payload=payload,
        correlation_id=correlation_id,
        evidence_path=out_dir,
        gate_reason=gate.reason,
        extras={"httpStatus": status},
    )
    write_evidence(
        out_dir,
        mode=mode,
        payload=payload,
        krpt=krpt,
        gate=gate,
        correlation_id=correlation_id,
        logic_app_endpoint=endpoint,
        response={"status": status, "body": resp_json},
        generated_at=now,
        event_outcome=outcome,
    )
    if 200 <= status < 300:
        return 0
    return 4


if __name__ == "__main__":
    raise SystemExit(main())
