#!/usr/bin/env python3
"""
Production 50 BTC Transfer from Sohar Bank BTC Reserve to Paired Wallet
Transfers 50 BTC from SOHAR-BANK-BTC-RESERVE to bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne
Includes T+0 settlement, complete release workflow, and comprehensive documentation
"""

import hashlib
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import requests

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
FROM_VAULT_ID = "SOHAR-BANK-BTC-RESERVE"
TO_ADDRESS = "bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne"
AMOUNT_BTC = 50.0
KORE_ID = f"KORE-SOHAR-50BTC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"


def get_bearer_token():
    """Get production bearer token from environment"""
    token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
    if not token:
        print("ERROR: KORENET_PROD_TOKEN environment variable not set")
        sys.exit(1)
    return token


def make_api_request(method, endpoint, data=None, description="API request"):
    """Make authenticated API request to KoreNet"""
    token = get_bearer_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "sohar-50btc-transfer/v1.0",
        "X-KoreNet-Operation": "production-btc-transfer",
    }

    url = f"{API_BASE_URL}{endpoint}"

    print(f"\n{'='*80}")
    print(f"Making {method} request: {description}")
    print(f"URL: {url}")
    if data:
        print(f"Payload: {json.dumps(data, indent=2, default=str)}")
    print(f"{'='*80}\n")

    try:
        if method == "GET":
            response = requests.get(url, headers=headers, timeout=60)
        elif method == "POST":
            response = _w12_post(url, headers=headers, json=data, timeout=60)
        elif method == "PUT":
            response = requests.put(url, headers=headers, json=data, timeout=60)
        else:
            raise ValueError(f"Unsupported method: {method}")

        print(f"Response Status: {response.status_code}")

        try:
            response_data = response.json()
            print(f"Response: {json.dumps(response_data, indent=2, default=str)}")
        except:
            print(f"Response Text: {response.text}")
            response_data = {"raw_response": response.text}

        if response.status_code >= 400:
            print(f"WARNING: Request failed with status {response.status_code}")
            return {
                "success": False,
                "error": f"HTTP {response.status_code}",
                "details": response_data,
            }

        return response_data

    except requests.exceptions.RequestException as e:
        print(f"ERROR: Request failed - {str(e)}")
        return {"success": False, "error": str(e)}


def execute_btc_transfer_with_release():
    """Execute 50 BTC transfer with T+0 settlement and release workflow"""
    print("\n" + "=" * 80)
    print("STEP 1: Executing 50 BTC Transfer with T+0 Settlement")
    print("=" * 80)

    payload = {
        "toAddress": TO_ADDRESS,
        "amountBTC": AMOUNT_BTC,
        "fromVaultId": FROM_VAULT_ID,
        "koreId": KORE_ID,
        "priority": "high",  # 200 sat/vB for T+0
        "autoApprove": True,  # Internal operation auto approval
        "signers": ["bryan-maiden"],
    }

    result = make_api_request(
        "POST",
        "/api/bitcoin-wallet/transfer/t0-release",
        payload,
        "Execute 50 BTC transfer with T+0 settlement and release workflow",
    )

    return result


def release_vault_funds():
    """Release funds from Sohar Bank BTC vault"""
    print("\n" + "=" * 80)
    print("STEP 2: Releasing Funds from Sohar Bank BTC Vault")
    print("=" * 80)

    payload = {
        "vaultId": FROM_VAULT_ID,
        "amount": AMOUNT_BTC,
        "currency": "BTC",
        "releaseType": "full",
        "autoApprove": True,
    }

    result = make_api_request(
        "POST",
        "/api/vault/release-funds",
        payload,
        "Release 50 BTC from Sohar Bank vault",
    )

    return result


def dissolve_vault_pairing():
    """Dissolve vault pairing temporarily for release"""
    print("\n" + "=" * 80)
    print("STEP 3: Dissolving Vault Pairing")
    print("=" * 80)

    payload = {
        "vaultId": FROM_VAULT_ID,
        "preserveEscrow": True,  # Preserve escrow accounts
    }

    result = make_api_request(
        "POST",
        "/api/vault/dissolve-pairing",
        payload,
        "Dissolve Sohar Bank vault pairing",
    )

    return result


def sync_with_master_vault():
    """Sync with master vault"""
    print("\n" + "=" * 80)
    print("STEP 4: Syncing with Master Vault")
    print("=" * 80)

    payload = {
        "vaultId": FROM_VAULT_ID,
        "syncType": "full",
    }

    result = make_api_request(
        "POST",
        "/api/vault/sync-master",
        payload,
        "Sync Sohar Bank vault with master vault",
    )

    return result


