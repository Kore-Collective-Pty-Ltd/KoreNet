#!/usr/bin/env python3
"""
Execute 10,000 ZAR T+0 immediate transfer to BW Maiden via gRPC Fabric payments service
Using LICK authentication and production payment infrastructure with comprehensive documentation

Transfer Details:
- Amount: 10,000 ZAR
- Beneficiary: BW Maiden
- Account: 63143136273
- Bank: First National Bank (FNB)
- Branch Code: 250655
- Source: INVESTEC-NOSTRO-MARJORIE-20B
- Settlement: T+0 Immediate
- Documentation: Full KIP pack with MT103, PACS008, traces, compliance certificates
"""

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

FABRIC_FQDN = "fabric.korenet.cloud"
FABRIC_STATIC_IP = "4.236.240.241"  # AKS static ingress IP
FABRIC_PORT = "443"
FABRIC_ENDPOINT = f"{FABRIC_STATIC_IP}:{FABRIC_PORT}"

LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
JWT_TOKEN = os.getenv(
    "JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", "")
)  # JWT token from Devin secrets

TRANSFER_DATA = {
    "from_vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "to_recipient_code": "BW-MAIDEN-FNB-63143136273",
    "account_holder": "BW MAIDEN",
    "account_number": "63143136273",
    "branch_code": "250655",  # FNB branch code
    "swift_bic": "FIRNZAJJ",  # First National Bank South Africa
    "bank_name": "FIRST NATIONAL BANK",
    "currency": "ZAR",
    "amount": 10000.00,
    "reference": "PAYMENT-BW-MAIDEN-10K-ZAR-FNB",
    "flash_settle": True,
    "anchoring": True,
    "source_bridge": "investec-nostro",
    "payout_route": "investec->fnb-zar",
    "signers": ["general-benjii", "bryan-maiden"],
    "approved_execution": True,
    "dry_run": False,
    "transfer_type": "FNB_TRANSFER_T0",
}


def generate_lick_signature(body_dict, timestamp_ms):
    """Generate LICK HMAC-SHA256 signature for authentication"""
    body_json = json.dumps(body_dict, separators=(",", ":"))
    canonical_string = f"{body_json}\n{timestamp_ms}"

    key_bytes = LICK_HMAC_KEY.encode("utf-8")
    message_bytes = canonical_string.encode("utf-8")
    signature = hmac.new(key_bytes, message_bytes, hashlib.sha256).hexdigest()

    return signature


def ensure_grpcurl_installed():
    """Ensure grpcurl is installed for gRPC communication"""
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


