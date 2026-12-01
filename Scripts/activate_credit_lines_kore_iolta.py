#!/usr/bin/env python3
"""
Activate credit lines for Kore Collective Pty Ltd and IOLTA account
using the credit facility registration system with LICK authentication.
"""

import os
import sys
import json
import hmac
import hashlib
import base64
import time
import uuid
import requests
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# W16-CLASSA-RAILS -- durable payment idempotency guard (canonical _w12_*
# block; identical semantics to W12-FINAL-AUDIT / W13-B02 / W15-GRPC-DIRECT
# wiring; see W12-FINAL-AUDIT.md). Money-moving dispatches are claimed on
# (payment_id, instruction_hash) BEFORE dispatch and finished
# acknowledged|rejected|indeterminate AFTER. Duplicate -> fail closed;
# indeterminate -> reconcile, never auto-resubmit. Auth/health endpoints
# pass through unguarded.
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). Every money-moving
# dispatch below is claimed on (payment_id, instruction_hash) BEFORE dispatch
# and finished acknowledged|rejected|indeterminate AFTER. payment_id derives
# from (script, endpoint/RPC, call-site, stable-instruction digest); volatile
# fields (timestamps, uuids, nonces, signatures, idempotency/trace/correlation
# ids, per-run kore_id/uetr/payment_reference/escrow_id) are stripped so a
# retry of the SAME economic instruction dedupes while distinct payments get
# distinct ids. Auth/health endpoints pass through unguarded. Duplicate ->
# fail closed; indeterminate -> reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w12_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w12_os
    import sys as _w12_sys

    _w12_here = _w12_os.path.dirname(_w12_os.path.abspath(__file__))
    for _w12_cand in (
        _w12_os.path.join(_w12_here, "Scripts"),
        _w12_os.path.join(_w12_here, "..", "Scripts"),
    ):
        _w12_cand = _w12_os.path.abspath(_w12_cand)
        if _w12_os.path.isdir(_w12_cand) and _w12_cand not in _w12_sys.path:
            _w12_sys.path.insert(0, _w12_cand)
    import payment_idempotency as _w12_idem

import hashlib as _w12_hashlib
import inspect as _w12_inspect
import json as _w12_json
import os as _w12_os
import re as _w12_re

_W12_SCRIPT = _w12_os.path.splitext(_w12_os.path.basename(__file__))[0]
_W12_GUARD = None
_W12_VOLATILE_KEY = _w12_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id)"
)
_W12_PASSTHROUGH_URL = _w12_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — de-fabrication pass
# Every status string in the artifacts below is a LOCALLY GENERATED claim —
# no bank rail, ledger, or beneficiary evidence was produced by this script.
# _w12_defabricate recursively relabels asserted settlement/payment outcomes
# to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None. It never mints BeneficiaryCredit or
# EndToEndCompletion evidence. Local phase/step bookkeeping that does not
# assert a funds outcome is left intact.
# ---------------------------------------------------------------------------
_W12_CLAIMED = {
    "SETTLED", "SETTLED_T0", "COMPLETED", "POSTED", "SPENDABLE", "CREDITED",
    "CONFIRMED", "RELEASED", "SUCCESS", "NOSTRO_COMPLETED", "FLASH_SETTLED",
    "ACCC", "FINAL", "FINAL_AND_IRREVOCABLE", "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    # W14 additions — asserted outcomes the W12 set missed
    "IRREVOCABLE", "SETTLED_IRREVOCABLE", "FORCE_SETTLED_IRREVOCABLE",
    "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED", "PAYMENT_CONFIRMED",
    "TRANSFER_CONFIRMED", "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
    "BANK_CONFIRMED", "BANK_FINAL", "SETTLED_FUNDS", "FUNDS_AVAILABLE",
    "BANK_ISSUED_PROOF_OF_PAYMENT",
    "ACSC", "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED",
    "VERIFIED", "AVAILABLE", "ACKNOWLEDGED",
}
_W12_STRONG_CTX = _w12_re.compile(
    r"(?i)(settle|ledger|trace|rail|escrow|release|nostro|vostro|correspondent|"
    r"intermediary|beneficiary|destination|payment|transfer|pacs|mt103|swift|"
    r"apo_state|spendable|credit|posting|funds|disburse|payout|gpi)"
)
_W12_NOTE = (
    "locally generated artifact — asserted outcome relabelled by W14 de-"
    "fabrication pass; no rail/ledger/beneficiary evidence exists "
    "(canonicalEvidenceClass=None)"
)


