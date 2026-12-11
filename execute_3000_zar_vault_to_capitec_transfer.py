#!/usr/bin/env python3
"""
Execute 3000 ZAR Internal Transfer: Vault 1560706447 → Capitec Account 1053597150
Uses superadmin JWT + LICK authentication for auto-approval
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import requests
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient



# ---------------------------------------------------------------------------
# W13-B02 -- durable payment idempotency guard (canonical _w12_* block,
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

class InternalCapitecTransfer:
    def __init__(self):
        self.api_base = "https://api.korenet.cloud"
        self.vault_id = "1560706447"
        self.account_id = "1053597150"
        self.amount = 3000.00
        self.currency = "ZAR"

        self.jwt_token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
        self.lick_key = None

    def fetch_lick_key_from_azure(self):
        """Fetch LICK HMAC key from Azure Key Vault"""
        print("🔑 Fetching LICK key from Azure Key Vault...")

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
                return True
            except Exception as e:
                print(f"   ⚠️  LICK HMAC key not found: {e}")
                return False

        except Exception as e:
            print(f"   ❌ Azure Key Vault access failed: {e}")
            return False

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

    def generate_superadmin_token(self):
        """Generate superadmin JWT token if not in environment"""
        print("🔐 Generating superadmin JWT token...")

        try:
            sys.path.insert(0, "/home/ubuntu/repos/KoreNet")
            from generate_superadmin_jwt_token import generate_superadmin_jwt_token

            token = generate_superadmin_jwt_token(expiration_hours=24)
            print("   ✅ Superadmin token generated")
            return token
        except Exception as e:
            print(f"   ❌ Token generation failed: {e}")
            return None

    def execute_transfer(self):
        """Execute 3000 ZAR vault-to-account transfer"""
        print(f"\n{'='*70}")
        print(f"💸 EXECUTING INTERNAL TRANSFER")
        print(f"{'='*70}")
        print(f"\n   From: Vault {self.vault_id}")
        print(f"   To: Capitec Business Account {self.account_id}")
        print(f"   Amount: R {self.amount:,.2f} {self.currency}")
        print(f"   Purpose: Enable card 5456 transactions\n")

        timestamp = str(int(time.time() * 1000))

        payload = {
            "vaultId": self.vault_id,
            "accountId": self.account_id,
            "amount": self.amount,
            "currency": self.currency,
            "reference": f"Internal Transfer - Card 5456 Funding Test - {datetime.now(timezone.utc).isoformat()}",
            "autoApprove": True,
            "signers": ["General Benjii", "BW Maiden"],
        }

        lick_sig = self.generate_lick_signature(payload, timestamp)

        headers = {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json",
            "x-lick-ts": timestamp,
            "x-sentinel-trace": str(uuid.uuid4()),
            "idempotency-key": f"INTERNAL-TRANSFER-{int(time.time())}",
        }

        if lick_sig:
            headers["x-lick-sig"] = lick_sig
            print(f"   🔒 LICK authentication: ENABLED")
        else:
            print(f"   ⚠️  LICK authentication: DISABLED (key not available)")

        print(f"\n   📡 Sending request to KoreNet API...")

        endpoints_to_try = [
            "/api/transfer/capitec-from-vault",
            "/api/transfer/vault-to-account",
            "/api/transfer/internal-capitec",
        ]

        for endpoint in endpoints_to_try:
            try:
                print(f"\n   Trying endpoint: {endpoint}")
                response = _w12_post(
                    f"{self.api_base}{endpoint}",
                    headers=headers,
                    json=payload,
                    timeout=30,
                )

                print(f"   Response status: {response.status_code}")

                if response.status_code == 200:
                    result = response.json()
                    print(f"\n{'='*70}")
                    print(f"✅ TRANSFER SUCCESSFUL")
                    print(f"{'='*70}")
                    print(f"\n   Transfer ID: {result.get('transferId', 'N/A')}")
                    print(f"   Status: {result.get('status', 'N/A')}")
                    print(f"   Timestamp: {datetime.now(timezone.utc).isoformat()}")
                    print(f"\n   💡 Next steps:")
                    print(f"      1. Verify account balance via Capitec online banking")
                    print(f"      2. Test card 5456 with R100 transaction")
                    print(f"      3. Wait 2-4 hours if still declining (Capitec sync)")
                    print(f"\n{'='*70}")
                    return {"success": True, "result": result, "endpoint": endpoint}
                elif response.status_code == 404:
                    print(f"   ⏭️  Endpoint not found, trying next...")
                    continue
                else:
                    print(f"   ❌ Error: {response.text}")

            except requests.exceptions.Timeout:
                print(f"   ⏱️  Request timeout, trying next endpoint...")
                continue
            except Exception as e:
                print(f"   ❌ Request failed: {str(e)}")
                continue

        print(f"\n{'='*70}")
        print(f"❌ TRANSFER FAILED - ALL ENDPOINTS TRIED")
        print(f"{'='*70}")
        print(f"\n   Attempted endpoints:")
        for endpoint in endpoints_to_try:
            print(f"      - {endpoint}")
        print(f"\n   💡 This may require manual Capitec online banking transfer")
        print(f"      OR Capitec OAuth2 API credentials configuration")
        print(f"\n{'='*70}")

        return {"success": False, "error": "All endpoints failed"}

    def run(self):
        """Main execution workflow"""
        print(f"\n{'='*70}")
        print(f"🚀 KORENET INTERNAL TRANSFER SYSTEM")
        print(f"{'='*70}")
        print(f"\nInternal Transfer: 3000 ZAR")
        print(f"Vault 1560706447 → Capitec Account 1053597150\n")

        if not self.jwt_token:
            print("   ⚠️  KORENET_PROD_TOKEN not found in environment")
            self.jwt_token = self.generate_superadmin_token()
            if not self.jwt_token:
                print("\n   ❌ CRITICAL: Cannot proceed without JWT token")
                return 1
        else:
            print("   ✅ Using KORENET_PROD_TOKEN from environment")

        self.fetch_lick_key_from_azure()

        result = self.execute_transfer()

        if result["success"]:
            print(f"\n✅ Transfer completed successfully via {result['endpoint']}")
            return 0
        else:
            print(f"\n❌ Transfer failed - manual intervention required")
            return 2


def main():
    transfer = InternalCapitecTransfer()
    return transfer.run()


if __name__ == "__main__":
    sys.exit(main())