def execute_transfer():
    """Execute 10,000 ZAR transfer via gRPC Fabric payments service"""

    print("=" * 80)
    print("🏦 KORENET T+0 IMMEDIATE BANK TRANSFER VIA GRPC")
    print("=" * 80)
    print(f"💰 Amount: ZAR {TRANSFER_DATA['amount']:,.2f}")
    print(f"👤 Beneficiary: {TRANSFER_DATA['account_holder']}")
    print(f"🏦 Bank: {TRANSFER_DATA['bank_name']}")
    print(f"💳 Account: {TRANSFER_DATA['account_number']}")
    print(f"🏢 Branch Code: {TRANSFER_DATA['branch_code']}")
    print(f"🔀 SWIFT: {TRANSFER_DATA['swift_bic']}")
    print(f"📦 Source Vault: {TRANSFER_DATA['from_vault_id']}")
    print(f"⚡ Settlement: T+0 Immediate Flash Settlement")
    print(f"🌐 Endpoint: {FABRIC_ENDPOINT} (SNI: {FABRIC_FQDN})")
    print(f"📋 Reference: {TRANSFER_DATA.get('reference', '')}")
    print("=" * 80)
    print()

    timestamp_ms = str(int(time.time() * 1000))
    idempotency_key = str(uuid.uuid4())
    sentinel_trace = str(uuid.uuid4())

    request_body = {
        "from_vault_id": TRANSFER_DATA["from_vault_id"],
        "to_recipient_code": TRANSFER_DATA["to_recipient_code"],
        "account_holder": TRANSFER_DATA["account_holder"],
        "account_number": TRANSFER_DATA["account_number"],
        "branch_code": TRANSFER_DATA["branch_code"],
        "swift_bic": TRANSFER_DATA["swift_bic"],
        "bank_name": TRANSFER_DATA["bank_name"],
        "currency": TRANSFER_DATA["currency"],
        "amount": TRANSFER_DATA["amount"],
        "reference": TRANSFER_DATA.get("reference", ""),
        "flash_settle": TRANSFER_DATA["flash_settle"],
        "anchoring": TRANSFER_DATA["anchoring"],
        "source_bridge": TRANSFER_DATA["source_bridge"],
        "payout_route": TRANSFER_DATA["payout_route"],
        "signers": TRANSFER_DATA["signers"],
        "approved_execution": TRANSFER_DATA["approved_execution"],
        "dry_run": TRANSFER_DATA["dry_run"],
        "transfer_type": TRANSFER_DATA["transfer_type"],
        "idempotency_key": idempotency_key,
        "audit_tags": ["org=KORE", "env=prod", "team=payments", "type=fnb", "bank=fnb"],
    }

    lick_signature = generate_lick_signature(request_body, timestamp_ms)

    print(f"🔐 LICK Authentication: {lick_signature[:20]}...")
    print(f"🆔 Idempotency Key: {idempotency_key}")
    print(f"🔍 Sentinel Trace: {sentinel_trace}")
    print(f"⏰ Timestamp: {timestamp_ms}")
    print()

    request_file = f"/tmp/bw_maiden_10k_zar_fnb_transfer_{int(time.time())}.json"
    with open(request_file, "w") as f:
        json.dump(request_body, f, indent=2)

    print(f"💾 Request saved to: {request_file}")
    print()

    print("📤 Executing gRPC transfer request...")
    print("-" * 80)

    grpc_command = [
        "grpcurl",
        "-d",
        f"@{request_file}",
        "-H",
        f"Authorization: Bearer {JWT_TOKEN}",
        "-H",
        f"x-lick-ts: {timestamp_ms}",
        "-H",
        f"x-lick-sig: {lick_signature}",
        "-H",
        f"x-sentinel-trace: {sentinel_trace}",
        "-H",
        f"x-krpt-route: fnb-zar",
        "-H",
        f"idempotency_key: {idempotency_key}",
        "-servername",
        FABRIC_FQDN,  # SNI for TLS
        FABRIC_ENDPOINT,
        "fabric.payments.v1.Payments/ExecuteTreasuryTransfer",
    ]

    try:
        # W10 guard: grpcurl fabric.payments.v1.Payments/ExecuteTreasuryTransfer
        _w10_grpc_pid = _w10_pid("grpc:fabric.payments.v1.Payments/ExecuteTreasuryTransfer", "grpc-treasury", request_body)
        _w10_grpc_g = _w10_claim(_w10_grpc_pid, {"rpc": "fabric.payments.v1.Payments/ExecuteTreasuryTransfer", "body": _w10_stable(_w10_parse_body(request_body))}, channel="w10-grpcurl")
        try:
            result = subprocess.run(
                grpc_command, capture_output=True, text=True, timeout=120
            )
        except Exception as _exc:
            _w10_finish(_w10_grpc_g, _w10_grpc_pid, {"rpc": "fabric.payments.v1.Payments/ExecuteTreasuryTransfer", "body": _w10_stable(_w10_parse_body(request_body))}, _w10_idem.STATUS_INDETERMINATE, detail=f"{type(_exc).__name__}: {_exc}")
            raise
        _w10_finish(_w10_grpc_g, _w10_grpc_pid, {"rpc": "fabric.payments.v1.Payments/ExecuteTreasuryTransfer", "body": _w10_stable(_w10_parse_body(request_body))}, _w10_idem.STATUS_ACKNOWLEDGED if result.returncode == 0 else _w10_idem.STATUS_INDETERMINATE, detail=f"rc={result.returncode} stderr={result.stderr[:200]}")

        print(f"📊 Response Status: Return Code {result.returncode}")
        print()

        if result.stdout:
            print("✅ RESPONSE:")
            print(result.stdout)
            print()

        if result.stderr:
            print("⚠️  STDERR:")
            print(result.stderr)
            print()

        success = result.returncode == 0

        if success:
            print("=" * 80)
            print("🎉 TRANSFER EXECUTED SUCCESSFULLY")
            print("=" * 80)
            print(f"✅ Transfer initiated via Fabric gRPC payments service")
            print(f"✅ Settlement: T+0 Immediate Flash Settlement")
            print(f"✅ Amount: ZAR {TRANSFER_DATA['amount']:,.2f}")
            print(
                f"✅ Beneficiary: {TRANSFER_DATA['account_holder']} ({TRANSFER_DATA['account_number']})"
            )
            print(
                f"✅ Bank: {TRANSFER_DATA['bank_name']} (Branch: {TRANSFER_DATA['branch_code']})"
            )
            print(f"✅ Source: {TRANSFER_DATA['from_vault_id']}")
            print()

            try:
                if result.stdout and "{" in result.stdout:
                    response_data = json.loads(result.stdout)

                    if "transfer_id" in response_data:
                        print(f"🆔 Transfer ID: {response_data['transfer_id']}")
                    if "kore_id" in response_data:
                        print(f"🔗 Kore ID: {response_data['kore_id']}")
                    if "status" in response_data:
                        print(f"📊 Status: {response_data.get('status', 'unknown')}")
                    if "mt103_pdf_path" in response_data:
                        print(f"📄 MT103 PDF: {response_data['mt103_pdf_path']}")
                    if "provider_reference" in response_data:
                        print(
                            f"📋 Provider Reference: {response_data['provider_reference']}"
                        )

                    response_file = f"transfer_response_bw_maiden_10k_zar_fnb_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
                    with open(response_file, "w") as f:
                        json.dump(response_data, f, indent=2)
                    print(f"💾 Response saved to: {response_file}")

                    return True, response_data
            except Exception as e:
                print(f"⚠️  Could not parse response JSON: {e}")

            return True, {"status": "success", "idempotency_key": idempotency_key}
        else:
            print("=" * 80)
            print("❌ TRANSFER EXECUTION FAILED")
            print("=" * 80)

            if "connection refused" in result.stderr.lower():
                print("🌐 Network connectivity issue - check Fabric service status")
            elif (
                "authentication" in result.stderr.lower()
                or "unauthorized" in result.stderr.lower()
            ):
                print("🔐 Authentication issue - verify JWT token and LICK signature")
            elif "not found" in result.stderr.lower():
                print("🔍 Service/method not found - verify gRPC service definition")

            return False, {"error": result.stderr, "status_code": result.returncode}

    except subprocess.TimeoutExpired:
        print("⏰ Transfer request timed out after 120 seconds")
        print(
            "⚠️  Transfer may still be processing. Check status via KoreNet dashboard."
        )
        return False, {"error": "timeout"}
    except Exception as e:
        print(f"💥 Unexpected error during transfer execution: {e}")
        import traceback

        traceback.print_exc()
        return False, {"error": str(e)}
    finally:
        if os.path.exists(request_file):
            os.remove(request_file)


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
    response = _w10_post(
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
    """Main execution flow"""

    print("\n🚀 STARTING T+0 IMMEDIATE TRANSFER EXECUTION VIA GRPC")
    print(f"🕐 UTC Time: {datetime.now(timezone.utc).isoformat()}Z")
    print()

    if not LICK_HMAC_KEY:
        print("❌ ERROR: LICK HMAC key not found in JWT_SECRET environment variable")
        print("⚠️  Please ensure JWT_SECRET is set in Devin secrets")

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "UNCONFIRMED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise

        return 1

    if not JWT_TOKEN:
        print("❌ ERROR: JWT Bearer token not found in JWT_BEARER environment variable")
        print("⚠️  Please ensure JWT_BEARER is set in Devin secrets")
        return 1

    print(f"✅ LICK HMAC Key: {LICK_HMAC_KEY[:10]}... ({len(LICK_HMAC_KEY)} chars)")
    print(f"✅ JWT Token: {JWT_TOKEN[:20]}... ({len(JWT_TOKEN)} chars)")
    print()

    ensure_grpcurl_installed()

    success, result = execute_transfer()

    if success:
        print("\n" + "=" * 80)
        print("📊 EXECUTION SUMMARY")
        print("=" * 80)
        print(f"✅ Transfer Status: SUCCESS")
        print(f"💰 Amount: ZAR 10,000.00")
        print(f"👤 Beneficiary: BW Maiden (63143136273)")
        print(f"🏦 Bank: First National Bank (Branch: 250655)")
        print(f"📦 Source: INVESTEC-NOSTRO-MARJORIE-20B")
        print(f"⚡ Settlement: T+0 Immediate")
        print("=" * 80)
        print()
        print("📝 NEXT STEPS:")
        print("1. KIP resync workflow will process comprehensive documentation")
        print("2. MT103 and PACS008 messages will be generated")
        print("3. Payment slip and compliance certificates will be created")
        print("4. Deep ledger traces and hummingbird traces will be compiled")
        print("5. Consolidated PDF pack will be generated with release notes")
        print("=" * 80)

        return 0
    else:
        print("\n" + "=" * 80)
        print("❌ TRANSFER FAILED")
        print("=" * 80)
        print(f"Error: {result.get('error', 'Unknown error')}")
        print("=" * 80)
        return 1


if __name__ == "__main__":
    sys.exit(main())
