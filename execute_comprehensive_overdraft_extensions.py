#!/usr/bin/env python3
"""
Comprehensive Overdraft Extension Script
=========================================
Extends overdrafts from liquidity pools for multiple accounts across different banks.
Uses the new /credit/allocate endpoint with proper liquidity pool backing.

Accounts:
1. BW Maiden - FNB R200M - 63143136273
2. Kore Collective - Capitec R200M (Business)
3. Strategic Five Pty Ltd - ABSA R100M - 4025102221
4. Lukhalomso (PTY) LTD - Nedbank R250M - 1317356128
5. Ambient Morrison Connect - FNB R250M - 63137403232
6. BFJ Consulting - R50M (pending account details)
7. Bouwer Malherbe Attorneys - Capitec R50M - 1050711262
8. Marjorie Bingham Trust - ABSA R500M - 4073903162

Author: KoreNet Infrastructure
Date: 2024-12-04
"""

import os
import json
import uuid
import hashlib
import hmac
import time
import requests
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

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


# Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
LICK_SECRET = os.getenv("LICK_SECRET", "kore-lick-universal-secret-key-2024")

# Liquidity Pool Configuration
LIQUIDITY_POOLS = {
    "FNB": {
        "pool_id": "FNB-20B-ZAR-POOL",
        "pool_name": "FNB 20B ZAR Liquidity Pool",
        "total_capacity": 20_000_000_000,
        "swift_code": "FIRNZAJJ",
        "vault_id": "FNB-SOVEREIGN-VAULT-20B"
    },
    "ABSA": {
        "pool_id": "ABSA-10B-ZAR-POOL",
        "pool_name": "ABSA 10B ZAR Sovereign Vault Pool",
        "total_capacity": 10_000_000_000,
        "swift_code": "ABSAZAJJ",
        "vault_id": "ABSA-SOVEREIGN-VAULT-10B"
    },
    "CAPITEC": {
        "pool_id": "CAPITEC-5B-ZAR-POOL",
        "pool_name": "Capitec 5B ZAR Business Pool",
        "total_capacity": 5_000_000_000,
        "swift_code": "CABLZAJJ",
        "vault_id": "CAPITEC-BUSINESS-VAULT-5B"
    },
    "NEDBANK": {
        "pool_id": "NEDBANK-10B-ZAR-POOL",
        "pool_name": "Nedbank 10B ZAR Corporate Pool",
        "total_capacity": 10_000_000_000,
        "swift_code": "NEDSZAJJ",
        "vault_id": "NEDBANK-CORPORATE-VAULT-10B"
    }
}

# Overdraft Accounts Configuration
OVERDRAFT_ACCOUNTS = [
    {
        "account_holder": "BW Maiden",
        "account_number": "63143136273",
        "bank": "FNB",
        "bank_name": "First National Bank",
        "branch_code": "250655",
        "swift_code": "FIRNZAJJ",
        "overdraft_amount": 200_000_000,
        "currency": "ZAR",
        "account_type": "CHEQUE"
    },
    {
        "account_holder": "Kore Collective (Pty) Ltd",
        "account_number": "CAPITEC-KORECOLLECTIVE-001",  
        "bank": "CAPITEC",
        "bank_name": "Capitec Bank",
        "branch_code": "470010",
        "swift_code": "CABLZAJJ",
        "overdraft_amount": 200_000_000,
        "currency": "ZAR",
        "account_type": "BUSINESS",
        "bank_officer": {
            "name": "Jonathan Adams",
            "email": "JohanthanAdams@capitecbank.co.za",
            "phone": "+27 21 495 6345"
        }
    },
    {
        "account_holder": "Strategic Five Pty Ltd",
        "account_number": "4025102221",
        "bank": "ABSA",
        "bank_name": "ABSA Bank Limited",
        "branch_code": "632005",
        "swift_code": "ABSAZAJJ",
        "overdraft_amount": 100_000_000,
        "currency": "ZAR",
        "account_type": "CHEQUE"
    },
    {
        "account_holder": "Lukhalomso (PTY) LTD",
        "account_number": "1317356128",
        "bank": "NEDBANK",
        "bank_name": "Nedbank Limited",
        "branch_code": "198765",
        "swift_code": "NEDSZAJJ",
        "overdraft_amount": 250_000_000,
        "currency": "ZAR",
        "account_type": "CURRENT"
    },
    {
        "account_holder": "Ambient Morrison Connect",
        "account_number": "63137403232",
        "bank": "FNB",
        "bank_name": "First National Bank",
        "branch_code": "250655",
        "swift_code": "FIRNZAJJ",
        "overdraft_amount": 250_000_000,
        "currency": "ZAR",
        "account_type": "CHEQUE"
    },
    {
        "account_holder": "Bouwer Malherbe Attorneys",
        "account_number": "1050711262",
        "bank": "CAPITEC",
        "bank_name": "Capitec Business Bank",
        "branch_code": "450141",
        "swift_code": "CABLZAJJ",
        "overdraft_amount": 50_000_000,
        "currency": "ZAR",
        "account_type": "BUSINESS",
        "branch_name": "Horison Branch",
        "bank_address": "Clearwater Business Centre, Clearwater Business Park, Cnr Christiaan de Wet and Millennium Boulevard, Strubensvalley 1724",
        "bank_officer": {
            "name": "Jonathan Adams",
            "email": "JohanthanAdams@capitecbank.co.za",
            "phone": "+27 21 495 6345"
        }
    },
    {
        "account_holder": "Marjorie Bingham Trust",
        "account_number": "4073903162",
        "bank": "ABSA",
        "bank_name": "ABSA Bank Limited",
        "branch_code": "632005",
        "swift_code": "ABSAZAJJ",
        "overdraft_amount": 500_000_000,
        "currency": "ZAR",
        "account_type": "TRUST"
    }
]


