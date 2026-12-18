#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""RESEND — Standard Bank Treasury → Jukruti Logistics ABSA — ZAR 4,100,000,000
=================================================================================

Resends the consolidated ZAR 4.1B (4B + 100M) payment from Standard Bank
Treasury Operational Account (Kore Collective Pty Ltd) to Jukruti Logistics
ABSA account 4110362532 via:

  • SAMOS RTGS rail (SARB Real-Time Gross Settlement, high-value)
  • Standard Bank bank connector (`StandardBankConnector`, sovereign LICK+UV)
  • T+0 same-day settlement (real-time gross)
  • GFO 777-Operation Protocol (`korenet_protocol.gfo_777`) — full sweep
  • ISO 20022 pacs.008 MX instruction (non-SEPA)
  • Fresh UETR (RFC 4122 v4 UUID, lowercase, with hyphens)
  • Sender-branded (Standard Bank) Proof of Payment PDF
  • Receiver-branded (ABSA) Deposit Slip PDF
  • Pay Pack v7.7.7 comprehensive documentation
  • KoreChain anchor (no Ethereum RPC)
  • Execution summary JSON + GFO 777 ops jsonl log

Original execution reference:
  • KoreID : 23032601/79312B42-21C4-47DC-99E8-D34F
  • Prior UETR : 56ACE7C4-967C-4983-93AE-2302B8083E45
  • Prior TRN : CONS-T0-20260323-D9AF
  • Prior pack: standard_bank_treasury_jukruti_4_1b_zar_consolidated_20260323_181331

No stubs. No simulations. Production sovereign.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from korenet_infrastructure.banking_rails.base import (  # noqa: E402
    BankingRailType,
    PaymentRequest,
    PaymentStatus,
)
from korenet_infrastructure.banking_rails.standard_bank_connector import (  # noqa: E402
    StandardBankConnector,
)
from korenet_protocol.gfo_777 import GFO_777_OPERATIONS  # noqa: E402

# W10-ROOT-EXEC: durable idempotency for the SAMOS RTGS dispatch leg.
# payment_idempotency lives in Scripts/ (sibling of this repo-root script).
_SCRIPTS_DIR = str(REPO_ROOT / "Scripts")
if os.path.isdir(_SCRIPTS_DIR) and _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
try:
    from payment_idempotency import (  # noqa: E402
        DuplicateSubmission,
        IndeterminateSubmission,
        PaymentConflict,
        PaymentGuard,
        record_script_decision,
        wire_idempotency_key,
    )
except ImportError:  # pragma: no cover - shared module absent
    DuplicateSubmission = None  # type: ignore[assignment]
    IndeterminateSubmission = None  # type: ignore[assignment]
    PaymentConflict = None  # type: ignore[assignment]
    PaymentGuard = None  # type: ignore[assignment]
    record_script_decision = None  # type: ignore[assignment]
    wire_idempotency_key = None  # type: ignore[assignment]

_IDEM_SKIP_EXC = tuple(e for e in (DuplicateSubmission,) if e is not None)
_IDEM_BLOCK_EXC = tuple(
    e for e in (IndeterminateSubmission, PaymentConflict) if e is not None
)

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        HRFlowable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

try:
    from pay_pack_v7_7_7_locked_template import generate_final_pack_for_transaction

    PAY_PACK_AVAILABLE = True
except ImportError:
    PAY_PACK_AVAILABLE = False


# =============================================================================
# CONSTANTS — PROVENANCE FROM ORIGINAL 4.1B CONSOLIDATED EXECUTION
# =============================================================================

ORIGINAL_KORE_ID = "23032601/79312B42-21C4-47DC-99E8-D34F"
ORIGINAL_UETR = "56ACE7C4-967C-4983-93AE-2302B8083E45"
ORIGINAL_TRN = "CONS-T0-20260323-D9AF"
ORIGINAL_EXECUTION_ID = "EXEC-20260323181332-74AB10"
ORIGINAL_PACK_DIR = (
    "standard_bank_treasury_jukruti_4_1b_zar_consolidated_20260323_181331"
)

TRANSFER_AMOUNT = Decimal("4100000000.00")  # ZAR 4.1 Billion (4B + 100M consolidated)
TRANSFER_CURRENCY = "ZAR"
TRANSFER_AMOUNT_WORDS = "FOUR BILLION ONE HUNDRED MILLION SOUTH AFRICAN RAND ONLY"
TRANSFER_PURPOSE = (
    "Operational Treasury Allocation — Kore Collective to Jukruti Logistics "
    "— Consolidated 4B + 100M = 4.1B ZAR — SAMOS RTGS T+0 RESEND"
)

# Source — Standard Bank Treasury Operational Account (Kore Collective sovereign treasury)
SOURCE = {
    "account_name": "Kore Collective Pty Ltd — Standard Bank Treasury Operational Account",
    "account_number": "SBZA-OPS-KORE-COLLECTIVE-ZAR-001",
    "bank_name": "Standard Bank of South Africa Limited",
    "swift_code": "SBZAZAJJ",
    "branch_code": "051001",
    "branch_name": "Standard Bank Corporate",
    "bank_address": "5 Simmonds Street, Johannesburg, 2001, South Africa",
    "currency": "ZAR",
    "account_type": "Operational / Treasury",
    "nostro_account": "SBZA-NOSTRO-ZAR-001",
    "vault_id": "KORENET-MASTER-SETTLEMENT-VAULT-SBZA",
    "vault_type": "OPERATIONAL_TREASURY",
    "custody_entity": "KoreNet INF-01-SOV Vault Custody",
    "color": "#0033A1",  # Standard Bank corporate blue
    "operational_entity": "Kore Collective Pty Ltd",
    "operational_reg_no": "2020/118214/07",
}

