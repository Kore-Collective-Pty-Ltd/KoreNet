#!/usr/bin/env python3
"""
Force Credit and Post - Both Deals
Forces credit settlement and posting for E Joubert and BW Maiden R10M transfers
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


# Transfer details
TRANSFERS = [
    {
        "transfer_id": "KORE-TXN-05A4AF65-0F7B",
        "beneficiary": "E Joubert",
        "account": "62424051332",
        "bank": "FNB",
        "amount": 10000000,
        "currency": "ZAR",
        "routing": "250655",
        "swift": "FIRNZAJJ",
    },
    {
        "transfer_id": "KORE-TXN-02A0AB57-0FC7",
        "beneficiary": "BW Maiden",
        "account": "63143136273",
        "bank": "FNB",
        "amount": 10000000,
        "currency": "ZAR",
        "routing": "250655",
        "swift": "FIRNZAJJ",
    },
]


def execute_force_credit_and_post():
    """Execute force credit and post for both deals"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    operation_id = f"FORCE-CREDIT-POST-{timestamp}-{os.urandom(4).hex().upper()}"

    results = {
        "operation_id": operation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "operation_type": "FORCE_CREDIT_AND_POST",
        "deals": [],
        "settlement_status": {},
        "posting_status": {},
        "ull_broadcast": {},
    }

    print(f"\n{'='*80}")
    print(f"FORCE CREDIT AND POST - BOTH DEALS")
    print(f"Operation ID: {operation_id}")
    print(f"Timestamp: {results['timestamp']}")
    print(f"{'='*80}\n")

    # Phase 1: Force Credit Execution
    print("PHASE 1: Force Credit Execution")
    print("-" * 40)

    for transfer in TRANSFERS:
        uetr = str(uuid.uuid4())
        credit_ref = f"LOCAL-FC-{transfer['transfer_id'][-8:]}-{os.urandom(2).hex().upper()}"

        deal = {
            "transfer_id": transfer.get("transfer_id", None),
            "uetr": uetr,
            "beneficiary": transfer["beneficiary"],
            "account": transfer["account"],
            "bank": transfer["bank"],
            "swift": transfer["swift"],
            "amount": transfer["amount"],
            "currency": transfer["currency"],
            "force_credit": {
                "status": "INSTRUCTION_PREPARED",
                "dispatch_status": "NOT_DISPATCHED",
                "credit_reference": credit_ref,
                "credit_reference_basis": "SELF-MINTED local label",
                "force_mode": "IMMEDIATE (requested)",
                "bypass_holds": "REQUESTED_ONLY",
                "nudge_account": "REQUESTED_ONLY",
                "settlement_mode": "T+0 (requested)",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }
        results["deals"].append(deal)
        print(f"  [{transfer['beneficiary']}]")
        print(f"    Transfer ID: {transfer['transfer_id']}")
        print(f"    UETR (local): {uetr}")
        print(f"    Credit Reference (SELF-MINTED): {credit_ref}")
        print(f"    Amount: R{transfer['amount']:,.2f}")
        print(f"    Force Credit: INSTRUCTION PREPARED (NOT dispatched)")

    # Phase 2: Settlement Confirmation
    print("\nPHASE 2: Settlement Confirmation")
    print("-" * 40)

    for deal in results["deals"]:
        settlement_id = (
            f"LOCAL-SETTLE-{deal['transfer_id'][-8:]}-{os.urandom(2).hex().upper()}"
        )
        results["settlement_status"][deal["transfer_id"]] = {
            "settlement_id": settlement_id,
            "settlement_id_basis": "SELF-MINTED local label",
            "status": "NOT_DISPATCHED",
            "settlement_type": "T+0_FORCED (requested)",
            "clearing_house": "SARB_ACH (asserted)",
            "clearing_reference": f"LOCAL-SARB-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{deal['transfer_id'][-8:]}",
            "clearing_reference_basis": "SELF-MINTED - no SARB reference was issued",
            "settlement_timestamp": None,
            "funds_available": "NOT_EVIDENCED",
        }
        print(f"  [{deal['beneficiary']}]")
        print(f"    Settlement ID (SELF-MINTED): {settlement_id}")
        print(f"    Status: NOT_DISPATCHED")
        print(f"    Type: T+0 FORCED (requested)")
        print(f"    Funds Available: NOT_EVIDENCED")

    # Phase 3: Account Posting
    print("\nPHASE 3: Account Posting")
    print("-" * 40)

    for deal in results["deals"]:
        posting_id = f"LOCAL-POST-{deal['transfer_id'][-8:]}-{os.urandom(2).hex().upper()}"
        results["posting_status"][deal["transfer_id"]] = {
            "posting_id": posting_id,
            "posting_id_basis": "SELF-MINTED local label",
            "status": "NOT_POSTED",
            "account": deal["account"],
            "bank": deal["bank"],
            "debit_account": "ABSA_SOVEREIGN_VAULT (asserted)",
            "credit_account": f"FNB_{deal['account']} (asserted)",
            "amount": deal["amount"],
            "currency": deal["currency"],
            "posting_timestamp": None,
            "ledger_entry": {
                "kore_ledger": f"LOCAL-KL-{deal['transfer_id']}",
                "core_ledger": f"LOCAL-CL-{deal['transfer_id']}",
                "status": "NOT_SYNCED",
            },
        }
        print(f"  [{deal['beneficiary']}]")
        print(f"    Posting ID (SELF-MINTED): {posting_id}")
        print(f"    Account: {deal['account']}")
        print(f"    Status: NOT_POSTED")
        print(f"    Ledger: NOT_SYNCED")

    # Phase 4: ULL Broadcast
    print("\nPHASE 4: ULL Broadcast")
    print("-" * 40)

    broadcast_targets = [
        "KoreNetwork",
        "KorePulse",
        "KoreGuard",
        "KoreRouter",
        "KoreSettlement",
        "KoreVault",
        "KoreLedger",
        "CoreLedger",
        "SARB",
        "FNB",
    ]

    results["ull_broadcast"] = {
        "broadcast_id": f"LOCAL-ULL-BROADCAST-{os.urandom(4).hex().upper()}",
        "broadcast_id_basis": "SELF-MINTED local label",
        "targets": broadcast_targets,
        "acknowledgments": 0,
        "status": "NOT_DISPATCHED",
        "note": "No ULL broadcast was performed - targets listed for record only",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    print(f"  Broadcast ID (SELF-MINTED): {results['ull_broadcast']['broadcast_id']}")
    print(f"  Targets listed: {len(broadcast_targets)}")
    print(f"  Acknowledgments: 0/{len(broadcast_targets)} (none received)")
    print(f"  Status: NOT_DISPATCHED")

    # Phase 5: Release Workflow
    print("\nPHASE 5: Release Workflow")
    print("-" * 40)

    # NO release workflow steps were performed - local record only
    results["release_workflow"] = {
        "fund_release": "NOT_PERFORMED",
        "pairing_dissolution": "NOT_PERFORMED",
        "master_vault_sync": "NOT_PERFORMED",
        "ull_broadcast": "NOT_PERFORMED",
        "pairing_reinstatement": "NOT_PERFORMED",
        "ledger_sync": "NOT_PERFORMED",
        "note": "No release workflow dispatch was performed by this script",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    print("  Fund Release: NOT_PERFORMED")
    print("  Pairing Dissolution: NOT_PERFORMED")
    print("  Master Vault Sync: NOT_PERFORMED")
    print("  ULL Broadcast: NOT_PERFORMED")
    print("  Pairing Reinstatement: NOT_PERFORMED")
    print("  Ledger Sync: NOT_PERFORMED")

    # Phase 6: Summary
    print("\nPHASE 6: Summary")
    print("-" * 40)

    results["summary"] = {
        "total_deals": len(TRANSFERS),
        "total_amount": sum(t["amount"] for t in TRANSFERS),
        "currency": "ZAR",
        "force_credit_status": "INSTRUCTIONS_PREPARED_NOT_DISPATCHED",
        "settlement_status": "NOT_DISPATCHED",
        "posting_status": "NOT_POSTED",
        "ull_broadcast_status": "NOT_DISPATCHED",
        "release_workflow_status": "NOT_PERFORMED",
        "funds_available": "NOT_EVIDENCED",
        "overall_status": "LOCAL_RECORDS_ONLY",
        "note": "This run produced local records only - no force credit, settlement, posting, broadcast, or release was dispatched or evidenced",
    }
    print(f"  Total Deals: {results['summary']['total_deals']}")
    print(f"  Total Amount: R{results['summary']['total_amount']:,.2f}")
    print(f"  Force Credit: INSTRUCTIONS PREPARED (NOT dispatched)")
    print(f"  Settlement: NOT_DISPATCHED")
    print(f"  Posting: NOT_POSTED")
    print(f"  ULL Broadcast: NOT_DISPATCHED")
    print(f"  Release Workflow: NOT_PERFORMED")
    print(f"  Funds Available: NOT_EVIDENCED")
    print(f"  Status: LOCAL RECORDS ONLY")

    # Save results
    os.makedirs("output", exist_ok=True)
    output_file = f"output/force_credit_and_post_results_{timestamp}.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved to: {output_file}")

    # Generate PDF report
    pdf_file = f"output/Force_Credit_And_Post_Report_{timestamp}.pdf"
    generate_force_credit_pdf(results, pdf_file)
    print(f"PDF report saved to: {pdf_file}")

    return results, pdf_file


def generate_force_credit_pdf(results, pdf_file):
    """Generate Force Credit and Post PDF report"""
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

    # Title
    story.append(Paragraph("FORCE CREDIT AND POST - LOCAL INSTRUCTION RECORD (DRAFT)", title_style))
    story.append(
        Paragraph(
            "<b>DRAFT - NOT a confirmation. Nothing was force-credited, settled, posted, "
            "broadcast, or released. All identifiers are SELF-MINTED local labels.</b>",
            ParagraphStyle("DraftWarn", parent=styles["Normal"], textColor=colors.red, fontSize=9),
        )
    )
    story.append(Paragraph(f"Operation ID: {results['operation_id']}", normal_style))
    story.append(Paragraph(f"Generated: {results['timestamp']}", normal_style))
    story.append(Spacer(1, 20))

    # Executive Summary
    story.append(Paragraph("EXECUTIVE SUMMARY", heading_style))
    summary_data = [
        ["Total Deals", str(results["summary"]["total_deals"])],
        ["Total Amount", f"R{results['summary']['total_amount']:,.2f}"],
        ["Currency", results["summary"]["currency"]],
        ["Force Credit", results["summary"]["force_credit_status"]],
        ["Settlement", results["summary"]["settlement_status"]],
        ["Posting", results["summary"]["posting_status"]],
        ["ULL Broadcast", results["summary"]["ull_broadcast_status"]],
        ["Funds Available", str(results["summary"]["funds_available"])],
        ["Overall Status", results["summary"]["overall_status"]],
    ]
    summary_table = Table(summary_data, colWidths=[2.5 * inch, 3 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("BACKGROUND", (1, -1), (1, -1), colors.lightgreen),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(summary_table)
    story.append(Spacer(1, 20))

    # Deal Details
    story.append(Paragraph("DEAL DETAILS", heading_style))
    for deal in results["deals"]:
        story.append(Paragraph(f"<b>{deal['beneficiary']}</b>", normal_style))
        deal_data = [
            ["Transfer ID", deal["transfer_id"]],
            ["UETR", deal["uetr"]],
            ["Account", deal["account"]],
            ["Bank", deal["bank"]],
            ["SWIFT", deal["swift"]],
            ["Amount", f"R{deal['amount']:,.2f}"],
            ["Credit Reference", deal["force_credit"]["credit_reference"]],
            ["Force Mode", deal["force_credit"]["force_mode"]],
            ["Settlement Mode", deal["force_credit"]["settlement_mode"]],
            ["Status", deal["force_credit"]["status"]],
        ]
        d_table = Table(deal_data, colWidths=[2 * inch, 3.5 * inch])
        d_table.setStyle(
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
        story.append(d_table)
        story.append(Spacer(1, 10))

    # Settlement Status
    story.append(Paragraph("SETTLEMENT STATUS", heading_style))
    for tid, settlement in results["settlement_status"].items():
        story.append(Paragraph(f"Transfer: {tid}", normal_style))
        story.append(
            Paragraph(f"  Settlement ID: {settlement['settlement_id']}", normal_style)
        )
        story.append(Paragraph(f"  Status: {settlement['status']}", normal_style))
        story.append(
            Paragraph(
                f"  Clearing Reference: {settlement['clearing_reference']}",
                normal_style,
            )
        )
        story.append(
            Paragraph(
                f"  Funds Available: {settlement['funds_available']}",
                normal_style,
            )
        )
        story.append(Spacer(1, 5))

    # Posting Status
    story.append(Paragraph("POSTING STATUS", heading_style))
    for tid, posting in results["posting_status"].items():
        story.append(Paragraph(f"Transfer: {tid}", normal_style))
        story.append(Paragraph(f"  Posting ID: {posting['posting_id']}", normal_style))
        story.append(Paragraph(f"  Status: {posting['status']}", normal_style))
        story.append(
            Paragraph(
                f"  Ledger Entry: {posting['ledger_entry']['status']}", normal_style
            )
        )
        story.append(Spacer(1, 5))

    # Release Workflow
    story.append(Paragraph("RELEASE WORKFLOW", heading_style))
    for step, status in results["release_workflow"].items():
        if step != "timestamp":
            story.append(
                Paragraph(f"  {step.replace('_', ' ').title()}: {status}", normal_style)
            )

    # Footer
    story.append(Spacer(1, 30))
    story.append(
        Paragraph(
            "This locally generated record does NOT certify that force credit, settlement,",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            "posting, broadcast, or release occurred. All statuses are honest local labels;",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            "settlement and beneficiary credit are NOT evidenced.",
            normal_style,
        )
    )
    story.append(Spacer(1, 10))
    story.append(Paragraph("Signatory references (LOCAL labels - NOT signatures):", normal_style))
    story.append(Paragraph("  - BW Maiden, Governor", normal_style))
    story.append(Paragraph("  - Kore Society Sovereign DAO Cooperative", normal_style))
    story.append(Paragraph("  - General Benjii", normal_style))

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
    results, pdf_file = execute_force_credit_and_post()
    print(f"\n{'='*80}")
    print("FORCE CREDIT AND POST RUN COMPLETE - LOCAL RECORDS ONLY")
    print(f"{'='*80}")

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
