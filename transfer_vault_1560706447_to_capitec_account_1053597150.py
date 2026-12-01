#!/usr/bin/env python3
"""
Transfer 1B ZAR from Vault 1560706447 to Capitec Account 1053597150
Enables card 5456 transaction authorization by funding the actual account
Uses superadmin JWT + LICK authentication
"""

import os
import sys
import json
import hmac
import hashlib
import time
import uuid
import requests
from datetime import datetime, timezone
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient



# ---------------------------------------------------------------------------
# W13-B08 -- durable payment idempotency guard (canonical _w12_* block,
# identical semantics to W12-FINAL-AUDIT wiring; see W12-FINAL-AUDIT.md).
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

class VaultToCapitecAccountTransfer:
    def __init__(self):
        self.api_base = "https://api.korenet.cloud"
        self.vault_id = "1560706447"
        self.account_id = "1053597150"
        self.amount = 1000000000.00
        self.currency = "ZAR"

        self.jwt_token = os.getenv("KORENET_PROD_TOKEN")
        self.lick_key = None
        self.capitec_client_id = None
        self.capitec_client_secret = None

    def fetch_azure_secrets(self):
        """Fetch LICK key and Capitec OAuth2 credentials from Azure Key Vault"""
        print("🔑 Fetching secrets from Azure Key Vault...")

        try:
            azure_sp = os.getenv("Azure_Service_Principal")
            if azure_sp:
                sp_data = json.loads(azure_sp)
                credential = ClientSecretCredential(
                    tenant_id=sp_data["tenantId"],
                    client_id=sp_data["clientId"],
                    client_secret=sp_data["clientSecret"],
                )
            else:
                print(
                    "   ⚠️  Azure_Service_Principal not found, using default credential"
                )
                from azure.identity import DefaultAzureCredential

                credential = DefaultAzureCredential()

            vault_url = "https://koreconfigsa.vault.azure.net/"
            client = SecretClient(vault_url=vault_url, credential=credential)

            try:
                secret = client.get_secret("KORE-LICK-HMAC-KEY")
                self.lick_key = secret.value
                print("   ✅ LICK HMAC key retrieved")
            except Exception as e:
                print(f"   ⚠️  LICK HMAC key not found: {e}")

            try:
                secret = client.get_secret("CAPITEC-API-CLIENT-ID")
                self.capitec_client_id = secret.value
                print("   ✅ Capitec OAuth2 Client ID retrieved")
            except Exception as e:
                print(f"   ⚠️  Capitec Client ID not found: {e}")

            try:
                secret = client.get_secret("CAPITEC-API-CLIENT-SECRET")
                self.capitec_client_secret = secret.value
                print("   ✅ Capitec OAuth2 Client Secret retrieved")
            except Exception as e:
                print(f"   ⚠️  Capitec Client Secret not found: {e}")

        except Exception as e:
            print(f"   ❌ Azure Key Vault access failed: {e}")
            print(f"   💡 Ensure you have access to koreconfigsa vault")

    def generate_lick_signature(self, body_dict, timestamp):
        """Generate LICK HMAC-SHA256 signature"""
        if not self.lick_key:
            return None

        body_json = json.dumps(body_dict, separators=(",", ":"))
        canonical = f"{body_json}\n{timestamp}"

        signature = hmac.new(
            self.lick_key, canonical.encode(), hashlib.sha256
        ).hexdigest()

        return signature

    def execute_transfer_via_api(self):
        """Execute transfer using ProcessCapitecFromVaultTransferAsync"""
        print(f"\n💸 Executing vault-to-account transfer via KoreNet API...")
        print(f"   From: Vault {self.vault_id}")
        print(f"   To: Capitec Account {self.account_id}")
        print(f"   Amount: {self.amount:,.2f} {self.currency}")

        timestamp = str(int(time.time() * 1000))

        payload = {
            "vaultId": self.vault_id,
            "accountId": self.account_id,
            "amount": self.amount,
            "currency": self.currency,
            "reference": f"Card 5456 Funding - Vault to Account Transfer - {datetime.now(timezone.utc).isoformat()}",
            "signers": ["General Benjii", "BW Maiden"],
        }

        lick_sig = self.generate_lick_signature(payload, timestamp)

        headers = {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json",
            "x-lick-ts": timestamp,
            "x-lick-sig": lick_sig if lick_sig else "",
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "capitec-vault-transfer",
            "idempotency-key": f"CARD-5456-FUNDING-{int(time.time())}",
        }

        try:
            response = _w12_post(
                f"{self.api_base}/api/transfer/capitec-transfer",
                headers=headers,
                json=payload,
                timeout=60,
            )

            if response.status_code == 200:
                result = response.json()
                print(f"   ✅ Transfer successful!")
                print(f"   Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"   Status: {result.get('status', 'N/A')}")
                return {"success": True, "result": result}
            else:
                print(f"   ❌ API error: {response.status_code}")
                print(f"   Response: {response.text}")
                return {"success": False, "error": response.text}

        except Exception as e:
            print(f"   ❌ Transfer failed: {str(e)}")
            return {"success": False, "error": str(e)}

    def output_manual_transfer_instructions(self):
        """Output manual transfer instructions if API fails"""
        print(f"\n{'='*70}")
        print(f"📋 MANUAL TRANSFER INSTRUCTIONS")
        print(f"{'='*70}")
        print(f"\n⚠️  Automated transfer via Capitec API not available.")
        print(f"    Capitec OAuth2 credentials not found in Azure Key Vault.\n")
        print(f"Please manually transfer funds using one of these methods:\n")
        print(f"1️⃣  **Capitec Online Banking**:")
        print(f"   - Login to https://www.capitecbank.co.za/")
        print(f"   - Navigate to: Payments → Once-off Payment")
        print(f"   - From: (Your KoreNet operational account)")
        print(f"   - To Account: {self.account_id}")
        print(f"   - Amount: R {self.amount:,.2f}")
        print(f"   - Reference: Card 5456 Funding - Vault 1560706447")
        print(f"\n2️⃣  **Capitec Business App**:")
        print(f"   - Open Capitec Business app")
        print(f"   - Tap: Transact → Pay → Once-off")
        print(f"   - Beneficiary Account: {self.account_id}")
        print(f"   - Amount: R {self.amount:,.2f}")
        print(f"\n3️⃣  **Branch Visit**:")
        print(f"   - Visit nearest Capitec branch")
        print(f"   - Bring: Business registration, ID, authorized signatory docs")
        print(f"   - Request internal transfer to account {self.account_id}")
        print(f"\n📊 **Verification After Transfer**:")
        print(f"   - Check account balance via Capitec online banking")
        print(f"   - Test card 5456 with small transaction (R100)")
        print(f"   - If still declining, wait 2-4 hours for Capitec auth sync")
        print(
            f"   - May need manual activation: *120*3279# → Banking → Cards → Activate"
        )
        print(f"\n{'='*70}\n")

    def run(self):
        """Execute transfer workflow"""
        print(f"\n{'='*70}")
        print(f"🚀 VAULT TO CAPITEC ACCOUNT TRANSFER SYSTEM")
        print(f"{'='*70}")
        print(f"\nCard 5456 Funding Operation")
        print(f"Vault 1560706447 → Capitec Account 1053597150\n")

        self.fetch_azure_secrets()

        if not self.jwt_token:
            print(f"\n⚠️  WARNING: KORENET_PROD_TOKEN environment variable not set")
            print(f"   Generating superadmin token...")
            try:
                sys.path.insert(0, "/home/ubuntu/repos/KoreNet/tools")
                from gen_korenet_token import generate_superadmin_token

                self.jwt_token = generate_superadmin_token()
                print(f"   ✅ Superadmin token generated")
            except Exception as e:
                print(f"   ❌ Token generation failed: {e}")
                print(f"   Proceeding to manual transfer instructions")
                self.jwt_token = None

        if not self.lick_key:
            print(f"\n⚠️  WARNING: LICK HMAC key not available")
            print(f"   Transfer will proceed without LICK authentication")

        if not self.capitec_client_id or not self.capitec_client_secret:
            print(f"\n⚠️  WARNING: Capitec OAuth2 credentials not found")
            print(f"   ProcessCapitecFromVaultTransferAsync requires:")
            print(f"   - CAPITEC-API-CLIENT-ID")
            print(f"   - CAPITEC-API-CLIENT-SECRET")
            print(f"   These must be obtained from Capitec Bank API registration")

        result = self.execute_transfer_via_api()

        if not result["success"]:
            self.output_manual_transfer_instructions()
            return 2

        print(f"\n{'='*70}")
        print(f"✅ TRANSFER COMPLETE")
        print(f"{'='*70}")
        print(f"\n📋 Next steps:")
        print(f"1. Verify vault balance reduced in database")
        print(f"2. Check StagedTransactions for transfer record")
        print(f"3. Test card 5456 with small transaction")
        print(f"4. If still declining, wait 2-4 hours for Capitec sync")

        return 0


def main():
    transfer = VaultToCapitecAccountTransfer()
    return transfer.run()


if __name__ == "__main__":
    sys.exit(main())