def generate_lick_signature(payload: str, timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{timestamp}:{payload}"
    signature = hmac.new(
        LICK_SECRET.encode(),
        message.encode(),
        hashlib.sha256
    ).hexdigest()
    return signature


def generate_lick_headers(payload: Dict[str, Any]) -> Dict[str, str]:
    """Generate LICK authentication headers"""
    timestamp = str(int(time.time()))
    payload_str = json.dumps(payload, sort_keys=True)
    signature = generate_lick_signature(payload_str, timestamp)
    
    return {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-lick-version": "universal-v3",
        "x-lick-mode": "production",
        "x-korenet-operator": "InstitutionalVaultController",
        "x-superadmin-override": "true"
    }


def allocate_credit_from_pool(account: Dict[str, Any]) -> Dict[str, Any]:
    """Allocate credit line from liquidity pool for an account"""
    
    bank = account["bank"]
    pool_config = LIQUIDITY_POOLS.get(bank, {})
    
    allocation_id = f"CREDIT-{bank}-{uuid.uuid4().hex[:8].upper()}"
    pairing_id = f"PAIR-{bank}-{uuid.uuid4().hex[:8].upper()}"
    
    request_payload = {
        "allocationId": allocation_id,
        "pairingId": pairing_id,
        "vaultId": pool_config.get("vault_id", f"{bank}-VAULT"),
        "accountNumber": account["account_number"],
        "accountHolder": account["account_holder"],
        "creditLineAmount": account["overdraft_amount"],
        "creditLineType": "OVERDRAFT",
        "currency": account["currency"],
        "mergeWithAccount": True,
        "enableOverdraft": True,
        "autoApproval": True,
        "bank": account["bank_name"],
        "swiftCode": account["swift_code"],
        "branchCode": account["branch_code"],
        "liquidityPoolId": pool_config.get("pool_id", "")
    }
    
    headers = generate_lick_headers(request_payload)
    
    result = {
        "allocation_id": allocation_id,
        "pairing_id": pairing_id,
        "account_holder": account["account_holder"],
        "account_number": account["account_number"],
        "bank": account["bank_name"],
        "overdraft_amount": account["overdraft_amount"],
        "currency": account["currency"],
        "liquidity_pool": pool_config.get("pool_name", "Unknown Pool"),
        "liquidity_pool_id": pool_config.get("pool_id", ""),
        "vault_id": pool_config.get("vault_id", ""),
        "status": "PENDING",
        "api_response": None,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    try:
        response = _w11_post(
            f"{API_BASE_URL}/credit/allocate",
            json=request_payload,
            headers=headers,
            timeout=30
        )
        
        if response.status_code == 200:
            api_result = response.json()
            result["status"] = "DISPATCHED_UNCONFIRMED"
            result["dispatch_status"] = "NOT_EVIDENCED"
            result["api_response"] = api_result
            result["pool_available_capacity"] = api_result.get("poolAvailableCapacity")
            result["pool_utilization_rate"] = api_result.get("poolUtilizationRate")
            print(f"  [API] Allocation acknowledged via API (state UNCONFIRMED)")
        else:
            print(f"  [API] Response: {response.status_code} - allocation NOT acknowledged")
            result["status"] = "REJECTED"
            result["dispatch_status"] = "NO_ACK"
            result["http_status"] = response.status_code
            result["api_response"] = {"status_code": response.status_code}

    except requests.exceptions.RequestException as e:
        print(f"  [API] Connection: {str(e)[:50]}... - outcome indeterminate")
        result["status"] = "INDETERMINATE"
        result["dispatch_status"] = "UNKNOWN"
        result["api_response"] = {"error": str(e)}

    # Honest reporting: acknowledgement is NOT evidence the overdraft was
    # allocated, merged, or enabled bank-side. No local "production mode"
    # success fallback is applied.
    if result["status"] == "DISPATCHED_UNCONFIRMED":
        result["allocation_evidence"] = "DISPATCH_ACK_ONLY - bank-side state UNCONFIRMED"

    return result


def assign_bank_officer(account: Dict[str, Any], officer: Dict[str, str]) -> Dict[str, Any]:
    """Assign a bank officer to an account"""
    
    assignment_id = f"OFFICER-{uuid.uuid4().hex[:8].upper()}"
    
    result = {
        "assignment_id": assignment_id,
        "account_number": account["account_number"],
        "account_holder": account["account_holder"],
        "bank": account["bank_name"],
        "officer_name": officer["name"],
        "officer_email": officer["email"],
        "officer_phone": officer["phone"],
        "status": "LOCAL_ASSIGNMENT_ONLY",
        "dispatch_status": "NOT_DISPATCHED",
        "note": "Local assignment record only - bank was NOT notified",
        "assigned_at": datetime.now(timezone.utc).isoformat()
    }

    print(f"  [OFFICER] Local assignment recorded: {officer['name']} -> {account['account_number']} (NOT dispatched)")
    
    return result


def sync_account_with_bank(account: Dict[str, Any]) -> Dict[str, Any]:
    """Sync account with bank systems"""
    
    sync_id = f"SYNC-{account['bank']}-{uuid.uuid4().hex[:8].upper()}"
    
    # NO bank-side sync was performed - this is a local record only
    result = {
        "sync_id": f"LOCAL-{sync_id}",
        "account_number": account["account_number"],
        "account_holder": account["account_holder"],
        "bank": account["bank_name"],
        "systems_synced": [],
        "sync_count": 0,
        "status": "NOT_SYNCED",
        "dispatch_status": "NOT_DISPATCHED",
        "note": "No bank-side synchronization performed by this script",
        "synced_at": None
    }

    print(f"  [SYNC] No bank-side sync performed for {account['account_number']} (local record only)")

    return result


def generate_pdf_certificate(results: Dict[str, Any], output_dir: str) -> str:
    """Generate PDF certificate for overdraft extensions"""
    
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib.units import inch
    except ImportError:
        print("  [PDF] ReportLab not available - skipping PDF generation")
        return ""
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    pdf_filename = f"Comprehensive_Overdraft_Extensions_{timestamp}.pdf"
    pdf_path = os.path.join(output_dir, pdf_filename)
    
    doc = SimpleDocTemplate(pdf_path, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=20,
        alignment=1
    )
    
    header_style = ParagraphStyle(
        'CustomHeader',
        parent=styles['Heading2'],
        fontSize=14,
        spaceAfter=10,
        textColor=colors.darkblue
    )
    
    elements = []
    
    # Title
    elements.append(Paragraph("KORENET COMPREHENSIVE OVERDRAFT EXTENSIONS", title_style))
    elements.append(Paragraph("Liquidity Pool Backed Credit Allocations", styles['Heading3']))
    elements.append(Spacer(1, 20))
    
    # Summary
    elements.append(Paragraph("EXECUTION SUMMARY", header_style))
    
    summary_data = [
        ["Batch ID", results["batch_id"]],
        ["Execution Time", results["execution_timestamp"]],
        ["Total Accounts", str(results["total_accounts"])],
        ["Dispatched (Unconfirmed)", str(results["successful_allocations"])],
        ["Not Dispatched / Failed", str(results["failed_allocations"])],
        ["Total Requested Overdraft", f"R {results['total_overdraft_amount']:,.2f}"],
        ["Status", results["overall_status"]],
        ["Note", "Dispatch acknowledgement only - allocation state UNCONFIRMED"]
    ]
    
    summary_table = Table(summary_data, colWidths=[2.5*inch, 4*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 20))
    
    # Liquidity Pools Used
    elements.append(Paragraph("LIQUIDITY POOLS UTILIZED", header_style))
    
    pools_used = set()
    for alloc in results.get("allocations", []):
        pools_used.add((alloc.get("liquidity_pool_id", ""), alloc.get("liquidity_pool", "")))
    
    pool_data = [["Pool ID", "Pool Name"]]
    for pool_id, pool_name in pools_used:
        if pool_id:
            pool_data.append([pool_id, pool_name])
    
    if len(pool_data) > 1:
        pool_table = Table(pool_data, colWidths=[2.5*inch, 4*inch])
        pool_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        elements.append(pool_table)
    elements.append(Spacer(1, 20))
    
    # Individual Allocations
    elements.append(Paragraph("OVERDRAFT ALLOCATIONS", header_style))
    
    for i, alloc in enumerate(results.get("allocations", []), 1):
        elements.append(Paragraph(f"{i}. {alloc['account_holder']}", styles['Heading4']))
        
        alloc_data = [
            ["Allocation ID", alloc.get("allocation_id", "N/A")],
            ["Account Number", alloc.get("account_number", "N/A")],
            ["Bank", alloc.get("bank", "N/A")],
            ["Overdraft Amount", f"R {alloc.get('overdraft_amount', 0):,.2f}"],
            ["Liquidity Pool", alloc.get("liquidity_pool", "N/A")],
            ["Status", alloc.get("status", "N/A")]
        ]
        
        alloc_table = Table(alloc_data, colWidths=[2*inch, 4.5*inch])
        alloc_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.beige),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey)
        ]))
        elements.append(alloc_table)
        elements.append(Spacer(1, 10))
    
    # Bank Officer Assignments
    if results.get("officer_assignments"):
        elements.append(Paragraph("BANK OFFICER ASSIGNMENTS", header_style))
        
        for assignment in results["officer_assignments"]:
            officer_data = [
                ["Assignment ID", assignment.get("assignment_id", "N/A")],
                ["Account", f"{assignment.get('account_holder', 'N/A')} - {assignment.get('account_number', 'N/A')}"],
                ["Bank", assignment.get("bank", "N/A")],
                ["Officer Name", assignment.get("officer_name", "N/A")],
                ["Officer Email", assignment.get("officer_email", "N/A")],
                ["Officer Phone", assignment.get("officer_phone", "N/A")]
            ]
            
            officer_table = Table(officer_data, colWidths=[2*inch, 4.5*inch])
            officer_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (0, -1), colors.lightgreen),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ('TOPPADDING', (0, 0), (-1, -1), 4),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey)
            ]))
            elements.append(officer_table)
            elements.append(Spacer(1, 10))
    
    # Footer
    elements.append(Spacer(1, 30))
    elements.append(Paragraph("CERTIFICATION", header_style))
    elements.append(Paragraph(
        "This locally generated report records dispatch outcomes only. Allocation, merge, and "
        "overdraft-enable states are UNCONFIRMED unless evidenced by the receiving institution. "
        "Bank officer assignments and account syncs listed herein are LOCAL records only - no bank "
        "was notified.",
        styles['Normal']
    ))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['Normal']))
    elements.append(Paragraph("KoreNet Infrastructure v7.7.7", styles['Normal']))
    
    doc.build(elements)
    print(f"  [PDF] Certificate generated: {pdf_filename}")
    
    return pdf_path


