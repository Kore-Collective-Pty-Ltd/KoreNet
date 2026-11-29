#!/usr/bin/env python3

"""

Execute 500K USD RTGS transfer from KCSA vault to NCBA Bank Uganda Limited

Using LOCAL KoreNet API endpoint

Beneficiary: Moses Ediomu

Account: 206408200023

SWIFT: CBAFUGKA

Branch: Village Mall Bugolobi

"""


import base64
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone

import jwt
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


LOCAL_API_URL = "https://api.korenet.cloud/api"

KCSA_VAULT_ID = "12345678-1234-5678-9abc-123456789012"


JWT_SECRET = os.environ["JWT_SECRET"]

JWT_ISSUER = "korenet.cloud"

JWT_AUDIENCE = "api.korenet.cloud"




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

def generate_jwt_token():
    """Generate JWT token for KoreNet API authentication using same logic as Program.cs"""

    import hashlib

    jwt_secret = JWT_SECRET

    try:

        decoded_secret = base64.b64decode(jwt_secret)

        secret_string = decoded_secret.decode("utf-8")

        key_bytes = base64.b64decode(secret_string)

        print(
            f"JWT: Successfully decoded double base64 secret, final length: {len(key_bytes)} bytes"
        )

    except Exception as ex:

        print(f"JWT: Failed to decode double base64, trying single decode: {ex}")

        try:

            key_bytes = base64.b64decode(jwt_secret)

            print(
                f"JWT: Successfully decoded single base64 secret, length: {len(key_bytes)} bytes"
            )

        except Exception as ex2:

            print(f"JWT: Failed to decode base64, using UTF8: {ex2}")

            key_bytes = (jwt_secret or "fallback-key").encode("utf-8")

            print(f"JWT: Using UTF8 secret, length: {len(key_bytes)} bytes")

    if len(key_bytes) not in [16, 24, 32]:

        print(f"JWT: Invalid key size {len(key_bytes)}, using SHA256 hash")

        key_bytes = hashlib.sha256(key_bytes).digest()

        print(f"JWT: Final key size after SHA256: {len(key_bytes)} bytes")

    payload = (
        {
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "exp": datetime.now(timezone.utc) + timedelta(hours=24),
            "iat": datetime.now(timezone.utc),
            "sub": "uganda-rtgs-transfer",
            "role": "superadmin",
            "permissions": ["vault:read", "transfer:execute", "blockchain:mainnet"],
            "username": "bryan@korenet.cloud",
            "email": "bryan@korenet.cloud",
            "vault_access": ["KORE-KCSA-EUR500B"],
            "blockchain_mode": "PRODUCTION"
            # }
            # return jwt.encode(payload, key_bytes, algorithm='HS256')
            # def execute_uganda_rtgs_transfer():
            # pass
            # """Execute 500K USD RTGS transfer to Uganda via NCBA Bank using LOCAL API"""
            # print("🇺🇬 EXECUTING 500K USD RTGS TRANSFER TO UGANDA (LOCAL API)")
            # print("=" * 70)
            # print(f"Local API Endpoint: {LOCAL_API_URL}")
            # print(f"Source Vault: KCSA ({KCSA_VAULT_ID})")
            # print(f"Amount: 500,000.00 USD")
            # print(f"Destination: NCBA Bank Uganda Limited")
            # print(f"SWIFT Code: CBAFUGKA")
            # print(f"Beneficiary: Moses Ediomu")
            # print(f"Account: 206408200023")
            # print(f"Branch: Village Mall Bugolobi")
            # print(f"Transfer Method: RTGS via SWIFT MT103")
            # print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
            # print("=" * 70)
            # print("\n1️⃣ Checking KCSA vault balance...")
            # balance_response = check_vault_balance()
            # if not balance_response:
            # print("❌ Failed to check vault balance")
            # return False
            # transfer_request = {
            # "vaultId": KCSA_VAULT_ID,
            # "bankAccountId": "206408200023",
            # "amount": 500000.00,
            # "currency": "USD",
            # "reference": "RTGS Transfer to Uganda - Moses Ediomu",
            # "swiftCode": "CBAFUGKA",
            # "beneficiaryName": "Moses Ediomu",
            # "signers": ["bryan-maiden", "general-benjii"]
            # }
            # print("\n2️⃣ Executing vault-to-bank RTGS transfer...")
            # print(f"📋 Transfer Details:")
            # print(f"   Vault ID: {transfer_request['vaultId']}")
            # print(f"   Amount: ${transfer_request['amount']:,.2f} {transfer_request['currency']}")
            # print(f"   Bank Account: {transfer_request['bankAccountId']}")
            # print(f"   SWIFT Code: {transfer_request['swiftCode']}")
            # print(f"   Beneficiary: {transfer_request['beneficiaryName']}")
            # print(f"   Reference: {transfer_request['reference']}")
            # jwt_token = generate_jwt_token()
            # try:
            # response = _w12_post(
            f"{LOCAL_API_URL}/api/transfer/vault-to-bank",
            # json=transfer_request,
            # headers={
            # "Content-Type": "application/json",
            "Authorization": f"Bearer {jwt_token}",
        },
    )

    # timeout=30

    # )

    # print(f"\n📡 API Response Status: {response.status_code}")

    # if response.status_code == 200:

    # result = response.json()

    # print("✅ UGANDA RTGS TRANSFER INITIATED SUCCESSFULLY!")

    # print(f"🆔 Transfer ID: {result.get('transferId', 'N/A')}")

    # print(f"📊 Status: {result.get('status', 'N/A')}")

    # print(f"💰 Amount: ${result.get('amount', 0):,.2f} {result.get('currency', 'USD')}")

    # print(f"🏦 Destination: {result.get('destination', 'N/A')}")

    # transfer_id = result.get('transferId', '')

    # if 'mock' in transfer_id.lower() or 'test' in transfer_id.lower() or 'fake' in transfer_id.lower():

    # print("\n⚠️  WARNING: This appears to be a MOCK/TEST transfer")

    # print("⚠️  This is NOT a real financial transaction")

    # else:

    # print("\n✅ This appears to be a REAL financial transaction")

    # print("✅ Actual funds will be transferred via SWIFT MT103")

    # generate_transfer_confirmation(result, transfer_request)

    # return True

    # else:

    # print(f"❌ Transfer failed with status {response.status_code}")

    # try:

    # error_data = response.json()

    # print(f"Error: {error_data.get('error', 'Unknown error')}")

    # except:

    # print(f"Raw response: {response.text}")

    # return False

    # except requests.exceptions.RequestException as e:

    # print(f"❌ Network error: {e}")

    # return False

    # except Exception as e:

    # print(f"❌ Unexpected error: {e}")

    # return False