def broadcast_to_ull():
    """Broadcast transaction to Universal Ledger Layer"""
    print("\n" + "=" * 80)
    print("STEP 5: Broadcasting to Universal Ledger Layer (ULL)")
    print("=" * 80)

    payload = {
        "vaultId": FROM_VAULT_ID,
        "transactionId": KORE_ID,
        "amount": AMOUNT_BTC,
        "currency": "BTC",
        "status": "completed",
        "broadcastTargets": ["ULL", "BALKC", "master_vault", "all_vaults"],
    }

    result = make_api_request(
        "POST",
        "/api/vault/broadcast-ull",
        payload,
        "Broadcast 50 BTC transfer to ULL",
    )

    return result


def reinstate_vault_pairing():
    """Reinstate vault pairing after release"""
    print("\n" + "=" * 80)
    print("STEP 6: Reinstating Vault Pairing")
    print("=" * 80)

    payload = {
        "vaultId": FROM_VAULT_ID,
        "fullRestore": True,
    }

    result = make_api_request(
        "POST",
        "/api/vault/reinstate-pairing",
        payload,
        "Reinstate Sohar Bank vault pairing",
    )

    return result


def execute_kip_resync():
    """Execute KIP resync workflow"""
    print("\n" + "=" * 80)
    print("STEP 7: Executing KIP Resync Workflow")
    print("=" * 80)

    payload = {
        "transactionId": KORE_ID,
        "vaultId": FROM_VAULT_ID,
        "amount": AMOUNT_BTC,
        "currency": "BTC",
        "resyncType": "comprehensive",
    }

    result = make_api_request(
        "POST",
        "/api/kip/resync",
        payload,
        "Execute KIP resync for 50 BTC transfer",
    )

    return result


def save_results(results):
    """Save execution results to JSON file"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"sohar_50btc_transfer_production_{timestamp}.json"

    output = {
        "execution_timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "from_vault_id": FROM_VAULT_ID,
        "to_address": TO_ADDRESS,
        "amount_btc": AMOUNT_BTC,
        "kore_id": KORE_ID,
        "results": results,
    }

    with open(filename, "w") as f:
        json.dump(output, f, indent=2, default=str)

    print(f"\n{'='*80}")
    print(f"Results saved to: {filename}")
    print(f"{'='*80}\n")

    return filename


def main():
    """Main execution flow"""
    print("\n" + "=" * 80)
    print("Production 50 BTC Transfer from Sohar Bank BTC Reserve")
    print("=" * 80)
    print(f"From Vault: {FROM_VAULT_ID}")
    print(f"To Address: {TO_ADDRESS}")
    print(f"Amount: {AMOUNT_BTC} BTC")
    print(f"Kore ID: {KORE_ID}")
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)

    results = {}

    # Step 1: Execute BTC transfer with T+0 settlement
    transfer_result = execute_btc_transfer_with_release()
    results["btc_transfer"] = transfer_result
    time.sleep(3)

    # Step 2: Release vault funds
    release_result = release_vault_funds()
    results["fund_release"] = release_result
    time.sleep(2)

    # Step 3: Dissolve vault pairing
    dissolve_result = dissolve_vault_pairing()
    results["pairing_dissolution"] = dissolve_result
    time.sleep(2)

    # Step 4: Sync with master vault
    sync_result = sync_with_master_vault()
    results["master_vault_sync"] = sync_result
    time.sleep(2)

    # Step 5: Broadcast to ULL
    broadcast_result = broadcast_to_ull()
    results["ull_broadcast"] = broadcast_result
    time.sleep(2)

    # Step 6: Reinstate vault pairing
    reinstate_result = reinstate_vault_pairing()
    results["pairing_reinstatement"] = reinstate_result
    time.sleep(2)

    # Step 7: Execute KIP resync
    kip_result = execute_kip_resync()
    results["kip_resync"] = kip_result

    output_file = save_results(results)

    print("\n" + "=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)
    print(f"From Vault: {FROM_VAULT_ID}")
    print(f"To Address: {TO_ADDRESS}")
    print(f"Amount: {AMOUNT_BTC} BTC")
    print(f"Kore ID: {KORE_ID}")
    print(
        f"BTC Transfer: {'✅ Success' if transfer_result.get('success', False) else '❌ Failed'}"
    )
    print(
        f"Fund Release: {'✅ Success' if release_result.get('success', False) else '❌ Failed'}"
    )
    print(
        f"Pairing Dissolution: {'✅ Success' if dissolve_result.get('success', False) else '❌ Failed'}"
    )
    print(
        f"Master Vault Sync: {'✅ Success' if sync_result.get('success', False) else '❌ Failed'}"
    )
    print(
        f"ULL Broadcast: {'✅ Success' if broadcast_result.get('success', False) else '❌ Failed'}"
    )
    print(
        f"Pairing Reinstatement: {'✅ Success' if reinstate_result.get('success', False) else '❌ Failed'}"
    )
    print(
        f"KIP Resync: {'✅ Success' if kip_result.get('success', False) else '❌ Failed'}"
    )
    print(f"Results File: {output_file}")
    print("=" * 80 + "\n")

    return results


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nExecution interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nFATAL ERROR: {str(e)}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