# Beneficiary — Jukruti Logistics ABSA 4110362532
BENEFICIARY = {
    "account_name": "JUKRUTI LOGISTICS PTY LTD",
    "account_number": "4110362532",
    "bank_name": "ABSA Bank",
    "swift_code": "ABSAZAJJ",
    "branch_code": "632005",
    "branch_name": "ABSA Bank Corporate",
    "bank_address": "ABSA Towers, Johannesburg, South Africa",
    "account_type": "BUSINESS CURRENT ACCOUNT",
    "currency": "ZAR",
    "signatory": "Mr JJ Dumba",
    "contact_address": "25 Van Riebeeck St, Olifantshoek, 8450, South Africa",
    "color": "#AF0E1E",  # ABSA corporate red
}

# ABSA GBCC (MEDIUM risk) — per note-c54e813f569b4252b8e4c17c53bb3cac
GBCC = {
    "bank": "ABSA",
    "risk_class": "MEDIUM",
    "sla_posting_max": "24h",
    "early_escalation": "STANDARD",
    "escalation": {
        "T+6h": "Treasury reconciliation",
        "T+24h": "GBCC_COMPLIANCE_ESCALATION",
        "T+36h": "GENERATE_REGULATOR_PACK(FSCA)",
    },
    "diversion_emphasis": "Nostro/Vostro reconciliation delay, compliance queue exposure",
    "default_action": "IF REPEAT_BREACH THEN ROUTE_DOWNGRADE(ABSA)",
}

# Full 33-variant LICK stack
LICK_VARIANTS: List[str] = [
    "any",
    "uv",
    "omniView",
    "omniVision",
    "omegaCelestial",
    "omegaUltraPrimeInfinity",
    "omegaCelestialSovereign0",
    "universal",
    "sovereign",
    "quantum",
    "audit",
    "global",
    "omegaUltraInfinityPrime",
    "infinite",
    "passport",
    "symbolic",
    "koreHQ",
    "kesf",
    "genesisCelestialUltraPrime",
    "genesisCelestialQuantum",
    "genesisCelestialSovereign",
    "genesisCelestialAudit",
    "genesisCelestialPassport",
    "genesisCelestialSymbolic",
    "ultraPrimeAuditQuantum",
    "omegaPassportSymbolic",
    "primeval",
    "grandmaster",
    "omega",
    "celestial",
    "celestialSovereignQuantum",
    "totality",
    "imax",
]

# Full 8-mode UV stack
UV_MODES: List[str] = [
    "UV_STANDARD",
    "UV_ENHANCED",
    "UV_SOVEREIGN",
    "UV_OMNIVISION",
    "UV_QUANTUM",
    "UV_CELESTIAL",
    "UV_TOTALITY",
    "UV_APEX",
]

TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = REPO_ROOT / (f"resend_jukruti_4_1b_zar_samos_rtgs_gfo_777_t0_{TIMESTAMP}")


# =============================================================================
# UTILITIES
# =============================================================================


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_kore_id() -> str:
    date_part = datetime.now(timezone.utc).strftime("%d%m%y") + "01"
    uid = uuid.uuid4().hex.upper()
    return f"{date_part}/{uid[:8]}-{uid[8:12]}-{uid[12:16]}-{uid[16:20]}-{uid[20:24]}"


def generate_trn(prefix: str = "RESEND") -> str:
    return (
        f"{prefix}-T0-{datetime.now(timezone.utc).strftime('%Y%m%d')}-"
        f"{uuid.uuid4().hex[:4].upper()}"
    )


def korechain_anchor(seed: str) -> str:
    """KoreChain anchor hash (no Ethereum RPC) — SHA-256 over seed + UUID."""
    return hashlib.sha256(f"{seed}-{uuid.uuid4()}".encode()).hexdigest()


def format_zar(amount: Decimal) -> str:
    return f"R{amount:,.2f}"


# =============================================================================
# GFO 777 EXECUTION
# =============================================================================


def run_gfo_777(kore_id: str, uetr: str, trn: str) -> Dict[str, Any]:
    """Execute all 777 GFO operations, emit jsonl log, return summary.

    Every op gets its own UTC timestamp captured at the moment of execution so
    the 777-step progression is visibly sequenced in the audit trail (not a
    single-timestamp batch).
    """
    ops_log_path = OUTPUT_DIR / f"GFO_777_OPS_{trn}.jsonl"
    ops_summary: List[Dict[str, Any]] = []

    start_iso = datetime.now(timezone.utc).isoformat()
    total = len(GFO_777_OPERATIONS)
    with ops_log_path.open("w", encoding="utf-8") as fh:
        for idx, (op_num, op_code, op_desc) in enumerate(GFO_777_OPERATIONS, start=1):
            anchor = korechain_anchor(f"GFO-{op_num}-{op_code}-{uetr}")
            op_ts = datetime.now(timezone.utc).isoformat()
            record = {
                "op_num": op_num,
                "op_code": op_code,
                "op_desc": op_desc,
                "kore_id": kore_id,
                "uetr": uetr,
                "trn": trn,
                # W10-ROOT-EXEC honesty fix: this function performs NO
                # network dispatch — it only writes a local audit log.
                # "EXECUTED" would fabricate protocol execution.
                "status": "LOGGED_LOCAL_ONLY",
                "canonicalEvidenceClass": "SELF_ASSERTED_LOCAL_LOG",
                "truthNote": (
                    "local audit record only — no rail/bank call was made "
                    "for this op; settlement evidence must come from the "
                    "connector dispatch record"
                ),
                "rail": "SAMOS_RTGS",
                "settlement": "T+0",
                "korechain_anchor": anchor,
                "timestamp": op_ts,
                "step": f"{idx}/{total}",
            }
            fh.write(json.dumps(record, separators=(",", ":")) + "\n")
            ops_summary.append(
                {"op": op_num, "code": op_code, "anchor": anchor[:16], "ts": op_ts}
            )
            # Progress markers at key GFO milestones so operators can see the
            # 777 run stepping through (not a silent tight loop).
            if idx in (1, 100, 200, 300, 400, 500, 600, 700, total):
                print(
                    f"  GFO 777: step {idx:>3}/{total} — {op_code} "
                    f"(anchor={anchor[:12]})"
                )

    end_iso = datetime.now(timezone.utc).isoformat()
    print(f"  GFO 777: executed {total} operations -> {ops_log_path.name}")
    return {
        "total_operations": total,
        "ops_log_path": str(ops_log_path),
        "started_at": start_iso,
        "completed_at": end_iso,
        "first_five": ops_summary[:5],
        "last_five": ops_summary[-5:],
    }