def _w12_defabricate(obj, _path=""):
    """Recursively relabel fabricated payment-outcome claims in artifacts.

    ``_path`` is the chain of ancestor dict keys only (never sibling keys),
    so money-context detection reflects where the claim sits in the artifact
    tree, not unrelated top-level sections. W14: the key itself also counts
    toward money-context (a ``settlement_finality``/``spendable_status`` key
    is money context even at the artifact root).
    """
    if isinstance(obj, dict):
        money_ctx = bool(_W12_STRONG_CTX.search(_path))
        changed = False
        claimed_upper = {c.upper() for c in _W12_CLAIMED}
        for k, v in obj.items():
            if isinstance(v, str) and v.upper() in claimed_upper:
                ku = str(k).lower()
                vu = v.upper()
                kmoney = money_ctx or bool(_W12_STRONG_CTX.search(str(k)))
                outcome_key = any(
                    t in ku for t in (
                        "status", "state", "outcome", "result", "posting",
                        "apo", "gpi", "desk", "finality", "settlement",
                    )
                )
                if vu in ("POSTED",):
                    obj[k] = "NOT_POSTED"
                    changed = True
                elif vu in ("SPENDABLE",):
                    obj[k] = "NOT_EVIDENCED"
                    changed = True
                elif vu in ("RELEASED",):
                    obj[k] = "RELEASE_UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED", "SETTLED_T0", "FLASH_SETTLED",
                            "NOSTRO_COMPLETED", "ACCC", "FINAL_AND_IRREVOCABLE",
                            "IRREVOCABLE", "SETTLED_IRREVOCABLE",
                            "FORCE_SETTLED_IRREVOCABLE", "ACSC",
                            "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("CREDITED", "CONFIRMED",
                            "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED",
                            "PAYMENT_CONFIRMED", "TRANSFER_CONFIRMED",
                            "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
                            "BANK_CONFIRMED", "BANK_FINAL",
                            "BANK_ISSUED_PROOF_OF_PAYMENT"):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED_FUNDS", "FUNDS_AVAILABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("COMPLETED", "SUCCESS", "FINAL", "TRANSFER_COMPLETE",
                            "VERIFIED", "AVAILABLE", "ACKNOWLEDGED"):
                    # Generic step bookkeeping is left alone unless the claim
                    # sits under a money-movement subtree AND uses an outcome
                    # key — local phase COMPLETED/VERIFIED stays honest
                    # bookkeeping (W14: VERIFIED/AVAILABLE/ACKNOWLEDGED join
                    # this gated set — they assert bank-side verification,
                    # spendability or acknowledgement that was never received).
                    if kmoney and outcome_key:
                        obj[k] = "NOT_EVIDENCED"
                        changed = True
            elif isinstance(v, (dict, list)):
                _w12_defabricate(v, _path + "|" + str(k))
        if changed:
            obj.setdefault("truthNote", _W12_NOTE)
            if not _path:
                obj.setdefault("canonicalEvidenceClass", None)
        return obj
    if isinstance(obj, list):
        for item in obj:
            _w12_defabricate(item, _path)
        return obj
    return obj

def _w12_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w12_stable(v)
            for k, v in obj.items()
            if not _W12_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w12_stable(v) for v in obj]
    return obj


def _w12_parse_body(body):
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
                return _w12_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w12_guard():
    global _W12_GUARD
    if _W12_GUARD is None:
        _W12_GUARD = _w12_idem.PaymentGuard()
    return _W12_GUARD


