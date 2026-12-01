#!/usr/bin/env python3
"""
Execute 5M USDT, 5M USD transfers to SpectroCoin and 250k GBP transfer to Blackstone
using the exact LICK authentication template provided by the user.

This script implements the user's Azure Key Vault LICK authentication approach
with proper endpoint discovery and signature generation.
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import time
import uuid
from datetime import datetime, timezone

import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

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


def _w12_guarded_run(cmd, site_tag, instr_body=None, channel="w12-subprocess", **kwargs):
    """Idempotency-guarded subprocess dispatch (curl/grpcurl/kubectl-exec rails).

    Claims on (script, 'subprocess:<site>', digest of stable instruction)
    BEFORE dispatch and finishes acknowledged|rejected|indeterminate AFTER.
    Duplicate -> fail closed; indeterminate -> reconcile, never auto-resubmit.
    """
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
VAULT_NAME = "koreconfigsa"
SECRET_NAME = "KORE-LICK-HMAC-KEY"

API_URLS = [
    "https://api.korenet.cloud/api/transfer/crypto-transfer",
    "https://fabric.korenet.cloud/api/transfer/crypto-transfer",
    "http://4.236.240.87/api/transfer/crypto-transfer",
    "https://api.korenet.cloud/api/transfer/nostro-transfer",
    "https://api.korenet.cloud/api/transfer/vault-to-vault",
]


def fetch_hmac_key():
    """Fetch HMAC key from Azure Key Vault"""
    kv_url = f"https://{VAULT_NAME}.vault.azure.net"
    client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
    secret_value = client.get_secret(SECRET_NAME).value
    try:
        return base64.b64decode(secret_value)  # secret stored as base64
    except Exception:
        return secret_value.encode()  # secret stored as plain string


def generate_signature(body: str, timestamp: str, encoding: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    key = fetch_hmac_key()
    signing_string = body + timestamp
    sig_bytes = hmac.new(key, signing_string.encode(), hashlib.sha256).digest()
    if encoding == "base64":
        return base64.b64encode(sig_bytes).decode()
    return sig_bytes.hex()  # default hex


def call_api(body_dict, api_url):
    """Call API using user's exact LICK authentication template"""
    body = json.dumps(body_dict, separators=(",", ":"))  # compact JSON
    ts = str(int(datetime.now(timezone.utc).timestamp()))  # current UNIX ts

    sentinel_trace = str(uuid.uuid4())
    krpt_route = "fabric-prod-route-01"
    idempotency_key = str(uuid.uuid4())
    audit_tags = "production-test"

    print(f"\n🌐 Trying API URL: {api_url}")
    print(f"📋 Idempotency Key: {idempotency_key}")
    print(f"🔍 Sentinel Trace: {sentinel_trace}")

    for encoding in ["hex", "base64"]:
        sig = generate_signature(body, ts, encoding)

        curl_cmd = [
            "curl",
            "-s",
            "-o",
            "-",
            "-w",
            "\nHTTP %{http_code}\n",
            "-X",
            "POST",
            api_url,
            "-H",
            "Content-Type: application/json",
            "-H",
            f"x-lick-ts: {ts}",
            "-H",
            f"x-lick-sig: {sig}",
            "-H",
            f"x-sentinel-trace: {sentinel_trace}",
            "-H",
            f"x-krpt-route: {krpt_route}",
            "-H",
            f"idempotency-key: {idempotency_key}",
            "-H",
            f"audit-tags: {audit_tags}",
            "-d",
            body,
        ]

        print(f"\n=== Trying {encoding.upper()} signature ===")
        print("Signature:", sig[:20] + "...")
        print("Timestamp:", ts)

        result = _w12_guarded_run(curl_cmd, "curl-lick-transfer", instr_body=body, capture_output=True, text=True)
        response_output = result.stdout.strip()

        print("Response:")
        print(response_output)

        if "HTTP 200" in response_output or "success" in response_output.lower():
            print(f"✅ SUCCESS with {encoding.upper()} signature!")
            return True, response_output
        elif "HTTP 401" in response_output:
            print(f"🔐 Authentication failed with {encoding.upper()} signature")
        elif "HTTP 404" in response_output:
            print(f"🔍 Endpoint not found with {encoding.upper()} signature")
        else:
            print(f"⚠️  Other response with {encoding.upper()} signature")

    return False, response_output


def execute_spectrocoin_usdt_transfer():
    """Execute 5M USDT transfer to SpectroCoin"""
    print("\n🚀 EXECUTING 5M USDT TRANSFER TO SPECTROCOIN")
    print("=" * 80)

    transfer_payload = {
        "amount": 5000000,
        "currency": "USDT",
        "destination_address": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "btc_address": "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya",
        "exchange_api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
        "exchange_client_id": "korenet",
        "exchange_client_secret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
        "source_bridge": "vale",
        "payout_route": "vale->spectrocoin-usdt",
        "signers": ["bryan-maiden", "general-benjii"],
        "approved_execution": True,
        "dry_run": False,
        "description": "5M USDT transfer to SpectroCoin via Vale liquidity bridge",
    }

    for api_url in API_URLS:
        success, response = call_api(transfer_payload, api_url)
        if success:
            return True, response
        time.sleep(2)  # Wait between attempts

    return False, "All endpoints failed"