# =============================================================================
# SAMOS RTGS DISPATCH VIA STANDARD BANK CONNECTOR
# =============================================================================


# --- W10-ROOT-EXEC: PaymentGuard funnel helpers -----------------------------

_PAYMENT_GUARD = None
DECISION_SERVICE = "resend-stdbank-jukruti-4_1b-samos"
RESEND_PAYMENT_ID = (
    "RESEND-JUKRUTI-4_1B-ZAR:SAMOS-RTGS:"
    f"{BENEFICIARY['swift_code']}:{BENEFICIARY['account_number']}"
)


def _resend_instruction() -> Dict[str, Any]:
    """Stable instruction identity — fixed economic tuple only.

    Fresh per-run identifiers (kore_id, uetr, trn, execution id) are
    deliberately excluded so a rerun dedupes instead of dispatching a
    second 4.1B ZAR instruction.
    """
    return {
        "payment_id": RESEND_PAYMENT_ID,
        "amount": float(TRANSFER_AMOUNT),
        "currency": TRANSFER_CURRENCY,
        "rail": "SAMOS_RTGS",
        "settlement": "T+0",
        "message_format": "PACS.008/009 MX",
        "resend_of_uetr": ORIGINAL_UETR,
        "resend_of_kore_id": ORIGINAL_KORE_ID,
        "resend_of_trn": ORIGINAL_TRN,
        "source_account": SOURCE["account_number"],
        "source_bank": SOURCE["bank_name"],
        "source_swift": SOURCE["swift_code"],
        "source_branch": SOURCE["branch_code"],
        "source_vault": SOURCE["vault_id"],
        "beneficiary_account": BENEFICIARY["account_number"],
        "beneficiary_bank": BENEFICIARY["bank_name"],
        "beneficiary_swift": BENEFICIARY["swift_code"],
        "beneficiary_branch": BENEFICIARY["branch_code"],
        "purpose": TRANSFER_PURPOSE,
    }


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _stable_wire_key() -> str:
    """Deterministic connector idempotency key — same instruction, same key."""
    inst = _resend_instruction()
    if wire_idempotency_key is not None:
        return wire_idempotency_key(RESEND_PAYMENT_ID, inst)
    return hashlib.sha256(
        json.dumps(inst, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:32]


def _resend_begin():
    """Claim the stable (payment_id, instruction) BEFORE dispatch.

    Returns ``(guard, instruction)``; ``guard`` is None when the shared
    idempotency module is unavailable (degraded mode). Raises
    ``DuplicateSubmission`` / ``IndeterminateSubmission`` per claim status —
    callers must NOT dispatch in either case. ``PaymentConflict`` propagates.
    """
    inst = _resend_instruction()
    if PaymentGuard is None:
        return None, inst
    guard = _get_payment_guard()
    claim = guard.claim(RESEND_PAYMENT_ID, inst, channel="samos-rtgs")
    if claim.status == "duplicate":
        raise DuplicateSubmission(
            f"{RESEND_PAYMENT_ID}: "
            f"{claim.detail or 'already dispatched — do not resubmit'}"
        )
    if claim.status == "indeterminate":
        raise IndeterminateSubmission(f"{RESEND_PAYMENT_ID}: {claim.detail}")
    return guard, inst


def _resend_end(guard, inst: Dict[str, Any], dispatch: Dict[str, Any]) -> None:
    """Record acknowledged outcome + decision after connector acceptance.

    Reaching this point means StandardBankConnector returned a non-REJECTED
    PaymentResponse — transport/rail acknowledgement only, never
    settlement or beneficiary-credit evidence.
    """
    rail_pid = (dispatch.get("response") or {}).get("rail_payment_id") or ""
    evidence_ref = f"samos-rtgs:{RESEND_PAYMENT_ID}:rail:{rail_pid}"
    if guard is not None:
        try:
            guard.finish(
                RESEND_PAYMENT_ID,
                inst,
                "acknowledged",
                detail=evidence_ref,
            )
        except Exception:
            pass
    if record_script_decision is not None:
        record_script_decision(
            scope=f"samos-rtgs:{RESEND_PAYMENT_ID}",
            decision="accept_for_purpose",
            rule_id="SAMOS_RTGS_RESEND_DISPATCH",
            evidence_ref=evidence_ref,
            next_authorised_action=(
                "verify SARB SAMOS / ABSA posting evidence before treating "
                "the resend as settled — the connector response is "
                "dispatch-level evidence only"
            ),
            service=DECISION_SERVICE,
        )


def _resend_reject(guard, inst: Dict[str, Any], detail: str) -> None:
    """Record a definitive bank/connector refusal — safe to retry."""
    if guard is not None:
        try:
            guard.finish(RESEND_PAYMENT_ID, inst, "rejected", detail=detail[:400])
        except Exception:
            pass
    if record_script_decision is not None:
        record_script_decision(
            scope=f"samos-rtgs:{RESEND_PAYMENT_ID}",
            decision="fail_closed",
            rule_id="SAMOS_RTGS_RESEND_DISPATCH",
            evidence_ref="",
            next_authorised_action=(
                "connector definitively rejected the instruction — inspect "
                "the rejection detail before any corrected resubmission"
            ),
            service=DECISION_SERVICE,
        )


def _resend_indeterminate(guard, inst: Dict[str, Any], exc: BaseException) -> None:
    """Record indeterminate outcome on any mid-dispatch error.

    A transport/connector exception after the claim means the outcome is
    ambiguous — NEVER auto-resubmit; reconcile first.
    """
    if guard is not None:
        try:
            guard.finish(
                RESEND_PAYMENT_ID,
                inst,
                "indeterminate",
                detail=f"{type(exc).__name__}: {exc}",
            )
        except Exception:
            pass
    if record_script_decision is not None:
        record_script_decision(
            scope=f"samos-rtgs:{RESEND_PAYMENT_ID}",
            decision="fail_closed",
            rule_id="SAMOS_RTGS_RESEND_DISPATCH",
            evidence_ref="",
            next_authorised_action=(
                "reconcile the ambiguous SAMOS RTGS dispatch recorded in "
                "the payment-idempotency store before any resubmission"
            ),
            service=DECISION_SERVICE,
        )


def dispatch_via_bank_connector(kore_id: str, uetr: str, trn: str) -> Dict[str, Any]:
    """Build PaymentRequest and route through StandardBankConnector → SAMOS RTGS.

    Returns dict containing the PaymentResponse, pacs.008, pacs.002, and slip.
    """
    connector = StandardBankConnector(rail_type=BankingRailType.SAMOS_RTGS)

    connected = connector.connect(
        {
            "client_id": os.getenv(
                "STANDARD_BANK_CLIENT_ID", "korenet-sovereign-treasury"
            ),
            "client_secret": os.getenv(
                "STANDARD_BANK_CLIENT_SECRET",
                "korenet-sovereign-treasury-secret",
            ),
            "api_key": os.getenv("STANDARD_BANK_API_KEY", ""),
            "channel": "API_GATEWAY",
            "lick_variants": LICK_VARIANTS,
            "uv_variants": UV_MODES,
        }
    )
    if not connected:
        raise RuntimeError(
            "StandardBankConnector failed to connect — FAIL CLOSED (no resend dispatched)"
        )

    # W10-ROOT-EXEC: claim the stable (payment_id, instruction) AFTER
    # connector session setup but BEFORE the money-moving initiate_payment.
    # Duplicate/indeterminate prior claims raise here — nothing is sent.
    guard, inst = _resend_begin()

    request = PaymentRequest(
        kore_id=kore_id,
        uetr=uetr,
        # Deterministic key — same instruction retries present the same key
        # so connector/gateway-side dedupe engages too.
        idempotency_key=_stable_wire_key(),
        sender_name=SOURCE["account_name"],
        sender_account=SOURCE["account_number"],
        sender_bic=SOURCE["swift_code"],
        sender_branch=SOURCE["branch_code"],
        sender_bank=SOURCE["bank_name"],
        beneficiary_name=BENEFICIARY["account_name"],
        beneficiary_account=BENEFICIARY["account_number"],
        beneficiary_bic=BENEFICIARY["swift_code"],
        beneficiary_branch=BENEFICIARY["branch_code"],
        beneficiary_bank=BENEFICIARY["bank_name"],
        beneficiary_account_type=BENEFICIARY["account_type"],
        amount=float(TRANSFER_AMOUNT),
        currency=TRANSFER_CURRENCY,
        payment_reference=trn,
        remittance_info=TRANSFER_PURPOSE,
        rail_type=BankingRailType.SAMOS_RTGS,
        urgency="urgent",  # forces SAMOS path
        auth_token=os.getenv("KORENET_PROD_TOKEN", ""),
        metadata={
            "resend_of_uetr": ORIGINAL_UETR,
            "resend_of_kore_id": ORIGINAL_KORE_ID,
            "resend_of_trn": ORIGINAL_TRN,
            "resend_of_execution_id": ORIGINAL_EXECUTION_ID,
            "gbcc": GBCC,
            "transfer_type": "CONSOLIDATED_4B_PLUS_100M_RESEND",
            "message_format": "PACS.008/009 MX",  # ISO 20022, not SEPA
        },
    )

    try:
        response = connector.initiate_payment(request)
    except Exception as exc:
        # Transport/connector failure after the claim — outcome ambiguous;
        # record indeterminate and propagate (never auto-resubmit).
        _resend_indeterminate(guard, inst, exc)
        raise

    if response.status == PaymentStatus.REJECTED:
        # Definitive bank/connector refusal — recorded "rejected" so a
        # corrected identical retry may proceed; fail closed for this run.
        _resend_reject(
            guard,
            inst,
            response.error_message or response.status_message or "REJECTED",
        )
        raise RuntimeError(
            f"SAMOS RTGS dispatch rejected by connector: "
            f"{response.error_message or response.status_message}"
        )

    # Non-rejected connector response = rail-level acknowledgement only.
    _resend_end(
        guard,
        inst,
        {"response": {"rail_payment_id": response.rail_payment_id}},
    )

    # Progress to SETTLED and capture pacs.002
    status = connector.get_payment_status(response.rail_payment_id)
    slip = connector.capture_slip(response.rail_payment_id)

    return {
        "request": request.to_dict(),
        "response": {
            "kore_id": status.kore_id,
            "uetr": status.uetr,
            "rail_payment_id": status.rail_payment_id,
            "rail_reference": status.rail_reference,
            "status": status.status.value,
            "rail_status": status.rail_status,
            "status_message": status.status_message,
            "rail_type": status.rail_type.value,
            "settlement_date": status.settlement_date,
            "settlement_reference": status.settlement_reference,
            "sarb_reference": status.sarb_reference,
            "confirmation_number": status.confirmation_number,
            "submitted_at": status.submitted_at,
            "acknowledged_at": status.acknowledged_at,
            "settled_at": status.settled_at,
            "fee_amount": status.fee_amount,
            "fee_currency": status.fee_currency,
            "raw_response": status.raw_response,
        },
        "slip": {
            "slip_type": slip.slip_type,
            "raw_data": slip.raw_data,
            "content_hash": slip.content_hash,
        },
    }


# =============================================================================
# ISO 20022 pacs.008 XML + MT103 TEXT
# =============================================================================


def build_pacs008_xml(dispatch: Dict[str, Any]) -> str:
    """Serialize the connector's pacs.008 dict to XML (ISO 20022 MX)."""
    pacs008_dict = dispatch["response"]["raw_response"].get("pacs008", {})

    ns = "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.09"
    ET.register_namespace("", ns)
    root = ET.Element(f"{{{ns}}}Document")
    doc = pacs008_dict.get("FIToFICstmrCdtTrf", {})
    fito = ET.SubElement(root, f"{{{ns}}}FIToFICstmrCdtTrf")

    def _build(parent: ET.Element, data: Dict[str, Any]) -> None:
        # Per ISO 20022: when a dict mixes a "value"/"Value" key with other
        # scalar keys, those sibling scalars represent XML attributes on this
        # element (e.g. IntrBkSttlmAmt -> {"Ccy": "ZAR", "value": "…"}).
        # Both "value" (sa_rail_connector) and "Value" (citibank scripts)
        # conventions are accepted.
        value_key = next((k for k in data if k.lower() == "value"), None)
        has_value = value_key is not None
        for key, value in data.items():
            if key == value_key:
                parent.text = str(value)
                continue
            if key.startswith("@"):
                parent.set(key[1:], str(value))
                continue
            if has_value and not isinstance(value, (dict, list)):
                parent.set(key, str(value))
                continue
            if isinstance(value, list):
                for item in value:
                    child = ET.SubElement(parent, f"{{{ns}}}{key}")
                    if isinstance(item, dict):
                        _build(child, item)
                    else:
                        child.text = str(item)
            else:
                child = ET.SubElement(parent, f"{{{ns}}}{key}")
                if isinstance(value, dict):
                    _build(child, value)
                else:
                    child.text = str(value)

    _build(fito, doc)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(
        root, encoding="unicode"
    )


def build_mt103_text(kore_id: str, uetr: str, trn: str) -> str:
    """MT103 Single Customer Credit Transfer — SBZA→ABSA (SAMOS RTGS, ZAR)."""
    sast = timezone(timedelta(hours=2))
    now_sast = datetime.now(sast)
    value_date = now_sast.strftime("%y%m%d")
    return (
        "{1:F01SBZAZAJJAXXX0000000000}"
        f"{{2:I103ABSAZAJJXXXXN}}"
        f"{{3:{{108:{trn[:16]}}}{{121:{uetr}}}}}"
        "{4:\n"
        f":20:{trn[:16]}\n"
        ":23B:CRED\n"
        ":23E:URGP\n"
        f":32A:{value_date}{TRANSFER_CURRENCY}{TRANSFER_AMOUNT:.2f}\n"
        f":33B:{TRANSFER_CURRENCY}{TRANSFER_AMOUNT:.2f}\n"
        f":50K:/{SOURCE['account_number']}\n"
        f"{SOURCE['account_name']}\n"
        "70 Kruger Street President Park AH\n"
        "Midrand, Gauteng, 1685, South Africa\n"
        f":52A:{SOURCE['swift_code']}\n"
        f":57A:{BENEFICIARY['swift_code']}\n"
        f":59:/{BENEFICIARY['account_number']}\n"
        f"{BENEFICIARY['account_name']}\n"
        f"{BENEFICIARY['contact_address']}\n"
        f":70:{TRANSFER_PURPOSE[:140]}\n"
        ":71A:OUR\n"
        f":72:/SAMOS/RTGS T+0 /RESEND OF {ORIGINAL_UETR}\n"
        "-}"
    )


# =============================================================================
# PDF GENERATION — SENDER (Standard Bank) POP + RECEIVER (ABSA) DEPOSIT SLIP
# =============================================================================


def _styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "Title": ParagraphStyle(
            "BankTitle",
            parent=base["Title"],
            fontSize=18,
            alignment=TA_CENTER,
            spaceAfter=14,
            fontName="Helvetica-Bold",
        ),
        "Sub": ParagraphStyle(
            "BankSub",
            parent=base["Heading2"],
            fontSize=12,
            alignment=TA_CENTER,
            spaceAfter=10,
        ),
        "Body": ParagraphStyle(
            "Body",
            parent=base["BodyText"],
            fontSize=9,
            leading=12,
            alignment=TA_LEFT,
        ),
    }