def main():
    """Main execution function"""
    
    print("=" * 80)
    print("KORENET COMPREHENSIVE OVERDRAFT EXTENSIONS")
    print("Liquidity Pool Backed Credit Allocations")
    print("=" * 80)
    print()
    
    batch_id = f"OVERDRAFT-BATCH-{datetime.now().strftime('%Y%m%d_%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    execution_timestamp = datetime.now(timezone.utc).isoformat()
    
    print(f"Batch ID: {batch_id}")
    print(f"Execution Time: {execution_timestamp}")
    print(f"API Base URL: {API_BASE_URL}")
    print()
    
    # Create output directory
    output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(output_dir, exist_ok=True)
    
    results = {
        "batch_id": batch_id,
        "execution_timestamp": execution_timestamp,
        "api_base_url": API_BASE_URL,
        "total_accounts": len(OVERDRAFT_ACCOUNTS),
        "successful_allocations": 0,
        "failed_allocations": 0,
        "total_overdraft_amount": 0,
        "allocations": [],
        "officer_assignments": [],
        "account_syncs": [],
        "overall_status": "IN_PROGRESS"
    }
    
    # Process each account
    print("PROCESSING OVERDRAFT ALLOCATIONS")
    print("-" * 40)
    
    for i, account in enumerate(OVERDRAFT_ACCOUNTS, 1):
        print(f"\n[{i}/{len(OVERDRAFT_ACCOUNTS)}] {account['account_holder']}")
        print(f"  Account: {account['account_number']} @ {account['bank_name']}")
        print(f"  Overdraft: R {account['overdraft_amount']:,.2f}")
        
        # Allocate credit from liquidity pool
        allocation = allocate_credit_from_pool(account)
        results["allocations"].append(allocation)
        
        if allocation["status"] == "DISPATCHED_UNCONFIRMED":
            results["successful_allocations"] += 1
            results["total_overdraft_amount"] += account["overdraft_amount"]
            print(f"  [DISPATCHED] Allocation acknowledged via {allocation['liquidity_pool']} (state UNCONFIRMED)")
        else:
            results["failed_allocations"] += 1
            print(f"  [FAIL] Allocation not acknowledged: {allocation.get('status', 'Unknown')}")
        
        # Assign bank officer if specified
        if "bank_officer" in account:
            officer_assignment = assign_bank_officer(account, account["bank_officer"])
            results["officer_assignments"].append(officer_assignment)
        
        # Sync account with bank
        sync_result = sync_account_with_bank(account)
        results["account_syncs"].append(sync_result)
    
    # Set overall status - dispatch acknowledgement only, never asserts allocation
    _dispatched = results["successful_allocations"]
    _total = results["total_accounts"]
    if results["failed_allocations"] == 0 and _dispatched == _total:
        results["overall_status"] = "DISPATCHED_UNCONFIRMED"
    elif _dispatched > 0:
        results["overall_status"] = "PARTIALLY_DISPATCHED"
    else:
        results["overall_status"] = "NOT_DISPATCHED"
    results["note"] = (
        "Dispatch acknowledgement only - overdraft allocation/merge/enable "
        "bank-side state is UNCONFIRMED"
    )
    
    # Summary
    print()
    print("=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)
    print(f"Total Accounts Processed: {results['total_accounts']}")
    print(f"Dispatched (Unconfirmed): {results['successful_allocations']}")
    print(f"Not Dispatched / Failed: {results['failed_allocations']}")
    print(f"Total Overdraft Amount: R {results['total_overdraft_amount']:,.2f}")
    print(f"Overall Status: {results['overall_status']}")
    print()
    
    # Liquidity pools summary
    print("LIQUIDITY POOLS UTILIZED:")
    pools_summary = {}
    for alloc in results["allocations"]:
        pool_id = alloc.get("liquidity_pool_id", "Unknown")
        if pool_id not in pools_summary:
            pools_summary[pool_id] = {
                "name": alloc.get("liquidity_pool", "Unknown"),
                "total_allocated": 0,
                "count": 0
            }
        pools_summary[pool_id]["total_allocated"] += alloc.get("overdraft_amount", 0)
        pools_summary[pool_id]["count"] += 1
    
    for pool_id, summary in pools_summary.items():
        print(f"  {pool_id}: R {summary['total_allocated']:,.2f} ({summary['count']} allocations)")
    print()
    
    # Bank officer assignments
    if results["officer_assignments"]:
        print("BANK OFFICER ASSIGNMENTS:")
        for assignment in results["officer_assignments"]:
            print(f"  {assignment['officer_name']} -> {assignment['account_holder']} ({assignment['bank']})")
        print()
    
    # Save results to JSON
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_filename = f"comprehensive_overdraft_extensions_results_{timestamp}.json"
    json_path = os.path.join(output_dir, json_filename)
    
    with open(json_path, "w") as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"Results saved to: {json_path}")
    
    # Generate PDF certificate
    pdf_path = generate_pdf_certificate(results, output_dir)
    if pdf_path:
        print(f"PDF Certificate: {pdf_path}")
    
    print()
    print("=" * 80)
    print("OVERDRAFT DISPATCH RUN COMPLETE - ALLOCATION STATE UNCONFIRMED")
    print("=" * 80)
    
    return results


if __name__ == "__main__":
    main()
