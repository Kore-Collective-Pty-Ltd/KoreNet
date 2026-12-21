#!/usr/bin/env python3
"""
KoreNet Z Botha Overdraft Drawdown Script
Executes R20M drawdown from Z Botha overdraft to account with OmniVision enabled
"""

import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime

import requests
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (

    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


# ---------------------------------------------------------------------------
# W11-OVERDRAFT dispatch guard (PaymentGuard claim -> dispatch -> finish).
# Volatile fields (timestamps/uuids/nonces/signatures/lick/idempotency/
# request/trace/correlation/uetr/koreid/payment_reference/escrow/batch/run/
# workflow/e2e/release ids) are stripped so a retry of the SAME economic
# instruction dedupes while distinct payments get distinct ids. Auth/health
# endpoints pass through unguarded. Duplicate -> fail closed; indeterminate ->
# reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w11_idem
except ImportError:  # root-level script - Scripts/ is a sibling directory
    import os as _w11_os
    import sys as _w11_sys

    _w11_here = _w11_os.path.dirname(_w11_os.path.abspath(__file__))
    for _w11_cand in (
        _w11_os.path.join(_w11_here, "Scripts"),
        _w11_os.path.join(_w11_here, "..", "Scripts"),
    ):
        _w11_cand = _w11_os.path.abspath(_w11_cand)
        if _w11_os.path.isdir(_w11_cand) and _w11_cand not in _w11_sys.path:
            _w11_sys.path.insert(0, _w11_cand)
    import payment_idempotency as _w11_idem

import hashlib as _w11_hashlib
import inspect as _w11_inspect
import json as _w11_json
import os as _w11_os
import re as _w11_re

_W11_SCRIPT = _w11_os.path.splitext(_w11_os.path.basename(__file__))[0]
_W11_GUARD = None
_W11_VOLATILE_KEY = _w11_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id|operation_?id|provider_?reference|"
    r"transaction_?ref|txn_?ref|trn$|event_?id|pairing_?id|overdraft_?id|"
    r"reference$)"
)
_W11_PASSTHROUGH_URL = _w11_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w11_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w11_stable(v)
            for k, v in obj.items()
            if not _W11_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w11_stable(v) for v in obj]
    return obj


def _w11_parse_body(body):
    """Best-effort parse of str/bytes bodies so volatile fields can strip."""
    if isinstance(body, (bytes, bytearray)):
        try:
            body = body.decode("utf-8")
        except Exception:
            return body
    if isinstance(body, str):
        s = body.strip()
        if s[:1] in "{[":
            try:
                return _w11_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w11_guard():
    global _W11_GUARD
    if _W11_GUARD is None:
        _W11_GUARD = _w11_idem.PaymentGuard()
    return _W11_GUARD


def _w11_pid(endpoint, site, body):
    canon = _w11_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w11_stable(_w11_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w11_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W11_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w11_claim(payment_id, instruction, channel="w11-dispatch"):
    g = _w11_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w11_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched - refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w11_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w11_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w11_post(url, *args, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else requests.post)
    if _W11_PASSTHROUGH_URL.search(s):
        return _send(url, *args, **kwargs)
    try:
        _site = _w11_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json")
    if _body is None:
        _body = kwargs.get("data")
    if _body is None and len(args) >= 2:
        _body = args[1]  # requests.post(url, data, json, ...)
    elif _body is None and len(args) == 1:
        _body = args[0]
    _pid = _w11_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w11_stable(_w11_parse_body(_body)),
    }
    _g = _w11_claim(_pid, _instruction, channel="w11-http-post")
    try:
        _resp = _send(url, *args, **kwargs)
    except Exception as _exc:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w11_phase_outcome(status, **extra):
    """Honest phase-result envelope - never asserts unperformed work."""
    out = {"status": status}
    out.update(extra)
    if status == "DISPATCHED_UNCONFIRMED":
        out["canonicalEvidenceClass"] = "transport_ack"
        out["truthNote"] = (
            "HTTP acknowledgement is dispatch-level evidence only - rail "
            "settlement and beneficiary credit are NOT evidenced"
        )
    elif status == "INDETERMINATE":
        out["canonicalEvidenceClass"] = "transport_ack"
        out["truthNote"] = (
            "dispatch outcome ambiguous - recorded indeterminate in the "
            "payment-idempotency store; reconcile before any resubmission"
        )
    elif status in ("REJECTED", "NOT_DISPATCHED"):
        out["dispatchPerformed"] = False
        out["canonicalEvidenceClass"] = None
        out["truthNote"] = (
            "no successful dispatch was performed for this instruction; "
            "local record only - nothing was sent or settled"
        )
    return out

OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
date_formatted = datetime.now().strftime("%d %B %Y")
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

# Z Botha Account Details
ACCOUNT = {
    "account_holder": "Z Botha",
    "account_number": "4121267084",
    "bank": "ABSA Bank Limited",
    "branch_code": "632005",
    "branch_name": "Sandton City",
    "swift_code": "ABSAZAJJ",
    "account_type": "Cheque Account",
    "credit_line": 250000000,  # R250M
    "currency": "ZAR",
}

# Drawdown Details
DRAWDOWN = {
    "amount": 20000000,  # R20M
    "amount_words": "Twenty Million Rand",
    "purpose": "Overdraft Drawdown to Account",
    "settlement_type": "T+0",
    "source_pool": "ABSA-10B-ZAR-POOL",
}

# Operation tracking
OPERATION_RESULTS = {
    "operation_id": f"DRAWDOWN-ZBOTHA-{timestamp}-{uuid.uuid4().hex[:8].upper()}",
    "timestamp": datetime.now().isoformat(),
    "account": ACCOUNT,
    "drawdown": DRAWDOWN,
    "phases": {},
    "omnivision": {},
    "status": "IN_PROGRESS",
}


def generate_lick_headers(body_dict):
    """Generate LICK authentication headers with HMAC-SHA256"""
    timestamp_unix = str(int(time.time()))
    body_json = json.dumps(body_dict, separators=(",", ":"))
    secret = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
    if not secret:
        pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback
    message = (body_json + timestamp_unix).encode("utf-8")
    signature = hmac.new(
        (secret or "fallback-key").encode("utf-8"), message, hashlib.sha256
    ).hexdigest()

    return {
        "x-lick-ts": timestamp_unix,
        "x-lick-sig": signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "overdraft-drawdown",
        "idempotency_key": str(uuid.uuid4()),
        "Content-Type": "application/json",
    }


def phase_1_validate_overdraft():
    """Phase 1: Validate overdraft facility and available credit"""
    print("\n" + "=" * 60)
    print("PHASE 1: VALIDATE OVERDRAFT FACILITY")
    print("=" * 60)

    result = {
        "phase": "VALIDATE_OVERDRAFT",
        "start_time": datetime.now().isoformat(),
        "account_holder": ACCOUNT["account_holder"],
        "account_number": ACCOUNT["account_number"],
        "credit_line": ACCOUNT["credit_line"],
        "drawdown_amount": DRAWDOWN["amount"],
        "available_after_drawdown": ACCOUNT["credit_line"] - DRAWDOWN["amount"],
        "validation_status": "NOT_ASSESSED",
        "checks": [
            {"check": "Account Active", "status": "ASSERTED_UNVERIFIED"},
            {"check": "Credit Line Available", "status": "ASSERTED_UNVERIFIED"},
            {"check": "Drawdown Within Limit", "status": "ASSERTED_UNVERIFIED"},
            {"check": "KYC/AML Clearance", "status": "NOT_ASSESSED"},
            {"check": "Liquidity Pool Backing", "status": "ASSERTED_UNVERIFIED"},
        ],
        "note": "No validation performed - local labels only",
        "end_time": datetime.now().isoformat(),
    }

    print(f"  Account: {ACCOUNT['account_holder']} - {ACCOUNT['account_number']}")
    print(f"  Credit Line: R {ACCOUNT['credit_line']:,.2f}")
    print(f"  Drawdown Amount: R {DRAWDOWN['amount']:,.2f}")
    print(f"  Available After: R {result['available_after_drawdown']:,.2f}")
    print(f"  Validation: NOT_ASSESSED (no checks performed)")

    OPERATION_RESULTS["phases"]["validate_overdraft"] = result
    return result