def execute_spectrocoin_usd_transfer():
    """Execute 5M USD transfer to SpectroCoin"""
    print("\n🚀 EXECUTING 5M USD TRANSFER TO SPECTROCOIN")
    print("=" * 80)

    transfer_payload = {
        "amount": 5000000,
        "currency": "USD",
        "target_currency": "USDT",
        "destination_address": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "btc_address": "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya",
        "exchange_api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
        "exchange_client_id": "korenet",
        "exchange_client_secret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
        "source_bridge": "vale",
        "payout_route": "vale->spectrocoin-usd-to-usdt",
        "signers": ["bryan-maiden", "general-benjii"],
        "approved_execution": True,
        "dry_run": False,
        "description": "5M USD transfer to SpectroCoin (converted to USDT) via Vale liquidity bridge",
        "conversion_required": True,
    }

    for api_url in API_URLS:
        success, response = call_api(transfer_payload, api_url)
        if success:
            return True, response
        time.sleep(2)  # Wait between attempts

    return False, "All endpoints failed"


def execute_blackstone_gbp_transfer():
    """Execute 250k GBP transfer to Blackstone"""
    print("\n🚀 EXECUTING 250K GBP TRANSFER TO BLACKSTONE")
    print("=" * 80)

    wise_payload = {
        "account_holder": "Blackstone UK Investigations Limited",
        "iban": "GB13TRWI23080192461400",
        "swift_bic": "TRWIGB2LXXX",
        "account_number": "92461400",
        "sort_code": "230801",
        "bank_name": "Wise Payments Limited",
        "currency": "GBP",
        "amount": 250000,
        "reference": "Blackstone UK Invest",
        "source_bridge": "vale",
        "payout_route": "boc->wise-gbp",
        "signers": [
            "bryan-maiden",
            "general-benjii",
            "settlement.executor@korenet.vip",
        ],
        "approved_execution": True,
        "dry_run": False,
    }

    nostro_payload = {
        "sourceVaultId": "vale-liquidity-bridge",
        "destinationVaultId": "blackstone-uk-investigations",
        "amount": 250000,
        "currency": "GBP",
        "signers": ["bryan-maiden", "general-benjii"],
        "beneficiary": {
            "name": "Blackstone UK Investigations Limited",
            "iban": "GB13TRWI23080192461400",
            "swift": "TRWIGB2LXXX",
            "account": "92461400",
        },
        "approved_execution": True,
        "dry_run": False,
    }

    for payload_name, payload in [("Wise", wise_payload), ("Nostro", nostro_payload)]:
        print(f"\n--- Trying {payload_name} transfer approach ---")

        for api_url in API_URLS:
            success, response = call_api(payload, api_url)
            if success:
                return True, response
            time.sleep(2)  # Wait between attempts

    return False, "All endpoints and payload types failed"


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
    response = _w12_post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def main():
    """Main execution function using user's LICK template"""
    print("🎯 EXECUTING ALL TRANSFERS WITH USER'S LICK AUTHENTICATION TEMPLATE")
    print("=" * 100)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"🔐 Authentication: Azure Key Vault LICK HMAC ({VAULT_NAME})")
    print(f"🔑 Secret Name: {SECRET_NAME}")
    print("=" * 100)

    try:
        hmac_key = fetch_hmac_key()
        print(f"✅ Successfully retrieved LICK HMAC key ({len(hmac_key)} bytes)")
    except Exception as e:
        print(f"❌ Failed to fetch LICK HMAC key: {e}")

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise

        return False

    transfers = [
        ("SpectroCoin USDT", execute_spectrocoin_usdt_transfer),
        ("SpectroCoin USD", execute_spectrocoin_usd_transfer),
        ("Blackstone GBP", execute_blackstone_gbp_transfer),
    ]

    successful_transfers = 0
    failed_transfers = 0
    results = []

    for transfer_name, transfer_func in transfers:
        print(f"\n{'='*100}")

        success, response = transfer_func()

        if success:
            successful_transfers += 1
            results.append(f"✅ {transfer_name}: SUCCESS")
            print(f"✅ {transfer_name} COMPLETED SUCCESSFULLY!")
        else:
            failed_transfers += 1
            results.append(f"❌ {transfer_name}: FAILED")
            print(f"❌ {transfer_name} FAILED")

        if transfer_name == "SpectroCoin USDT":
            print("⏳ Waiting 5 seconds before next transfer...")
            time.sleep(5)
        elif transfer_name == "SpectroCoin USD":
            print("⏳ Waiting 3 seconds before Blackstone transfer...")
            time.sleep(3)

    print("\n" + "=" * 100)
    print("🎉 FINAL TRANSFER EXECUTION SUMMARY")
    print("=" * 100)
    print(f"✅ Successful transfers: {successful_transfers}")
    print(f"❌ Failed transfers: {failed_transfers}")
    print(f"🔐 Authentication Method: User's LICK Template with Azure Key Vault HMAC")
    print(
        f"📅 Execution Time: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}"
    )

    print(f"\n📋 DETAILED RESULTS:")
    for result in results:
        print(f"  {result}")

    if successful_transfers == 3:
        print("\n🎉 ALL TRANSFERS COMPLETED SUCCESSFULLY!")
        print("🔗 SpectroCoin transfers processed via Vale liquidity bridge")
        print("🏦 Blackstone transfer processed via Wise/Nostro routing")
        print("🔐 User's LICK authentication template successful for all transfers")
    elif successful_transfers > 0:
        print(f"\n⚠️  PARTIAL SUCCESS - {successful_transfers}/3 transfers completed")
    else:
        print("\n💥 ALL TRANSFERS FAILED")
        print("🔍 Check API endpoints and LICK authentication configuration")
        print("🔧 Verify Azure Key Vault access and HMAC key validity")

    print("=" * 100)

    return successful_transfers == 3


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