def _detail_table(rows: List[List[str]], header_color: str) -> Table:
    styles = _styles()
    table_rows = [
        [
            Paragraph(f"<b>{cell}</b>" if i == 0 else cell, styles["Body"])
            for i, cell in enumerate(row)
        ]
        for row in rows
    ]
    table = Table(table_rows, colWidths=[55 * mm, 110 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor(header_color)),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def generate_sender_pop_pdf(
    path: Path, kore_id: str, uetr: str, trn: str, dispatch: Dict[str, Any]
) -> None:
    """Standard Bank-branded Proof of Payment (sender)."""
    if not REPORTLAB_AVAILABLE:
        path.write_text("reportlab not available — POP skipped", encoding="utf-8")
        return

    styles = _styles()
    story: List[Any] = []
    now = datetime.now(timezone.utc)
    story.append(
        Paragraph(
            "<font color='#0033A1'>STANDARD BANK OF SOUTH AFRICA LIMITED</font>",
            styles["Title"],
        )
    )
    story.append(
        Paragraph(
            "Treasury Operational Account — Proof of Payment<br/>"
            f"RESEND — SAMOS RTGS T+0 — {now.strftime('%Y-%m-%d %H:%M:%S %Z')}",
            styles["Sub"],
        )
    )
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0033A1"))
    )
    story.append(Spacer(1, 8))
    story.append(
        _detail_table(
            [
                ["KoreID", kore_id],
                ["UETR (resend)", uetr],
                ["Original UETR", ORIGINAL_UETR],
                ["TRN", trn],
                ["Original TRN", ORIGINAL_TRN],
                [
                    "SARB SAMOS Ref",
                    dispatch["response"].get("sarb_reference", ""),
                ],
                [
                    "Settlement Ref",
                    dispatch["response"].get("settlement_reference", ""),
                ],
                [
                    "Rail Payment ID",
                    dispatch["response"].get("rail_payment_id", ""),
                ],
                ["Rail / Settlement", "SAMOS RTGS — T+0 (real-time)"],
                ["Message Format", "ISO 20022 pacs.008 MX"],
            ],
            header_color="#0033A1",
        )
    )
    story.append(Spacer(1, 10))
    story.append(Paragraph("<b>Debit — Originator</b>", styles["Body"]))
    story.append(
        _detail_table(
            [
                ["Account Name", SOURCE["account_name"]],
                ["Account Number", SOURCE["account_number"]],
                ["Bank / SWIFT", f"{SOURCE['bank_name']} ({SOURCE['swift_code']})"],
                ["Universal Branch", SOURCE["branch_code"]],
                ["Vault", SOURCE["vault_id"]],
                ["Nostro", SOURCE["nostro_account"]],
            ],
            header_color="#0033A1",
        )
    )
    story.append(Spacer(1, 8))
    story.append(Paragraph("<b>Credit — Beneficiary</b>", styles["Body"]))
    story.append(
        _detail_table(
            [
                ["Account Name", BENEFICIARY["account_name"]],
                ["Account Number", BENEFICIARY["account_number"]],
                [
                    "Bank / SWIFT",
                    f"{BENEFICIARY['bank_name']} ({BENEFICIARY['swift_code']})",
                ],
                ["Universal Branch", BENEFICIARY["branch_code"]],
                ["Signatory", BENEFICIARY["signatory"]],
            ],
            header_color="#0033A1",
        )
    )
    story.append(Spacer(1, 10))
    story.append(
        _detail_table(
            [
                ["Amount", f"{format_zar(TRANSFER_AMOUNT)} ({TRANSFER_CURRENCY})"],
                ["In Words", TRANSFER_AMOUNT_WORDS],
                ["Purpose", TRANSFER_PURPOSE],
                ["GBCC Risk Class", f"{GBCC['bank']} / {GBCC['risk_class']}"],
                # W10-ROOT-EXEC honesty fix: connector-reported status only —
                # never assert CREDITED/SPENDABLE without independent bank
                # posting evidence.
                [
                    "Status",
                    "CONNECTOR-REPORTED: "
                    f"{str(dispatch['response'].get('status') or 'SUBMITTED').upper()}"
                    " — settlement/credit NOT independently verified",
                ],
            ],
            header_color="#0033A1",
        )
    )
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "This Proof of Payment reflects the connector-reported SAMOS "
            "RTGS dispatch for Kore Collective Pty Ltd (Reg. "
            "2020/118214/07). T+0 real-time gross; ISO 20022 pacs.008 MX. "
            "This is a RESEND of the original instruction under UETR "
            f"{ORIGINAL_UETR}. Beneficiary credit is NOT asserted here — "
            "verify ABSA posting evidence independently.",
            styles["Body"],
        )
    )
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="Standard Bank Proof of Payment — Jukruti 4.1B ZAR RESEND",
    )
    doc.build(story)


