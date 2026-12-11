#!/usr/bin/env python3
"""
Execute 6 payments totaling R247m ZAR and £5m GBP using LICK authentication
- 5 SA bank payments via REST API with LICK signing
- 1 international payment via gRPC Fabric with LICK signing

This uses the same LICK HMAC-SHA256 authentication that KoreNet Fabric uses internally.
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone

import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient


# ---------------------------------------------------------------------------
# W10-FINAL-SWEEP — durable payment idempotency guard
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
    import payment_idempotency as _w10_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w10_os
    import sys as _w10_sys

    _w10_here = _w10_os.path.dirname(_w10_os.path.abspath(__file__))
    for _w10_cand in (
        _w10_os.path.join(_w10_here, "Scripts"),
        _w10_os.path.join(_w10_here, "..", "Scripts"),
    ):
        _w10_cand = _w10_os.path.abspath(_w10_cand)
        if _w10_os.path.isdir(_w10_cand) and _w10_cand not in _w10_sys.path:
            _w10_sys.path.insert(0, _w10_cand)
    import payment_idempotency as _w10_idem

import hashlib as _w10_hashlib
import inspect as _w10_inspect
import json as _w10_json
import os as _w10_os
import re as _w10_re

_W10_SCRIPT = _w10_os.path.splitext(_w10_os.path.basename(__file__))[0]
_W10_GUARD = None
_W10_VOLATILE_KEY = _w10_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id)"
)
_W10_PASSTHROUGH_URL = _w10_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w10_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w10_stable(v)
            for k, v in obj.items()
            if not _W10_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w10_stable(v) for v in obj]
    return obj


def _w10_parse_body(body):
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
                return _w10_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w10_guard():
    global _W10_GUARD
    if _W10_GUARD is None:
        _W10_GUARD = _w10_idem.PaymentGuard()
    return _W10_GUARD


def _w10_pid(endpoint, site, body):
    canon = _w10_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w10_stable(_w10_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w10_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W10_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w10_claim(payment_id, instruction, channel="w10-dispatch"):
    g = _w10_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w10_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w10_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w10_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w10_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else requests.post)
    if _W10_PASSTHROUGH_URL.search(s):
        return _send(url, **kwargs)
    try:
        _site = _w10_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w10_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w10_stable(_w10_parse_body(_body)),
    }
    _g = _w10_claim(_pid, _instruction, channel="w10-http-post")
    try:
        _resp = _send(url, **kwargs)
    except Exception as _exc:
        _w10_finish(_g, _pid, _instruction, _w10_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w10_finish(_g, _pid, _instruction, _w10_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w10_finish(_g, _pid, _instruction, _w10_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w10_finish(_g, _pid, _instruction, _w10_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp

VAULT_NAME = "koreconfigsa"
LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"
API_BASE = "http://korenet-api.korenet-prod.svc.cluster.local:8080/api"
GRPC_ENDPOINT = "fabric.korenet.cloud:443"

PAYMENTS = [
    {
        "id": 1,
        "beneficiary": "BFJ CONSULTING (PTY) LTD",
        "bank": "First National Bank",
        "swift": "FIRNZAJJ",
        "account": "62749749795",
        "branch_code": "250655",
        "amount": 50000000.00,
        "currency": "ZAR",
        "reference": "Payment to BFJ Consulting Pty Ltd",
        "method": "rest",
    },
    {
        "id": 2,
        "beneficiary": "Corne Kotze",
        "bank": "First National Bank - Fusion Premier",
        "swift": "FIRNZAJJ",
        "account": "63143889898",
        "branch_code": "250655",
        "amount": 5000000.00,
        "currency": "ZAR",
        "reference": "Payment to Corne Kotze - FNB Fusion Premier",
        "method": "rest",
    },
    {
        "id": 3,
        "beneficiary": "Dawn Ford",
        "bank": "ABSA Bank",
        "swift": "ABSAZAJJ",
        "account": "3803456114",
        "branch_code": "632005",
        "amount": 2000000.00,
        "currency": "ZAR",
        "reference": "Payment to Dawn Ford - ABSA Cheque Account",
        "method": "rest",
    },
    {
        "id": 4,
        "beneficiary": "Blackstone UK Investments Limited",
        "bank": "Wise Payments Limited",
        "swift": "TRWIGB2LXXX",
        "iban": "GB13TRWI23080192461400",
        "account": "92461400",
        "amount": 5000000.00,
        "currency": "GBP",
        "reference": "International payment to Blackstone UK",
        "method": "grpc",
    },
    {
        "id": 5,
        "beneficiary": "Nkeza trading and projects pty ltd",
        "bank": "Capitec Bank",
        "swift": "CABLZAJJ",
        "account": "1051447178",
        "branch_code": "470010",
        "amount": 100000000.00,
        "currency": "ZAR",
        "reference": "Payment to Nkeza Trading Pty Ltd",
        "method": "rest",
    },
    {
        "id": 6,
        "beneficiary": "Victor",
        "bank": "First National Bank",
        "swift": "FIRNZAJJ",
        "account": "63054171491",
        "branch_code": "250655",
        "amount": 90000000.00,
        "currency": "ZAR",
        "reference": "Payment to Victor - FNB Account",
        "method": "rest",
    },
]


def fetch_azure_lick_hmac_key():
    """Fetch LICK HMAC key from Azure Key Vault"""
    try:
        print(f"🔐 Fetching LICK HMAC key from Azure Key Vault {VAULT_NAME}...")
        kv_url = f"https://{VAULT_NAME}.vault.azure.net"
        client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
        secret_value = client.get_secret(LICK_SECRET_NAME).value
        print(f"✅ Retrieved LICK HMAC key from Azure Key Vault")
        return secret_value
    except Exception as e:
        print(f"❌ Failed to fetch LICK HMAC key: {e}")
        return None


def generate_lick_signature(payload, timestamp, hmac_key):
    """Generate LICK HMAC-SHA256 signature matching reference implementation"""
    canonical_string = (
        json.dumps(payload, separators=(",", ":"), sort_keys=True)
        + "\n"
        + str(timestamp)
    )
    signature = hmac.new(
        (hmac_key or "fallback-key").encode("utf-8"),
        canonical_string.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return signature


def get_jwt_token():
    """Get JWT token from environment or generate one"""
    token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if not token:
        print("⚠️  No KORENET_PROD_TOKEN found in environment")
        token = os.getenv("UNIVERSAL_SETTLEMENT_TOKEN")
    return token


def ensure_grpcurl_installed():
    """Ensure grpcurl is installed"""
    grpcurl_check = subprocess.run(["which", "grpcurl"], capture_output=True, text=True)
    if grpcurl_check.returncode != 0:
        print("⚠️  grpcurl not found. Installing grpcurl...")
        install_cmd = [
            "bash",
            "-c",
            "curl -sSL https://github.com/fullstorydev/grpcurl/releases/download/v1.8.9/grpcurl_1.8.9_linux_x86_64.tar.gz | tar -xz -C /tmp && sudo mv /tmp/grpcurl /usr/local/bin/",
        ]
        subprocess.run(install_cmd, check=True)
        print("✅ grpcurl installed successfully")


def execute_rest_payment_with_lick(payment, hmac_key, jwt_token):
    """Execute vault-to-bank payment via REST API with LICK authentication"""
    print(f"\n{'='*80}")
    print(f"EXECUTING PAYMENT #{payment['id']} (REST API + LICK)")
    print(f"{'='*80}")
    print(f"Beneficiary: {payment['beneficiary']}")
    print(f"Bank: {payment['bank']} ({payment['swift']})")
    print(f"Account: {payment['account']}")
    if payment.get("branch_code"):
        print(f"Branch Code: {payment['branch_code']}")
    print(f"Amount: {payment['currency']} {payment['amount']:,.2f}")
    print(f"Reference: {payment.get('reference', '')}")
    print(f"{'-'*80}")

    try:
        idempotency_key = (
            f"payment-{payment['id']}-{int(time.time())}-{str(uuid.uuid4())[:8]}"
        )

        payload = {
            "vaultId": "korenet-master-vault",
            "bankAccountId": f"{payment['swift']}-{payment['account']}",
            "amount": payment["amount"],
            "currency": payment["currency"],
            "reference": payment.get("reference", None),
            "signers": ["bryan-maiden", "general-benjii"],
            "swiftCode": payment["swift"],
            "beneficiaryName": payment["beneficiary"],
            "beneficiaryAccount": payment["account"],
            "bankName": payment["bank"],
            "approved_execution": True,
            "flash_settle": True,
            "idempotency_key": idempotency_key,
        }

        if payment.get("branch_code"):
            payload["branchCode"] = payment["branch_code"]

        timestamp = int(time.time() * 1000)
        signature = generate_lick_signature(payload, timestamp, hmac_key)

        print(f"🔐 Generated LICK signature (hexdigest)")
        print(f"⏰ Timestamp: {timestamp} (milliseconds)")
        print(f"📋 Idempotency Key: {idempotency_key}")

        body_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)

        headers = {
            "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/json",
            "x-lick-ts": str(timestamp),
            "x-lick-sig": signature,
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "fabric_payments_v1",
            "idempotency-key": idempotency_key,
            "audit-tags": "org=KORE,env=prod,team=payments,operation=vault-to-bank",
        }

        url = f"{API_BASE}/Transfer/vault-to-bank"
        print(f"📡 Sending request to {url}...")

        response = _w10_post(url, data=body_json, headers=headers, timeout=60)

        print(f"\n📤 PAYMENT EXECUTION RESULT")
        print(f"{'='*60}")
        print(f"Status Code: {response.status_code}")

        if response.status_code in [200, 201, 202]:
            print(f"✅ Payment #{payment['id']} SUCCESSFUL")
            try:
                result_data = response.json()
                print(f"Response: {json.dumps(result_data, indent=2)}")
                return True, result_data
            except:
                print(f"Response: {response.text}")
                return True, {"status": "submitted", "text": response.text}
        else:
            print(f"❌ Payment #{payment['id']} FAILED")
            print(f"Response: {response.text}")
            return False, {"error": response.text, "status_code": response.status_code}

    except Exception as e:
        print(f"❌ Exception during payment #{payment['id']}: {e}")
        return False, {"error": str(e)}


def execute_grpc_payment_with_lick(payment, hmac_key, jwt_token):
    """Execute Wise GBP payment via gRPC Fabric with LICK authentication"""
    print(f"\n{'='*80}")
    print(f"EXECUTING PAYMENT #{payment['id']} (gRPC FABRIC + LICK)")
    print(f"{'='*80}")
    print(f"Beneficiary: {payment['beneficiary']}")
    print(f"Bank: {payment['bank']} ({payment['swift']})")
    print(f"IBAN: {payment['iban']}")
    print(f"Amount: {payment['currency']} {payment['amount']:,.2f}")
    print(f"Reference: {payment.get('reference', '')}")
    print(f"{'-'*80}")

    try:
        ensure_grpcurl_installed()

        idempotency_key = (
            f"payment-{payment['id']}-{int(time.time())}-{str(uuid.uuid4())[:8]}"
        )

        grpc_payload = {
            "account_holder": payment["beneficiary"],
            "iban": payment["iban"],
            "swift_bic": payment["swift"],
            "account_number": payment["account"],
            "bank_name": payment["bank"],
            "currency": payment["currency"],
            "amount": payment["amount"],
            "reference": payment.get("reference", None),
            "flash_settle": True,
            "anchoring": True,
            "source_bridge": "vale",
            "payout_route": "vault->wise-gbp",
            "signers": ["bryan-maiden", "general-benjii"],
            "approved_execution": True,
            "dry_run": False,
        }

        payload_file = f"/tmp/payment_{payment['id']}_grpc_payload.json"
        with open(payload_file, "w") as f:
            json.dump(grpc_payload, f, indent=2)

        print(f"📄 Created gRPC payload file: {payload_file}")

        timestamp = int(time.time() * 1000)
        signature = generate_lick_signature(grpc_payload, timestamp, hmac_key)

        print(f"🔐 Generated LICK signature (hexdigest)")
        print(f"⏰ Timestamp: {timestamp} (milliseconds)")
        print(f"📋 Idempotency Key: {idempotency_key}")

        grpc_command = [
            "grpcurl",
            "-vv",
            "-insecure",
            "-d",
            f"@{payload_file}",
            "-H",
            f"Authorization: Bearer {jwt_token}",
            "-H",
            f"x-lick-ts: {str(timestamp)}",
            "-H",
            f"x-lick-sig: {signature}",
            "-H",
            f"idempotency-key: {idempotency_key}",
            "-H",
            f"x-sentinel-trace: {str(uuid.uuid4())}",
            "-H",
            "x-krpt-route: fabric-prod-route-01",
            "-H",
            "audit-tags: org=KORE,env=prod,team=payments",
            GRPC_ENDPOINT,
            "fabric.payments.v1.Payments.ExecuteWiseGbpTransfer",
        ]

        print(f"🚀 Executing gRPC transfer request...")
        print(f"📡 Endpoint: {GRPC_ENDPOINT}")
        print(f"🔧 Service: fabric.payments.v1.Payments.ExecuteWiseGbpTransfer")
        print(f"🔐 LICK Authentication: Enabled")

        # W10 guard: grpcurl fabric.payments.v1.Payments.ExecuteWiseGbpTransfer
        _w10_grpc_pid = _w10_pid("grpc:fabric.payments.v1.Payments.ExecuteWiseGbpTransfer", f"grpc-pay-{payment['id']}", grpc_payload)
        _w10_grpc_g = _w10_claim(_w10_grpc_pid, {"payment": payment.get("id"), "rpc": "fabric.payments.v1.Payments.ExecuteWiseGbpTransfer", "body": _w10_stable(_w10_parse_body(grpc_payload))}, channel="w10-grpcurl")
        try:
            result = subprocess.run(
                grpc_command, capture_output=True, text=True, timeout=60
            )
        except Exception as _exc:
            _w10_finish(_w10_grpc_g, _w10_grpc_pid, {"payment": payment.get("id"), "rpc": "fabric.payments.v1.Payments.ExecuteWiseGbpTransfer", "body": _w10_stable(_w10_parse_body(grpc_payload))}, _w10_idem.STATUS_INDETERMINATE, detail=f"{type(_exc).__name__}: {_exc}")
            raise
        _w10_finish(_w10_grpc_g, _w10_grpc_pid, {"payment": payment.get("id"), "rpc": "fabric.payments.v1.Payments.ExecuteWiseGbpTransfer", "body": _w10_stable(_w10_parse_body(grpc_payload))}, _w10_idem.STATUS_ACKNOWLEDGED if result.returncode == 0 else _w10_idem.STATUS_INDETERMINATE, detail=f"rc={result.returncode} stderr={result.stderr[:200]}")

        print(f"\n📤 PAYMENT EXECUTION RESULT")
        print(f"{'='*60}")
        print(f"Return Code: {result.returncode}")

        if result.stdout:
            print("✅ STDOUT:")
            print(result.stdout)

        if result.stderr:
            print("⚠️  STDERR:")
            print(result.stderr)

        success = result.returncode == 0

        if success:
            print(f"✅ Payment #{payment['id']} SUCCESSFUL")
            return True, {"stdout": result.stdout, "stderr": result.stderr}
        else:
            print(f"❌ Payment #{payment['id']} FAILED")
            return False, {
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode,
            }

    except Exception as e:
        print(f"❌ Exception during payment #{payment['id']}: {e}")
        return False, {"error": str(e)}


def main():
    """Execute all 6 payments with LICK authentication"""
    print("🚀 Starting KoreNet Multi-Bank Payment Execution with LICK Authentication")
    print("=" * 80)
    print(f"Total Payments: {len(PAYMENTS)}")
    print(f"Total Amount: R247,000,000 ZAR + £5,000,000 GBP")
    print(f"Authentication: LICK HMAC-SHA256")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 80)

    hmac_key = fetch_azure_lick_hmac_key()
    if not hmac_key:
        print("❌ Failed to fetch LICK HMAC key from Azure Key Vault")
        print(
            "💡 Ensure Azure credentials are configured and you have access to koreconfigsa"
        )
        return 1

    jwt_token = get_jwt_token()
    if not jwt_token:
        print("❌ No JWT token available")
        print(
            "💡 Set KORENET_PROD_TOKEN or UNIVERSAL_SETTLEMENT_TOKEN environment variable"
        )
        return 1

    print(f"✅ JWT token available ({len(jwt_token)} chars)")

    results = []
    successful = 0
    failed = 0

    for payment in PAYMENTS:
        if payment["method"] == "grpc":
            success, data = execute_grpc_payment_with_lick(payment, hmac_key, jwt_token)
        else:
            success, data = execute_rest_payment_with_lick(payment, hmac_key, jwt_token)

        results.append(
            {
                "payment_id": payment["id"],
                "beneficiary": payment["beneficiary"],
                "amount": payment["amount"],
                "currency": payment["currency"],
                "method": payment["method"],
                "success": success,
                "data": data,
            }
        )

        if success:
            successful += 1
        else:
            failed += 1

        time.sleep(2)

    print(f"\n{'='*80}")
    print("EXECUTION SUMMARY")
    print(f"{'='*80}")
    print(f"Total Payments: {len(PAYMENTS)}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    print(f"Total ZAR: R247,000,000.00")
    print(f"Total GBP: £5,000,000.00")
    print(f"{'='*80}")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = f"payment_lick_execution_results_{timestamp}.json"
    with open(results_file, "w") as f:
        json.dump(
            {
                "execution_time": datetime.now(timezone.utc).isoformat(),
                "authentication_method": "LICK HMAC-SHA256",
                "total_payments": len(PAYMENTS),
                "successful": successful,
                "failed": failed,
                "results": results,
            },
            f,
            indent=2,
        )

    print(f"\n📄 Results saved to: {results_file}")

    if failed > 0:
        print(f"\n⚠️  {failed} payment(s) failed. Please review the results.")
        return 1
    else:
        print(f"\n🎉 All {successful} payments completed successfully!")
        return 0


if __name__ == "__main__":
    sys.exit(main())
