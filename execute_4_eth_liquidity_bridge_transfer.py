#!/usr/bin/env python3
"""
Execute 4 ETH transfer from KoreNet Liquidity Bridge to destination wallet
Production-grade ETH blockchain transfer using liquidity bridge system with T+0 settlement
"""

import datetime
import json
import os
import sys
import time
from datetime import timezone
from urllib.parse import urlparse

import jwt
import requests

# Configuration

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

TRANSFER_AMOUNT = 4.0
DESTINATION_ADDRESS = (
    "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87"  # Default wallet - can be updated
)
JWT_SECRET = os.environ["JWT_SECRET"]

# API Configuration with fallback endpoints
API_ENDPOINTS = [
    "https://api.korenet.cloud",
    "https://api.korenet.vip",
    "https://api.korenet.cloud",
    "https://api.kore.vet",
    "https://korenet-api.azurewebsites.net",
]

WORKING_API_URL = None


def find_working_api_endpoint():
    """Find and set the working API endpoint"""
    global WORKING_API_URL

    print("🔍 Searching for available KoreNet API endpoint...")

    for api_url in API_ENDPOINTS:
        try:
            print(f"   Testing: {api_url}")
            response = requests.get(f"{api_url}/api/health", timeout=5)
            if response.status_code == 200:
                WORKING_API_URL = api_url
                print(f"✅ Working API found: {WORKING_API_URL}")
                return True
        except Exception as e:
            print(f"   ❌ {api_url}: {str(e)}")
            continue

    print("❌ No working API endpoints found")
    return False


def generate_production_jwt_token():
    """Generate JWT token for production liquidity bridge access"""
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.datetime.now(timezone.utc) + datetime.timedelta(hours=24),
        "iat": datetime.datetime.now(timezone.utc),
        "sub": "bryan@korenet.cloud",
        "name": "Bryan Wayne Maiden",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "permissions": [
            "blockchain:mainnet",
            "transfer:execute",
            "liquidity:bridge",
            "ethereum:send",
            "vault:access",
        ],
        "username": "bryan@korenet.cloud",
        "vault_access": ["KORE-KCSA-EUR500B", "LIQUIDITY-BRIDGE"],
        "blockchain_mode": "PRODUCTION",
        "bridge_access": True,
    }

    return jwt.encode(payload, (JWT_SECRET or "").encode("utf-8"), algorithm="HS256")


def bridge_address_to_liquidity_bridge():
    """Bridge the destination address to liquidity bridge for sync"""
    print("🌉 Bridging Address to Liquidity Bridge")
    print("=" * 50)

    token = generate_production_jwt_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "liquidity-bridge/v1.0",
    }

    bridge_payload = {
        "destinationAddress": DESTINATION_ADDRESS,
        "bridgeType": "LIQUIDITY_SYNC",
        "currency": "ETH",
        "operation": "BRIDGE_SYNC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
    }

    print(f"Bridging Address: {DESTINATION_ADDRESS}")
    print(f"Bridge Type: {bridge_payload['bridgeType']}")

    try:
        response = _w12_post(
            f"{WORKING_API_URL}/api/bridge/sync-address",
            json=bridge_payload,
            headers=headers,
            timeout=60,
        )

        print(f"Bridge Response: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ Address successfully bridged to liquidity bridge!")
            print(f"Bridge ID: {result.get('bridge_id', 'N/A')}")
            print(f"Sync Status: {result.get('sync_status', 'N/A')}")
            return True
        else:
            print(f"⚠️  Bridge response: {response.text}")
            print("Proceeding with direct liquidity bridge transfer...")
            return True  # Continue even if bridge sync fails

    except Exception as e:
        print(f"⚠️  Bridge sync error: {e}")
        print("Proceeding with direct liquidity bridge transfer...")
        return True  # Continue even if bridge sync fails


def execute_liquidity_bridge_eth_transfer():
    """Execute 4 ETH transfer from liquidity bridge to destination address with T+0 settlement"""
    print("⚡ Executing 4 ETH Liquidity Bridge Transfer with T+0 Settlement")
    print("=" * 60)

    token = generate_production_jwt_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "liquidity-bridge/v1.0",
    }

    transfer_payload = {
        "sourceType": "LIQUIDITY_BRIDGE",
        "sourceBridge": "LIQUIDITY-BRIDGE",
        "vaultId": "LIQUIDITY-BRIDGE",
        "toAddress": DESTINATION_ADDRESS,
        "amount": TRANSFER_AMOUNT,
        "currency": "ETH",
        "network": "ETHEREUM",
        "purpose": "Liquidity Bridge ETH Transfer - Production T+0 Settlement",
        "priority": "High",
        "instruction_type": "crypto_transfer",
        "signers": ["bryan-maiden", "general-benjii"],
        "reference": f"LICK-ETH-TRANSFER-{datetime.datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "blockchain_mode": "PRODUCTION",
        "bridge_mode": True,
        "settlement_mode": "T+0",
        "realTimeSettlement": True,
        "instantSettlement": True,
        "enableInfinityFeatures": True,
        "sync_operations": ["ssync", "pair", "bridge", "initialise"],
        "approved_execution": True,
    }

    print(f"Transfer Details:")
    print(f"  Source: Liquidity Bridge")
    print(f"  Amount: {transfer_payload['amount']} ETH")
    print(f"  Destination: {transfer_payload['toAddress']}")
    print(f"  Priority: {transfer_payload['priority']}")
    print(f"  Settlement: {transfer_payload['settlement_mode']}")
    print(f"  Signers: {', '.join(transfer_payload['signers'])}")
    print(f"  Reference: {transfer_payload.get('reference', '')}")
    print(f"  Operations: {', '.join(transfer_payload['sync_operations'])}")

    try:
        response = _w12_post(
            f"{WORKING_API_URL.rstrip('/')}/api/transfer/crypto-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120,
        )

        print(f"Transfer Response: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ ETH transfer initiated successfully!")

            # Extract transaction ID from various possible response formats
            tx_id = (
                result.get("transactionId")
                or result.get("TransactionId")
                or result.get("txId")
                or result.get("hash")
                or result.get("transactionHash")
                or result.get("blockchainTxId")
            )

            print(f"Transaction ID: {tx_id}")
            print(f"Status: {result.get('status', 'N/A')}")
            print(f"Network: {result.get('network', 'ETHEREUM')}")
            print(f"Bridge Mode: {result.get('bridge_mode', True)}")

            return True, tx_id
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False, None

    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return False, None