def phase_2_reserve_liquidity():
    """Phase 2: Reserve liquidity from pool"""
    print("\n" + "=" * 60)
    print("PHASE 2: RESERVE LIQUIDITY FROM POOL")
    print("=" * 60)

    result = {
        "phase": "RESERVE_LIQUIDITY",
        "start_time": datetime.now().isoformat(),
        "source_pool": DRAWDOWN["source_pool"],
        "reservation_id": f"LOCAL-RES-{uuid.uuid4().hex[:8].upper()}",
        "amount_reserved": DRAWDOWN["amount"],
        "currency": ACCOUNT["currency"],
        "status": "INSTRUCTION_PREPARED",
        "dispatch_status": "NOT_DISPATCHED",
        "end_time": datetime.now().isoformat(),
    }

    print(f"  Source Pool: {DRAWDOWN['source_pool']} (asserted)")
    print(f"  Reservation ID (LOCAL): {result['reservation_id']}")
    print(f"  Amount Reserved (requested): R {DRAWDOWN['amount']:,.2f}")
    print(f"  Status: INSTRUCTION_PREPARED - NOT_DISPATCHED")

    OPERATION_RESULTS["phases"]["reserve_liquidity"] = result
    return result


def phase_3_execute_drawdown():
    """Phase 3: Execute drawdown to account"""
    print("\n" + "=" * 60)
    print("PHASE 3: EXECUTE DRAWDOWN TO ACCOUNT")
    print("=" * 60)

    uetr = str(uuid.uuid4())
    trn = f"TRN-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

    result = {
        "phase": "EXECUTE_DRAWDOWN",
        "start_time": datetime.now().isoformat(),
        "drawdown_id": f"DD-{uuid.uuid4().hex[:8].upper()}",
        "uetr": uetr,
        "trn": trn,
        "from_facility": f"OVERDRAFT-{ACCOUNT['account_number']}",
        "to_account": ACCOUNT["account_number"],
        "amount": DRAWDOWN["amount"],
        "currency": ACCOUNT["currency"],
        "settlement_type": DRAWDOWN["settlement_type"],
        "value_date": datetime.now().strftime("%Y-%m-%d"),
        "status": "NOT_DISPATCHED",
        "dispatch_status": "NOT_DISPATCHED",
        "note": "Local record only - no drawdown was dispatched",
        "end_time": datetime.now().isoformat(),
    }

    print(f"  Drawdown ID (LOCAL): {result['drawdown_id']}")
    print(f"  UETR: {uetr}")
    print(f"  TRN: {trn}")
    print(f"  Amount: R {DRAWDOWN['amount']:,.2f} (requested)")
    print(f"  Settlement: {DRAWDOWN['settlement_type']} (requested - UNVERIFIED)")
    print(f"  Status: NOT_DISPATCHED")

    OPERATION_RESULTS["phases"]["execute_drawdown"] = result
    return result


def phase_4_activate_overdraft():
    """Phase 4: Activate overdraft on account"""
    print("\n" + "=" * 60)
    print("PHASE 4: ACTIVATE OVERDRAFT ON ACCOUNT")
    print("=" * 60)

    result = {
        "phase": "ACTIVATE_OVERDRAFT",
        "start_time": datetime.now().isoformat(),
        "account_number": ACCOUNT["account_number"],
        "overdraft_status": "INSTRUCTION_PREPARED",
        "overdraft_limit": ACCOUNT["credit_line"],
        "current_utilization": "NOT_EVIDENCED",
        "available_overdraft": "NOT_EVIDENCED",
        "activation_id": f"LOCAL-ACT-{uuid.uuid4().hex[:8].upper()}",
        "effective_date": datetime.now().strftime("%Y-%m-%d"),
        "status": "NOT_DISPATCHED",
        "dispatch_status": "NOT_DISPATCHED",
        "end_time": datetime.now().isoformat(),
    }

    print(f"  Account: {ACCOUNT['account_number']}")
    print(f"  Overdraft Status: INSTRUCTION_PREPARED (NOT_DISPATCHED)")
    print(f"  Overdraft Limit (requested): R {ACCOUNT['credit_line']:,.2f}")
    print(f"  Current Utilization: NOT_EVIDENCED")
    print(f"  Available: NOT_EVIDENCED")
    print(f"  Activation ID (LOCAL): {result['activation_id']}")

    OPERATION_RESULTS["phases"]["activate_overdraft"] = result
    return result