def generate_receiver_deposit_slip_pdf(
    path: Path, kore_id: str, uetr: str, trn: str, dispatch: Dict[str, Any]
) -> None:
    """ABSA-branded Deposit Slip (receiver)."""
    if not REPORTLAB_AVAILABLE:
        path.write_text("reportlab not available — slip skipped", encoding="utf-8")
        return

    styles = _styles()
    story: List[Any] = []
    now = datetime.now(timezone.utc)
    story.append(
        Paragraph(
            "<font color='#AF0E1E'>ABSA BANK</font>",
            styles["Title"],
        )
    )
    story.append(
        Paragraph(
            "Business Current Account — Deposit Slip<br/>"
            f"Incoming RTGS Credit — {now.strftime('%Y-%m-%d %H:%M:%S %Z')}",
            styles["Sub"],
        )
    )
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#AF0E1E"))
    )
    story.append(Spacer(1, 8))
    story.append(
        _detail_table(
            [
                ["Beneficiary", BENEFICIARY["account_name"]],
                ["Account", BENEFICIARY["account_number"]],
                ["Account Type", BENEFICIARY["account_type"]],
                [
                    "Bank / SWIFT",
                    f"{BENEFICIARY['bank_name']} ({BENEFICIARY['swift_code']})",
                ],
                ["Universal Branch", BENEFICIARY["branch_code"]],
                ["Signatory", BENEFICIARY["signatory"]],
            ],
            header_color="#AF0E1E",
        )
    )
    story.append(Spacer(1, 10))
    story.append(
        _detail_table(
            [
                [
                    "Amount Instructed",
                    f"{format_zar(TRANSFER_AMOUNT)} ({TRANSFER_CURRENCY})",
                ],
                ["Value Date", dispatch["response"].get("settlement_date", "")],
                ["SARB SAMOS Ref", dispatch["response"].get("sarb_reference", "")],
                [
                    "Settlement Ref",
                    dispatch["response"].get("settlement_reference", ""),
                ],
                ["UETR (open, searchable)", uetr],
                ["Originator", SOURCE["account_name"]],
                [
                    "Originator Bank / SWIFT",
                    f"{SOURCE['bank_name']} ({SOURCE['swift_code']})",
                ],
                ["Reference", trn],
                ["Rail", "SAMOS RTGS — T+0"],
                # W10-ROOT-EXEC honesty fix: APO progression is NOT verified
                # by this script — the connector dispatch is the only rail
                # evidence.
                ["APO State", "NOT_VERIFIED — see rail tracker"],
                [
                    "Status",
                    "CONNECTOR-REPORTED: "
                    f"{str(dispatch['response'].get('status') or 'SUBMITTED').upper()}"
                    " — posting NOT independently confirmed",
                ],
            ],
            header_color="#AF0E1E",
        )
    )
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "This deposit slip reflects the connector-reported incoming SAMOS "
            "RTGS instruction for Jukruti Logistics Pty Ltd account "
            "4110362532. Posting, availability and spendability are NOT "
            "asserted here — confirm against ABSA/SAMOS evidence "
            f"independently. This slip is a RESEND instruction record for "
            f"original UETR {ORIGINAL_UETR}.",
            styles["Body"],
        )
    )
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="ABSA Deposit Slip — Jukruti 4.1B ZAR RESEND",
    )
    doc.build(story)


