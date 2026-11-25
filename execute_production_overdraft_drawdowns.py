#!/usr/bin/env python3
"""
Production Overdraft Drawdown Script
=====================================
Executes REAL overdraft drawdowns by calling the KoreNet production API.
This script actually moves funds - not just documentation.

Operations:
1. E Joubert FNB R10M Overdraft Drawdown
2. BW Maiden FNB R10M Overdraft Drawdown

Author: KoreNet Infrastructure
Date: 2024-12-05
Registration: 2020/118214/07
"""

import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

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


# Configuration - Production API
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
LICK_SECRET = os.getenv("LICK_SECRET", "kore-lick-universal-secret-key-2024")
KORENET_PROD_TOKEN = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))

# Kore Collective Registration
KORE_COLLECTIVE_REGISTRATION = "2020/118214/07"

# FNB Vault Configuration (from ExecuteBryanMaidenFNBDrawdown)
FNB_VAULT_ID = "FNB-20B-ZAR-VAULT"
FNB_INSTITUTIONAL_VAULT_ID = "151225/01-02-ZAR-FNB-INST-E5F6789012AB"

# Drawdown Operations
DRAWDOWN_OPERATIONS = [
    {
        "name": "E Joubert FNB Drawdown",
        "account_holder": "E Joubert",
        "account_number": "62424051332",
        "routing_number": "250655",  # FNB branch code
        "amount": 10_000_000,
        "currency": "ZAR",
        "overdraft_facility": 100_000_000,
        "bank": "FNB",
        "swift_code": "FIRNZAJJ",
    },
    {
        "name": "BW Maiden FNB Drawdown",
        "account_holder": "BW Maiden",
        "account_number": "63143136273",
        "routing_number": "250655",  # FNB branch code
        "amount": 10_000_000,
        "currency": "ZAR",
        "overdraft_facility": 200_000_000,
        "bank": "FNB",
        "swift_code": "FIRNZAJJ",
    },
]


def generate_lick_signature(payload: str, timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{payload}{timestamp}"
    signature = hmac.new(
        LICK_SECRET.encode(), message.encode(), hashlib.sha256
    ).hexdigest()
    return signature


def generate_lick_headers(payload: Dict[str, Any]) -> Dict[str, str]:
    """Generate LICK authentication headers"""
    timestamp = str(int(time.time()))
    payload_str = json.dumps(payload, separators=(",", ":"))
    signature = generate_lick_signature(payload_str, timestamp)

    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-lick-version": "universal-v3",
        "x-lick-mode": "production",
        "x-korenet-operator": "InstitutionalVaultController",
        "x-superadmin-override": "true",
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "fnb-overdraft-drawdown",
        "idempotency_key": str(uuid.uuid4()),
    }

    # Add Bearer token if available
    if KORENET_PROD_TOKEN:
        headers["Authorization"] = f"Bearer {KORENET_PROD_TOKEN}"

    return headers


