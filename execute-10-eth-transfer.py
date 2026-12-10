#!/usr/bin/env python3


import json
import time
from datetime import datetime

import requests


def execute_eth_transfer():
    """Execute 10 ETH transfer from KCSA vault to Binance wallet"""

    print("🔗 Executing 10 ETH transfer from KCSA vault to Binance wallet...")

    print(f"⏰ Timestamp: {datetime.now().isoformat()}")

    transfer_payload = {
        "Amount": 10.0,
        "Currency": "ETH",
        "ToAddress": "0x189e68461cde198755291c35933a2191ac7915d0",
        "FromVaultId": "12345678-1234-5678-9abc-123456789012",
    }

    print(f"💰 Transfer Details:")

    print(f"   Amount: {transfer_payload['Amount']} {transfer_payload['Currency']}")

    print(f"   From Vault: {transfer_payload['FromVaultId']}")

    print(f"   To Address: {transfer_payload['ToAddress']}")

    print(f"   Blockchain: Ethereum")

    api_url = "https://api.korenet.cloud/api/validator/ethereum/transfer"

    try:

        print(f"\n🚀 Sending transfer request to {api_url}...")

        headers = {"Content-Type": "application/json", "Accept": "application/json"}

        response = _w12_post(
            api_url, json=transfer_payload, headers=headers, timeout=30
        )

        print(f"📡 Response Status: {response.status_code}")

        if response.status_code == 200:

            result = response.json()

            print(f"✅ Transfer Successful!")

            print(f"📋 Transaction Details:")

            print(f"   Transaction Hash: {result.get('transactionHash', 'N/A')}")

            print(f"   Block Number: {result.get('blockNumber', 'N/A')}")

            print(f"   Gas Used: {result.get('gasUsed', 'N/A')}")

            print(f"   Blockchain: {result.get('blockchain', 'N/A')}")

            print(f"   Node URL: {result.get('nodeUrl', 'N/A')}")

            print(f"   Timestamp: {result.get('timestamp', 'N/A')}")

            tx_hash = result.get("transactionHash")

            if tx_hash:

                print(f"\n🔍 Transaction Hash for verification: {tx_hash}")

                print(f"🌐 Verify at: http://verify.korenet.cloud")

                print(f"🔗 Etherscan: https://etherscan.io/tx/{tx_hash}")

            return True, result

        else:

            error_data = response.json() if response.content else {}

            print(f"❌ Transfer Failed!")

            print(f"   Error: {error_data.get('error', 'Unknown error')}")

            print(f"   Status: {response.status_code}")

            return False, error_data

    except requests.exceptions.ConnectionError:

        print(f"❌ Connection Error: Could not connect to KoreNet API at {api_url}")

        print(f"💡 Make sure the KoreNet API is running on port 8081")

        return False, {"error": "Connection failed"}

    except requests.exceptions.Timeout:

        print(f"⏱️ Timeout Error: Request timed out after 30 seconds")

        return False, {"error": "Request timeout"}

    except Exception as e:

        print(f"❌ Unexpected Error: {str(e)}")

        return False, {"error": str(e)}


def check_validator_health():
    """Check if validator services are enabled and healthy"""

    print("\n🏥 Checking validator service health...")

    try:

        health_url = "https://api.korenet.cloud/api/validator/health"

        response = requests.get(health_url, timeout=10)

        if response.status_code == 200:

            health_data = response.json()

            print(f"✅ Validator Health Check Passed")

            print(f"   Status: {health_data.get('message', 'N/A')}")

            print(
                f"   Active Validators: {health_data.get('validators_active', 'N/A')}"
            )

            print(
                f"   Blockchain Nodes: {health_data.get('blockchain_nodes_connected', 'N/A')}"
            )

            return True

        else:

            print(f"❌ Validator Health Check Failed: {response.status_code}")

            return False

    except Exception as e:

        print(f"❌ Health Check Error: {str(e)}")

        return False


def main():
    """Main execution function"""

    print("=" * 60)

    print("🏦 KoreNet KCSA Vault ETH Transfer Execution")

    print("=" * 60)

    if not check_validator_health():

        print("\n⚠️ Validator services are not healthy. Transfer may fail.")

        print("💡 Make sure the KoreNet API is running and validators are enabled.")

    success, result = execute_eth_transfer()

    print("\n" + "=" * 60)

    if success:

        print("🎉 ETH TRANSFER COMPLETED SUCCESSFULLY!")

        print(f"📝 Transaction Hash: {result.get('transactionHash', 'N/A')}")

        print("🔍 Use the transaction hash to verify on blockchain explorers")

    else:

        print("💥 ETH TRANSFER FAILED!")

        print("🔧 Check the error details above and try again")

    print("=" * 60)


if __name__ == "__main__":

    main()


#!/usr/bin/env python3