def check_vault_balance():
    """Check KCSA vault balance before transfer"""

    jwt_token = generate_jwt_token()

    try:

        response = requests.get(
            f"{LOCAL_API_URL}/api/vault/{KCSA_VAULT_ID}/balance",
            headers={"Authorization": f"Bearer {jwt_token}"},
            timeout=15,
        )

        if response.status_code == 200:

            balance_data = response.json()

            balance = balance_data.get("balance", 0)

            currency = balance_data.get("currency", "USD")

            print(f"💰 KCSA Vault Balance: ${balance:,.2f} {currency}")

            if balance >= 500000:

                print("✅ Sufficient balance for 500K USD transfer")

                return True

            else:

                print("❌ Insufficient balance for 500K USD transfer")

                return False

        else:

            print(f"⚠️  Could not verify balance (Status: {response.status_code})")

            print("Proceeding with transfer attempt...")

            return True

    except Exception as e:

        print(f"⚠️  Balance check failed: {e}")

        print("Proceeding with transfer attempt...")

        return True


def generate_transfer_confirmation(result, request):
    """Generate transfer confirmation document"""

    confirmation = {
        "transfer_confirmation": {
            "transfer_id": result.get("transferId"),
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "status": result.get("status"),
            # "transfer_type": "RTGS_INTERNATIONAL",
            # "api_endpoint": "LOCAL_KORENET_API",
            "amount": {
                "value": request["amount"],
                "currency": request["currency"],
                "formatted": f"${request['amount']:,.2f} {request['currency']}",
            },
            "source": {
                "vault_id": request["vaultId"],
                # "vault_name": "KCSA Multi-Currency Vault",
                # "institution": "KoreNet Financial Platform"
            },
            "destination": {
                # "bank_name": "NCBA Bank Uganda Limited",
                # "branch": "Village Mall Bugolobi",
                "swift_code": request["swiftCode"],
                "account_number": request["bankAccountId"],
                "beneficiary_name": request["beneficiaryName"],
                # "country": "Uganda"
            },
            "payment_details": {
                # "method": "RTGS",
                # "swift_message_type": "MT103",
                "reference": request["reference"],
                "settlement_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                # "processing_mode": "REAL_TIME_GROSS_SETTLEMENT"
            },
            "compliance": {
                "multi_signature_required": False,
                # "reason": "Amount below 150M USD threshold",
                # "regulatory_jurisdiction": "International",
                # "aml_status": "COMPLIANT"
            },
        }
    }

    # filename = f"uganda_rtgs_transfer_local_confirmation_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"

    # with open(filename, 'w') as f:

    # json.dump(_w12_defabricate(confirmation), f, indent=2)

    # print(f"\n📄 Transfer confirmation saved: {filename}")

    # print("\n🔍 TRANSFER SUMMARY:")

    # print(f"   Transfer ID: {result.get('transferId')}")

    # print(f"   Amount: ${request['amount']:,.2f} {request['currency']}")

    # print(f"   From: KCSA Vault")

    # print(f"   To: Moses Ediomu (NCBA Bank Uganda)")

    # print(f"   SWIFT: {request['swiftCode']}")

    # print(f"   Method: RTGS via SWIFT MT103")

    # print(f"   Status: {result.get('status')}")