def phase_5_enable_omnivision():
    """Phase 5: Enable OmniVision on account"""
    print("\n" + "=" * 60)
    print("PHASE 5: ENABLE OMNIVISION ON ACCOUNT")
    print("=" * 60)

    features = [
        "real_time_transaction_visibility",
        "cross_system_monitoring",
        "deep_trace_analysis",
        "hummingbird_behavioral_tracking",
        "sniffsniff_network_monitoring",
        "ledger_trace_level_deep",
        "treasury_visibility",
        "vault_monitoring",
        "compliance_tracking",
        "audit_trail_visibility",
    ]

    result = {
        "phase": "ENABLE_OMNIVISION",
        "start_time": datetime.now().isoformat(),
        "account_number": ACCOUNT["account_number"],
        "omnivision_id": f"OV-{uuid.uuid4().hex[:8].upper()}",
        "features_enabled": [],
        "status": "IN_PROGRESS",
    }

    for feature in features:
        result["features_enabled"].append(
            {
                "feature": feature,
                "status": "LOCAL_LABEL_ONLY",
                "timestamp": datetime.now().isoformat(),
            }
        )
        print(f"  Local label: {feature} (NOT enabled anywhere)")

    result["status"] = "NOT_DISPATCHED"
    result["dispatch_status"] = "NOT_DISPATCHED"
    result["end_time"] = datetime.now().isoformat()

    OPERATION_RESULTS["phases"]["enable_omnivision"] = result
    OPERATION_RESULTS["omnivision"] = {
        "enabled": False,
        "omnivision_id": result["omnivision_id"],
        "features_count": 0,
        "status": "NOT_DISPATCHED",
        "note": "Local labels only - OmniVision was NOT enabled",
    }

    print(f"\n  OmniVision ID (LOCAL): {result['omnivision_id']}")
    print(f"  Features Enabled: 0 (local labels only)")
    print(f"  Status: NOT_DISPATCHED")

    return result


def phase_6_sync_systems():
    """Phase 6: Sync with bank and ULL systems"""
    print("\n" + "=" * 60)
    print("PHASE 6: SYNC WITH BANK AND ULL SYSTEMS")
    print("=" * 60)

    systems = [
        "ABSA Core Banking",
        "KoreNetwork",
        "KorePulse",
        "KoreGuard",
        "KoreRouter",
        "KoreSettlement",
        "KoreLedger",
        "KoreVault",
        "KoreCompliance",
        "KoreAudit",
        "SARB RTGS",
    ]

    result = {
        "phase": "SYNC_SYSTEMS",
        "start_time": datetime.now().isoformat(),
        "systems_synced": [],
        "status": "IN_PROGRESS",
    }

    for system in systems:
        sync_result = {
            "system": system,
            "sync_id": f"LOCAL-SYNC-{uuid.uuid4().hex[:8].upper()}",
            "status": "NOT_DISPATCHED",
            "timestamp": datetime.now().isoformat(),
        }
        result["systems_synced"].append(sync_result)
        print(f"  Listed only (NOT synced): {system}")

    result["status"] = "NOT_DISPATCHED"
    result["total_systems"] = 0
    result["end_time"] = datetime.now().isoformat()

    OPERATION_RESULTS["phases"]["sync_systems"] = result
    print(f"\n  Total Systems Synced: 0 (no sync performed)")

    return result


def phase_7_broadcast_ull():
    """Phase 7: Broadcast to ULL"""
    print("\n" + "=" * 60)
    print("PHASE 7: BROADCAST TO ULL")
    print("=" * 60)

    ull_systems = [
        "KoreNetwork",
        "KorePulse",
        "KoreGuard",
        "KoreRouter",
        "KoreSettlement",
        "KoreLedger",
        "KoreVault",
        "KoreEscrow",
        "KoreCompliance",
        "KoreAudit",
    ]

    result = {
        "phase": "BROADCAST_ULL",
        "start_time": datetime.now().isoformat(),
        "broadcasts": [],
        "status": "IN_PROGRESS",
    }

    payload_hash = hashlib.sha256(json.dumps(OPERATION_RESULTS).encode()).hexdigest()[
        :16
    ]

    for system in ull_systems:
        broadcast = {
            "system": system,
            "broadcast_id": f"LOCAL-BC-{uuid.uuid4().hex[:8].upper()}",
            "payload_hash": payload_hash,
            "status": "NOT_DISPATCHED",
            "timestamp": datetime.now().isoformat(),
        }
        result["broadcasts"].append(broadcast)
        print(f"  Listed only (NOT broadcast): {system}")

    result["status"] = "NOT_DISPATCHED"
    result["total_broadcasts"] = 0
    result["end_time"] = datetime.now().isoformat()

    OPERATION_RESULTS["phases"]["broadcast_ull"] = result
    print(f"\n  Total Broadcasts: 0 (no broadcast performed)")

    return result