import json
import os
import time
from datetime import datetime

import requests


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

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")


if os.getenv("ENVIRONMENT") == "development":

    API_BASE = "https://api.korenet.cloud/api"


def execute_eth_transfer():
    """Execute 10 ETH transfer from KCSA vault to Binance wallet"""

    print("🔗 Executing 10 ETH transfer from KCSA vault to Binance wallet...")

    print(f"⏰ Timestamp: {datetime.now().isoformat()}")

    transfer_payload = {
        "Amount": 10.0,
        "Currency": "ETH",
        "ToAddress": "0x189e68461cde198755291c35933a2191ac7915d0",
        "FromVaultId": "12345678-1234-5678-9abc-123456789012",
    }

    print(f"💰 Transfer Details:")

    print(f"   Amount: {transfer_payload['Amount']} {transfer_payload['Currency']}")

    print(f"   From Vault: {transfer_payload['FromVaultId']}")

    print(f"   To Address: {transfer_payload['ToAddress']}")

    print(f"   Blockchain: Ethereum")

    api_url = f"{API_BASE}/validator/ethereum/transfer"

    try:

        print(f"\n🚀 Sending transfer request to {api_url}...")

        headers = {"Content-Type": "application/json", "Accept": "application/json"}

        response = _w12_post(
            api_url, json=transfer_payload, headers=headers, timeout=30
        )

        print(f"📡 Response Status: {response.status_code}")

        if response.status_code == 200:

            result = response.json()

            print(f"✅ Transfer Successful!")

            print(f"📋 Transaction Details:")

            print(f"   Transaction Hash: {result.get('transactionHash', 'N/A')}")

            print(f"   Block Number: {result.get('blockNumber', 'N/A')}")

            print(f"   Gas Used: {result.get('gasUsed', 'N/A')}")

            print(f"   Blockchain: {result.get('blockchain', 'N/A')}")

            print(f"   Node URL: {result.get('nodeUrl', 'N/A')}")

            print(f"   Timestamp: {result.get('timestamp', 'N/A')}")

            tx_hash = result.get("transactionHash")

            if tx_hash:

                print(f"\n🔍 Transaction Hash for verification: {tx_hash}")

                print(f"🌐 Verify at: http://verify.korenet.cloud")

                print(f"🔗 Etherscan: https://etherscan.io/tx/{tx_hash}")

            return True, result

        else:

            error_data = response.json() if response.content else {}

            print(f"❌ Transfer Failed!")

            print(f"   Error: {error_data.get('error', 'Unknown error')}")

            print(f"   Status: {response.status_code}")

            return False, error_data

    except requests.exceptions.ConnectionError:

        print(f"❌ Connection Error: Could not connect to KoreNet API at {api_url}")

        print(f"💡 Make sure the KoreNet API is running on port 8081")

        return False, {"error": "Connection failed"}

    except requests.exceptions.Timeout:

        print(f"⏱️ Timeout Error: Request timed out after 30 seconds")

        return False, {"error": "Request timeout"}

    except Exception as e:

        print(f"❌ Unexpected Error: {str(e)}")

        return False, {"error": str(e)}


def check_validator_health():
    """Check if validator services are enabled and healthy"""

    print("\n🏥 Checking validator service health...")

    try:

        health_url = f"{API_BASE}/validator/health"

        response = requests.get(health_url, timeout=10)

        if response.status_code == 200:

            health_data = response.json()

            print(f"✅ Validator Health Check Passed")

            print(f"   Status: {health_data.get('message', 'N/A')}")

            print(
                f"   Active Validators: {health_data.get('validators_active', 'N/A')}"
            )

            print(
                f"   Blockchain Nodes: {health_data.get('blockchain_nodes_connected', 'N/A')}"
            )

            return True

        else:

            print(f"❌ Validator Health Check Failed: {response.status_code}")

            return False

    except Exception as e:

        print(f"❌ Health Check Error: {str(e)}")

        return False


def main():
    """Main execution function"""

    print("=" * 60)

    print("🏦 KoreNet KCSA Vault ETH Transfer Execution")

    print("=" * 60)

    if not check_validator_health():

        print("\n⚠️ Validator services are not healthy. Transfer may fail.")

        print("💡 Make sure the KoreNet API is running and validators are enabled.")

    success, result = execute_eth_transfer()

    print("\n" + "=" * 60)

    if success:

        print("🎉 ETH TRANSFER COMPLETED SUCCESSFULLY!")

        print(f"📝 Transaction Hash: {result.get('transactionHash', 'N/A')}")

        print("🔍 Use the transaction hash to verify on blockchain explorers")

    else:

        print("💥 ETH TRANSFER FAILED!")

        print("🔧 Check the error details above and try again")

    print("=" * 60)


if __name__ == "__main__":

    main()