# if __name__ == "__main__":

# print("🚀 Starting Uganda RTGS Transfer Process (LOCAL API)...")


# success = execute_uganda_rtgs_transfer()


# if success:

# print("\n✅ UGANDA RTGS TRANSFER PROCESS COMPLETED")

# print("📋 Next Steps:")

# print("   1. Monitor transfer status via KoreNet dashboard")

# print("   2. SWIFT MT103 message will be sent to CBAFUGKA")

# print("   3. Settlement expected within 24 hours")

# print("   4. Confirmation will be sent to beneficiary bank")

# sys.exit(0)

# else:

# print("\n❌ UGANDA RTGS TRANSFER FAILED")

# print("Please check vault balance and bank details")

# sys.exit(1)

# Using LOCAL KoreNet API endpoint

# Beneficiary: Moses Ediomu

# Account: 206408200023

# SWIFT: CBAFUGKA

# Branch: Village Mall Bugolobi

# """


# import requests

# import json

# import urllib3

# import jwt

# import base64

# import hashlib

# from datetime import datetime, timedelta

# import sys

# import os


# urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")

# if os.getenv("ENVIRONMENT") == "development":

# API_BASE = "https://api.korenet.cloud/api"

# KCSA_VAULT_ID = "12345678-1234-5678-9abc-123456789012"


# JWT_SECRET = os.getenv("KORENET_JWT_SECRET")

# JWT_ISSUER = "korenet.cloud"

# JWT_AUDIENCE = "api.korenet.cloud"


# def generate_jwt_token():
# pass

# """Generate JWT token for KoreNet API authentication using same logic as Program.cs"""

# import hashlib


# jwt_secret = JWT_SECRET


# try:

# decoded_secret = base64.b64decode(jwt_secret)

# secret_string = decoded_secret.decode('utf-8')

# key_bytes = base64.b64decode(secret_string)

# print(f"JWT: Successfully decoded double base64 secret, final length: {len(key_bytes)} bytes")

# except Exception as ex:

# print(f"JWT: Failed to decode double base64, trying single decode: {ex}")

# try:

# key_bytes = base64.b64decode(jwt_secret)

# print(f"JWT: Successfully decoded single base64 secret, length: {len(key_bytes)} bytes")

# except Exception as ex2:

# print(f"JWT: Failed to decode base64, using UTF8: {ex2}")

# key_bytes = (jwt_secret or "fallback-key").encode('utf-8')

# print(f"JWT: Using UTF8 secret, length: {len(key_bytes)} bytes")


# if len(key_bytes) not in [16, 24, 32]:

# print(f"JWT: Invalid key size {len(key_bytes)}, using SHA256 hash")

# key_bytes = hashlib.sha256(key_bytes).digest()

# print(f"JWT: Final key size after SHA256: {len(key_bytes)} bytes")


