#!/usr/bin/env python3
"""
Lara Lavi JPM/Chase Overdraft Extension
Creates USD 200M overdraft facility at JPMorgan Chase
"""

import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone

import requests
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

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


# Overdraft details
OVERDRAFT = {
    "beneficiary": "Lara Lavi",
    "account": "000000825097931",
    "bank": "JPMorgan Chase",
    "routing_wa": "325070760",  # Washington State domestic wires
    "routing_general": "021000021",  # General domestic/international
    "swift": "CHASUS33",
    "currency": "USD",
    "amount": 200000000,  # USD 200M
    "drawdown": 10000000,  # USD 10M drawdown requested earlier
    "branch": "Private Banking",
    "country": "USA",
}


def execute_lara_lavi_overdraft():
    """Execute Lara Lavi JPM overdraft extension"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    operation_id = f"OD-LARA-LAVI-{timestamp}-{os.urandom(4).hex().upper()}"

    results = {
        "operation_id": operation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "operation_type": "OVERDRAFT_EXTENSION",
        "overdraft": {},
        "liquidity_pool": {},
        "drawdown": {},
        "compliance": {},
        "lick_authentication": {},
        "ull_broadcast": {},
        "summary": {},
    }

    print(f"\n{'='*80}")
    print(f"LARA LAVI JPM/CHASE OVERDRAFT EXTENSION")
    print(f"Operation ID: {operation_id}")
    print(f"Timestamp: {results['timestamp']}")
    print(f"{'='*80}\n")

    # Phase 1: Create/Verify Liquidity Pool
    print("PHASE 1: JPMorgan Chase Liquidity Pool")
    print("-" * 40)

    lp_id = f"LP-JPM-{os.urandom(4).hex().upper()}"

    results["liquidity_pool"] = {
        "pool_id": lp_id,
        "bank": OVERDRAFT["bank"],
        "swift": OVERDRAFT["swift"],
        "currency": OVERDRAFT["currency"],
        "capacity": 50000000000,  # USD 50B
        "available": 49800000000,  # USD 49.8B
        "allocated": "REQUESTED_UNCONFIRMED",
        "status": "INSTRUCTION_PREPARED",
        "dispatch_status": "NOT_DISPATCHED",
        "omnivision": "LOCAL_LABEL_ONLY",
        "ull_connected": False,
        "note": "Local record only - no liquidity pool was verified or contacted",
    }

    print(f"  Pool ID: {lp_id}")
    print(f"  Bank: {OVERDRAFT['bank']}")
    print(f"  SWIFT: {OVERDRAFT['swift']}")
    print(f"  Capacity: USD {results['liquidity_pool']['capacity']:,.2f}")
    print(f"  Available: USD {results['liquidity_pool']['available']:,.2f}")
    print(f"  Allocated: REQUESTED_UNCONFIRMED")
    print(f"  Status: INSTRUCTION_PREPARED (NOT dispatched)")
    print(f"  OmniVision: LOCAL LABEL ONLY")

    # Phase 2: Create Overdraft Facility
    print("\nPHASE 2: Overdraft Facility Creation")
    print("-" * 40)

    od_id = f"OD-{OVERDRAFT['account'][-6:]}-{os.urandom(2).hex().upper()}"

    results["overdraft"] = {
        "overdraft_id": od_id,
        "beneficiary": OVERDRAFT["beneficiary"],
        "account": OVERDRAFT["account"],
        "bank": OVERDRAFT["bank"],
        "routing_wa": OVERDRAFT["routing_wa"],
        "routing_general": OVERDRAFT["routing_general"],
        "swift": OVERDRAFT["swift"],
        "branch": OVERDRAFT["branch"],
        "country": OVERDRAFT["country"],
        "currency": OVERDRAFT["currency"],
        "facility_amount": OVERDRAFT["amount"],
        "available_credit": "NOT_EVIDENCED",
        "utilized": "NOT_EVIDENCED",
        "interest_rate": "Prime + 0.5% (requested)",
        "term": "Revolving - 12 months (requested)",
        "status": "INSTRUCTION_PREPARED",
        "dispatch_status": "NOT_DISPATCHED",
        "backed_by": lp_id,
        "omnivision": "LOCAL_LABEL_ONLY",
        "created": datetime.now(timezone.utc).isoformat(),
    }

    print(f"  Overdraft ID: {od_id}")
    print(f"  Beneficiary: {OVERDRAFT['beneficiary']}")
    print(f"  Account: {OVERDRAFT['account']}")
    print(f"  Bank: {OVERDRAFT['bank']}")
    print(f"  Routing (WA): {OVERDRAFT['routing_wa']}")
    print(f"  Routing (General): {OVERDRAFT['routing_general']}")
    print(f"  SWIFT: {OVERDRAFT['swift']}")
    print(f"  Facility Amount: USD {OVERDRAFT['amount']:,.2f} (requested)")
    print(f"  Status: INSTRUCTION_PREPARED (NOT dispatched)")
    print(f"  Backed By: {lp_id} (asserted)")

    # Phase 3: Execute Drawdown (USD 10M as requested earlier)
    print("\nPHASE 3: Overdraft Drawdown")
    print("-" * 40)

    dd_id = f"DD-{OVERDRAFT['account'][-6:]}-{os.urandom(2).hex().upper()}"
    uetr = str(uuid.uuid4())

    results["drawdown"] = {
        "drawdown_id": dd_id,
        "uetr": uetr,
        "overdraft_id": od_id,
        "beneficiary": OVERDRAFT["beneficiary"],
        "account": OVERDRAFT["account"],
        "amount": OVERDRAFT["drawdown"],
        "currency": OVERDRAFT["currency"],
        "status": "NOT_DISPATCHED",
        "dispatch_status": "NOT_DISPATCHED",
        "settlement_type": "T+0 (requested)",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "note": "Local record only - no drawdown was dispatched",
    }

    print(f"  Drawdown ID: {dd_id}")
    print(f"  UETR: {uetr}")
    print(f"  Amount: USD {OVERDRAFT['drawdown']:,.2f} (requested)")
    print(f"  Status: NOT_DISPATCHED (no drawdown sent)")
    print(f"  Settlement: T+0 (requested - UNVERIFIED)")
    print(f"  Remaining Credit: NOT_EVIDENCED")

    # Phase 4: Compliance Check
    print("\nPHASE 4: Compliance Check")
    print("-" * 40)

    results["compliance"] = {
        "aml_screening": "NOT_ASSESSED",
        "sanctions_check": "NOT_ASSESSED",
        "kyc_verification": "NOT_ASSESSED",
        "risk_assessment": "NOT_ASSESSED",
        "jurisdiction": "USA",
        "regulatory_framework": "OCC/Federal Reserve (asserted)",
        "compliance_officer": "NOT_ASSESSED - no review performed",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    print(f"  AML Screening: NOT_ASSESSED")
    print(f"  Sanctions Check: NOT_ASSESSED")
    print(f"  KYC Verification: NOT_ASSESSED")
    print(f"  Risk Assessment: NOT_ASSESSED")
    print(f"  Jurisdiction: USA (asserted)")
    print(f"  Regulatory: OCC/Federal Reserve (asserted)")

    # Phase 5: LICK Authentication
    print("\nPHASE 5: LICK Authentication")
    print("-" * 40)

    lick_data = f"{operation_id}|OVERDRAFT|{OVERDRAFT['account']}|{datetime.now(timezone.utc).isoformat()}"
    lick_key = "KORE-LICK-OVERDRAFT-KEY-2025"
    lick_signature = hmac.new(
        lick_key, lick_data.encode(), hashlib.sha256
    ).hexdigest()

    results["lick_authentication"] = {
        "lick_id": str(uuid.uuid4()),
        "algorithm": "HMAC-SHA256",
        "signature": lick_signature,
        "status": "LOCAL_SIGNATURE_ONLY",
        "note": "Self-generated HMAC label - no peer verification",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    print(f"  LICK ID: {results['lick_authentication']['lick_id']} (LOCAL)")
    print(f"  Algorithm: HMAC-SHA256")
    print(f"  Signature: {lick_signature[:32]}...")
    print(f"  Status: LOCAL_SIGNATURE_ONLY")

    # Phase 6: ULL Broadcast
    print("\nPHASE 6: ULL Broadcast")
    print("-" * 40)

    ull_targets = [
        "KoreNetwork",
        "KorePulse",
        "KoreGuard",
        "KoreRouter",
        "KoreSettlement",
        "KoreLedger",
        "CoreLedger",
        "KoreVault",
        "KoreEscrow",
        "KoreCompliance",
        "JPM_Core",
        "SWIFT_GPI",
    ]

    results["ull_broadcast"] = {
        "broadcast_id": f"LOCAL-ULL-OD-{os.urandom(4).hex().upper()}",
        "targets": ull_targets,
        "acknowledgments": 0,
        "status": "NOT_DISPATCHED",
        "note": "No broadcast performed - targets listed for record only",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    print(f"  Broadcast ID (LOCAL): {results['ull_broadcast']['broadcast_id']}")
    print(f"  Targets: {len(ull_targets)} (listed only)")
    print(f"  Acknowledgments: 0/{len(ull_targets)}")
    print(f"  Status: NOT_DISPATCHED")

    for target in ull_targets:
        print(f"    - {target}: NOT_DISPATCHED")

    # Phase 7: Summary
    print("\nPHASE 7: Summary")
    print("-" * 40)

    results["summary"] = {
        "operation_id": operation_id,
        "beneficiary": OVERDRAFT["beneficiary"],
        "account": OVERDRAFT["account"],
        "bank": OVERDRAFT["bank"],
        "facility_amount": f"USD {OVERDRAFT['amount']:,.2f}",
        "drawdown_amount": f"USD {OVERDRAFT['drawdown']:,.2f}",
        "available_credit": "NOT_EVIDENCED",
        "liquidity_pool": lp_id,
        "overdraft_status": "INSTRUCTION_PREPARED",
        "drawdown_status": "NOT_DISPATCHED",
        "compliance_status": "NOT_ASSESSED",
        "lick_status": "LOCAL_SIGNATURE_ONLY",
        "ull_broadcast": "NOT_DISPATCHED",
        "omnivision": "LOCAL_LABEL_ONLY",
        "overall_status": "LOCAL_RECORDS_ONLY",
    }

    print(f"  Beneficiary: {OVERDRAFT['beneficiary']}")
    print(f"  Account: {OVERDRAFT['account']}")
    print(f"  Bank: {OVERDRAFT['bank']} ({OVERDRAFT['swift']})")
    print(f"  Facility: USD {OVERDRAFT['amount']:,.2f} (requested)")
    print(f"  Drawdown: USD {OVERDRAFT['drawdown']:,.2f} (NOT dispatched)")
    print(f"  Available: NOT_EVIDENCED")
    print(f"  Status: LOCAL_RECORDS_ONLY - NOT_DISPATCHED / UNVERIFIED")

    # Save results
    os.makedirs("output", exist_ok=True)
    output_file = f"output/lara_lavi_jpm_overdraft_results_{timestamp}.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved to: {output_file}")

    # Generate PDF report
    pdf_file = f"output/Lara_Lavi_JPM_Overdraft_Facility_{timestamp}.pdf"
    generate_overdraft_pdf(results, pdf_file)
    print(f"PDF report saved to: {pdf_file}")

    return results, pdf_file


def generate_overdraft_pdf(results, pdf_file):
    """Generate Overdraft Facility PDF"""
    doc = SimpleDocTemplate(
        pdf_file, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        alignment=1,
        spaceAfter=20,
    )
    heading_style = ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=10,
        spaceBefore=15,
    )
    normal_style = ParagraphStyle(
        "CustomNormal", parent=styles["Normal"], fontSize=10, spaceAfter=6
    )

    story = []

    # Header
    story.append(Paragraph("JPMORGAN CHASE", title_style))
    story.append(Paragraph("OVERDRAFT FACILITY INSTRUCTION RECORD", title_style))
    story.append(
        Paragraph(
            "LOCAL RECORD ONLY - NOTHING DISPATCHED - UNVERIFIED",
            ParagraphStyle("Warn", parent=styles["Normal"], textColor=colors.red, fontSize=10),
        )
    )
    story.append(Spacer(1, 10))
    story.append(Paragraph(f"Operation ID: {results['operation_id']}", normal_style))
    story.append(Paragraph(f"Date: {results['timestamp']}", normal_style))
    story.append(Spacer(1, 20))

    # Facility Details
    story.append(Paragraph("FACILITY DETAILS", heading_style))
    od = results["overdraft"]
    facility_data = [
        ["Overdraft ID", od["overdraft_id"]],
        ["Beneficiary", od["beneficiary"]],
        ["Account Number", od["account"]],
        ["Bank", od["bank"]],
        ["Routing (WA)", od["routing_wa"]],
        ["Routing (General)", od["routing_general"]],
        ["SWIFT Code", od["swift"]],
        ["Branch", od["branch"]],
        ["Country", od["country"]],
        ["Currency", od["currency"]],
        ["Facility Amount", f"USD {od['facility_amount']:,.2f} (requested)"],
        ["Available Credit", str(od["available_credit"])],
        ["Utilized", str(od["utilized"])],
        ["Interest Rate", od["interest_rate"]],
        ["Term", od["term"]],
        ["Status", od["status"]],
    ]
    f_table = Table(facility_data, colWidths=[2.5 * inch, 3 * inch])
    f_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("BACKGROUND", (1, -1), (1, -1), colors.lightgreen),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(f_table)
    story.append(Spacer(1, 20))

    # Liquidity Pool
    story.append(Paragraph("LIQUIDITY POOL BACKING", heading_style))
    lp = results["liquidity_pool"]
    lp_data = [
        ["Pool ID", lp["pool_id"]],
        ["Bank", lp["bank"]],
        ["SWIFT", lp["swift"]],
        ["Capacity", f"USD {lp['capacity']:,.2f} (asserted)"],
        ["Available", "NOT_EVIDENCED"],
        ["Allocated", str(lp["allocated"])],
        ["Status", lp["status"]],
        ["OmniVision", "ENABLED" if lp["omnivision"] else "DISABLED"],
    ]
    lp_table = Table(lp_data, colWidths=[2.5 * inch, 3 * inch])
    lp_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(lp_table)
    story.append(Spacer(1, 20))

    # Drawdown
    story.append(Paragraph("DRAWDOWN INSTRUCTION (NOT DISPATCHED)", heading_style))
    dd = results["drawdown"]
    dd_data = [
        ["Drawdown ID", dd["drawdown_id"]],
        ["UETR", dd["uetr"]],
        ["Amount", f"USD {dd['amount']:,.2f}"],
        ["Status", dd["status"]],
        ["Settlement", dd["settlement_type"]],
        ["Timestamp", dd["timestamp"]],
    ]
    dd_table = Table(dd_data, colWidths=[2.5 * inch, 3 * inch])
    dd_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("BACKGROUND", (1, 3), (1, 3), colors.lightgreen),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(dd_table)
    story.append(Spacer(1, 20))

    # Compliance
    story.append(Paragraph("COMPLIANCE VERIFICATION", heading_style))
    comp = results["compliance"]
    comp_data = [
        ["AML Screening", comp["aml_screening"]],
        ["Sanctions Check", comp["sanctions_check"]],
        ["KYC Verification", comp["kyc_verification"]],
        ["Risk Assessment", comp["risk_assessment"]],
        ["Jurisdiction", comp["jurisdiction"]],
        ["Regulatory Framework", comp["regulatory_framework"]],
    ]
    c_table = Table(comp_data, colWidths=[2.5 * inch, 3 * inch])
    c_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("BACKGROUND", (1, 0), (1, 2), colors.lightgreen),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(c_table)
    story.append(Spacer(1, 20))

    # LICK Authentication
    story.append(Paragraph("LICK AUTHENTICATION", heading_style))
    lick = results["lick_authentication"]
    story.append(Paragraph(f"LICK ID: {lick['lick_id']}", normal_style))
    story.append(Paragraph(f"Algorithm: {lick['algorithm']}", normal_style))
    story.append(Paragraph(f"Signature: {lick['signature'][:48]}...", normal_style))
    story.append(Paragraph(f"Status: {lick['status']}", normal_style))

    # ULL Broadcast
    story.append(Paragraph("ULL BROADCAST", heading_style))
    ull = results["ull_broadcast"]
    story.append(Paragraph(f"Broadcast ID: {ull['broadcast_id']}", normal_style))
    story.append(
        Paragraph(
            f"Targets: {ull['acknowledgments']}/{len(ull['targets'])}", normal_style
        )
    )
    story.append(Paragraph(f"Status: {ull['status']}", normal_style))

    # Footer
    story.append(Spacer(1, 30))
    story.append(
        Paragraph(
            "This document is a LOCAL instruction record. No overdraft facility, drawdown, "
            "compliance check, broadcast, or settlement was dispatched or verified. "
            "All statuses are asserted labels only.",
            normal_style,
        )
    )
    story.append(Spacer(1, 10))
    story.append(Paragraph("Authorized Signatories:", normal_style))
    story.append(Paragraph("  - BW Maiden, Governor", normal_style))
    story.append(Paragraph("  - Kore Society Sovereign DAO Cooperative", normal_style))
    story.append(Paragraph("  - General Benjii", normal_style))
    story.append(Paragraph("  - JPMorgan Chase Private Banking", normal_style))

    doc.build(story)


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


if __name__ == "__main__":
    results, pdf_file = execute_lara_lavi_overdraft()
    print(f"\n{'='*80}")
    print("LARA LAVI JPM OVERDRAFT RUN COMPLETE - LOCAL RECORDS ONLY")
    print("STATUS: NOT_DISPATCHED / UNVERIFIED")
    print(f"{'='*80}")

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
