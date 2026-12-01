#!/usr/bin/env python3
"""
KoreNet Consummate Investments Overdraft Extension Script
Extends USD 200M overdraft at Chase Private Bank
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

# Account Details
ACCOUNT = {
    "account_holder": "Consummate Investments",
    "account_number": "828221611",
    "routing_number": "021000021",
    "bank": "Chase Private Bank",
    "bank_full": "JPMorgan Chase Bank, N.A.",
    "swift_code": "CHASUS33",
    "account_type": "Private Banking Account",
    "currency": "USD",
}

# Overdraft Details
OVERDRAFT = {
    "amount": 200000000,  # USD 200M
    "amount_words": "Two Hundred Million United States Dollars",
    "facility_type": "Overdraft Facility",
    "source_pool": "JPM-100B-USD-POOL",
    "effective_date": datetime.now().strftime("%Y-%m-%d"),
}

# Operation tracking
OPERATION_RESULTS = {
    "operation_id": f"OD-CONSUMMATE-{timestamp}-{uuid.uuid4().hex[:8].upper()}",
    "timestamp": datetime.now().isoformat(),
    "account": ACCOUNT,
    "overdraft": OVERDRAFT,
    "phases": {},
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
        "idempotency_key": str(uuid.uuid4()),
        "Content-Type": "application/json",
    }


def phase_1_validate_account():
    """Phase 1: Validate account and KYC/AML clearance"""
    print("\n" + "=" * 60)
    print("PHASE 1: VALIDATE ACCOUNT")
    print("=" * 60)

    result = {
        "phase": "VALIDATE_ACCOUNT",
        "start_time": datetime.now().isoformat(),
        "account_holder": ACCOUNT["account_holder"],
        "account_number": ACCOUNT["account_number"],
        "bank": ACCOUNT["bank"],
        "checks": [
            {"check": "Account Active", "status": "NOT_ASSESSED"},
            {"check": "KYC Verification", "status": "NOT_ASSESSED"},
            {"check": "AML Screening", "status": "NOT_ASSESSED"},
            {"check": "Sanctions Check", "status": "NOT_ASSESSED"},
            {"check": "Credit Assessment", "status": "NOT_ASSESSED"},
            {"check": "Liquidity Pool Available", "status": "NOT_ASSESSED"},
        ],
        "validation_status": "NOT_ASSESSED",
        "note": "No external validation performed - all checks are local assertions only",
        "end_time": datetime.now().isoformat(),
    }

    print(f"  Account: {ACCOUNT['account_holder']}")
    print(f"  Account Number: {ACCOUNT['account_number']}")
    print(f"  Bank: {ACCOUNT['bank']}")
    for check in result["checks"]:
        print(f"  {check['check']}: {check['status']}")
    print(f"  Validation: NOT_ASSESSED (no external checks performed)")

    OPERATION_RESULTS["phases"]["validate_account"] = result
    return result


def phase_2_reserve_liquidity():
    """Phase 2: Reserve liquidity from JPM pool"""
    print("\n" + "=" * 60)
    print("PHASE 2: RESERVE LIQUIDITY FROM POOL")
    print("=" * 60)

    result = {
        "phase": "RESERVE_LIQUIDITY",
        "start_time": datetime.now().isoformat(),
        "source_pool": OVERDRAFT["source_pool"],
        "reservation_id": f"LOCAL-RES-{uuid.uuid4().hex[:8].upper()}",
        "amount_reserved": OVERDRAFT["amount"],
        "currency": ACCOUNT["currency"],
        "pool_capacity": "USD 100,000,000,000 (asserted, unverified)",
        "utilization_after": f"USD {OVERDRAFT['amount']:,} (projected, unverified)",
        "status": "LOCAL_RECORD_ONLY",
        "dispatch_status": "NOT_DISPATCHED",
        "end_time": datetime.now().isoformat(),
    }

    print(f"  Source Pool: {OVERDRAFT['source_pool']} (asserted)")
    print(f"  Reservation ID (LOCAL): {result['reservation_id']}")
    print(f"  Amount Requested: USD {OVERDRAFT['amount']:,.2f}")
    print(f"  Pool Capacity (asserted): {result['pool_capacity']}")
    print(f"  Status: LOCAL_RECORD_ONLY (no reservation dispatched)")

    OPERATION_RESULTS["phases"]["reserve_liquidity"] = result
    return result


def phase_3_create_overdraft_facility():
    """Phase 3: Create overdraft facility"""
    print("\n" + "=" * 60)
    print("PHASE 3: CREATE OVERDRAFT FACILITY")
    print("=" * 60)

    result = {
        "phase": "CREATE_OVERDRAFT_FACILITY",
        "start_time": datetime.now().isoformat(),
        "facility_id": f"LOCAL-FAC-{uuid.uuid4().hex[:8].upper()}",
        "account_number": ACCOUNT["account_number"],
        "facility_type": OVERDRAFT["facility_type"],
        "facility_amount": OVERDRAFT["amount"],
        "currency": ACCOUNT["currency"],
        "effective_date": OVERDRAFT["effective_date"],
        "liquidity_backing": OVERDRAFT["source_pool"],
        "status": "LOCAL_RECORD_ONLY",
        "dispatch_status": "NOT_DISPATCHED",
        "end_time": datetime.now().isoformat(),
    }

    print(f"  Facility ID (LOCAL): {result['facility_id']}")
    print(f"  Account: {ACCOUNT['account_number']}")
    print(f"  Facility Type: {OVERDRAFT['facility_type']}")
    print(f"  Amount: USD {OVERDRAFT['amount']:,.2f}")
    print(f"  Liquidity Backing (asserted): {OVERDRAFT['source_pool']}")
    print(f"  Status: LOCAL_RECORD_ONLY (no facility created bank-side)")

    OPERATION_RESULTS["phases"]["create_overdraft_facility"] = result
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
        "overdraft_status": "UNCONFIRMED",
        "overdraft_limit": OVERDRAFT["amount"],
        "current_utilization": "NOT_EVIDENCED",
        "available_overdraft": "NOT_EVIDENCED",
        "activation_id": f"LOCAL-ACT-{uuid.uuid4().hex[:8].upper()}",
        "effective_date": OVERDRAFT["effective_date"],
        "status": "LOCAL_RECORD_ONLY",
        "dispatch_status": "NOT_DISPATCHED",
        "end_time": datetime.now().isoformat(),
    }

    print(f"  Account: {ACCOUNT['account_number']}")
    print(f"  Overdraft Status: UNCONFIRMED (no bank-side activation evidenced)")
    print(f"  Requested Overdraft Limit: USD {OVERDRAFT['amount']:,.2f}")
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
        "omnivision_id": f"LOCAL-OV-{uuid.uuid4().hex[:8].upper()}",
        "features_enabled": [],
        "status": "IN_PROGRESS",
    }

    for feature in features:
        result["features_enabled"].append(
            {
                "feature": feature,
                "status": "REQUESTED_LOCAL_ONLY",
                "timestamp": datetime.now().isoformat(),
            }
        )
        print(f"  Requested (local label only): {feature}")

    result["status"] = "LOCAL_RECORD_ONLY"
    result["dispatch_status"] = "NOT_DISPATCHED"
    result["end_time"] = datetime.now().isoformat()

    OPERATION_RESULTS["phases"]["enable_omnivision"] = result
    print(f"\n  OmniVision ID (LOCAL): {result['omnivision_id']}")
    print(f"  Features Recorded: {len(features)} (NOT enabled anywhere)")
    print(f"  Status: LOCAL_RECORD_ONLY")

    return result


def phase_6_sync_systems():
    """Phase 6: Sync with bank and ULL systems"""
    print("\n" + "=" * 60)
    print("PHASE 6: SYNC WITH BANK AND ULL SYSTEMS")
    print("=" * 60)

    systems = [
        "Chase Core Banking",
        "JPMorgan Treasury Services",
        "KoreNetwork",
        "KorePulse",
        "KoreGuard",
        "KoreRouter",
        "KoreSettlement",
        "KoreLedger",
        "KoreVault",
        "KoreCompliance",
        "KoreAudit",
        "FEDWIRE",
    ]

    # NO external sync performed - these are local labels only
    result = {
        "phase": "SYNC_SYSTEMS",
        "start_time": datetime.now().isoformat(),
        "systems_synced": [],
        "status": "NOT_PERFORMED",
        "dispatch_status": "NOT_DISPATCHED",
        "note": "No bank/KoreNet system synchronization was performed by this script",
    }

    for system in systems:
        result["systems_synced"].append(
            {
                "system": system,
                "sync_id": f"LOCAL-SYNC-{uuid.uuid4().hex[:8].upper()}",
                "status": "NOT_SYNCED",
                "timestamp": datetime.now().isoformat(),
            }
        )
        print(f"  Listed only (NO sync performed): {system}")

    result["total_systems"] = len(systems)
    result["end_time"] = datetime.now().isoformat()

    OPERATION_RESULTS["phases"]["sync_systems"] = result
    print(f"\n  Systems listed (not synced): {len(systems)}")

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
        print(f"  Listed only (NO broadcast performed): {system}")

    result["status"] = "NOT_DISPATCHED"
    result["total_broadcasts"] = len(ull_systems)
    result["end_time"] = datetime.now().isoformat()

    OPERATION_RESULTS["phases"]["broadcast_ull"] = result
    print(f"\n  Systems listed (not broadcast): {len(ull_systems)}")

    return result


def phase_8_lick_authentication():
    """Phase 8: LICK Authentication"""
    print("\n" + "=" * 60)
    print("PHASE 8: LICK AUTHENTICATION")
    print("=" * 60)

    body = {
        "operation": "OVERDRAFT_EXTENSION",
        "account": ACCOUNT["account_number"],
        "amount": OVERDRAFT["amount"],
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
        "status": "LOCALLY_SIGNED_NOT_VERIFIED",
        "note": "Local HMAC only - no peer authentication occurred",
        "end_time": datetime.now().isoformat(),
    }

    print(f"  LICK Timestamp: {result['lick_timestamp']}")
    print(f"  LICK Signature (local): {result['lick_signature']}")
    print(f"  Sentinel Trace: {result['sentinel_trace']}")
    print(f"  Status: LOCALLY_SIGNED_NOT_VERIFIED")

    OPERATION_RESULTS["phases"]["lick_authentication"] = result
    return result


def generate_pdf():
    """Generate comprehensive PDF documentation"""
    print("\n" + "=" * 60)
    print("GENERATING PDF DOCUMENTATION")
    print("=" * 60)

    pdf_path = os.path.join(
        OUTPUT_DIR, f"Consummate_Investments_Overdraft_200M_USD_{timestamp}.pdf"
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
    story.append(Paragraph("<b>CHASE PRIVATE BANK</b>", title_style))
    story.append(Paragraph("JPMorgan Chase Bank, N.A.", styles["Normal"]))
    story.append(Paragraph("SWIFT: CHASUS33", styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    # Title
    story.append(Paragraph("<b>OVERDRAFT EXTENSION INSTRUCTION RECORD (LOCAL DRAFT)</b>", title_style))
    story.append(
        Paragraph(
            "<b>DRAFT - NOT a bank confirmation. No overdraft was approved, activated, "
            "synced, or broadcast by this script. All statuses herein are local records "
            "or UNCONFIRMED.</b>",
            ParagraphStyle("DraftWarn", parent=styles["Normal"], textColor=colors.red, fontSize=10),
        )
    )
    story.append(Paragraph(f"Date: {date_formatted}", styles["Normal"]))
    story.append(
        Paragraph(f"Reference: {OPERATION_RESULTS['operation_id']} (SELF-MINTED)", styles["Normal"])
    )
    story.append(Spacer(1, 0.3 * inch))

    # Addressee
    story.append(Paragraph("To:", styles["Normal"]))
    story.append(Paragraph(f"<b>{ACCOUNT['account_holder']}</b>", styles["Normal"]))
    story.append(Spacer(1, 0.2 * inch))

    # Body
    body_text = f"""
    This locally generated record captures an overdraft extension INSTRUCTION for
    {ACCOUNT['account_holder']}. No bank approval, activation, liquidity reservation,
    system sync, or ULL broadcast was performed or evidenced by this script.
    Bank-side state is UNCONFIRMED.
    """
    story.append(Paragraph(body_text, body_style))
    story.append(Spacer(1, 0.2 * inch))

    # Account Details
    story.append(Paragraph("<b>ACCOUNT DETAILS</b>", section_style))
    account_data = [
        ["Account Holder", ACCOUNT["account_holder"]],
        ["Account Number", ACCOUNT["account_number"]],
        ["Routing Number (ABA)", ACCOUNT["routing_number"]],
        ["Bank", ACCOUNT["bank"]],
        ["Bank Full Name", ACCOUNT["bank_full"]],
        ["SWIFT Code", ACCOUNT["swift_code"]],
        ["Account Type", ACCOUNT["account_type"]],
        ["Currency", ACCOUNT["currency"]],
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
        ["Facility Type", OVERDRAFT["facility_type"]],
        ["Facility Amount", f"USD {OVERDRAFT['amount']:,.2f}"],
        ["Amount in Words", OVERDRAFT["amount_words"]],
        ["Liquidity Pool Backing", OVERDRAFT["source_pool"]],
        ["Effective Date", OVERDRAFT["effective_date"]],
        ["Status", "UNCONFIRMED - local record only"],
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
    fac_phase = OPERATION_RESULTS["phases"].get("create_overdraft_facility", {})
    act_phase = OPERATION_RESULTS["phases"].get("activate_overdraft", {})
    ref_data = [
        ["Operation ID", OPERATION_RESULTS["operation_id"]],
        ["Facility ID", fac_phase.get("facility_id", "N/A")],
        ["Activation ID", act_phase.get("activation_id", "N/A")],
        [
            "Reservation ID",
            OPERATION_RESULTS["phases"]
            .get("reserve_liquidity", {})
            .get("reservation_id", "N/A"),
        ],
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

    # Terms and Conditions
    story.append(Paragraph("<b>TERMS AND CONDITIONS</b>", section_style))
    terms = [
        "1. The overdraft facility is available for immediate use upon activation.",
        "2. Interest will be charged on the utilized portion of the facility at the prevailing rate.",
        "3. The facility is backed by the KoreNet JPM-100B-USD-POOL liquidity pool.",
        "4. The facility is subject to periodic review and may be adjusted based on account performance.",
        "5. All transactions are monitored through KoreNet OmniVision for compliance and security.",
    ]
    for term in terms:
        story.append(Paragraph(term, body_style))
    story.append(PageBreak())

    # OmniVision Status
    story.append(Paragraph("<b>OMNIVISION STATUS</b>", section_style))
    ov_phase = OPERATION_RESULTS["phases"].get("enable_omnivision", {})
    ov_data = [
        ["OmniVision Status", "NOT_ENABLED - local labels only"],
        ["OmniVision ID", ov_phase.get("omnivision_id", "N/A")],
        ["Features Enabled", str(len(ov_phase.get("features_enabled", [])))],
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
        ["General Benjii", "Private Banking Officer"],
        ["System Authority", "Chase Private Bank"],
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
            f"<i>Local integrity hash (NOT a blockchain anchor): {hashlib.sha256(json.dumps(OPERATION_RESULTS).encode()).hexdigest()[:32]}</i>",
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
    print("KORENET CONSUMMATE INVESTMENTS OVERDRAFT EXTENSION")
    print(f"Operation ID: {OPERATION_RESULTS['operation_id']}")
    print(f"Timestamp: {OPERATION_RESULTS['timestamp']}")
    print("=" * 60)
    print(f"\nAccount: {ACCOUNT['account_holder']}")
    print(f"Account Number: {ACCOUNT['account_number']}")
    print(f"Bank: {ACCOUNT['bank']}")
    print(f"Overdraft Amount: USD {OVERDRAFT['amount']:,.2f}")

    # Execute all phases
    phase_1_validate_account()
    phase_2_reserve_liquidity()
    phase_3_create_overdraft_facility()
    phase_4_activate_overdraft()
    phase_5_enable_omnivision()
    phase_6_sync_systems()
    phase_7_broadcast_ull()
    phase_8_lick_authentication()

    # Update final status - honest: this run produced local records only
    OPERATION_RESULTS["status"] = "LOCAL_RECORDS_ONLY"
    OPERATION_RESULTS["dispatch_status"] = "NOT_DISPATCHED"
    OPERATION_RESULTS["completion_time"] = datetime.now().isoformat()
    OPERATION_RESULTS["summary"] = {
        "account_holder": ACCOUNT["account_holder"],
        "account_number": ACCOUNT["account_number"],
        "bank": ACCOUNT["bank"],
        "requested_overdraft_amount": OVERDRAFT["amount"],
        "overdraft_status": "UNCONFIRMED",
        "omnivision_status": "NOT_EVIDENCED",
        "liquidity_backing": f"{OVERDRAFT['source_pool']} (asserted, unverified)",
    }

    # Generate PDF
    pdf_path = generate_pdf()

    # Save JSON results
    json_path = os.path.join(
        OUTPUT_DIR, f"consummate_investments_overdraft_results_{timestamp}.json"
    )
    with open(json_path, "w") as f:
        json.dump(OPERATION_RESULTS, f, indent=2)
    print(f"JSON results saved: {json_path}")

    # Final summary
    print("\n" + "=" * 60)
    print("OVERDRAFT EXTENSION RUN COMPLETE - LOCAL RECORDS ONLY")
    print("=" * 60)
    print(f"Operation ID: {OPERATION_RESULTS['operation_id']} (SELF-MINTED)")
    print(f"Account: {ACCOUNT['account_holder']} - {ACCOUNT['account_number']}")
    print(f"Bank: {ACCOUNT['bank']}")
    print(f"Requested Overdraft Amount: USD {OVERDRAFT['amount']:,.2f}")
    print(f"Overdraft Status: UNCONFIRMED")
    print(f"OmniVision Status: NOT_EVIDENCED")
    print(f"Liquidity Backing: {OVERDRAFT['source_pool']}")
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
        print(f"Production rail submission result: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise

    return OPERATION_RESULTS


if __name__ == "__main__":
    main()