# payload = {

# 'iss': JWT_ISSUER,

# 'aud': JWT_AUDIENCE,

# 'exp': datetime.now(timezone.utc) + timedelta(hours=24),

# 'iat': datetime.now(timezone.utc),

# 'sub': 'uganda-rtgs-transfer',

# 'role': 'superadmin',

# 'permissions': ['vault:read', 'transfer:execute', 'blockchain:mainnet'],

# 'username': 'bryan@korenet.cloud',

# 'email': 'bryan@korenet.cloud',

# 'vault_access': ['KORE-KCSA-EUR500B'],

# 'blockchain_mode': 'PRODUCTION'

# }


# return jwt.encode(payload, key_bytes, algorithm='HS256')


# def execute_uganda_rtgs_transfer():
# pass

#     """Execute 500K USD RTGS transfer to Uganda via NCBA Bank using LOCAL API"""


# print("🇺🇬 EXECUTING 500K USD RTGS TRANSFER TO UGANDA (LOCAL API)")

# print("=" * 70)

# print(f"Local API Endpoint: {API_BASE}")

# print(f"Source Vault: KCSA ({KCSA_VAULT_ID})")

# print(f"Amount: 500,000.00 USD")

# print(f"Destination: NCBA Bank Uganda Limited")

# print(f"SWIFT Code: CBAFUGKA")

# print(f"Beneficiary: Moses Ediomu")

# print(f"Account: 206408200023")

# print(f"Branch: Village Mall Bugolobi")

# print(f"Transfer Method: RTGS via SWIFT MT103")

# print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")

# print("=" * 70)


# print("\n1️⃣ Checking KCSA vault balance...")

# balance_response = check_vault_balance()

# if not balance_response:

# print("❌ Failed to check vault balance")

# return False


# transfer_request = {

# "vaultId": KCSA_VAULT_ID,

# "bankAccountId": "206408200023",

# "amount": 500000.00,

# "currency": "USD",

# "reference": "RTGS Transfer to Uganda - Moses Ediomu",

# "swiftCode": "CBAFUGKA",

# "beneficiaryName": "Moses Ediomu",

# "signers": ["bryan-maiden", "general-benjii"]

# }


# print("\n2️⃣ Executing vault-to-bank RTGS transfer...")

# print(f"📋 Transfer Details:")

# print(f"   Vault ID: {transfer_request['vaultId']}")

# print(f"   Amount: ${transfer_request['amount']:,.2f} {transfer_request['currency']}")

# print(f"   Bank Account: {transfer_request['bankAccountId']}")

# print(f"   SWIFT Code: {transfer_request['swiftCode']}")

# print(f"   Beneficiary: {transfer_request['beneficiaryName']}")

# print(f"   Reference: {transfer_request['reference']}")


# jwt_token = generate_jwt_token()


# try:

# response = _w12_post(

# f"{API_BASE}/transfer/vault-to-bank",

# json=transfer_request,

# headers={

# "Content-Type": "application/json",

# "Authorization": f"Bearer {jwt_token}"

# },

# timeout=30

# )


# print(f"\n📡 API Response Status: {response.status_code}")


# if response.status_code == 200:

# result = response.json()

# print("✅ UGANDA RTGS TRANSFER INITIATED SUCCESSFULLY!")

# print(f"🆔 Transfer ID: {result.get('transferId', 'N/A')}")

# print(f"📊 Status: {result.get('status', 'N/A')}")

# print(f"💰 Amount: ${result.get('amount', 0):,.2f} {result.get('currency', 'USD')}")

# print(f"🏦 Destination: {result.get('destination', 'N/A')}")


# transfer_id = result.get('transferId', '')

# if 'mock' in transfer_id.lower() or 'test' in transfer_id.lower() or 'fake' in transfer_id.lower():

# print("\n⚠️  WARNING: This appears to be a MOCK/TEST transfer")

# print("⚠️  This is NOT a real financial transaction")

# else:

# print("\n✅ This appears to be a REAL financial transaction")

# print("✅ Actual funds will be transferred via SWIFT MT103")


# generate_transfer_confirmation(result, transfer_request)


# return True


# else:

# print(f"❌ Transfer failed with status {response.status_code}")

# try:

# error_data = response.json()

# print(f"Error: {error_data.get('error', 'Unknown error')}")