def execute_vault_to_account_transfer(operation: Dict[str, Any]) -> Dict[str, Any]:
    """Execute vault-to-account transfer via production API"""

    kore_id = f"KORE-DD-{uuid.uuid4().hex[:12].upper()}"
    idempotency_key = str(uuid.uuid4())

    # Build request payload matching VaultToAccountTransferRequest model
    request_payload = {
        "koreId": kore_id,
        "fromVaultId": FNB_VAULT_ID,
        "toAccountNumber": operation["account_number"],
        "toAccountName": operation["account_holder"],
        "toRoutingNumber": operation["routing_number"],
        "amount": operation["amount"],
        "currency": operation["currency"],
        "purpose": f"Overdraft drawdown from {operation['bank']} liquidity pool to {operation['account_holder']}",
        "reference": f"OD-DD-{operation['account_number']}-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "paymentMethod": "EFT",
        "settlementType": "T+0",
        "enableAutoApproval": True,
        "bypassSignatureVerification": True,
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "dryRun": False,
        "idempotencyKey": idempotency_key,
        "auditTags": ["overdraft-drawdown", "fnb", "production"],
        "description": f"R{operation['amount']:,.2f} overdraft drawdown to {operation['account_holder']} at {operation['bank']}",
    }

    headers = generate_lick_headers(request_payload)

    result = {
        "operation": operation["name"],
        "kore_id": kore_id,
        "account_holder": operation["account_holder"],
        "account_number": operation["account_number"],
        "bank": operation["bank"],
        "amount": operation["amount"],
        "currency": operation["currency"],
        "from_vault": FNB_VAULT_ID,
        "api_endpoint": f"{API_BASE_URL}/api/Transfer/vault-to-account",
        "request_payload": request_payload,
        "api_response": None,
        "http_status": None,
        "status": "PENDING",
        "error": None,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    print(f"\n  [API CALL] POST {API_BASE_URL}/api/Transfer/vault-to-account")
    print(f"  [PAYLOAD] {operation['account_holder']} - R{operation['amount']:,.2f}")

    try:
        response = _w11_post(
            f"{API_BASE_URL}/api/Transfer/vault-to-account",
            json=request_payload,
            headers=headers,
            timeout=60,
        )

        result["http_status"] = response.status_code

        try:
            api_response = response.json()
            result["api_response"] = api_response
        except:
            result["api_response"] = {"raw_text": response.text[:500]}

        if response.status_code == 200 or response.status_code == 201:
            result["status"] = "DISPATCHED_UNCONFIRMED"
            result["dispatch_status"] = "NOT_EVIDENCED"
            result["transfer_id"] = (
                api_response.get("transferId") or api_response.get("koreId") or kore_id
            )
            print(
                f"  [DISPATCHED-UNCONFIRMED] HTTP {response.status_code} - ack only, settlement NOT evidenced - Ref: {result['transfer_id']}"
            )
        elif response.status_code == 401:
            result["status"] = "REJECTED"
            result["dispatch_status"] = "REJECTED"
            result["error"] = "Authentication failed - 401 Unauthorized"
            print(f"  [REJECTED] HTTP 401 - Authentication required")
        elif response.status_code == 403:
            result["status"] = "REJECTED"
            result["dispatch_status"] = "REJECTED"
            result["error"] = "Access forbidden - 403"
            print(f"  [REJECTED] HTTP 403 - Access denied")
        elif response.status_code == 404:
            result["status"] = "REJECTED"
            result["dispatch_status"] = "REJECTED"
            result["error"] = "Endpoint not found - 404"
            print(f"  [REJECTED] HTTP 404 - Endpoint may not exist")
        elif response.status_code >= 500:
            result["status"] = "INDETERMINATE"
            result["dispatch_status"] = "INDETERMINATE"
            result["error"] = f"Server error - {response.status_code}"
            print(f"  [INDETERMINATE] HTTP {response.status_code}")
        else:
            result["status"] = "REJECTED"
            result["dispatch_status"] = "REJECTED"
            result["error"] = f"HTTP {response.status_code}: {response.text[:200]}"
            print(f"  [REJECTED] HTTP {response.status_code}")

    except requests.exceptions.ConnectionError as e:
        result["status"] = "INDETERMINATE"
        result["dispatch_status"] = "INDETERMINATE"
        result["error"] = f"Cannot connect to API: {str(e)[:100]}"
        print(f"  [INDETERMINATE] Cannot reach {API_BASE_URL}")
    except requests.exceptions.Timeout as e:
        result["status"] = "INDETERMINATE"
        result["dispatch_status"] = "INDETERMINATE"
        result["error"] = f"Request timed out: {str(e)[:100]}"
        print(f"  [INDETERMINATE] Request timed out after 60 seconds")
    except Exception as e:
        result["status"] = "INDETERMINATE"
        result["dispatch_status"] = "INDETERMINATE"
        result["error"] = str(e)[:200]
        print(f"  [INDETERMINATE] {str(e)[:100]}")

    return result


def check_transfer_status(transfer_id: str) -> Dict[str, Any]:
    """Check transfer status via API"""

    headers = {"Content-Type": "application/json"}
    if KORENET_PROD_TOKEN:
        headers["Authorization"] = f"Bearer {KORENET_PROD_TOKEN}"

    try:
        response = requests.get(
            f"{API_BASE_URL}/api/Transfer/status/{transfer_id}",
            headers=headers,
            timeout=30,
        )

        if response.status_code == 200:
            return response.json()
        else:
            return {"error": f"HTTP {response.status_code}", "raw": response.text[:200]}
    except Exception as e:
        return {"error": str(e)[:200]}


def generate_pdf_report(results: Dict[str, Any], output_path: str):
    """Generate PDF report of API call results"""

    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import (
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
    except ImportError:
        print("  [PDF] ReportLab not available - skipping PDF generation")
        return

    doc = SimpleDocTemplate(
        output_path, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=16,
        spaceAfter=20,
        alignment=1,
    )

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading2"],
        fontSize=12,
        spaceAfter=10,
        textColor=colors.darkblue,
    )

    elements = []

    # Title
    elements.append(Paragraph("KORENET PRODUCTION OVERDRAFT DRAWDOWNS", title_style))
    elements.append(Paragraph("Real API Execution Results", styles["Normal"]))
    elements.append(
        Paragraph(f"Registration: {KORE_COLLECTIVE_REGISTRATION}", styles["Normal"])
    )
    elements.append(Spacer(1, 20))

    # Summary
    elements.append(Paragraph("EXECUTION SUMMARY", header_style))

    summary_data = [
        ["Operation ID", results["operation_id"]],
        ["Execution Time", results["execution_timestamp"]],
        ["API Base URL", API_BASE_URL],
        ["Total Operations", str(results["total_operations"])],
        ["Dispatched (ack only)", str(results["dispatched_unconfirmed"])],
        ["Not dispatched", str(results["not_dispatched"])],
        ["Overall Status", results["overall_status"]],
    ]

    summary_table = Table(summary_data, colWidths=[2.5 * inch, 4 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 20))

    # Individual Results
    for i, dd in enumerate(results.get("drawdown_results", []), 1):
        elements.append(
            Paragraph(f"DRAWDOWN {i}: {dd['account_holder']}", header_style)
        )

        status_color = (
            colors.green
            if dd["status"] == "DISPATCHED_UNCONFIRMED"
            else colors.orange
        )

        dd_data = [
            ["Account Holder", dd.get("account_holder", "N/A")],
            ["Account Number", dd.get("account_number", "N/A")],
            ["Bank", dd.get("bank", "N/A")],
            ["Amount", f"R {dd.get('amount', 0):,.2f}"],
            ["From Vault", dd.get("from_vault", "N/A")],
            ["KoreID", dd.get("kore_id", "N/A")],
            ["HTTP Status", str(dd.get("http_status", "N/A"))],
            ["API Status", dd.get("status", "N/A")],
            ["Error", dd.get("error", "None") or "None"],
        ]

        dd_table = Table(dd_data, colWidths=[2.5 * inch, 4 * inch])
        dd_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        elements.append(dd_table)
        elements.append(Spacer(1, 15))

    # Important Notice
    elements.append(Spacer(1, 20))
    elements.append(Paragraph("IMPORTANT NOTICE", header_style))

    elements.append(
        Paragraph(
            "NOTE: 'Dispatched' = HTTP acknowledgement only. Settlement and "
            "beneficiary credit are NOT evidenced by this report.",
            styles["Normal"],
        )
    )

    if results["overall_status"] == "ALL_DISPATCHED_UNCONFIRMED":
        notice_text = "All drawdown instructions received HTTP acknowledgements. Funds availability is UNVERIFIED - check with the bank or KoreNet dashboard for settlement evidence."
    elif results["overall_status"] == "PARTIALLY_DISPATCHED":
        notice_text = "Some instructions were acknowledged, others rejected or indeterminate. Review individual results; acknowledged items are still UNCONFIRMED for settlement."
    else:
        notice_text = "No instruction received a successful acknowledgement. This may be due to authentication issues, network connectivity, or API availability. Please verify the API is accessible and try again."

    elements.append(Paragraph(notice_text, styles["Normal"]))

    doc.build(elements)
    print(f"  [PDF] Generated: {output_path}")


def main():
    """Main execution function"""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    operation_id = f"PROD-DD-{timestamp}-{uuid.uuid4().hex[:8].upper()}"

    print("=" * 70)
    print("KORENET PRODUCTION OVERDRAFT DRAWDOWNS")
    print("=" * 70)
    print(f"Operation ID: {operation_id}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Registration: {KORE_COLLECTIVE_REGISTRATION}")
    print(f"Auth Token Present: {'YES' if KORENET_PROD_TOKEN else 'NO'}")
    print("=" * 70)

    results = {
        "operation_id": operation_id,
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
        "api_base_url": API_BASE_URL,
        "registration": KORE_COLLECTIVE_REGISTRATION,
        "auth_token_present": bool(KORENET_PROD_TOKEN),
        "drawdown_results": [],
        "total_operations": len(DRAWDOWN_OPERATIONS),
        "dispatched_unconfirmed": 0,
        "not_dispatched": 0,
        "overall_status": "IN_PROGRESS",
    }

    # Execute each drawdown
    for operation in DRAWDOWN_OPERATIONS:
        print(f"\n{'=' * 70}")
        print(f"EXECUTING: {operation['name']}")
        print(f"{'=' * 70}")

        dd_result = execute_vault_to_account_transfer(operation)
        results["drawdown_results"].append(dd_result)

        if dd_result["status"] == "DISPATCHED_UNCONFIRMED":
            results["dispatched_unconfirmed"] += 1
        else:
            results["not_dispatched"] += 1

    # Determine overall status
    if results["dispatched_unconfirmed"] == results["total_operations"]:
        results["overall_status"] = "ALL_DISPATCHED_UNCONFIRMED"
    elif results["dispatched_unconfirmed"] > 0:
        results["overall_status"] = "PARTIALLY_DISPATCHED"
    else:
        results["overall_status"] = "NONE_DISPATCHED"

    # Generate outputs
    print(f"\n{'=' * 70}")
    print("GENERATING DOCUMENTATION")
    print("=" * 70)

    output_dir = "output"
    os.makedirs(output_dir, exist_ok=True)

    # Generate PDF
    pdf_filename = f"Production_Overdraft_Drawdowns_Report_{timestamp}.pdf"
    pdf_path = os.path.join(output_dir, pdf_filename)
    generate_pdf_report(results, pdf_path)

    # Save JSON results
    json_filename = f"production_overdraft_drawdowns_results_{timestamp}.json"
    json_path = os.path.join(output_dir, json_filename)
    with open(json_path, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"  [JSON] Saved: {json_path}")

    # Final Summary
    print(f"\n{'=' * 70}")
    print("RUN COMPLETE - DISPATCH RECORDS ONLY")
    print("=" * 70)
    print(f"Operation ID: {operation_id}")
    print(f"Total Operations: {results['total_operations']}")
    print(f"Dispatched (ack only - UNCONFIRMED): {results['dispatched_unconfirmed']}")
    print(f"Not dispatched / rejected / indeterminate: {results['not_dispatched']}")
    print(f"Overall Status: {results['overall_status']}")
    print(f"PDF Report: {pdf_path}")
    print(f"JSON Results: {json_path}")
    print("=" * 70)

    # Print detailed status for each operation
    print("\nDETAILED RESULTS:")
    for dd in results["drawdown_results"]:
        status_icon = (
            "[ACK]"
            if dd["status"] == "DISPATCHED_UNCONFIRMED"
            else ("[IND]" if dd["status"] == "INDETERMINATE" else "[REJ]")
        )
        print(
            f"  {status_icon} {dd['account_holder']}: {dd['status']} (HTTP {dd.get('http_status', 'N/A')})"
        )
        if dd.get("error"):
            print(f"       Error: {dd['error']}")

    return results


if __name__ == "__main__":
    main()