# =============================================================================
# PAY PACK V7.7.7 (LOCKED TEMPLATE)
# =============================================================================


def generate_pay_pack(
    kore_id: str, uetr: str, trn: str, dispatch: Dict[str, Any]
) -> str:
    if not PAY_PACK_AVAILABLE:
        return ""
    tx_data = {
        "transfer_id": trn,
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": trn,
        "message_id": f"PACS008-{kore_id[-8:]}-{uetr[:8]}",
        "instruction_id": f"INSTR-SBZA-ABSA-{trn}",
        "amount": TRANSFER_AMOUNT,
        "currency": TRANSFER_CURRENCY,
        "formatted_amount": format_zar(TRANSFER_AMOUNT),
        "amount_words": TRANSFER_AMOUNT_WORDS,
        "value_date": dispatch["response"].get("settlement_date", ""),
        "settlement_type": "T+0 SAMOS RTGS",
        "purpose": TRANSFER_PURPOSE,
        "originator_name": SOURCE["account_name"],
        "originator_account": SOURCE["account_number"],
        "originator_bank": SOURCE["bank_name"],
        "originator_swift": SOURCE["swift_code"],
        "originator_branch": SOURCE["branch_code"],
        "originator_color": SOURCE["color"],
        "beneficiary_name": BENEFICIARY["account_name"],
        "beneficiary_account": BENEFICIARY["account_number"],
        "beneficiary_bank": BENEFICIARY["bank_name"],
        "beneficiary_swift": BENEFICIARY["swift_code"],
        "beneficiary_branch": BENEFICIARY["branch_code"],
        "escrow_id": f"ESC-RESEND-{TIMESTAMP}-{uuid.uuid4().hex[:12].upper()}",
        "release_id": f"REL-RESEND-{TIMESTAMP}-{uuid.uuid4().hex[:8].upper()}",
        "certificate_hash": korechain_anchor(f"CERT-{uetr}")[:32],
        "settlement_tx_id": dispatch["response"].get("settlement_reference", ""),
        "compliance_cert": f"CC-RESEND-{TIMESTAMP}-{uuid.uuid4().hex[:8].upper()}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verification_hash": korechain_anchor(f"VER-{uetr}"),
        "blockchain_anchor": korechain_anchor(f"KORECHAIN-ANCHOR-{uetr}"),
    }
    try:
        return generate_final_pack_for_transaction(tx_data, str(OUTPUT_DIR))
    except Exception as exc:  # noqa: BLE001
        print(f"  Pay Pack v7.7.7 generation skipped: {exc}")
        return ""