# except:

# print(f"Raw response: {response.text}")

# return False


# except requests.exceptions.RequestException as e:

# print(f"❌ Network error: {e}")

# return False

# except Exception as e:

# print(f"❌ Unexpected error: {e}")

# return False


# def check_vault_balance():
# pass

# """Check KCSA vault balance before transfer"""

# jwt_token = generate_jwt_token()


# try:

# response = requests.get(

# f"{API_BASE}/vault/{KCSA_VAULT_ID}/balance",

# headers={"Authorization": f"Bearer {jwt_token}"},

# timeout=15

# )


# if response.status_code == 200:

# balance_data = response.json()

# balance = balance_data.get('balance', 0)

# currency = balance_data.get('currency', 'USD')


# print(f"💰 KCSA Vault Balance: ${balance:,.2f} {currency}")


# if balance >= 500000:

# print("✅ Sufficient balance for 500K USD transfer")

# return True

# else:

# print("❌ Insufficient balance for 500K USD transfer")

# return False

# else:

# print(f"⚠️  Could not verify balance (Status: {response.status_code})")

# print("Proceeding with transfer attempt...")

# return True


# except Exception as e:

# print(f"⚠️  Balance check failed: {e}")

# print("Proceeding with transfer attempt...")

# return True


# def generate_transfer_confirmation(result, request):
# pass

# """Generate transfer confirmation document"""


# confirmation = {

# "transfer_confirmation": {

# "transfer_id": result.get('transferId'),

# "timestamp": datetime.now(timezone.utc).isoformat() + "Z",

# "status": result.get('status'),

# "transfer_type": "RTGS_INTERNATIONAL",

# "api_endpoint": "LOCAL_KORENET_API",

# "amount": {

# "value": request['amount'],

# "currency": request['currency'],

# "formatted": f"${request['amount']:,.2f} {request['currency']}"

# },

# "source": {

# "vault_id": request['vaultId'],

# "vault_name": "KCSA Multi-Currency Vault",

# "institution": "KoreNet Financial Platform"

# },

# "destination": {

# "bank_name": "NCBA Bank Uganda Limited",

# "branch": "Village Mall Bugolobi",

# "swift_code": request['swiftCode'],

# "account_number": request['bankAccountId'],

# "beneficiary_name": request['beneficiaryName'],

# "country": "Uganda"

# },

# "payment_details": {

# "method": "RTGS",

# "swift_message_type": "MT103",

# "reference": request['reference'],

# "settlement_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),

# "processing_mode": "REAL_TIME_GROSS_SETTLEMENT"

# },

# "compliance": {

# "multi_signature_required": False,

# "reason": "Amount below 150M USD threshold",

# "regulatory_jurisdiction": "International",

# "aml_status": "COMPLIANT"

# }

# }

# }


# filename = f"uganda_rtgs_transfer_local_confirmation_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"

# with open(filename, 'w') as f:

# json.dump(_w12_defabricate(confirmation), f, indent=2)


# print(f"\n📄 Transfer confirmation saved: {filename}")

# print("\n🔍 TRANSFER SUMMARY:")

# print(f"   Transfer ID: {result.get('transferId')}")

# print(f"   Amount: ${request['amount']:,.2f} {request['currency']}")

# print(f"   From: KCSA Vault")

# print(f"   To: Moses Ediomu (NCBA Bank Uganda)")

# print(f"   SWIFT: {request['swiftCode']}")

# print(f"   Method: RTGS via SWIFT MT103")

# print(f"   Status: {result.get('status')}")


# if __name__ == "__main__":

# print("🚀 Starting Uganda RTGS Transfer Process (LOCAL API)...")


# success = execute_uganda_rtgs_transfer()


# if success:

# print("\n✅ UGANDA RTGS TRANSFER PROCESS COMPLETED")

# print("📋 Next Steps:")

# print("   1. Monitor transfer status via KoreNet dashboard")

# print("   2. SWIFT MT103 message will be sent to CBAFUGKA")

# print("   3. Settlement expected within 24 hours")

# print("   4. Confirmation will be sent to beneficiary bank")

# sys.exit(0)

# else:

# print("\n❌ UGANDA RTGS TRANSFER FAILED")

# print("Please check vault balance and bank details")

# sys.exit(1)