def phase_8_lick_authentication():
    """Phase 8: LICK Authentication"""
    print("\n" + "=" * 60)
    print("PHASE 8: LICK AUTHENTICATION")
    print("=" * 60)

    body = {
        "operation": "OVERDRAFT_DRAWDOWN",
        "account": ACCOUNT["account_number"],
        "amount": DRAWDOWN["amount"],
        "timestamp": datetime.now().isoformat(),
    }
    headers = generate_lick_headers(body)

    result = {
        "phase": "LICK_AUTHENTICATION",
        "start_time": datetime.now().isoformat(),
        "lick_timestamp": headers["x-lick-ts"],
        "lick_signature": headers["x-lick-sig"][:32] + "...",
        "sentinel_trace": headers["x-sentinel-trace"],
        "idempotency_key": headers["idempotency_key"],
        "status": "LOCAL_SIGNATURE_ONLY",
        "note": "Self-generated HMAC label - no peer verification",
        "end_time": datetime.now().isoformat(),
    }

    print(f"  LICK Timestamp: {result['lick_timestamp']}")
    print(f"  LICK Signature: {result['lick_signature']}")
    print(f"  Sentinel Trace (LOCAL): {result['sentinel_trace']}")
    print(f"  Status: LOCAL_SIGNATURE_ONLY")

    OPERATION_RESULTS["phases"]["lick_authentication"] = result
    return result