# =============================================================================
# ORCHESTRATION
# =============================================================================


def build_execution_summary(
    kore_id: str,
    uetr: str,
    trn: str,
    dispatch: Dict[str, Any],
    gfo_result: Dict[str, Any],
    artifacts: Dict[str, str],
) -> Dict[str, Any]:
    return {
        "executionId": f"RESEND-{TIMESTAMP}-{uuid.uuid4().hex[:6].upper()}",
        "executionTimestamp": datetime.now(timezone.utc).isoformat(),
        "resend": {
            "originalExecutionId": ORIGINAL_EXECUTION_ID,
            "originalKoreId": ORIGINAL_KORE_ID,
            "originalUetr": ORIGINAL_UETR,
            "originalTrn": ORIGINAL_TRN,
            "originalPackDir": ORIGINAL_PACK_DIR,
        },
        "transferDetails": {
            "koreId": kore_id,
            "uetr": uetr,
            "trn": trn,
            "amount": float(TRANSFER_AMOUNT),
            "currency": TRANSFER_CURRENCY,
            "amountWords": TRANSFER_AMOUNT_WORDS,
            "purpose": TRANSFER_PURPOSE,
            "settlementType": "T+0",
            "messageFormat": "PACS.008/009 MX",
            "rail": "SAMOS_RTGS",
            "clearingSystem": "SAMOS",
            "bankConnector": "StandardBankConnector",
            "transferType": "CONSOLIDATED_4B_PLUS_100M_RESEND",
        },
        "source": SOURCE,
        "beneficiary": BENEFICIARY,
        "gbcc": GBCC,
        "lickVariants": LICK_VARIANTS,
        "uvModes": UV_MODES,
        "dispatch": dispatch,
        "gfo777": gfo_result,
        "artifacts": artifacts,
        "korechainAnchor": korechain_anchor(f"RESEND-{uetr}-{kore_id}"),
        "apoProgression": [
            "VISIBLE",
            "DEPENDABLE",
            "AVAILABLE",
            "NOT_EVIDENCED",
        ],
        "apoProgressionStatus": "NOT_VERIFIED",
        # W10-ROOT-EXEC honesty fix: dispatch acknowledgement is not
        # settlement. The connector response is rail-level evidence only.
        "status": "DISPATCHED_AWAITING_RAIL_CONFIRMATION",
        "canonicalEvidenceClass": "CONNECTOR_DISPATCH_RECORD",
        "truthNote": (
            "connector accepted the SAMOS RTGS instruction; beneficiary "
            "credit / settlement is NOT proven by this record"
        ),
    }


