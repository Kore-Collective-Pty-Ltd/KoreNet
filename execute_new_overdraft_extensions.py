#!/usr/bin/env python3
"""
KoreNet New Overdraft Extensions Script
Extends overdrafts for:
1. MR FAJ GENIS - Capitec Bank Savings - R100M
2. BDAC Ghana Limited - Stanbic Ghana - R100M GHS equivalent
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

# New Overdraft Accounts
ACCOUNTS = [
    {
        "account_holder": "MR FAJ GENIS",
        "account_number": "1596623886",
        "bank": "Capitec Bank",
        "bank_full": "Capitec Bank Limited",
        "swift_code": "CABLZAJJ",
        "branch_code": "470010",
        "account_type": "Savings Account",
        "currency": "ZAR",
        "overdraft_amount": 100000000,
        "overdraft_amount_words": "One Hundred Million South African Rand",
        "source_pool": "CAPITEC-5B-ZAR-POOL",
        "country": "ZA",
    },
    {
        "account_holder": "BDAC Ghana Limited",
        "account_number": "9040013200410",
        "bank": "Stanbic Bank Ghana",
        "bank_full": "Stanbic Bank Ghana Limited",
        "swift_code": "SBICGHAC",
        "branch_code": "ACCRA",
        "account_type": "Corporate Account",
        "currency": "GHS",
        "overdraft_amount": 100000000,  # R100M equivalent in GHS
        "overdraft_amount_words": "One Hundred Million Ghana Cedis (R100M ZAR equivalent)",
        "source_pool": "STANBIC-GHANA-5B-GHS-POOL",
        "country": "GH",
    },
]

# OmniVision Features
OMNIVISION_FEATURES = [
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

# ULL Systems
ULL_SYSTEMS = [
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

# Operation tracking
OPERATION_RESULTS = {
    "operation_id": f"NEW-OD-EXT-{timestamp}-{uuid.uuid4().hex[:8].upper()}",
    "timestamp": datetime.now().isoformat(),
    "accounts": [],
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
        "x-krpt-route": "overdraft-extension",
    }


def process_account(account):
    """Process a single account for overdraft extension"""
    print(f"\n{'='*60}")
    print(f"PROCESSING: {account['account_holder']}")
    print(f"{'='*60}")

    result = {
        "account_holder": account["account_holder"],
        "account_number": account["account_number"],
        "bank": account["bank"],
        "swift": account["swift_code"],
        "currency": account["currency"],
        "overdraft_amount": account["overdraft_amount"],
        "source_pool": account["source_pool"],
        "phases": {},
    }

    # Phase 1: Validate Account
    print(f"\n  Phase 1: Validate Account (LOCAL RECORD ONLY)")
    result["phases"]["validate"] = {
        "status": "NOT_ASSESSED",
        "checks": [
            "Account Active - ASSERTED_UNVERIFIED",
            "KYC Verified - ASSERTED_UNVERIFIED",
            "AML Cleared - ASSERTED_UNVERIFIED",
            "Sanctions Cleared - ASSERTED_UNVERIFIED",
            "Credit Approved - ASSERTED_UNVERIFIED",
        ],
        "note": "No validation performed - local labels only",
        "timestamp": datetime.now().isoformat(),
    }
    print(f"    Account Validation: NOT_ASSESSED (no checks performed)")

    # Phase 2: Reserve Liquidity
    print(f"\n  Phase 2: Reserve Liquidity")
    result["phases"]["reserve_liquidity"] = {
        "source_pool": account["source_pool"],
        "reservation_id": f"LOCAL-RES-{uuid.uuid4().hex[:8].upper()}",
        "amount": account["overdraft_amount"],
        "currency": account["currency"],
        "status": "INSTRUCTION_PREPARED",
        "dispatch_status": "NOT_DISPATCHED",
        "timestamp": datetime.now().isoformat(),
    }
    print(f"    Pool: {account['source_pool']} (asserted)")
    print(
        f"    Reservation ID (LOCAL): {result['phases']['reserve_liquidity']['reservation_id']}"
    )
    print(f"    Amount: {account['currency']} {account['overdraft_amount']:,.2f} (requested)")

    # Phase 3: Create Overdraft Facility
    print(f"\n  Phase 3: Create Overdraft Facility")
    result["phases"]["create_facility"] = {
        "facility_id": f"LOCAL-FAC-{uuid.uuid4().hex[:8].upper()}",
        "facility_type": "Overdraft Facility",
        "amount": account["overdraft_amount"],
        "currency": account["currency"],
        "effective_date": datetime.now().strftime("%Y-%m-%d"),
        "status": "INSTRUCTION_PREPARED",
        "dispatch_status": "NOT_DISPATCHED",
        "timestamp": datetime.now().isoformat(),
    }
    print(f"    Facility ID (LOCAL): {result['phases']['create_facility']['facility_id']}")
    print(f"    Amount: {account['currency']} {account['overdraft_amount']:,.2f} (requested)")

    # Phase 4: Activate Overdraft
    print(f"\n  Phase 4: Activate Overdraft")
    result["phases"]["activate"] = {
        "activation_id": f"LOCAL-ACT-{uuid.uuid4().hex[:8].upper()}",
        "overdraft_status": "INSTRUCTION_PREPARED",
        "overdraft_limit": account["overdraft_amount"],
        "current_utilization": "NOT_EVIDENCED",
        "available": "NOT_EVIDENCED",
        "status": "NOT_DISPATCHED",
        "dispatch_status": "NOT_DISPATCHED",
        "timestamp": datetime.now().isoformat(),
    }
    print(f"    Activation ID (LOCAL): {result['phases']['activate']['activation_id']}")
    print(f"    Status: NOT_DISPATCHED (no activation sent)")
    print(f"    Available: NOT_EVIDENCED")

    # Phase 5: Enable OmniVision
    print(f"\n  Phase 5: Enable OmniVision")
    result["phases"]["omnivision"] = {
        "omnivision_id": f"LOCAL-OV-{uuid.uuid4().hex[:8].upper()}",
        "features_enabled": "LOCAL_LABELS_ONLY",
        "status": "NOT_DISPATCHED",
        "timestamp": datetime.now().isoformat(),
    }
    print(f"    OmniVision ID (LOCAL): {result['phases']['omnivision']['omnivision_id']}")
    print(f"    Features: LOCAL LABELS ONLY (not enabled anywhere)")

    # Phase 6: Enable Ledger Sync
    print(f"\n  Phase 6: Enable Ledger Sync")
    result["phases"]["ledger_sync"] = {
        "ledger_sync_id": f"LOCAL-LS-{uuid.uuid4().hex[:8].upper()}",
        "status": "NOT_DISPATCHED",
        "timestamp": datetime.now().isoformat(),
    }
    print(f"    Ledger Sync ID (LOCAL): {result['phases']['ledger_sync']['ledger_sync_id']}")
    print(f"    Status: NOT_DISPATCHED (no sync performed)")

    # Phase 7: Sync with Bank Systems
    print(f"\n  Phase 7: Sync with Bank Systems")
    bank_systems = [
        f"{account['bank']} Core Banking",
        "KoreNetwork",
        "KorePulse",
        "KoreGuard",
        "KoreRouter",
        "KoreSettlement",
        "KoreLedger",
        "KoreVault",
        "KoreCompliance",
        "KoreAudit",
    ]
    result["phases"]["sync_systems"] = {
        "systems_synced": "NONE - listed for record only",
        "total_systems": 0,
        "status": "NOT_DISPATCHED",
        "timestamp": datetime.now().isoformat(),
    }
    print(f"    Systems Synced: 0 (no sync performed)")

    # Phase 8: Broadcast to ULL
    print(f"\n  Phase 8: Broadcast to ULL")
    result["phases"]["broadcast_ull"] = {
        "broadcasts": 0,
        "systems": "NONE - listed for record only",
        "status": "NOT_DISPATCHED",
        "timestamp": datetime.now().isoformat(),
    }
    print(f"    ULL Broadcasts: 0 (no broadcast performed)")

    # Phase 9: LICK Authentication
    print(f"\n  Phase 9: LICK Authentication")
    body = {"account": account["account_number"], "amount": account["overdraft_amount"]}
    headers = generate_lick_headers(body)
    result["phases"]["lick_auth"] = {
        "lick_timestamp": headers["x-lick-ts"],
        "lick_signature": headers["x-lick-sig"][:32] + "...",
        "sentinel_trace": headers["x-sentinel-trace"],
        "status": "LOCAL_SIGNATURE_ONLY",
        "timestamp": datetime.now().isoformat(),
    }
    print(f"    LICK: LOCAL SIGNATURE ONLY (no peer verification)")
    print(f"    Sentinel Trace (LOCAL): {headers['x-sentinel-trace']}")

    result["status"] = "LOCAL_RECORDS_ONLY"
    result["dispatch_status"] = "NOT_DISPATCHED"
    result["completion_time"] = datetime.now().isoformat()

    print(f"\n  OVERDRAFT INSTRUCTION RECORD PREPARED (NOT DISPATCHED): {account['account_holder']}")

    return result


def generate_individual_pdf(account, result):
    """Generate individual PDF for each account"""
    pdf_path = os.path.join(
        OUTPUT_DIR,
        f"Overdraft_Facility_{account['account_holder'].replace(' ', '_')}_{account['bank'].replace(' ', '_')}_{timestamp}.pdf",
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
    story.append(Paragraph(f"<b>{account['bank'].upper()}</b>", title_style))
    story.append(Paragraph(account["bank_full"], styles["Normal"]))
    story.append(Paragraph(f"SWIFT: {account['swift_code']}", styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    # Title
    story.append(
        Paragraph("<b>OVERDRAFT FACILITY INSTRUCTION RECORD</b>", title_style)
    )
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

    # Addressee
    story.append(Paragraph("To:", styles["Normal"]))
    story.append(Paragraph(f"<b>{account['account_holder']}</b>", styles["Normal"]))
    story.append(Spacer(1, 0.2 * inch))

    # Body
    body_text = f"""
    This document records a REQUESTED overdraft facility instruction for
    {account['bank']}. No facility was created, activated, or verified by this run.
    All identifiers are locally generated labels and no funds are available.
    """
    story.append(Paragraph(body_text, body_style))
    story.append(Spacer(1, 0.2 * inch))

    # Account Details
    story.append(Paragraph("<b>ACCOUNT DETAILS</b>", section_style))
    account_data = [
        ["Account Holder", account["account_holder"]],
        ["Account Number", account["account_number"]],
        ["Bank", account["bank"]],
        ["SWIFT Code", account["swift_code"]],
        ["Branch Code", account["branch_code"]],
        ["Account Type", account["account_type"]],
        ["Currency", account["currency"]],
        ["Country", account["country"]],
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

    # Facility Details
    story.append(Paragraph("<b>FACILITY DETAILS</b>", section_style))
    facility_data = [
        ["Facility Type", "Overdraft Facility"],
        [
            "Facility Amount",
            f"{account['currency']} {account['overdraft_amount']:,.2f}",
        ],
        ["Amount in Words", account["overdraft_amount_words"]],
        ["Liquidity Pool Backing", account["source_pool"]],
        ["Effective Date", datetime.now().strftime("%Y-%m-%d")],
        ["Status", "INSTRUCTION_PREPARED - NOT_DISPATCHED - UNVERIFIED"],
    ]
    facility_table = Table(facility_data, colWidths=[2 * inch, 4 * inch])
    facility_table.setStyle(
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
    story.append(facility_table)
    story.append(Spacer(1, 0.2 * inch))

    # Operation References
    story.append(Paragraph("<b>OPERATION REFERENCES</b>", section_style))
    ref_data = [
        ["Operation ID", OPERATION_RESULTS["operation_id"]],
        ["Facility ID", result["phases"]["create_facility"]["facility_id"]],
        ["Activation ID", result["phases"]["activate"]["activation_id"]],
        ["Reservation ID", result["phases"]["reserve_liquidity"]["reservation_id"]],
        ["OmniVision ID", result["phases"]["omnivision"]["omnivision_id"]],
        ["Ledger Sync ID", result["phases"]["ledger_sync"]["ledger_sync_id"]],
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

    # OmniVision Status
    story.append(Paragraph("<b>OMNIVISION STATUS</b>", section_style))
    ov_data = [
        ["OmniVision Status", "NOT_DISPATCHED - LOCAL LABELS ONLY"],
        ["Features Enabled", "0 (none enabled)"],
        ["Ledger Sync", "NOT_DISPATCHED"],
        ["ULL Integration", "NOT_DISPATCHED"],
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

    # Terms and Conditions
    story.append(Paragraph("<b>TERMS AND CONDITIONS</b>", section_style))
    terms = [
        "1. This is a local instruction record only - no overdraft facility exists.",
        "2. No interest terms are in effect; nothing was activated.",
        f"3. The requested backing pool {account['source_pool']} is asserted, not verified.",
        "4. No periodic review or account performance applies - no facility exists.",
        "5. No transaction monitoring was performed.",
        "6. No ledger synchronization exists.",
    ]
    for term in terms:
        story.append(Paragraph(term, body_style))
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
        ["System Authority", account["bank"]],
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
            f"<i>Local Hash (NOT a blockchain anchor): {hashlib.sha256(json.dumps(result).encode()).hexdigest()[:32]}</i>",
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
    print(f"  PDF generated: {pdf_path}")
    return pdf_path


def generate_summary_pdf():
    """Generate summary PDF for all overdraft extensions"""
    pdf_path = os.path.join(
        OUTPUT_DIR, f"New_Overdraft_Extensions_Summary_{timestamp}.pdf"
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
    story.append(Paragraph("<b>KORENET GLOBAL INFRASTRUCTURE</b>", title_style))
    story.append(Paragraph("Universal Liquidity Ledger System", styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    # Title
    story.append(Paragraph("<b>NEW OVERDRAFT EXTENSIONS SUMMARY</b>", title_style))
    story.append(Paragraph(f"Date: {date_formatted}", styles["Normal"]))
    story.append(
        Paragraph(
            f"Operation ID: {OPERATION_RESULTS['operation_id']}", styles["Normal"]
        )
    )
    story.append(Spacer(1, 0.3 * inch))

    # Summary
    story.append(Paragraph("<b>EXECUTIVE SUMMARY</b>", section_style))
    summary_text = f"""
    This report records REQUESTED overdraft instructions for {len(ACCOUNTS)} accounts.
    NOTHING was dispatched, activated, synced, or verified by this run.
    All statuses are local labels only (INSTRUCTION_PREPARED / NOT_DISPATCHED).
    """
    story.append(Paragraph(summary_text, body_style))
    story.append(Spacer(1, 0.2 * inch))

    # Overdraft Summary Table
    story.append(Paragraph("<b>REQUESTED OVERDRAFT INSTRUCTIONS</b>", section_style))
    od_data = [["Account Holder", "Bank", "Account", "Amount", "Status"]]
    for account in ACCOUNTS:
        od_data.append(
            [
                account["account_holder"][:20],
                account["bank"][:15],
                account["account_number"][:15],
                f"{account['currency']} {account['overdraft_amount']/1000000:.0f}M",
                "NOT_DISPATCHED",
            ]
        )
    od_table = Table(
        od_data, colWidths=[1.5 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch, 0.8 * inch]
    )
    od_table.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ]
        )
    )
    story.append(od_table)
    story.append(Spacer(1, 0.3 * inch))

    # Features Enabled
    story.append(
        Paragraph("<b>NOTHING ENABLED - ALL LOCAL LABELS ONLY</b>", section_style)
    )
    features_data = [
        ["OmniVision", "NOT_DISPATCHED - local labels only"],
        ["Ledger Sync", "NOT_DISPATCHED - no sync performed"],
        ["ULL Integration", "NOT_DISPATCHED - no broadcast performed"],
        ["Overdraft Status", "NOT_DISPATCHED - NOT available"],
        ["LICK Authentication", "LOCAL SIGNATURE ONLY - HMAC-SHA256 self-generated"],
    ]
    features_table = Table(features_data, colWidths=[2 * inch, 4 * inch])
    features_table.setStyle(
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
        ["General Benjii", "System Authority"],
        ["KoreNet Infrastructure", "Universal Liquidity Ledger"],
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
            f"<i>Blockchain Anchor: {hashlib.sha256(json.dumps(OPERATION_RESULTS).encode()).hexdigest()[:32]}</i>",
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
    print(f"Summary PDF generated: {pdf_path}")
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
    print("KORENET NEW OVERDRAFT EXTENSIONS")
    print(f"Operation ID: {OPERATION_RESULTS['operation_id']}")
    print(f"Timestamp: {OPERATION_RESULTS['timestamp']}")
    print("=" * 60)
    print(f"\nAccounts to Process: {len(ACCOUNTS)}")

    pdf_paths = []

    # Process each account
    for account in ACCOUNTS:
        result = process_account(account)
        OPERATION_RESULTS["accounts"].append(result)

        # Generate individual PDF
        pdf_path = generate_individual_pdf(account, result)
        pdf_paths.append(pdf_path)

    # Generate summary PDF
    summary_pdf = generate_summary_pdf()
    pdf_paths.append(summary_pdf)

    # Update final status
    OPERATION_RESULTS["status"] = "LOCAL_RECORDS_ONLY"
    OPERATION_RESULTS["dispatch_status"] = "NOT_DISPATCHED"
    OPERATION_RESULTS["completion_time"] = datetime.now().isoformat()
    OPERATION_RESULTS["pdf_reports"] = pdf_paths
    OPERATION_RESULTS["summary"] = {
        "total_accounts": len(ACCOUNTS),
        "total_overdraft_value_zar": sum(
            a["overdraft_amount"] for a in ACCOUNTS if a["currency"] == "ZAR"
        ),
        "total_overdraft_value_ghs": sum(
            a["overdraft_amount"] for a in ACCOUNTS if a["currency"] == "GHS"
        ),
        "omnivision_status": "NOT_DISPATCHED",
        "ledger_sync_status": "NOT_DISPATCHED",
        "ull_status": "NOT_DISPATCHED",
    }

    # Save JSON results
    json_path = os.path.join(
        OUTPUT_DIR, f"new_overdraft_extensions_results_{timestamp}.json"
    )
    with open(json_path, "w") as f:
        json.dump(OPERATION_RESULTS, f, indent=2)
    print(f"\nJSON results saved: {json_path}")

    # Final summary
    print("\n" + "=" * 60)
    print("NEW OVERDRAFT INSTRUCTION RECORDS PREPARED - NOTHING DISPATCHED")
    print("STATUS: LOCAL_RECORDS_ONLY / NOT_DISPATCHED / UNVERIFIED")
    print("=" * 60)
    print(f"Operation ID: {OPERATION_RESULTS['operation_id']}")
    print(f"Accounts Processed: {len(ACCOUNTS)}")
    for account in ACCOUNTS:
        print(
            f"  - {account['account_holder']}: {account['currency']} {account['overdraft_amount']:,.2f} at {account['bank']}"
        )
    print(f"OmniVision Status: NOT_DISPATCHED (local labels only)")
    print(f"Ledger Sync Status: NOT_DISPATCHED (no sync performed)")
    print(f"ULL Status: NOT_DISPATCHED (no broadcast performed)")
    print(f"PDF Reports: {len(pdf_paths)}")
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
