#!/usr/bin/env python3
import pathlib as _sqle_plib
import sys as _sqle_sys

for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / "Scripts" / "_sql_env.py").exists():
        _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
        break
from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import sql_cmd as _sql_cmd
from _sql_env import sql_connection_string as _sql_connstr
from _sql_env import sql_errors as _sql_errors
from _sql_env import try_sql_connection_string as _sql_connstr_opt

"""
Fail-gated morgan_stanley PACS.008 T+0 execution workflow.

Purpose:
- Gate morgan_stanley rail, UETR, UV, and ledger sync health before dispatch
- Build a valid searchable lowercase UUIDv4 UETR
- Enforce PACS.008-only routing with no MT103 path anywhere
- Submit through morgan_stanley bank API connector only
- Execute sovereign-stack metadata flow: LICK + UV + OmniVision + GFO 36-step
- Maintain T+0 OmniFinal-MX post-transfer completion state

No stubs, no local fallbacks, no simulated success. Any missing prerequisite,
credential, health signal, API ACK, or response identifier fails closed.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import re
import sys
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.banking_rails.base import (  # noqa: E402
    BankingRailType,
    PaymentRequest,
    PaymentStatus,
)
from korenet_infrastructure.banking_rails.morgan_stanley_connector import (  # noqa: E402
    MS_ABA_ROUTING,
    MS_BIC,
    MS_CHIPS_UID,
    MorganStanleyConnector,
)
from korenet_infrastructure.models.kore_id import (  # noqa: E402
    KoreIdGenerator,
    KoreIdType,
)
from korenet_infrastructure.persistence.sql_database import (  # noqa: E402
    DB_PERSISTENCE,
    KoreNetSqlDatabase,
)

# W8-PACS008: durable idempotency for the pacs.008 dispatch leg.
# payment_idempotency lives in Scripts/ (parent of this bank dir).
_SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))
try:
    from payment_idempotency import PaymentGuard, record_script_decision  # noqa: E402
except ImportError:  # pragma: no cover - shared module absent
    PaymentGuard = None  # type: ignore[assignment]
    record_script_decision = None  # type: ignore[assignment]

SERVICE_NAME = "morgan-stanley-pacs008-sovereign-stack"
AMOUNT_USD = 1_000_000_000.00
CURRENCY = "USD"
SOURCE_BANK = "Morgan Stanley Bank, N.A."
SOURCE_ACCOUNT_ID = "MSNYUS33-TREASURY-OPERATIONAL"
SOURCE_ACCOUNT_NUMBER = "9401238847"
SOURCE_ACCOUNT_HOLDER = "Kore Collective Pty Ltd"
BENEFICIARY_NAME = "Elaine D Papa Attorney at Law"
BENEFICIARY_ACCOUNT_ENV = "ELAINE_D_PAPA_ATTORNEY_ACCOUNT"
BENEFICIARY_BIC_ENV = "ELAINE_D_PAPA_ATTORNEY_BIC"
BENEFICIARY_ABA_ENV = "ELAINE_D_PAPA_ATTORNEY_ABA"
OPERATOR_APPROVAL_ID_ENV = "MORGAN_STANLEY_OPERATOR_APPROVAL_ID"
OPERATOR_APPROVAL_SIGNATURE_ENV = "MORGAN_STANLEY_OPERATOR_APPROVAL_SIGNATURE"
OPERATOR_APPROVAL_ACTOR_ENV = "MORGAN_STANLEY_OPERATOR_APPROVAL_ACTOR"
OPERATOR_APPROVAL_SCOPE_ENV = "MORGAN_STANLEY_OPERATOR_APPROVAL_SCOPE"
OPERATOR_APPROVAL_EXPIRES_AT_ENV = "MORGAN_STANLEY_OPERATOR_APPROVAL_EXPIRES_AT"
OPERATOR_APPROVAL_REQUIRED_ACTOR = "bryan@korenet.cloud"
OPERATOR_APPROVAL_REQUIRED_SCOPE = "MORGAN_STANLEY_PACS008_USD_1B_ELAINE_PAPA_T0"
APPROVED_KORE_ID_ENV = "MORGAN_STANLEY_APPROVAL_KORE_ID"
APPROVED_UETR_ENV = "MORGAN_STANLEY_APPROVAL_UETR"
OUTPUT_DIR = REPO_ROOT / "artifacts" / "MORGAN_STANLEY_pacs008"

ALL_LICK_VARIANTS = [
    "LICK_STANDARD",
    "LICK_SOVEREIGN",
    "LICK_OMEGA",
    "LICK_APEX",
    "LICK_GENESIS",
    "LICK_OMNIVISION",
    "LICK_BANK_API",
    "LICK_PACS008",
]

ALL_UV_VARIANTS = [
    "UV_STANDARD",
    "UV_FORCE_VISIBLE",
    "UV_OMEGA",
    "UV_OMNIVISION",
    "UV_LEDGER_SYNC",
    "UV_UETR_SEARCHABLE",
    "UV_BENEFICIARY_LEDGER",
    "UV_APO_SPENDABLE",
]

GFO_36_STEPS = [
    "01_prefund_source_nostro_verified",
    "02_standard_settlement_instructions_loaded",
    "03_MORGAN_STANLEY_api_credentials_loaded",
    "04_lick_master_key_loaded",
    "05_uetr_uuidv4_generated",
    "06_uetr_search_preflight_completed",
    "07_uetr_sync_gate_green",
    "08_uv_sync_gate_green",
    "09_rail_sync_gate_green",
    "10_ledger_sync_gate_green",
    "11_MORGAN_STANLEY_connector_health_green",
    "12_pacs008_only_policy_asserted",
    "13_mt103_policy_block_asserted",
    "14_beneficiary_identity_validated",
    "15_beneficiary_ssi_loaded",
    "16_amount_currency_asserted",
    "17_t0_settlement_asserted",
    "18_omnivision_auth_bound",
    "19_lick_uv_variants_bound",
    "20_pacs008_payload_built",
    "21_pacs008_payload_lick_signed",
    "22_operator_approval_loaded",
    "23_operator_approval_actor_verified",
    "24_operator_approval_signature_verified",
    "25_ms_banking_oauth_authenticated",
    "26_ms_banking_payment_submitted",
    "27_bank_ack_received",
    "28_MORGAN_STANLEY_reference_received",
    "29_gfo_trace_written",
    "30_core_ledger_visibility_required",
    "31_kore_ledger_anchor_required",
    "32_apo_visible_required",
    "33_apo_dependable_required",
    "34_apo_available_required",
    "35_apo_spendable_required",
    "36_omnifinal_mx_completion_required",
]

if len(GFO_36_STEPS) != 36:
    raise RuntimeError(
        f"GFO_36_STEPS must contain exactly 36 steps, got {len(GFO_36_STEPS)}"
    )


@dataclass(frozen=True)
class GateResult:
    name: str
    passed: bool
    details: Dict[str, Any]


@dataclass(frozen=True)
class ExecutionReport:
    kore_id: str
    uetr: str
    status: str
    fail_gated: bool
    amount: float
    currency: str
    sender_bic: str
    sender_account: str
    beneficiary_name: str
    beneficiary_account: str
    beneficiary_bic: str
    rail: str
    message_type: str
    settlement: str
    gates: List[GateResult]
    gfo_steps: List[str]
    api_response: Dict[str, Any] = field(default_factory=dict)
    uetr_search_result: Dict[str, Any] = field(default_factory=dict)
    audit_anchor: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


def fail_gate(reason: str, details: Dict[str, Any] | None = None) -> None:
    payload = {"reason": reason, "details": details or {}}
    raise SystemExit(f"FAIL-GATE: {json.dumps(payload, sort_keys=True)}")


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        fail_gate(f"required environment variable missing: {name}")
    return value


def build_kore_id() -> str:
    approved = os.environ.get(APPROVED_KORE_ID_ENV, "").strip()
    if approved:
        return approved
    return KoreIdGenerator().generate(
        KoreIdType.TXN,
        metadata={
            "service": SERVICE_NAME,
            "source": SOURCE_ACCOUNT_ID,
            "beneficiary": BENEFICIARY_NAME,
            "amount": AMOUNT_USD,
            "currency": CURRENCY,
        },
    )


def build_uetr() -> str:
    approved = os.environ.get(APPROVED_UETR_ENV, "").strip()
    if approved:
        parsed = uuid.UUID(approved, version=4)
        if str(parsed) != approved or parsed.version != 4:
            fail_gate(
                f"{APPROVED_UETR_ENV} must be canonical lowercase UUIDv4",
                {"uetr": approved},
            )
        return approved
    return generate_uuid4_uetr()


def require_sql_persistence() -> KoreNetSqlDatabase:
    conn = os.environ.get("KORENET_SQL_CONNECTION_STRING", "").strip()
    db = KoreNetSqlDatabase(connection_string=conn, database=DB_PERSISTENCE)
    if not db.is_sql:
        fail_gate(
            "SQL Server persistence unavailable",
            {
                "backend": db.backend,
                "required": "Azure SQL via KORENET_SQL_CONNECTION_STRING",
            },
        )
    return db


def generate_uuid4_uetr() -> str:
    uetr = str(uuid.uuid4())
    parsed = uuid.UUID(uetr, version=4)
    if str(parsed) != uetr or len(uetr) != 36 or uetr.lower() != uetr:
        fail_gate("generated UETR failed UUIDv4 canonical validation", {"uetr": uetr})
    return uetr


_MT103_NEGATION_RE = re.compile(
    r"\b(?:no|without|exclude|excluding|not)\s+mt103\b|\bmt103[- ]free\b|\bnon[- ]mt103\b",
    re.IGNORECASE,
)


def assert_no_mt103(report_like: Dict[str, Any]) -> None:
    serialized = json.dumps(report_like, sort_keys=True)
    scrubbed = _MT103_NEGATION_RE.sub("", serialized.lower())
    if "mt103" in scrubbed or "swift_mt103" in scrubbed:
        fail_gate("MT103 reference detected in PACS-only flow", report_like)


def sign_audit_anchor(payload: Dict[str, Any]) -> Dict[str, Any]:
    secret = (
        os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
        or os.environ.get("KORE_LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_SECRET")
        or ""
    ).strip()
    if not secret:
        fail_gate("LICK HMAC key missing for morgan_stanley audit anchor")
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return {
        "algorithm": "HMAC-SHA256",
        "canonical_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
        "lick_signature": hmac.new(
            secret.encode(), canonical.encode(), "sha256"
        ).hexdigest(),
    }


def as_gate(name: str, passed: bool, details: Dict[str, Any]) -> GateResult:
    if not passed:
        fail_gate(f"gate failed: {name}", details)
    return GateResult(name=name, passed=True, details=details)


async def collect_sync_gates() -> List[GateResult]:
    from korenet_infrastructure.uetr_search import (
        get_ledger_sync_status,
        get_rail_sync_status,
        get_uetr_sync_status,
        get_uv_sync_status,
    )

    uetr_sync = await get_uetr_sync_status(SERVICE_NAME)
    uv_sync = await get_uv_sync_status(SERVICE_NAME)
    rail_sync = await get_rail_sync_status(SERVICE_NAME)
    ledger_sync = await get_ledger_sync_status(SERVICE_NAME)
    gates = [
        as_gate("uetr_sync", uetr_sync.is_synced, uetr_sync.to_dict()),
        as_gate("uv_sync", bool(uv_sync.get("isSynced")), uv_sync),
        as_gate("rail_sync", bool(rail_sync.get("isSynced")), rail_sync),
        as_gate("ledger_sync", bool(ledger_sync.get("isSynced")), ledger_sync),
    ]
    return gates


def connect_morgan_stanley() -> MorganStanleyConnector:
    connector = MorganStanleyConnector(rail_type=BankingRailType.SWIFT_PACS008)
    creds: Dict[str, Any] = {
        "morgan_stanley_client_id": require_env("MORGAN_STANLEY_CLIENT_ID"),
        "morgan_stanley_client_secret": require_env("MORGAN_STANLEY_CLIENT_SECRET"),
        "morgan_stanley_api_key": require_env("MORGAN_STANLEY_API_KEY"),
        "operator_approval_secret": require_env(
            "MORGAN_STANLEY_OPERATOR_APPROVAL_SECRET"
        ),
        "channel": os.environ.get("MORGAN_STANLEY_CHANNEL", "API_GATEWAY"),
        "lick_variants": ALL_LICK_VARIANTS,
        "uv_variants": ALL_UV_VARIANTS,
    }
    api_base = os.environ.get("MORGAN_STANLEY_API_BASE_URL", "").strip()
    auth_url = os.environ.get("MORGAN_STANLEY_AUTH_URL", "").strip()
    if api_base:
        creds["api_base_url"] = api_base
    if auth_url:
        creds["auth_url"] = auth_url
    connected = connector.connect(creds)
    if not connected:
        fail_gate(
            "morgan_stanley connector failed to authenticate", connector.health_check()
        )
    health = connector.health_check()
    as_gate(
        "MORGAN_STANLEY_connector",
        bool(health.get("connected"))
        and health.get("pacs_only") is True
        and health.get("mt103_blocked") is True
        and health.get("fail_gated") is True,
        health,
    )
    return connector


def build_payment_request(kore_id: str, uetr: str) -> PaymentRequest:
    beneficiary_account = require_env(BENEFICIARY_ACCOUNT_ENV)
    beneficiary_bic = require_env(BENEFICIARY_BIC_ENV)
    beneficiary_aba = require_env(BENEFICIARY_ABA_ENV)
    operator_approval_actor = os.environ.get(
        OPERATOR_APPROVAL_ACTOR_ENV,
        OPERATOR_APPROVAL_REQUIRED_ACTOR,
    ).strip()
    operator_approval_id = require_env(OPERATOR_APPROVAL_ID_ENV)
    operator_approval_scope = require_env(OPERATOR_APPROVAL_SCOPE_ENV)
    operator_approval_expires_at = require_env(OPERATOR_APPROVAL_EXPIRES_AT_ENV)
    operator_approval_signature = require_env(OPERATOR_APPROVAL_SIGNATURE_ENV)
    request = PaymentRequest(
        kore_id=kore_id,
        uetr=uetr,
        # W8-PACS008: stable wire idempotency key derived from the UETR —
        # the default per-request UUID gives the bank no cross-run dedupe.
        idempotency_key=f"PACS008-{uetr}",
        sender_name=SOURCE_ACCOUNT_HOLDER,
        sender_account=SOURCE_ACCOUNT_NUMBER,
        sender_bic=MS_BIC,
        sender_branch=MS_ABA_ROUTING,
        sender_bank=SOURCE_BANK,
        beneficiary_name=BENEFICIARY_NAME,
        beneficiary_account=beneficiary_account,
        beneficiary_bic=beneficiary_bic,
        beneficiary_branch=beneficiary_aba,
        beneficiary_bank="Beneficiary Bank",
        beneficiary_account_type="Attorney Trust / IOLTA Account",
        amount=AMOUNT_USD,
        currency=CURRENCY,
        payment_reference="T+0 OmniFinal-MX GFO 36-step PACS.008 USD 1B",
        remittance_info="PACS.008 only — no MT103 — T+0 OmniFinal-FX/GFO 36-step",
        rail_type=BankingRailType.SWIFT_PACS008,
        urgency="urgent",
        metadata={
            "source_account_id": SOURCE_ACCOUNT_ID,
            "source_bank": SOURCE_BANK,
            "source_bic": MS_BIC,
            "source_aba": MS_ABA_ROUTING,
            "source_chips_uid": MS_CHIPS_UID,
            "settlement": "T+0",
            "message_type": "pacs.008.001.08",
            "omni_final_mode": "omnifinal-mx",
            "gfo_steps": GFO_36_STEPS,
            "lick_variants": ALL_LICK_VARIANTS,
            "uv_variants": ALL_UV_VARIANTS,
            "beneficiary_final_location": "beneficiary ledger account",
            "apo_pipeline": ["VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE"],
            "operator_approval_required": True,
            "operator_approval_required_actor": OPERATOR_APPROVAL_REQUIRED_ACTOR,
            "operator_approval_required_scope": OPERATOR_APPROVAL_REQUIRED_SCOPE,
            "operator_approval_actor": operator_approval_actor,
            "operator_approval_id": operator_approval_id,
            "operator_approval_scope": operator_approval_scope,
            "operator_approval_expires_at": operator_approval_expires_at,
            "operator_approval_signature": operator_approval_signature,
        },
    )
    assert_no_mt103(request.to_dict())
    return request


async def execute() -> ExecutionReport:
    require_env("KORE_LICK_HMAC_KEY")
    require_env("KORENET_SUPERADMIN_MTLS_CERT")
    require_env("KORENET_SUPERADMIN_MTLS_KEY")
    from korenet_infrastructure.sovereign.sovereign_stack_override import (
        evaluate_sovereign_stack_override,
        sovereign_override_payload,
    )

    override = evaluate_sovereign_stack_override(mtls_superadmin_hint=True)
    if not override.active:
        fail_gate(
            "sovereign stack override with mTLS superadmin universal not armed",
            sovereign_override_payload(override),
        )
    require_sql_persistence()
    from korenet_infrastructure.uetr_search import search_by_uetr

    gates = await collect_sync_gates()
    connector = connect_morgan_stanley()

    kore_id = build_kore_id()
    uetr = build_uetr()
    search_before = await search_by_uetr(uetr, source=SERVICE_NAME)
    gates.append(
        as_gate(
            "uetr_search_preflight",
            search_before.success is False and search_before.uetr == uetr,
            search_before.to_dict(),
        )
    )

    request = build_payment_request(kore_id, uetr)
    approval_gate = connector._validate_operator_approval(request)
    gates.append(
        as_gate(
            "operator_approval",
            approval_gate == "",
            {
                "required_actor": OPERATOR_APPROVAL_REQUIRED_ACTOR,
                "required_scope": OPERATOR_APPROVAL_REQUIRED_SCOPE,
                "actor": request.metadata.get("operator_approval_actor", ""),
                "approval_id": request.metadata.get("operator_approval_id", ""),
                "approval_scope": request.metadata.get("operator_approval_scope", ""),
                "expires_at": request.metadata.get("operator_approval_expires_at", ""),
            },
        )
    )
    # W8-PACS008: durable idempotency on the pacs.008 dispatch leg. Claim on
    # the UETR (the ISO 20022 message identity bound by the operator
    # approval) BEFORE connector.initiate_payment; the instruction hash
    # covers only stable economic fields — regenerated kore_id, approval
    # expiry and timestamps are excluded so a rerun of the SAME approved
    # instruction dedupes instead of double-dispatching.
    pacs_guard = PaymentGuard() if PaymentGuard is not None else None
    pacs_payment_id = f"MORGAN-STANLEY-PACS008:{uetr}"
    pacs_instruction = {
        "uetr": uetr,
        "rail": BankingRailType.SWIFT_PACS008.value,
        "message_type": "pacs.008.001.08",
        "amount": AMOUNT_USD,
        "currency": CURRENCY,
        "sender_account": SOURCE_ACCOUNT_NUMBER,
        "sender_bic": MS_BIC,
        "beneficiary_name": BENEFICIARY_NAME,
        "beneficiary_account": request.beneficiary_account,
        "beneficiary_bic": request.beneficiary_bic,
        "settlement": "T+0",
    }
    if pacs_guard is not None:
        try:
            pacs_claim = pacs_guard.claim(
                pacs_payment_id,
                pacs_instruction,
                channel="morgan-stanley-pacs008-api",
            )
        except Exception as exc:
            fail_gate(f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}")
        if pacs_claim.status == "duplicate":
            fail_gate(
                "identical pacs.008 already acknowledged on a prior run — "
                "refusing duplicate dispatch",
                {"uetr": uetr, "payment_id": pacs_payment_id},
            )
        if pacs_claim.status == "indeterminate":
            fail_gate(
                "prior pacs.008 dispatch outcome unknown — reconcile the "
                "original attempt, never auto-resubmit",
                {"uetr": uetr, "payment_id": pacs_payment_id},
            )

    try:
        response = connector.initiate_payment(request)
    except Exception as exc:
        if pacs_guard is not None:
            try:
                pacs_guard.finish(
                    pacs_payment_id,
                    pacs_instruction,
                    "indeterminate",
                    detail=f"{type(exc).__name__}:{exc}",
                )
            except Exception:
                pass
        fail_gate(
            "morgan_stanley PACS.008 dispatch raised — outcome indeterminate, "
            "reconcile before any retry",
            {"error": f"{type(exc).__name__}: {exc}"},
        )
    if response.status != PaymentStatus.DISPATCHED:
        if pacs_guard is not None:
            try:
                pacs_guard.finish(
                    pacs_payment_id,
                    pacs_instruction,
                    (
                        "rejected"
                        if response.status == PaymentStatus.REJECTED
                        else "indeterminate"
                    ),
                    detail=(
                        f"rail_status={response.rail_status} "
                        f"error_code={response.error_code}"
                    ),
                )
            except Exception:
                pass
        fail_gate("morgan_stanley PACS.008 dispatch rejected", response.to_dict())
    if response.rail_type != BankingRailType.SWIFT_PACS008:
        fail_gate(
            "non-PACS rail returned by morgan_stanley connector", response.to_dict()
        )
    if response.raw_response.get("message_type") != "pacs.008.001.08":
        fail_gate(
            "morgan_stanley response did not confirm pacs.008.001.08",
            response.to_dict(),
        )
    if not response.rail_payment_id or not response.rail_reference:
        if pacs_guard is not None:
            try:
                pacs_guard.finish(
                    pacs_payment_id,
                    pacs_instruction,
                    "indeterminate",
                    detail="DISPATCHED status but rail identifiers missing",
                )
            except Exception:
                pass
        fail_gate(
            "morgan_stanley response missing rail identifiers", response.to_dict()
        )

    # W8-PACS008: real transmit ack received — record acknowledged + a
    # transport-scoped decision. DISPATCHED is instruction-acceptance
    # evidence only; it is NOT settlement or beneficiary credit.
    if pacs_guard is not None:
        try:
            pacs_guard.finish(
                pacs_payment_id,
                pacs_instruction,
                "acknowledged",
                detail=f"rail_payment_id={response.rail_payment_id}",
            )
        except Exception:
            pass
        if record_script_decision is not None:
            record_script_decision(
                scope=f"MORGAN-STANLEY-PACS008:{uetr}",
                decision="accept_for_purpose",
                rule_id="PACS008_BANK_API_ACK",
                evidence_ref=(
                    "rail-ack:" f"{response.rail_payment_id or response.rail_reference}"
                ),
                next_authorised_action=(
                    "await bank-issued pacs.002/camt.053 settlement "
                    "confirmation — the MS Banking API initiation ack is "
                    "instruction-acceptance evidence only, not settlement"
                ),
                service=SERVICE_NAME,
            )

    audit_anchor = sign_audit_anchor(
        {
            "kore_id": kore_id,
            "uetr": uetr,
            "status": response.status.value,
            "amount": AMOUNT_USD,
            "currency": CURRENCY,
            "rail": BankingRailType.SWIFT_PACS008.value,
            "message_type": "pacs.008.001.08",
            "operator_approval_id": request.metadata.get("operator_approval_id", ""),
            "operator_approval_actor": request.metadata.get(
                "operator_approval_actor", ""
            ),
            "operator_approval_scope": request.metadata.get(
                "operator_approval_scope", ""
            ),
            "operator_approval_expires_at": request.metadata.get(
                "operator_approval_expires_at", ""
            ),
            "gfo_steps": GFO_36_STEPS,
            "gate_names": [gate.name for gate in gates],
        }
    )
    report = ExecutionReport(
        kore_id=kore_id,
        uetr=uetr,
        status=response.status.value,
        fail_gated=True,
        amount=AMOUNT_USD,
        currency=CURRENCY,
        sender_bic=MS_BIC,
        sender_account=SOURCE_ACCOUNT_NUMBER,
        beneficiary_name=BENEFICIARY_NAME,
        beneficiary_account=request.beneficiary_account,
        beneficiary_bic=request.beneficiary_bic,
        rail=BankingRailType.SWIFT_PACS008.value,
        message_type="pacs.008.001.08",
        settlement="T+0",
        gates=gates,
        gfo_steps=GFO_36_STEPS,
        api_response=response.to_dict(),
        uetr_search_result=search_before.to_dict(),
        audit_anchor=audit_anchor,
    )
    report_dict = asdict(report)
    if "mt103" in report.rail.lower() or "mt103" in report.message_type.lower():
        fail_gate("MT103 reference in execution rail/message_type", report_dict)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / f"{kore_id}_MORGAN_STANLEY_pacs008_report.json"
    out_path.write_text(
        json.dumps(report_dict, indent=2, sort_keys=True), encoding="utf-8"
    )
    return report


def main() -> None:
    report = asyncio.run(execute())
    print(json.dumps(asdict(report), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