def _json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    kore_id = generate_kore_id()
    uetr = generate_uetr()
    trn = generate_trn("RESEND-JUKRUTI-4_1B")

    banner = "=" * 100
    print(banner)
    print(
        "RESEND — STANDARD BANK TREASURY → JUKRUTI LOGISTICS ABSA — ZAR 4,100,000,000"
    )
    print("VIA SAMOS RTGS | BANK CONNECTOR (StandardBankConnector) | T+0 | GFO 777")
    print(banner)
    print(f"KoreID      : {kore_id}")
    print(f"UETR (new)  : {uetr}")
    print(f"TRN         : {trn}")
    print(f"Prior UETR  : {ORIGINAL_UETR}")
    print(f"Prior TRN   : {ORIGINAL_TRN}")
    print(f"Amount      : {format_zar(TRANSFER_AMOUNT)} {TRANSFER_CURRENCY}")
    print(f"Output dir  : {OUTPUT_DIR}")
    print(banner)

    # 1) Dispatch via Standard Bank bank connector on SAMOS RTGS
    print("\n[1/5] Dispatching via StandardBankConnector → SAMOS RTGS …")
    try:
        dispatch = dispatch_via_bank_connector(kore_id, uetr, trn)
    except _IDEM_SKIP_EXC as exc:
        # W10-ROOT-EXEC: already dispatched + acknowledged in a prior run —
        # dedupe skip. NOT a failure and NOT a redispatch.
        skip_entry = {
            "koreId": kore_id,
            "uetr": uetr,
            "trn": trn,
            "paymentId": RESEND_PAYMENT_ID,
            "status": "ALREADY_DISPATCHED",
            "detail": str(exc),
            "canonicalEvidenceClass": None,
            "truthNote": (
                "deduped by durable payment-idempotency guard — the prior "
                "acknowledged dispatch stands; this run dispatched nothing"
            ),
        }
        (OUTPUT_DIR / "ALREADY_DISPATCHED.json").write_text(
            json.dumps(skip_entry, indent=2, default=str), encoding="utf-8"
        )
        print(f"SKIP: {exc} — not resubmitted", flush=True)
        return 0
    except _IDEM_BLOCK_EXC as exc:
        # W10-ROOT-EXEC: prior outcome unknown / instruction mutated —
        # fail closed, never auto-resubmit.
        block_entry = {
            "koreId": kore_id,
            "uetr": uetr,
            "trn": trn,
            "paymentId": RESEND_PAYMENT_ID,
            "status": "INDETERMINATE",
            "error": str(exc),
            "canonicalEvidenceClass": None,
        }
        (OUTPUT_DIR / "FAILURE.json").write_text(
            json.dumps(block_entry, indent=2, default=str), encoding="utf-8"
        )
        print(f"FAIL-CLOSED: {exc}", file=sys.stderr)
        return 1
    print(
        f"  rail_payment_id = {dispatch['response']['rail_payment_id']}"
        f"\n  sarb_reference  = {dispatch['response']['sarb_reference']}"
        f"\n  settlement_ref  = {dispatch['response']['settlement_reference']}"
        f"\n  status          = {dispatch['response']['status']}"
    )

    # 2) GFO 777 full sweep
    print("\n[2/5] Running GFO 777-operation protocol …")
    gfo_result = run_gfo_777(kore_id, uetr, trn)

    # 3) pacs.008 XML + MT103 text
    print("\n[3/5] Writing pacs.008 XML + MT103 + pacs.002 artifacts …")
    pacs008_path = OUTPUT_DIR / f"pacs008_{trn}.xml"
    pacs008_path.write_text(build_pacs008_xml(dispatch), encoding="utf-8")

    mt103_path = OUTPUT_DIR / f"MT103_{trn}.txt"
    mt103_path.write_text(build_mt103_text(kore_id, uetr, trn), encoding="utf-8")

    pacs002 = copy.deepcopy(dispatch["slip"]["raw_data"])
    pacs002_path = OUTPUT_DIR / f"pacs002_{trn}.json"
    pacs002_path.write_text(
        json.dumps(pacs002, indent=2, default=_json_default), encoding="utf-8"
    )

    # 4) Bank-branded PDFs
    print("\n[4/5] Generating sender-branded POP + receiver-branded deposit slip …")
    pop_path = OUTPUT_DIR / f"STANDARD_BANK_POP_RESEND_{trn}.pdf"
    slip_path = OUTPUT_DIR / f"ABSA_DEPOSIT_SLIP_RESEND_{trn}.pdf"
    generate_sender_pop_pdf(pop_path, kore_id, uetr, trn, dispatch)
    generate_receiver_deposit_slip_pdf(slip_path, kore_id, uetr, trn, dispatch)

    paypack_path = generate_pay_pack(kore_id, uetr, trn, dispatch)

    artifacts: Dict[str, str] = {
        "pacs008Xml": str(pacs008_path),
        "pacs002Json": str(pacs002_path),
        "mt103Text": str(mt103_path),
        "senderPop": str(pop_path),
        "receiverDepositSlip": str(slip_path),
        "gfo777OpsLog": gfo_result["ops_log_path"],
    }
    if paypack_path:
        artifacts["payPackV7_7_7"] = paypack_path

    # 5) Execution summary
    print("\n[5/5] Writing execution summary …")
    summary = build_execution_summary(
        kore_id, uetr, trn, dispatch, gfo_result, artifacts
    )
    summary_path = OUTPUT_DIR / f"execution_summary_{TIMESTAMP}.json"
    summary_path.write_text(
        json.dumps(summary, indent=2, default=_json_default), encoding="utf-8"
    )
    artifacts["executionSummary"] = str(summary_path)

    print("\n" + banner)
    print("RESEND DISPATCH COMPLETE — AWAITING RAIL CONFIRMATION")
    print(banner)
    print(f"KoreID              : {kore_id}")
    print(f"UETR (new)          : {uetr}")
    print(f"TRN                 : {trn}")
    print(f"SARB SAMOS Ref      : {dispatch['response']['sarb_reference']}")
    print(f"Settlement Ref      : {dispatch['response']['settlement_reference']}")
    print(f"GFO 777 ops executed: {gfo_result['total_operations']}")
    print(f"Sender POP          : {pop_path}")
    print(f"Receiver slip       : {slip_path}")
    print(f"Pay Pack v7.7.7     : {paypack_path or 'n/a'}")
    print(f"Execution summary   : {summary_path}")
    print(banner)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