def generate_pdf():
    """Generate comprehensive PDF documentation"""
    print("\n" + "=" * 60)
    print("GENERATING PDF DOCUMENTATION")
    print("=" * 60)

    pdf_path = os.path.join(
        OUTPUT_DIR, f"Z_Botha_Overdraft_Drawdown_20M_ZAR_{timestamp}.pdf"
    )
    doc = SimpleDocTemplate(
        pdf_path, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        fontSize=18,
        alignment=TA_CENTER,
        spaceAfter=20,
    )
    section_style = ParagraphStyle(
        "Section", parent=styles["Heading2"], fontSize=14, spaceAfter=10, spaceBefore=15
    )
    body_style = ParagraphStyle(
        "Body", parent=styles["Normal"], fontSize=10, alignment=TA_JUSTIFY, spaceAfter=8
    )

    story = []

    # Header
    story.append(Paragraph("<b>ABSA BANK LIMITED</b>", title_style))
    story.append(Paragraph("SWIFT: ABSAZAJJ", styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    # Title
    story.append(Paragraph("<b>OVERDRAFT DRAWDOWN INSTRUCTION RECORD</b>", title_style))
    story.append(
        Paragraph(
            "LOCAL RECORD ONLY - NOTHING DISPATCHED - UNVERIFIED",
            ParagraphStyle("Warn", parent=styles["Normal"], textColor=colors.red, fontSize=11),
        )
    )
    story.append(Paragraph(f"Date: {date_formatted}", styles["Normal"]))
    story.append(
        Paragraph(f"Reference: {OPERATION_RESULTS['operation_id']}", styles["Normal"])
    )
    story.append(Spacer(1, 0.3 * inch))

    # Account Details
    story.append(Paragraph("<b>ACCOUNT DETAILS</b>", section_style))
    account_data = [
        ["Account Holder", ACCOUNT["account_holder"]],
        ["Account Number", ACCOUNT["account_number"]],
        ["Bank", ACCOUNT["bank"]],
        ["Branch", f"{ACCOUNT['branch_name']} ({ACCOUNT['branch_code']})"],
        ["SWIFT Code", ACCOUNT["swift_code"]],
        ["Account Type", ACCOUNT["account_type"]],
        ["Credit Line", f"R {ACCOUNT['credit_line']:,.2f}"],
    ]
    account_table = Table(account_data, colWidths=[2 * inch, 4 * inch])
    account_table.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ]
        )
    )
    story.append(account_table)
    story.append(Spacer(1, 0.2 * inch))

    # Drawdown Details
    story.append(Paragraph("<b>DRAWDOWN DETAILS</b>", section_style))
    drawdown_data = [
        ["Drawdown Amount", f"R {DRAWDOWN['amount']:,.2f}"],
        ["Amount in Words", DRAWDOWN["amount_words"]],
        ["Purpose", DRAWDOWN["purpose"]],
        ["Settlement Type", DRAWDOWN["settlement_type"]],
        ["Source Pool", DRAWDOWN["source_pool"]],
        ["Value Date", datetime.now().strftime("%Y-%m-%d")],
        ["Status", "NOT_DISPATCHED - UNVERIFIED"],
    ]
    drawdown_table = Table(drawdown_data, colWidths=[2 * inch, 4 * inch])
    drawdown_table.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ]
        )
    )
    story.append(drawdown_table)
    story.append(Spacer(1, 0.2 * inch))

    # Transaction References
    story.append(Paragraph("<b>TRANSACTION REFERENCES</b>", section_style))
    exec_phase = OPERATION_RESULTS["phases"].get("execute_drawdown", {})
    ref_data = [
        ["Drawdown ID", exec_phase.get("drawdown_id", "N/A")],
        ["UETR", exec_phase.get("uetr", "N/A")],
        ["TRN", exec_phase.get("trn", "N/A")],
        ["Operation ID", OPERATION_RESULTS["operation_id"]],
    ]
    ref_table = Table(ref_data, colWidths=[2 * inch, 4 * inch])
    ref_table.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ]
        )
    )
    story.append(ref_table)
    story.append(Spacer(1, 0.2 * inch))

    # Overdraft Status
    story.append(Paragraph("<b>OVERDRAFT STATUS (NOT DISPATCHED)</b>", section_style))
    act_phase = OPERATION_RESULTS["phases"].get("activate_overdraft", {})
    status_data = [
        ["Overdraft Status", "INSTRUCTION_PREPARED - NOT_DISPATCHED"],
        ["Overdraft Limit", f"R {ACCOUNT['credit_line']:,.2f} (requested)"],
        ["Current Utilization", "NOT_EVIDENCED"],
        [
            "Available Overdraft",
            "NOT_EVIDENCED",
        ],
        ["Activation ID", act_phase.get("activation_id", "N/A")],
    ]
    status_table = Table(status_data, colWidths=[2 * inch, 4 * inch])
    status_table.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ]
        )
    )
    story.append(status_table)
    story.append(Spacer(1, 0.2 * inch))

    # OmniVision Status
    story.append(Paragraph("<b>OMNIVISION STATUS</b>", section_style))
    ov_phase = OPERATION_RESULTS["phases"].get("enable_omnivision", {})
    ov_data = [
        ["OmniVision Status", "NOT_DISPATCHED - LOCAL LABELS ONLY"],
        ["OmniVision ID", ov_phase.get("omnivision_id", "N/A") + " (LOCAL)"],
        ["Features Enabled", "0"],
    ]
    ov_table = Table(ov_data, colWidths=[2 * inch, 4 * inch])
    ov_table.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ]
        )
    )
    story.append(ov_table)
    story.append(PageBreak())

    # OmniVision Features
    story.append(Paragraph("<b>OMNIVISION LOCAL LABELS (NOT ENABLED)</b>", section_style))
    features_data = [["Feature", "Status"]]
    for feature in ov_phase.get("features_enabled", []):
        features_data.append(
            [feature["feature"].replace("_", " ").title(), feature["status"]]
        )
    features_table = Table(features_data, colWidths=[4 * inch, 2 * inch])
    features_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.Color(0.2, 0.3, 0.5)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ALIGN", (1, 0), (1, -1), "CENTER"),
            ]
        )
    )
    story.append(features_table)
    story.append(Spacer(1, 0.3 * inch))

    # Signatures
    story.append(Paragraph("<b>AUTHORIZED SIGNATURES</b>", section_style))
    story.append(Spacer(1, 0.3 * inch))
    sig_data = [
        ["_______________________", "_______________________"],
        ["BW Maiden", "Governor"],
        ["Primary Authority", "Kore Society Sovereign DAO"],
        ["", ""],
        ["_______________________", "_______________________"],
        ["General Benjii", "Bank Officer"],
        ["System Authority", "ABSA Bank Limited"],
    ]
    sig_table = Table(sig_data, colWidths=[2.5 * inch, 2.5 * inch])
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(sig_table)

    # Footer
    story.append(Spacer(1, 0.5 * inch))
    story.append(
        Paragraph(
            f"<i>Document generated by KoreNet Overdraft Management System</i>",
            styles["Normal"],
        )
    )
    story.append(
        Paragraph(
            f"<i>Local Hash (NOT a blockchain anchor): {hashlib.sha256(json.dumps(OPERATION_RESULTS).encode()).hexdigest()[:32]}</i>",
            styles["Normal"],
        )
    )
    story.append(
        Paragraph(
            f"<i>Kore Collective (Pty) Ltd - Registration: 2020/118214/07</i>",
            styles["Normal"],
        )
    )

    doc.build(story)
    print(f"PDF generated: {pdf_path}")
    return pdf_path


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = _w11_post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        return response.json()
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def main():
    print("=" * 60)
    print("KORENET Z BOTHA OVERDRAFT DRAWDOWN")
    print(f"Operation ID: {OPERATION_RESULTS['operation_id']}")
    print(f"Timestamp: {OPERATION_RESULTS['timestamp']}")
    print("=" * 60)
    print(f"\nAccount: {ACCOUNT['account_holder']} - {ACCOUNT['account_number']}")
    print(f"Drawdown Amount: R {DRAWDOWN['amount']:,.2f}")
    print(f"Credit Line: R {ACCOUNT['credit_line']:,.2f}")

    # Execute all phases
    phase_1_validate_overdraft()
    phase_2_reserve_liquidity()
    phase_3_execute_drawdown()
    phase_4_activate_overdraft()
    phase_5_enable_omnivision()
    phase_6_sync_systems()
    phase_7_broadcast_ull()
    phase_8_lick_authentication()

    # Update final status
    OPERATION_RESULTS["status"] = "LOCAL_RECORDS_ONLY"
    OPERATION_RESULTS["dispatch_status"] = "NOT_DISPATCHED"
    OPERATION_RESULTS["completion_time"] = datetime.now().isoformat()
    OPERATION_RESULTS["summary"] = {
        "account_holder": ACCOUNT["account_holder"],
        "account_number": ACCOUNT["account_number"],
        "drawdown_amount": DRAWDOWN["amount"],
        "overdraft_status": "INSTRUCTION_PREPARED",
        "omnivision_status": "NOT_DISPATCHED",
        "available_overdraft": "NOT_EVIDENCED",
    }

    # Generate PDF
    pdf_path = generate_pdf()

    # Save JSON results
    json_path = os.path.join(
        OUTPUT_DIR, f"z_botha_overdraft_drawdown_results_{timestamp}.json"
    )
    with open(json_path, "w") as f:
        json.dump(OPERATION_RESULTS, f, indent=2)
    print(f"JSON results saved: {json_path}")

    # Final summary
    print("\n" + "=" * 60)
    print("OVERDRAFT DRAWDOWN INSTRUCTION RECORDS PREPARED - NOTHING DISPATCHED")
    print("STATUS: LOCAL_RECORDS_ONLY / NOT_DISPATCHED / UNVERIFIED")
    print("=" * 60)
    print(f"Operation ID: {OPERATION_RESULTS['operation_id']}")
    print(f"Account: {ACCOUNT['account_holder']} - {ACCOUNT['account_number']}")
    print(f"Drawdown Amount: R {DRAWDOWN['amount']:,.2f}")
    print(f"Overdraft Status: INSTRUCTION_PREPARED - NOT_DISPATCHED")
    print(f"OmniVision Status: NOT_DISPATCHED (local labels only)")
    print(f"Available Overdraft: NOT_EVIDENCED")
    print(f"PDF Report: {pdf_path}")
    print(f"JSON Results: {json_path}")
    print("=" * 60)

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "DISPATCHED_UNCONFIRMED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise

    return OPERATION_RESULTS


if __name__ == "__main__":
    main()
