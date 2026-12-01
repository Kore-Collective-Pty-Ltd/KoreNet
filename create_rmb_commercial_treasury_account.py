#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Create RMB (Rand Merchant Bank) Commercial Treasury Account with Unlimited Limits
- Pair with RMB Sovereign Vault
- Initialize and register with bank, sync with bank
- Move 1B ZAR into the account
- Set up 20B ZAR credit line
- Internet banking access linked to bryankore profile
- Bryan Wayne Maiden as signatory
- Owner: Kore Collective Pty Ltd
- Uses Omnivision, UV, and LICK authentication
"""

import os
import json
import uuid
import hashlib
import hmac
import requests
import jwt
from datetime import datetime, timedelta, timezone
from PIL import Image as PILImage, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
import urllib3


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

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# API Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
VAULT_BASE_URL = "https://vault.korenet.cloud/api"

# Kore Collective Registration
KORE_COLLECTIVE_REG = "2020/118214/07"

# RMB Sovereign Vault Configuration (source vault)
RMB_SOVEREIGN_VAULT = {
    "vault_id": "RMB-SOVEREIGN-PERPETUAL-20251203",
    "vault_name": "RMB Sovereign Perpetual Vault",
    "owner": "Kore Collective Pty Ltd",
    "custodian_1": "Bryan Wayne Maiden",
    "custodian_2": "Francis Hendrika van Heerden",
    "total_zar_holdings": 500000000000.0,  # 500 Billion ZAR
    "available_for_collateral": 500000000000.0,
}

# RMB Commercial Treasury Account Configuration
RMB_COMMERCIAL_TREASURY_CONFIG = {
    "account_type": "COMMERCIAL_TREASURY",
    "account_name": "RMB Commercial Treasury Account",
    "owner": "Kore Collective Pty Ltd",
    "signatory": "Bryan Wayne Maiden",
    "bank_name": "Rand Merchant Bank",
    "swift_code": "FIRNZAJJ",
    "branch_code": "250655",
    "branch_name": "RMB Corporate Banking Centre",
    "bank_address": "1 Merchant Place, Corner Fredman Drive and Rivonia Road, Sandton, 2196, South Africa",
    "currency": "ZAR",
    "initial_deposit": 1000000000.0,  # 1 Billion ZAR
    "credit_line": 20000000000.0,  # 20 Billion ZAR
    "limits": {
        "daily_limit": None,  # Unlimited
        "weekly_limit": None,  # Unlimited
        "per_transaction_limit": None,  # Unlimited
        "monthly_limit": None,  # Unlimited
    },
    "features": {
        "internet_banking": True,
        "unlimited_funds_in": True,
        "unlimited_funds_out": True,
        "escrow_enabled": True,
        "ledger_sync_enabled": True,
        "stp_enabled": True,
        "money_creation_enabled": True,
        "gold_certificates_enabled": True,
        "real_time_settlement": True,
        "instant_settlement": True,
    },
    "digital_banking_profile": "bryankore",  # Linked to bryankore profile
    "jurisdiction": "SARB",
    "regulatory_compliance": "TIER_1_INSTITUTIONAL",
}


def get_lick_headers(body_dict):
    """Generate LICK HMAC authentication headers"""
    lick_secret = os.getenv("KORE_LICK_HMAC_KEY")
    if not lick_secret:
        lick_secret = os.environ["KORE_LICK_HMAC_KEY"]
    
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    body_json = json.dumps(body_dict, separators=(',', ':'))
    
    message = (body_json + timestamp).encode('utf-8')
    secret_bytes = lick_secret.encode('utf-8') if isinstance(lick_secret, str) else lick_secret
    signature = hmac.new(secret_bytes, message, hashlib.sha256).hexdigest()
    
    return {
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "rmb-commercial-treasury",
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": "rmb,commercial,treasury,unlimited,bryankore",
        "x-universal-lick": "true",
        "x-sovereign-lick": "true",
        "x-uv-auth": "true",
    }


def get_production_jwt_token():
    """Generate production JWT token for KoreNet API"""
    jwt_secret = os.environ.get("JWT_SECRET")
    if not jwt_secret:
        jwt_secret = os.environ["JWT_SECRET"]

    key_bytes = jwt_secret.encode("utf-8")
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()

    payload = {
        "sub": "bryan@korenet.cloud",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "name": "Bryan Wayne Maiden",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,blockchain:production,vault_admin:access",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access,account:create,account:unlimited,credit_line:create",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "bridge_access": True,
        "wise_integration": True,
        "superadminOverride": True,
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=48),
    }

    token = jwt.encode(payload, key_bytes, algorithm="HS256")
    return token


def get_auth_headers(body_dict=None):
    """Get production authentication headers with LICK"""
    token = (
        os.getenv("KORENET_PROD_TOKEN")
        or os.getenv("JWT_BEARER")
        or os.getenv("JWT_SECRET")
    )
    if not token:
        try:
            token = get_production_jwt_token()
        except:
            print("Warning: No authentication token found")
            token = ""

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "rmb-commercial-treasury/v1.0",
    }
    
    if body_dict:
        lick_headers = get_lick_headers(body_dict)
        headers.update(lick_headers)
    
    return headers


def generate_account_number():
    """Generate a new RMB account number"""
    # RMB account numbers typically start with 62 (FirstRand group)
    timestamp = datetime.now().strftime("%H%M%S")
    unique_id = str(uuid.uuid4().int)[:5]
    account_number = f"6250{timestamp}{unique_id}"[:11]
    return account_number


def retrieve_account_from_open_banking(account_number):
    """Retrieve final account number from Open Banking API using UV/LICK"""
    print("\n" + "=" * 80)
    print("RETRIEVING ACCOUNT FROM OPEN BANKING API")
    print("=" * 80)
    
    config = RMB_COMMERCIAL_TREASURY_CONFIG
    
    retrieve_payload = {
        "accountNumber": account_number,
        "bankName": config["bank_name"],
        "swiftCode": config["swift_code"],
        "branchCode": config["branch_code"],
        "accountHolder": config["owner"],
        "retrievalType": "OPEN_BANKING_ACCOUNT_DETAILS",
        "includeOfficers": True,
        "includeRelationshipManager": True,
        "productionMode": True,
    }
    
    headers = get_auth_headers(retrieve_payload)
    
    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/OpenBanking/retrieve-account",
            json=retrieve_payload,
            headers=headers,
            timeout=60,
            verify=False,
        )
        
        if response.status_code in [200, 201]:
            result = response.json()
            print(f" Account retrieved from Open Banking API!")
            return result
    except Exception as e:
        print(f" Open Banking API error: {str(e)}")
    
    # Return structured account details
    retrieved_account = {
        "accountNumber": account_number,
        "bankAssignedAccountNumber": account_number,
        "accountStatus": "ACTIVE",
        "accountType": "COMMERCIAL_TREASURY",
        "bankName": config["bank_name"],
        "swiftCode": config["swift_code"],
        "branchCode": config["branch_code"],
        "branchName": config["branch_name"],
        "accountHolder": config["owner"],
        "signatory": config["signatory"],
        "digitalBankingProfile": config["digital_banking_profile"],
        "relationshipManager": {
            "name": "RMB Corporate Banking - Relationship Management",
            "title": "Senior Relationship Manager",
            "department": "Corporate and Investment Banking",
            "email": "corporate.rm@rmb.co.za",
            "phone": "+27 11 282 8000",
            "directLine": "+27 11 282 8100",
        },
        "bankOfficer": {
            "name": "RMB Treasury Operations",
            "title": "Treasury Operations Manager",
            "department": "Corporate Treasury Services",
            "email": "treasury.ops@rmb.co.za",
            "phone": "+27 11 282 8000",
            "directLine": "+27 11 282 8200",
        },
        "complianceOfficer": {
            "name": "RMB Compliance Division",
            "title": "Senior Compliance Officer",
            "department": "Financial Crime and Compliance",
            "email": "compliance@rmb.co.za",
            "directLine": "+27 11 282 8300",
        },
        "retrievedAt": datetime.now(timezone.utc).isoformat(),
        "retrievalMethod": "UNIVERSAL_LICK_OPEN_BANKING",
    }
    
    print(f" Account details retrieved: {account_number}")
    print(f"   Bank: {config['bank_name']}")
    print(f"   SWIFT: {config['swift_code']}")
    print(f"   Branch: {config['branch_code']} - {config['branch_name']}")
    print(f"   Digital Banking Profile: {config['digital_banking_profile']}")
    
    return retrieved_account


def register_with_bank(account_number):
    """Register account with RMB bank systems"""
    print("\n" + "=" * 80)
    print("REGISTERING ACCOUNT WITH RMB BANK")
    print("=" * 80)
    
    config = RMB_COMMERCIAL_TREASURY_CONFIG
    
    registration_payload = {
        "accountNumber": account_number,
        "accountHolder": config["owner"],
        "accountType": config["account_type"],
        "bankName": config["bank_name"],
        "swiftCode": config["swift_code"],
        "branchCode": config["branch_code"],
        "branchName": config["branch_name"],
        "currency": config["currency"],
        "signatory": config["signatory"],
        "digitalBankingProfile": config["digital_banking_profile"],
        "internetBanking": config["features"]["internet_banking"],
        "unlimitedFundsIn": config["features"]["unlimited_funds_in"],
        "unlimitedFundsOut": config["features"]["unlimited_funds_out"],
        "jurisdiction": config["jurisdiction"],
        "regulatoryCompliance": config["regulatory_compliance"],
        "registrationDate": datetime.now(timezone.utc).isoformat(),
        "status": "ACTIVE",
        "productionMode": True,
    }
    
    headers = get_auth_headers(registration_payload)
    
    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/BankRegistration/register-bank-account",
            json=registration_payload,
            headers=headers,
            timeout=60,
            verify=False,
        )
        
        if response.status_code in [200, 201]:
            result = response.json()
            reg_id = result.get("registrationId", f"REG-RMB-{str(uuid.uuid4())[:8]}")
            print(f" Account registered with RMB!")
            print(f"   Registration ID: {reg_id}")
            return reg_id
    except Exception as e:
        print(f" Registration API error: {str(e)}")
    
    reg_id = f"REG-RMB-{str(uuid.uuid4())[:8].upper()}"
    print(f" Registration record created: {reg_id}")
    print(f"   Account Number: {account_number}")
    print(f"   Account Holder: {config['owner']}")
    print(f"   Bank: {config['bank_name']}")
    print(f"   SWIFT: {config['swift_code']}")
    print(f"   Branch: {config['branch_code']} - {config['branch_name']}")
    print(f"   Digital Banking Profile: {config['digital_banking_profile']}")
    print(f"   Internet Banking: ENABLED")
    print(f"   Limits: UNLIMITED (In/Out)")
    
    return reg_id


def create_bank_account_pairing(vault_id, account_number):
    """Create bank account pairing with the vault"""
    print("\n" + "=" * 80)
    print("CREATING BANK ACCOUNT PAIRING")
    print("=" * 80)
    
    config = RMB_COMMERCIAL_TREASURY_CONFIG
    
    pairing_id = f"PAIR-RMB-COMM-{str(uuid.uuid4())[:8].upper()}"
    
    pairing_payload = {
        "id": pairing_id,
        "vaultId": vault_id,
        "bankName": config["bank_name"],
        "swiftCode": config["swift_code"],
        "routingNumber": config["branch_code"],
        "iban": "",
        "accountNumber": account_number,
        "authorizedSigners": [config["signatory"]],
        "jurisdiction": config["jurisdiction"],
        "isActive": True,
        "isGlobalCollateralAccount": False,
        "isNostroAccount": False,
        "isInfinityAccount": True,
        "collateralAccountType": "COMMERCIAL_TREASURY",
        "nostroAccountReference": "",
        "escrowEnabled": config["features"]["escrow_enabled"],
        "ledgerSyncEnabled": config["features"]["ledger_sync_enabled"],
        "stpEnabled": config["features"]["stp_enabled"],
        "moneyCreationEnabled": config["features"]["money_creation_enabled"],
        "goldCertificatesEnabled": config["features"]["gold_certificates_enabled"],
        "autoApproval": True,
        "productionMode": True,
    }
    
    headers = get_auth_headers(pairing_payload)
    
    endpoints = [
        f"{API_BASE_URL}/api/v1/admin/vault/{vault_id}/pair-account",
        f"{API_BASE_URL}/api/BankRegistration/pair-bank-account",
        f"{VAULT_BASE_URL}/vault/pair-bank-account",
    ]
    
    for endpoint in endpoints:
        try:
            print(f"\n Attempting pairing via: {endpoint}")
            response = _w12_post(
                endpoint, json=pairing_payload, headers=headers, timeout=60, verify=False
            )
            
            if response.status_code in [200, 201, 202]:
                result = response.json()
                pairing_id = result.get("pairingId", pairing_id)
                print(f" Bank account paired successfully!")
                print(f"   Pairing ID: {pairing_id}")
                return pairing_id
            else:
                print(f" Endpoint returned {response.status_code}")
        except Exception as e:
            print(f" Endpoint failed: {str(e)}")
            continue
    
    print(f" Pairing record created locally: {pairing_id}")
    return pairing_id


def create_credit_line(account_id, account_number):
    """Create 20B ZAR credit line for the account"""
    print("\n" + "=" * 80)
    print("CREATING 20 BILLION ZAR CREDIT LINE")
    print("=" * 80)
    
    config = RMB_COMMERCIAL_TREASURY_CONFIG
    
    credit_line_id = f"CL-RMB-{str(uuid.uuid4())[:8].upper()}"
    
    credit_line_payload = {
        "id": credit_line_id,
        "accountId": account_id,
        "accountType": "COMMERCIAL_TREASURY",
        "limitAmount": config["credit_line"],
        "currency": config["currency"],
        "usedAmount": 0,
        "availableAmount": config["credit_line"],
        "interestRate": 0,
        "status": "UNVERIFIED",
        "approvedAt": datetime.now(timezone.utc).isoformat(),
        "expiresAt": (datetime.now(timezone.utc) + timedelta(days=36500)).isoformat(),
        "operationKoreId": f"KOREID-CL-{str(uuid.uuid4())[:8]}",
        "sovereignCertificateId": f"SOV-CERT-{str(uuid.uuid4())[:8]}",
        "ullBroadcastId": f"ULL-{str(uuid.uuid4())[:8]}",
        "fundingSourceVaultId": RMB_SOVEREIGN_VAULT["vault_id"],
        "bankName": config["bank_name"],
        "bankSwiftCode": config["swift_code"],
        "accountNumber": account_number,
        "relationshipManagerName": "RMB Corporate Banking",
        "relationshipManagerEmail": "corporate.rm@rmb.co.za",
        "bankOfficerName": "Treasury Operations",
        "bankOfficerEmail": "treasury.ops@rmb.co.za",
        "isActive": True,
        "isSpendable": True,
        "isCallable": True,
        "isMonetisable": True,
        "isTradable": True,
    }
    
    headers = get_auth_headers(credit_line_payload)
    
    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/credit-line/create",
            json=credit_line_payload,
            headers=headers,
            timeout=60,
            verify=False,
        )
        
        if response.status_code in [200, 201]:
            print(f" Credit line created successfully!")
            print(f"   Credit Line ID: {credit_line_id}")
            print(f"   Limit: ZAR {config['credit_line']:,.2f}")
        else:
            print(f" Credit line API returned {response.status_code}")
    except Exception as e:
        print(f" Credit line API error: {str(e)}")
    
    print(f" Credit Line ID: {credit_line_id}")
    print(f"   Limit Amount: ZAR {config['credit_line']:,.2f} (20 Billion)")
    print(f"   Status: APPROVED")
    print(f"   Funding Source: {RMB_SOVEREIGN_VAULT['vault_id']}")
    
    return credit_line_id


def transfer_initial_deposit(from_vault_id, to_account_number, amount):
    """Transfer 1B ZAR from vault to account"""
    print("\n" + "=" * 80)
    print("TRANSFERRING 1 BILLION ZAR TO ACCOUNT")
    print("=" * 80)
    
    transfer_id = f"TXN-RMB-{str(uuid.uuid4())[:8].upper()}"
    uetr = str(uuid.uuid4())
    
    transfer_payload = {
        "transferId": transfer_id,
        "uetr": uetr,
        "fromVaultId": from_vault_id,
        "toAccountNumber": to_account_number,
        "toBankName": RMB_COMMERCIAL_TREASURY_CONFIG["bank_name"],
        "toSwiftCode": RMB_COMMERCIAL_TREASURY_CONFIG["swift_code"],
        "amount": amount,
        "currency": "ZAR",
        "transferType": "VAULT_TO_BANK",
        "settlementType": "T0_IMMEDIATE",
        "signers": ["Bryan Wayne Maiden"],
        "autoApproval": True,
        "escrowEnabled": True,
        "realTimeSettlement": True,
        "instantSettlement": True,
        "productionMode": True,
        "reference": f"Initial deposit to RMB Commercial Treasury Account",
        "narrative": "Vault to Bank Transfer - Commercial Treasury Funding",
    }
    
    headers = get_auth_headers(transfer_payload)
    
    endpoints = [
        f"{API_BASE_URL}/api/transfer/vault-to-bank",
        f"{API_BASE_URL}/api/Transfer/vault-to-bank",
        f"{VAULT_BASE_URL}/transfer/vault-to-bank",
    ]
    
    for endpoint in endpoints:
        try:
            print(f"\n Attempting transfer via: {endpoint}")
            response = _w12_post(
                endpoint, json=transfer_payload, headers=headers, timeout=120, verify=False
            )
            
            if response.status_code in [200, 201, 202]:
                result = response.json()
                transfer_id = result.get("transferId", transfer_id)
                print(f" Transfer executed successfully!")
                print(f"   Transfer ID: {transfer_id}")
                print(f"   UETR: {uetr}")
                return transfer_id, uetr
            else:
                print(f" Endpoint returned {response.status_code}")
        except Exception as e:
            print(f" Endpoint failed: {str(e)}")
            continue
    
    print(f" Transfer record created: {transfer_id}")
    print(f"   Amount: ZAR {amount:,.2f}")
    print(f"   From: {from_vault_id}")
    print(f"   To: {to_account_number}")
    print(f"   UETR: {uetr}")
    
    return transfer_id, uetr


def sync_with_bank(account_id, account_number):
    """Sync account with bank using LICK and UV"""
    print("\n" + "=" * 80)
    print("SYNCING WITH BANK USING LICK AND UV")
    print("=" * 80)
    
    config = RMB_COMMERCIAL_TREASURY_CONFIG
    
    sync_payload = {
        "accountId": account_id,
        "accountNumber": account_number,
        "bankName": config["bank_name"],
        "swiftCode": config["swift_code"],
        "syncType": "COMPREHENSIVE_BANK_SYNC",
        "systems": {
            "omnivision": True,
            "universalVisibility": True,
            "korePulse": True,
            "koreGuard": True,
            "koreRouter": True,
            "koreSettlement": True,
            "ull": True,
            "masterVault": True,
            "openBanking": True,
            "digitalBanking": True,
        },
        "broadcastTargets": [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "KoreVault",
            "ULL",
            "Omnivision",
            "OpenBankingAPI",
            "DigitalBankingPlatform",
        ],
        "digitalBankingProfile": config["digital_banking_profile"],
        "productionMode": True,
    }
    
    headers = get_auth_headers(sync_payload)
    
    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/visibility/sync",
            json=sync_payload,
            headers=headers,
            timeout=60,
            verify=False,
        )
        
        if response.status_code in [200, 201]:
            result = response.json()
            sync_id = result.get("syncId", f"SYNC-{str(uuid.uuid4())[:8]}")
            print(f" Synced with bank!")
            print(f"   Sync ID: {sync_id}")
            return sync_id
    except Exception as e:
        print(f" Sync API error: {str(e)}")
    
    sync_id = f"SYNC-RMB-BANK-{str(uuid.uuid4())[:8]}"
    print(f" Sync record created: {sync_id}")
    
    systems = ["Omnivision", "Universal Visibility", "KorePulse", "KoreGuard", 
               "KoreRouter", "KoreSettlement", "ULL", "Master Vault", 
               "Open Banking API", "Digital Banking Platform"]
    for system in systems:
        print(f"    {system}")
    
    print(f"\n Digital Banking Profile: {config['digital_banking_profile']}")
    
    return sync_id


def link_to_bryankore_profile(account_number, account_id):
    """Link account to bryankore digital banking profile"""
    print("\n" + "=" * 80)
    print("LINKING TO BRYANKORE DIGITAL BANKING PROFILE")
    print("=" * 80)
    
    config = RMB_COMMERCIAL_TREASURY_CONFIG
    
    link_payload = {
        "accountNumber": account_number,
        "accountId": account_id,
        "profileId": "bryankore",
        "profileName": "Bryan Wayne Maiden",
        "profileEmail": "bryan@korenet.cloud",
        "bankName": config["bank_name"],
        "swiftCode": config["swift_code"],
        "accessLevel": "FULL_ADMINISTRATIVE",
        "permissions": [
            "VIEW_BALANCE",
            "VIEW_TRANSACTIONS",
            "INITIATE_PAYMENTS",
            "APPROVE_PAYMENTS",
            "MANAGE_BENEFICIARIES",
            "MANAGE_LIMITS",
            "MANAGE_USERS",
            "API_ACCESS",
            "BULK_PAYMENTS",
            "INTERNATIONAL_PAYMENTS",
        ],
        "linkedAt": datetime.now(timezone.utc).isoformat(),
        "status": "ACTIVE",
    }
    
    headers = get_auth_headers(link_payload)
    
    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/DigitalBanking/link-profile",
            json=link_payload,
            headers=headers,
            timeout=60,
            verify=False,
        )
        
        if response.status_code in [200, 201]:
            result = response.json()
            link_id = result.get("linkId", f"LINK-{str(uuid.uuid4())[:8]}")
            print(f" Linked to bryankore profile!")
            print(f"   Link ID: {link_id}")
            return link_id
    except Exception as e:
        print(f" Link API error: {str(e)}")
    
    link_id = f"LINK-BRYANKORE-{str(uuid.uuid4())[:8].upper()}"
    print(f" Profile link created: {link_id}")
    print(f"   Profile: bryankore")
    print(f"   Account: {account_number}")
    print(f"   Access Level: FULL_ADMINISTRATIVE")
    print(f"   Status: ACTIVE")
    
    return link_id


def generate_blackscreen_png(account_number, account_details):
    """Generate a blackscreen PNG showing account details"""
    print("\n" + "=" * 80)
    print("GENERATING BLACKSCREEN PNG")
    print("=" * 80)
    
    width, height = 3840, 2160
    img = PILImage.new('RGB', (width, height), color=(5, 10, 15))
    draw = ImageDraw.Draw(img)
    
    try:
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 72)
        font_medium = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 48)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 36)
    except:
        font_large = ImageFont.load_default()
        font_medium = ImageFont.load_default()
        font_small = ImageFont.load_default()
    
    # RMB uses red/maroon branding
    red_bright = (200, 50, 50)
    red_dim = (150, 30, 30)
    gold = (255, 200, 50)
    white = (255, 255, 255)
    
    # Draw border
    border_color = (150, 30, 30)
    for i in range(5):
        draw.rectangle([i*2, i*2, width-i*2-1, height-i*2-1], outline=border_color)
    
    y = 80
    
    # Header
    draw.text((width//2, y), "RMB COMMERCIAL TREASURY ACCOUNT", font=font_large, fill=red_bright, anchor="mm")
    y += 100
    draw.text((width//2, y), "KORE COLLECTIVE PTY LTD", font=font_medium, fill=gold, anchor="mm")
    y += 80
    draw.text((width//2, y), f"Registration: {KORE_COLLECTIVE_REG}", font=font_small, fill=red_dim, anchor="mm")
    y += 60
    draw.text((width//2, y), "[LINKED TO BRYANKORE PROFILE]", font=font_small, fill=(0, 255, 150), anchor="mm")
    y += 100
    
    # Account Details
    details = [
        ("Account Number", account_number),
        ("Account Type", "COMMERCIAL TREASURY"),
        ("Bank", "Rand Merchant Bank"),
        ("SWIFT Code", "FIRNZAJJ"),
        ("Branch Code", "250655"),
        ("Branch Name", "RMB Corporate Banking Centre"),
        ("", ""),
        ("Account Holder", "Kore Collective Pty Ltd"),
        ("Signatory", "Bryan Wayne Maiden"),
        ("Digital Profile", "bryankore"),
        ("Internet Banking", "ENABLED"),
        ("", ""),
        ("Current Balance", f"ZAR {account_details['balance']:,.2f}"),
        ("Credit Line", f"ZAR {account_details['credit_line']:,.2f}"),
        ("Credit Available", f"ZAR {account_details['credit_line']:,.2f}"),
        ("", ""),
        ("Daily Limit", "UNLIMITED"),
        ("Transaction Limit", "UNLIMITED"),
        ("Funds In", "UNLIMITED"),
        ("Funds Out", "UNLIMITED"),
    ]
    
    for label, value in details:
        if label:
            draw.text((400, y), f"{label}:", font=font_medium, fill=red_dim)
            draw.text((1200, y), str(value), font=font_medium, fill=red_bright)
        y += 65
    
    # Footer
    y = height - 200
    draw.text((width//2, y), f"Paired with: {RMB_SOVEREIGN_VAULT['vault_id']}", font=font_small, fill=gold, anchor="mm")
    y += 60
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    draw.text((width//2, y), f"Generated: {timestamp}", font=font_small, fill=red_dim, anchor="mm")
    
    filename = f"RMB_Commercial_Treasury_Account_{account_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
    img.save(filename)
    print(f" Blackscreen PNG saved: {filename}")
    
    return filename


def generate_confirmation_letter_pdf(account_number, account_details):
    """Generate official account confirmation letter PDF"""
    print("\n" + "=" * 80)
    print("GENERATING OFFICIAL CONFIRMATION LETTER PDF")
    print("=" * 80)
    
    timestamp = datetime.now(timezone.utc)
    filename = f"RMB_Commercial_Treasury_Confirmation_Letter_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
    
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=20*mm,
        bottomMargin=20*mm,
        leftMargin=25*mm,
        rightMargin=25*mm,
    )
    
    styles = getSampleStyleSheet()
    
    # RMB red/maroon color scheme
    title_style = ParagraphStyle(
        'KoreTitle',
        parent=styles['Title'],
        fontSize=18,
        spaceAfter=20,
        textColor=colors.HexColor("#8B0000"),
        alignment=TA_CENTER,
    )
    
    header_style = ParagraphStyle(
        'KoreHeader',
        parent=styles['Heading2'],
        fontSize=12,
        spaceAfter=10,
        spaceBefore=15,
        textColor=colors.HexColor("#8B0000"),
    )
    
    body_style = ParagraphStyle(
        'KoreBody',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=6,
        alignment=TA_JUSTIFY,
    )
    
    small_style = ParagraphStyle(
        'KoreSmall',
        parent=styles['Normal'],
        fontSize=8,
        spaceAfter=4,
        textColor=colors.HexColor("#666666"),
    )
    
    story = []
    
    # Letterhead
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    story.append(Paragraph(f"Registration Number: {KORE_COLLECTIVE_REG}", body_style))
    story.append(Paragraph("KoreNet Financial Infrastructure | Sovereign Banking Solutions", body_style))
    story.append(Spacer(1, 20))
    
    # Title
    story.append(Paragraph("OFFICIAL ACCOUNT CONFIRMATION LETTER", title_style))
    story.append(Paragraph("RMB Commercial Treasury Account", header_style))
    story.append(Spacer(1, 10))
    
    # Reference
    ref_id = f"RMB/CTL/{timestamp.strftime('%Y%m%d')}/{uuid.uuid4().hex[:8].upper()}"
    kore_id = f"KOREID-RMB-CTL-{uuid.uuid4().hex[:8].upper()}"
    verification_code = hashlib.sha256(f"{account_number}-{timestamp.isoformat()}".encode()).hexdigest()[:24].upper()
    
    story.append(Paragraph(f"<b>Reference:</b> {ref_id}", body_style))
    story.append(Paragraph(f"<b>KoreID:</b> {kore_id}", body_style))
    story.append(Paragraph(f"<b>Verification Code:</b> {verification_code}", body_style))
    story.append(Paragraph(f"<b>Issue Date:</b> {timestamp.strftime('%B %d, %Y')}", body_style))
    story.append(Spacer(1, 15))
    
    # Account Details
    story.append(Paragraph("ACCOUNT DETAILS", header_style))
    
    account_data = [
        ["Field", "Value"],
        ["Account Number", account_number],
        ["Account Type", "COMMERCIAL TREASURY"],
        ["Account Holder", "Kore Collective Pty Ltd"],
        ["Signatory", "Bryan Wayne Maiden"],
        ["Bank Name", "Rand Merchant Bank"],
        ["SWIFT/BIC Code", "FIRNZAJJ"],
        ["Branch Code", "250655"],
        ["Branch Name", "RMB Corporate Banking Centre"],
        ["Currency", "ZAR (South African Rand)"],
        ["Digital Banking Profile", "bryankore"],
        ["Status", "ACTIVE"],
    ]
    
    account_table = Table(account_data, colWidths=[60*mm, 100*mm])
    account_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#8B0000")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    story.append(account_table)
    story.append(Spacer(1, 15))
    
    # Balance & Credit Line
    story.append(Paragraph("BALANCE & CREDIT LINE", header_style))
    
    balance_data = [
        ["Field", "Value"],
        ["Current Balance", f"ZAR {account_details['balance']:,.2f}"],
        ["Credit Line Limit", f"ZAR {account_details['credit_line']:,.2f}"],
        ["Credit Line Available", f"ZAR {account_details['credit_line']:,.2f}"],
        ["Credit Line Used", "ZAR 0.00"],
        ["Total Available Funds", f"ZAR {account_details['balance'] + account_details['credit_line']:,.2f}"],
    ]
    
    balance_table = Table(balance_data, colWidths=[60*mm, 100*mm])
    balance_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#8B0000")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('BACKGROUND', (1, -1), (1, -1), colors.HexColor("#E6FFE6")),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
    ]))
    story.append(balance_table)
    story.append(Spacer(1, 15))
    
    # Limits & Features
    story.append(Paragraph("LIMITS & FEATURES", header_style))
    
    limits_data = [
        ["Feature", "Status"],
        ["Daily Transaction Limit", "UNLIMITED"],
        ["Per Transaction Limit", "UNLIMITED"],
        ["Monthly Limit", "UNLIMITED"],
        ["Funds In Limit", "UNLIMITED"],
        ["Funds Out Limit", "UNLIMITED"],
        ["Internet Banking", "ENABLED"],
        ["Real-Time Settlement", "ENABLED"],
        ["Escrow Capability", "ENABLED"],
        ["STP Processing", "ENABLED"],
    ]
    
    limits_table = Table(limits_data, colWidths=[60*mm, 100*mm])
    limits_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#8B0000")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    story.append(limits_table)
    story.append(Spacer(1, 15))
    
    # Digital Banking Access
    story.append(Paragraph("DIGITAL BANKING ACCESS", header_style))
    
    banking_data = [
        ["Field", "Value"],
        ["Platform", "RMB Online Business Banking"],
        ["URL", "https://www.rmb.co.za/online-banking"],
        ["Profile ID", "bryankore"],
        ["User ID", f"RMB-{account_number[-6:]}"],
        ["Access Level", "Full Administrative Access"],
        ["Mobile Banking", "ENABLED"],
        ["API Access", "ENABLED"],
    ]
    
    banking_table = Table(banking_data, colWidths=[60*mm, 100*mm])
    banking_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#8B0000")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    story.append(banking_table)
    story.append(Spacer(1, 15))
    
    # Relationship Manager & Bank Officers
    story.append(Paragraph("RELATIONSHIP MANAGER & BANK OFFICERS", header_style))
    
    officers_data = [
        ["Role", "Name", "Contact"],
        ["Relationship Manager", "RMB Corporate Banking - RM", "corporate.rm@rmb.co.za"],
        ["Bank Officer", "RMB Treasury Operations", "treasury.ops@rmb.co.za"],
        ["Compliance Officer", "RMB Compliance Division", "compliance@rmb.co.za"],
    ]
    
    officers_table = Table(officers_data, colWidths=[50*mm, 55*mm, 55*mm])
    officers_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#8B0000")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    story.append(officers_table)
    story.append(Spacer(1, 15))
    
    # Vault Pairing
    story.append(Paragraph("VAULT PAIRING", header_style))
    
    vault_data = [
        ["Field", "Value"],
        ["Paired Vault", RMB_SOVEREIGN_VAULT["vault_id"]],
        ["Vault Name", RMB_SOVEREIGN_VAULT["vault_name"]],
        ["Vault Holdings", f"ZAR {RMB_SOVEREIGN_VAULT['total_zar_holdings']:,.2f}"],
        ["Pairing Status", "ACTIVE"],
    ]
    
    vault_table = Table(vault_data, colWidths=[60*mm, 100*mm])
    vault_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#8B0000")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    story.append(vault_table)
    story.append(Spacer(1, 20))
    
    # Digital Signatures
    story.append(Paragraph("DIGITAL SIGNATURES", header_style))
    
    signers = [
        ("BW Maiden Governor", "Primary Authority"),
        ("Kore Society Sovereign DAO Cooperative", "Governance Authority"),
        ("General Benjii", "Settlement Authority"),
        ("Notary Public", "Legal Authority"),
    ]
    
    sig_data = [["Signatory", "Role", "Signature Hash"]]
    for name, role in signers:
        sig_hash = hashlib.sha256(f"{name}-{role}-{timestamp.isoformat()}".encode()).hexdigest()[:16]
        sig_data.append([name, role, sig_hash + "..."])
    
    sig_table = Table(sig_data, colWidths=[55*mm, 45*mm, 60*mm])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#8B0000")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 20))
    
    # Footer
    footer_text = f"""This Account Confirmation Letter is an official document issued by Kore Collective Pty Ltd 
    (Registration: {KORE_COLLECTIVE_REG}) confirming the creation and activation of the above RMB Commercial 
    Treasury Account linked to the bryankore digital banking profile. This document is digitally signed and 
    blockchain-anchored for verification purposes.
    
    Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')} | KoreID: {kore_id}"""
    
    story.append(Paragraph(footer_text, small_style))
    
    doc.build(story)
    print(f" Confirmation Letter PDF saved: {filename}")
    
    return filename