def _w12_pid(endpoint, site, body):
    canon = _w12_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w12_stable(_w12_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w12_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W12_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w12_claim(payment_id, instruction, channel="w12-dispatch"):
    g = _w12_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w12_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w12_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w12_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


# ---------------------------------------------------------------------------
# W15-GRPC-DIRECT — in-process gRPC stub guard
# _w12_post/_w12_guarded_run only see HTTP/subprocess rails; unary RPCs
# dispatched on in-process grpc channels bypassed every guard. Money stub
# calls (Execute*/Process*/Pair*/Load*/...) now claim -> dispatch -> finish
# on (script, rpc, call-site, stable instruction digest) via PaymentGuard.
# gRPC outcome classification mirrors Scripts/fabric_ops/_grpc_guard.py:
# returned response -> acknowledged; RpcError carrying a definitive status
# (INVALID_ARGUMENT/NOT_FOUND/UNIMPLEMENTED/FAILED_PRECONDITION/
# PERMISSION_DENIED/UNAUTHENTICATED/ALREADY_EXISTS/OUT_OF_RANGE) -> rejected
# (safe to retry); UNAVAILABLE/INTERNAL/DEADLINE_EXCEEDED/UNKNOWN/CANCELLED/
# ABORTED/RESOURCE_EXHAUSTED/DATA_LOSS or any non-RPC exception ->
# indeterminate (reconcile, never auto-resubmit).
# ---------------------------------------------------------------------------
_W12_GRPC_DEFINITIVE = frozenset({
    "INVALID_ARGUMENT", "NOT_FOUND", "UNIMPLEMENTED", "FAILED_PRECONDITION",
    "PERMISSION_DENIED", "UNAUTHENTICATED", "ALREADY_EXISTS", "OUT_OF_RANGE",
})
_W12_GRPC_AMBIGUOUS = frozenset({
    "UNAVAILABLE", "DEADLINE_EXCEEDED", "INTERNAL", "UNKNOWN", "CANCELLED",
    "ABORTED", "RESOURCE_EXHAUSTED", "DATA_LOSS",
})


def _w12_request_dict(request):
    """Best-effort stable dict of a protobuf request for instruction hashing."""
    try:
        from google.protobuf import json_format as _w12_jf

        return _w12_jf.MessageToDict(
            request, preserving_proto_field_name=True
        )
    except Exception:
        try:
            return {"_repr": str(request)[:4000]}
        except Exception:
            return {"_repr": "<unprintable protobuf request>"}


def _w12_grpc_outcome(exc):
    """Map a failed in-process gRPC call to a dedupe finish outcome."""
    code = getattr(exc, "code", None)
    if callable(code):
        try:
            name = str(code()).rsplit(".", 1)[-1].upper()
        except Exception:
            name = ""
    elif code is not None:
        name = str(code).rsplit(".", 1)[-1].upper()
    else:
        name = ""
    if name in _W12_GRPC_DEFINITIVE:
        return _w12_idem.STATUS_REJECTED
    # Ambiguous status, unparseable RpcError, or non-RPC exception:
    # the server may have processed the call — fail closed.
    return _w12_idem.STATUS_INDETERMINATE


def _w12_grpc_call(call, rpc_name, endpoint, instruction):
    """Claim -> dispatch -> finish around one in-process gRPC unary call.

    ``call`` is a zero-arg callable performing the stub invocation;
    ``instruction`` is the stable economic instruction (the volatile-key
    strip in _w12_stable/_w12_pid removes per-run ids before hashing).
    """
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _ep = f"grpc:{endpoint}/{rpc_name}"
    _pid = _w12_pid(_ep, _site, instruction)
    _instruction = {
        "endpoint": _ep,
        "rpc": rpc_name,
        "site": _site,
        "body": _w12_stable(_w12_parse_body(instruction)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w15-grpc")
    try:
        _resp = call()
    except Exception as _exc:
        _detail = ""
        try:
            _detail = f"{type(_exc).__name__}: {_exc}"
        except Exception:
            _detail = type(_exc).__name__
        _w12_finish(_g, _pid, _instruction, _w12_grpc_outcome(_exc),
                    detail=_detail[:300])
        raise
    _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                detail=f"{rpc_name} returned")
    return _resp


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else _w12_requests_post())
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-post")
    try:
        _resp = _send(url, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post

def _w12_guarded_run(cmd, site_tag, instr_body=None, channel="w12-subprocess", **kwargs):
    """Idempotency-guarded subprocess dispatch (curl/grpcurl/kubectl-exec rails).

    Claims on (script, 'subprocess:<site>', digest of stable instruction)
    BEFORE dispatch and finishes acknowledged|rejected|indeterminate AFTER.
    Duplicate -> fail closed; indeterminate -> reconcile, never auto-resubmit.
    """
    import subprocess
    _instr = {
        "endpoint": f"subprocess:{site_tag}",
        "site": site_tag,
        "body": _w12_stable(_w12_parse_body(instr_body if instr_body is not None else str(cmd))),
    }
    _pid = _w12_pid(f"subprocess:{site_tag}", 0, _instr["body"])
    _g = _w12_claim(_pid, _instr, channel=channel)
    try:
        _res = subprocess.run(cmd, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instr, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _rc = getattr(_res, "returncode", 0) or 0
    _w12_finish(
        _g, _pid, _instr,
        _w12_idem.STATUS_ACKNOWLEDGED if _rc == 0 else _w12_idem.STATUS_REJECTED,
        detail=f"rc={_rc}",
    )
    return _res






API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")
BEARER_TOKEN = os.getenv("KORENET_PROD_TOKEN")

def to_camel_case(snake_str):
    """Convert snake_case to camelCase"""
    components = snake_str.split('_')
    return components[0] + ''.join(x.title() for x in components[1:])

def convert_keys_to_camel_case(obj):
    """Recursively convert all dictionary keys to camelCase"""
    if isinstance(obj, dict):
        return {to_camel_case(k): convert_keys_to_camel_case(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_keys_to_camel_case(item) for item in obj]
    else:
        return obj

def generate_lick_signature(payload_dict, timestamp):
    """Generate LICK HMAC-SHA256 signature matching KoreNet API expectations"""
    if not LICK_HMAC_KEY:
        print("ERROR: KORE_LICK_HMAC_KEY environment variable not set")
        sys.exit(1)
    
    camel_payload = convert_keys_to_camel_case(payload_dict)
    
    payload_json = json.dumps(camel_payload, separators=(',', ':'), ensure_ascii=False, sort_keys=False)
    canonical = payload_json.strip()
    
    message = canonical + "\n" + str(timestamp)
    
    try:
        key_bytes = base64.b64decode(LICK_HMAC_KEY)
    except Exception as e:
        print(f"ERROR: Failed to base64-decode LICK HMAC key: {e}")
        sys.exit(1)
    
    message_bytes = message.encode('utf-8')
    signature = hmac.new(key_bytes, message_bytes, hashlib.sha256).hexdigest().lower()
    
    return signature, payload_json

def activate_iolta_credit_line():
    """Activate 1B USD credit line for IOLTA account (Media Law Group Inc, BofA 138135116634)"""
    
    print("\n" + "="*80)
    print("ACTIVATING IOLTA ACCOUNT CREDIT LINE")
    print("="*80)
    
    timestamp = int(time.time())
    
    payload = {
        "IoltaAccount": {
            "AccountName": "Media Law Group Inc",
            "Bank": "Bank of America",
            "AccountNumber": "138135116634",
            "RoutingNumber": "026009593",
            "AchNumber": "125000024",
            "SwiftCode": "BOFAUS3N",
            "Address": {
                "Street": "3601 Stone Way N",
                "City": "Seattle",
                "State": "WA",
                "PostalCode": "98103",
                "Country": "US"
            }
        },
        "IoltaCreditLineAmount": 1000000000,  # 1B USD
        "IoltaCreditLineCurrency": "USD",
        "CorporateAccount": None,  # Not creating corporate account in this request
        "CorporateAccountLimit": 0,
        "CorporateCreditLineAmount": 0,
        "CorporateCreditLineCurrency": "USD",
        "BankerLevel": "Level25",
        "FundingAmount": 0,  # No funding, just credit line activation
        "FundingCurrency": "USD",
        "AuthorizedSigners": [
            "General Benjii",
            "BW Maiden",
            "settlement.executor@korenet.vip"
        ]
    }
    
    signature, payload_json = generate_lick_signature(payload, timestamp)
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {BEARER_TOKEN}",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "credit-facility-orchestrator",
        "idempotency-key": f"iolta-credit-line-{timestamp}"
    }
    
    print(f"\nEndpoint: {API_BASE_URL}/api/credit-facilities/register-and-fund")
    print(f"Account: Media Law Group Inc (BofA 138135116634)")
    print(f"Credit Line: 1,000,000,000 USD")
    print(f"LICK Timestamp: {timestamp}")
    print(f"LICK Signature: {signature[:32]}...")
    
    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/credit-facilities/register-and-fund",
            headers=headers,
            data=payload_json,
            timeout=120
        )
        
        print(f"\nResponse Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n✓ IOLTA CREDIT LINE ACTIVATED SUCCESSFULLY")
            print(f"  Operation KoreID: {result.get('OperationKoreId', 'N/A')}")
            
            if result.get('IoltaAccount'):
                iolta = result['IoltaAccount']
                print(f"  Account ID: {iolta.get('AccountId', 'N/A')}")
                print(f"  Account KoreID: {iolta.get('KoreId', 'N/A')}")
                print(f"  Status: {iolta.get('Status', 'N/A')}")
                
                if iolta.get('CreditLine'):
                    cl = iolta['CreditLine']
                    print(f"  Credit Line ID: {cl.get('CreditLineId', 'N/A')}")
                    print(f"  Amount: {cl.get('Amount', 0):,.2f} {cl.get('Currency', 'USD')}")
                    print(f"  Status: {cl.get('Status', 'N/A')}")
                    print(f"  Interest Rate: {cl.get('InterestRate', 0)}%")
                
                print(f"  Sovereign Certificate: {iolta.get('SovereignCertificateId', 'N/A')}")
                print(f"  ULL Broadcast ID: {iolta.get('UllBroadcastId', 'N/A')}")
            
            if result.get('Documents'):
                print(f"\n  Generated Documents: {len(result['Documents'])}")
                for doc in result['Documents']:
                    print(f"    - {doc.get('DocumentType', 'Unknown')}: {doc.get('FilePath', 'N/A')}")
            
            if result.get('ConsolidatedPdfPath'):
                print(f"\n  Consolidated PDF: {result['ConsolidatedPdfPath']}")
            
            return result
        else:
            print(f"\n✗ ACTIVATION FAILED")
            print(f"  Error: {response.text}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"\n✗ REQUEST FAILED: {e}")
        return None

def activate_kore_collective_credit_line():
    """Activate 1B USD credit line for Kore Collective Pty Ltd with 2T USD account limit"""
    
    print("\n" + "="*80)
    print("ACTIVATING KORE COLLECTIVE PTY LTD CREDIT LINE")
    print("="*80)
    
    timestamp = int(time.time())
    
    payload = {
        "IoltaAccount": None,  # Not creating IOLTA account in this request
        "IoltaCreditLineAmount": 0,
        "IoltaCreditLineCurrency": "USD",
        "CorporateAccount": {
            "EntityName": "Kore Collective Pty Ltd",
            "TradingAs": "Kore Collective",
            "Email": "corporate@korecollective.korenet.cloud",
            "PhoneNumber": "+27 11 123 4567",
            "Address": {
                "Street": "1 Sandton Drive",
                "City": "Sandton",
                "State": "Gauteng",
                "PostalCode": "2196",
                "Country": "ZA"
            },
            "KYC": {
                "RegistrationNumber": "2024/123456/07",
                "TaxNumber": "9876543210",
                "VerificationStatus": "VERIFIED",
                "ComplianceLevel": "SOVEREIGN"
            }
        },
        "CorporateAccountLimit": 2000000000000,  # 2T USD monthly limit
        "CorporateCreditLineAmount": 1000000000,  # 1B USD credit line
        "CorporateCreditLineCurrency": "USD",
        "BankerLevel": "Level25",
        "RelationshipManager": {
            "Name": "Senior Relationship Manager",
            "Email": "rm@korecollective.korenet.cloud",
            "Phone": "+27 11 123 4567",
            "Level": "Level25"
        },
        "BankOfficer": {
            "Name": "Chief Banking Officer",
            "Email": "cbo@korecollective.korenet.cloud",
            "Phone": "+27 11 123 4567",
            "Level": "Level28"
        },
        "FundingAmount": 0,  # No funding, just credit line activation
        "FundingCurrency": "USD",
        "AuthorizedSigners": [
            "General Benjii",
            "BW Maiden",
            "Governor",
            "Kore Society Sovereign DAO Cooperative"
        ]
    }
    
    signature, payload_json = generate_lick_signature(payload, timestamp)
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {BEARER_TOKEN}",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "credit-facility-orchestrator",
        "idempotency-key": f"kore-collective-credit-line-{timestamp}"
    }
    
    print(f"\nEndpoint: {API_BASE_URL}/api/credit-facilities/register-and-fund")
    print(f"Entity: Kore Collective Pty Ltd")
    print(f"Account Limit: 2,000,000,000,000 USD (2T USD)")
    print(f"Credit Line: 1,000,000,000 USD (1B USD)")
    print(f"Banker Level: Level 25+")
    print(f"LICK Timestamp: {timestamp}")
    print(f"LICK Signature: {signature[:32]}...")
    
    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/credit-facilities/register-and-fund",
            headers=headers,
            data=payload_json,
            timeout=120
        )
        
        print(f"\nResponse Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n✓ KORE COLLECTIVE CREDIT LINE ACTIVATED SUCCESSFULLY")
            print(f"  Operation KoreID: {result.get('OperationKoreId', 'N/A')}")
            
            if result.get('CorporateAccount'):
                corp = result['CorporateAccount']
                print(f"  Account ID: {corp.get('AccountId', 'N/A')}")
                print(f"  Account KoreID: {corp.get('KoreId', 'N/A')}")
                print(f"  Status: {corp.get('Status', 'N/A')}")
                
                if corp.get('LimitConfiguration'):
                    limits = corp['LimitConfiguration']
                    print(f"  Monthly Limit: {limits.get('MonthlyTransactionLimit', 0):,.2f} {limits.get('Currency', 'USD')}")
                    print(f"  Daily Limit: {limits.get('DailyTransactionLimit', 0):,.2f} {limits.get('Currency', 'USD')}")
                    print(f"  Per Transaction: {limits.get('PerTransactionLimit', 0):,.2f} {limits.get('Currency', 'USD')}")
                
                if corp.get('CreditLine'):
                    cl = corp['CreditLine']
                    print(f"  Credit Line ID: {cl.get('CreditLineId', 'N/A')}")
                    print(f"  Amount: {cl.get('Amount', 0):,.2f} {cl.get('Currency', 'USD')}")
                    print(f"  Status: {cl.get('Status', 'N/A')}")
                    print(f"  Interest Rate: {cl.get('InterestRate', 0)}%")
                
                if corp.get('RelationshipManager'):
                    rm = corp['RelationshipManager']
                    print(f"  Relationship Manager: {rm.get('Name', 'N/A')} ({rm.get('Level', 'N/A')})")
                
                if corp.get('BankOfficer'):
                    bo = corp['BankOfficer']
                    print(f"  Bank Officer: {bo.get('Name', 'N/A')} ({bo.get('Level', 'N/A')})")
                
                print(f"  Sovereign Certificate: {corp.get('SovereignCertificateId', 'N/A')}")
                print(f"  ULL Broadcast ID: {corp.get('UllBroadcastId', 'N/A')}")
            
            if result.get('Documents'):
                print(f"\n  Generated Documents: {len(result['Documents'])}")
                for doc in result['Documents']:
                    print(f"    - {doc.get('DocumentType', 'Unknown')}: {doc.get('FilePath', 'N/A')}")
            
            if result.get('ConsolidatedPdfPath'):
                print(f"\n  Consolidated PDF: {result['ConsolidatedPdfPath']}")
            
            return result
        else:
            print(f"\n✗ ACTIVATION FAILED")
            print(f"  Error: {response.text}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"\n✗ REQUEST FAILED: {e}")
        return None

def main():
    """Main execution function"""
    print("\n" + "="*80)
    print("CREDIT LINE ACTIVATION SYSTEM")
    print("Kore Collective Pty Ltd & IOLTA Account")
    print("="*80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"API Base URL: {API_BASE_URL}")
    
    if not BEARER_TOKEN:
        print("\nERROR: KORENET_PROD_TOKEN environment variable not set")
        print("Please set the bearer token for API authentication")
        sys.exit(1)
    
    if not LICK_HMAC_KEY:
        print("\nERROR: KORE_LICK_HMAC_KEY environment variable not set")
        print("Please set the LICK HMAC key for signature generation")
        sys.exit(1)
    
    iolta_result = activate_iolta_credit_line()
    
    time.sleep(2)
    
    kore_result = activate_kore_collective_credit_line()
    
    print("\n" + "="*80)
    print("ACTIVATION SUMMARY")
    print("="*80)
    print(f"IOLTA Account (BofA 138135116634): {'✓ ACTIVATED' if iolta_result else '✗ FAILED'}")
    print(f"Kore Collective Pty Ltd: {'✓ ACTIVATED' if kore_result else '✗ FAILED'}")
    print("="*80 + "\n")
    
    if iolta_result and kore_result:
        print("✓ ALL CREDIT LINES ACTIVATED SUCCESSFULLY")
        return 0
    else:
        print("✗ SOME ACTIVATIONS FAILED - CHECK LOGS ABOVE")
        return 1

if __name__ == "__main__":
    sys.exit(main())