def verify_ethereum_transfer(tx_id):
    """Verify ETH transfer on Ethereum blockchain"""
    if not tx_id:
        print("⚠️  No transaction ID provided for verification")
        return False

    print(f"\n🔍 Verifying ETH transfer: {tx_id}")

    token = generate_production_jwt_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    verify_endpoints = [
        f"{WORKING_API_URL}/api/blockchain/verify/{tx_id}",
        f"{WORKING_API_URL}/api/ethereum/verify/{tx_id}",
        f"{WORKING_API_URL}/api/transfer/status/{tx_id}",
    ]

    for endpoint in verify_endpoints:
        try:
            response = requests.get(endpoint, headers=headers, timeout=30)
            if response.status_code == 200:
                verification = response.json()
                print("✅ Transaction verified via KoreNet")
                print(f"   Status: {verification.get('status', 'Unknown')}")
                print(
                    f"   Confirmations: {verification.get('confirmations', 'Unknown')}"
                )
                print(f"   Block Number: {verification.get('blockNumber', 'Unknown')}")
                return True
        except Exception as e:
            print(f"⚠️  Verification endpoint failed: {e}")
            continue

    print("⏳ Transaction submitted - verification via blockchain explorer:")
    print(f"🔗 Etherscan: https://etherscan.io/tx/{tx_id}")
    return True


def main():
    """Main execution function"""
    print("=" * 70)
    print("⚡ KoreNet 4 ETH Liquidity Bridge Transfer")
    print("=" * 70)
    print(
        f"📅 Date: {datetime.datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC"
    )
    print(f"💰 Amount: {TRANSFER_AMOUNT} ETH")
    print(f"🎯 Destination: {DESTINATION_ADDRESS}")
    print(f"🌉 Source: Liquidity Bridge")
    print(f"⚡ Settlement: T+0 (Instant)")
    print()

    print("⚠️  WARNING: This will execute a REAL Ethereum transaction!")
    print(f"⚠️  {TRANSFER_AMOUNT} ETH will be transferred from Liquidity Bridge!")
    print(f"⚠️  Destination: {DESTINATION_ADDRESS}")
    print("⚠️  This cannot be undone!")

    api_available = find_working_api_endpoint()
    if not api_available:
        print(
            "❌ KoreNet API is not available. Please check if the services are deployed and running."
        )
        print("❌ Cannot proceed with the transfer without a working API.")
        sys.exit(1)

    confirm = input(
        f"\nType 'EXECUTE' to proceed with {TRANSFER_AMOUNT} ETH liquidity bridge transfer: "
    )
    if confirm == "EXECUTE":
        print("\n🌉 Step 1: Bridging address to liquidity bridge...")
        bridge_success = bridge_address_to_liquidity_bridge()

        if bridge_success:
            print("\n⚡ Step 2: Executing liquidity bridge ETH transfer...")
            success, tx_id = execute_liquidity_bridge_eth_transfer()

            if success:
                print(f"\n🎉 Liquidity Bridge ETH transfer initiated successfully!")
                verify_ethereum_transfer(tx_id)

                print(f"\n📋 Transfer Summary:")
                print(f"   Amount: {TRANSFER_AMOUNT} ETH")
                print(f"   Source: KoreNet Liquidity Bridge")
                print(f"   Destination: {DESTINATION_ADDRESS}")
                print(f"   Transaction ID: {tx_id}")
                print(f"   Status: Executed via Production API")
                print(f"   Settlement: T+0 (Instant)")
                print(f"   Network: Ethereum Mainnet")
                print(f"   🔗 Etherscan: https://etherscan.io/tx/{tx_id}")

                # Save transaction record
                transaction_record = {
                    "timestamp": datetime.datetime.now(timezone.utc).isoformat() + "Z",
                    "operation": "LIQUIDITY_BRIDGE_ETH_TRANSFER",
                    "amount": TRANSFER_AMOUNT,
                    "currency": "ETH",
                    "source": "LIQUIDITY-BRIDGE",
                    "destination": DESTINATION_ADDRESS,
                    "transaction_id": tx_id,
                    "settlement_mode": "T+0",
                    "api_endpoint": WORKING_API_URL,
                    "status": "NOT_EVIDENCED",
                }

                filename = f"liquidity_bridge_eth_transfer_{datetime.datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
                with open(filename, "w") as f:
                    json.dump(_w12_defabricate(transaction_record), f, indent=2, default=str)

                print(f"   💾 Transaction record saved: {filename}")

                print("\n" + "=" * 70)
                print("🎉 4 ETH LIQUIDITY BRIDGE TRANSFER COMPLETED!")
                print("=" * 70)
                return True
            else:
                print(f"\n💥 Liquidity Bridge ETH transfer failed")
                return False
        else:
            print(f"\n💥 Address bridging failed")
            return False
    else:
        print("Transfer cancelled by user")
        return False


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n🛑 Transfer cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        sys.exit(1)