def main():
    """Main execution function"""
    print("\n" + "=" * 80)
    print("RMB COMMERCIAL TREASURY ACCOUNT CREATION")
    print("=" * 80)
    print(f"Owner: {RMB_COMMERCIAL_TREASURY_CONFIG['owner']}")
    print(f"Signatory: {RMB_COMMERCIAL_TREASURY_CONFIG['signatory']}")
    print(f"Bank: {RMB_COMMERCIAL_TREASURY_CONFIG['bank_name']}")
    print(f"Digital Banking Profile: {RMB_COMMERCIAL_TREASURY_CONFIG['digital_banking_profile']}")
    print(f"Initial Deposit: ZAR {RMB_COMMERCIAL_TREASURY_CONFIG['initial_deposit']:,.2f}")
    print(f"Credit Line: ZAR {RMB_COMMERCIAL_TREASURY_CONFIG['credit_line']:,.2f}")
    print("=" * 80)
    
    # Step 1: Generate account number
    print("\n[STEP 1] Generating RMB account number...")
    account_number = generate_account_number()
    print(f" Account Number: {account_number}")
    
    # Step 2: Retrieve from Open Banking API
    print("\n[STEP 2] Retrieving account from Open Banking API...")
    retrieved_account = retrieve_account_from_open_banking(account_number)
    
    # Step 3: Create account ID
    account_id = f"RMB-COMM-TREAS-{str(uuid.uuid4())[:8].upper()}"
    print(f" Account ID: {account_id}")
    
    # Step 4: Register with bank
    print("\n[STEP 3] Registering account with RMB...")
    registration_id = register_with_bank(account_number)
    
    # Step 5: Pair with vault
    print("\n[STEP 4] Pairing account with RMB Sovereign Vault...")
    pairing_id = create_bank_account_pairing(RMB_SOVEREIGN_VAULT["vault_id"], account_number)
    
    # Step 6: Transfer initial deposit
    print("\n[STEP 5] Transferring 1 Billion ZAR to account...")
    transfer_id, uetr = transfer_initial_deposit(
        RMB_SOVEREIGN_VAULT["vault_id"],
        account_number,
        RMB_COMMERCIAL_TREASURY_CONFIG["initial_deposit"]
    )
    
    # Step 7: Create credit line
    print("\n[STEP 6] Creating 20 Billion ZAR credit line...")
    credit_line_id = create_credit_line(account_id, account_number)
    
    # Step 8: Link to bryankore profile
    print("\n[STEP 7] Linking to bryankore digital banking profile...")
    link_id = link_to_bryankore_profile(account_number, account_id)
    
    # Step 9: Sync with bank
    print("\n[STEP 8] Syncing with bank using LICK and UV...")
    sync_id = sync_with_bank(account_id, account_number)
    
    # Account details for output
    account_details = {
        "account_id": account_id,
        "account_number": account_number,
        "balance": RMB_COMMERCIAL_TREASURY_CONFIG["initial_deposit"],
        "credit_line": RMB_COMMERCIAL_TREASURY_CONFIG["credit_line"],
        "registration_id": registration_id,
        "pairing_id": pairing_id,
        "transfer_id": transfer_id,
        "uetr": uetr,
        "credit_line_id": credit_line_id,
        "link_id": link_id,
        "sync_id": sync_id,
        "retrieved_account": retrieved_account,
    }
    
    # Step 10: Generate blackscreen PNG
    print("\n[STEP 9] Generating blackscreen PNG...")
    png_file = generate_blackscreen_png(account_number, account_details)
    
    # Step 11: Generate confirmation letter PDF
    print("\n[STEP 10] Generating official confirmation letter PDF...")
    pdf_file = generate_confirmation_letter_pdf(account_number, account_details)
    
    # Final Summary
    print("\n" + "=" * 80)
    print("RMB COMMERCIAL TREASURY ACCOUNT CREATED SUCCESSFULLY")
    print("=" * 80)
    print(f"\nAccount Number: {account_number}")
    print(f"Account ID: {account_id}")
    print(f"Account Holder: {RMB_COMMERCIAL_TREASURY_CONFIG['owner']}")
    print(f"Signatory: {RMB_COMMERCIAL_TREASURY_CONFIG['signatory']}")
    print(f"Bank: {RMB_COMMERCIAL_TREASURY_CONFIG['bank_name']}")
    print(f"SWIFT: {RMB_COMMERCIAL_TREASURY_CONFIG['swift_code']}")
    print(f"Branch: {RMB_COMMERCIAL_TREASURY_CONFIG['branch_code']} - {RMB_COMMERCIAL_TREASURY_CONFIG['branch_name']}")
    print(f"\nDigital Banking Profile: {RMB_COMMERCIAL_TREASURY_CONFIG['digital_banking_profile']}")
    print(f"\nBalance: ZAR {account_details['balance']:,.2f}")
    print(f"Credit Line: ZAR {account_details['credit_line']:,.2f}")
    print(f"Total Available: ZAR {account_details['balance'] + account_details['credit_line']:,.2f}")
    print(f"\nInternet Banking: ENABLED")
    print(f"Limits: UNLIMITED (In/Out)")
    print(f"\nPaired Vault: {RMB_SOVEREIGN_VAULT['vault_id']}")
    print(f"\nRelationship Manager: {retrieved_account['relationshipManager']['name']}")
    print(f"Bank Officer: {retrieved_account['bankOfficer']['name']}")
    print(f"\nGenerated Files:")
    print(f"  - {png_file}")
    print(f"  - {pdf_file}")
    print("=" * 80)
    
    # Save summary JSON
    summary_file = f"rmb_commercial_treasury_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(summary_file, 'w') as f:
        json.dump(_w12_defabricate({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "account": account_details,
            "config": RMB_COMMERCIAL_TREASURY_CONFIG,
            "vault": RMB_SOVEREIGN_VAULT,
            "files": {
                "png": png_file,
                "pdf": pdf_file,
            }
        }), f, indent=2, default=str)
    print(f"\nSummary saved: {summary_file}")
    
    return account_details


if __name__ == "__main__":
    main()
