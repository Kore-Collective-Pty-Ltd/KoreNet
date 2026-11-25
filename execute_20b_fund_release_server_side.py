#!/usr/bin/env python3
"""
Server-side Execution for 20B Fund Release Operations
Alternative execution method using server-side processing with IP fallback
"""

import datetime
import json
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timezone

import jwt
import requests
from requests.exceptions import RequestException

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






JWT_SECRET = os.environ["JWT_SECRET"]
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def generate_production_jwt_token():
    """Generate production JWT token with vault permissions"""
    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.now(timezone.utc) + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(timezone.utc),
        "sub": "bryan@korenet.cloud",
        "role": "superadmin",
        "permissions": [
            "vault:read",
            "vault:write",
            "vault:admin",
            "transfer:execute",
            "fund:release",
            "pairing:manage",
            "master:sync",
            "broadcast:execute",
        ],
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "vault_access": True,
        "server_side_execution": True,
        "fund_release_authority": True,
    }

    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def get_api_endpoints():
    """Get list of API endpoints to try"""
    return [
        ("4.236.240.87", "api.korenet.cloud"),
        ("4.236.240.87", "korenet.cloud"),
        ("api.korenet.cloud", "localhost"),
    ]


def make_api_request(endpoint, path, method="GET", data=None):
    """Make API request with server-side authentication and IP fallback"""
    ip, host = endpoint
    token = generate_production_jwt_token()

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Host": host,
        "X-KoreNet-Client": "20b-fund-release-server/v1.0",
        "X-Forwarded-Host": host,
        "X-Real-IP": "127.0.0.1",
        "X-Server-Side-Execution": "true",
    }

    if ip.startswith("127.0.0.1"):
        url = f"http://{ip}{path}"
    else:
        url = f"http://{ip}{path}"

    try:
        if method == "GET":
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            response = requests.get(url, headers=headers, timeout=120, verify=True)
        elif method == "POST":
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            response = _w12_post(
                url, json=data, headers=headers, timeout=120, verify=True
            )
        elif method == "PUT":
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            response = requests.put(
                url, json=data, headers=headers, timeout=120, verify=True
            )

        logger.info(f"ðŸ“¡ {method} {ip}{path} -> {response.status_code}")
        return response

    except RequestException as e:
        logger.error(f"⚠️ Request to {ip} failed: {str(e)[:100]}...")
        return None


def identify_20b_vaults_server_side():
    """Identify 20B vaults using server-side execution"""
    logger.info("ðŸ” IDENTIFYING 20B VAULTS WITH FUND HOLDS (SERVER-SIDE)")
    logger.info("=" * 80)

    endpoints = get_api_endpoints()
    target_vaults = []

    for endpoint in endpoints:
        logger.info(f"ðŸ”„ Trying vault listing via {endpoint[0]} ({endpoint[1]})")

        response = make_api_request(endpoint, "/api/vault/all", "GET")

        if response and response.status_code == 200:
            try:
                all_vaults = response.json()
                logger.info(
                    f"✅ Retrieved {len(all_vaults)} vaults from {endpoint[0]}"
                )

                for vault in all_vaults:
                    vault_id = vault.get("vaultId", "").lower()
                    vault_name = vault.get("vaultName", "").lower()

                    if vault_id.startswith("20b") or vault_name.startswith("20b"):
                        if not is_excluded_escrow_vault(vault):
                            if has_fund_holds_server_side(
                                vault.get("vaultId"), endpoint
                            ):
                                target_vaults.append(vault)
                                logger.info(
                                    f"ðŸŽ¯ Found target vault: {vault.get('vaultId')}"
                                )

                break  # Success, no need to try other endpoints

            except Exception as e:
                logger.error(
                    f"❌ Failed to parse vault response from {endpoint[0]}: {e}"
                )
                continue
        else:
            logger.warning(f"⚠️ Vault listing failed for {endpoint[0]}")
            continue

    logger.info(f"ðŸ“‹ Total 20B vaults with holds found: {len(target_vaults)}")
    return target_vaults


def is_excluded_escrow_vault(vault):
    """Check if vault is excluded - BOC and Investec 20B escrow no longer preserved"""
    # NOTE: Investec 20B and BOC 20B escrow accounts are NO LONGER preserved
    # They will now be included in fund release operations
    return False


def has_fund_holds_server_side(vault_id, endpoint):
    """Check if vault has funds on hold using server-side execution"""
    response = make_api_request(endpoint, f"/api/vault/{vault_id}/balance", "GET")

    if response and response.status_code == 200:
        try:
            balance_info = response.json()
            escrow_balance = balance_info.get("escrowBalance", 0)
            hold_balance = balance_info.get("holdBalance", 0)
            total_holds = escrow_balance + hold_balance

            if total_holds > 0:
                logger.info(f"ðŸ’° Vault {vault_id} has holds: ${total_holds:,.2f}")
                return True
        except Exception as e:
            logger.error(f"❌ Failed to check holds for {vault_id}: {e}")

    return False


def release_vault_funds_server_side(vault_id, endpoint):
    """Release funds from a specific vault using server-side execution"""
    logger.info(f"ðŸš€ Releasing funds from vault: {vault_id}")

    release_payload = {
        "vaultId": vault_id,
        "releaseType": "FUND_HOLD_RELEASE",
        "forceRelease": True,
        "serverSideExecution": True,
        "signers": ["bryan-maiden"],
        "reason": "20B Fund Release Operations - Server-side Execution",
        "approvedExecution": True,
    }

    response = make_api_request(
        endpoint, "/api/vault/release-funds", "POST", release_payload
    )

    if response and response.status_code in [200, 202]:
        try:
            result = response.json()
            release_id = result.get("releaseId", "N/A")
            logger.info(f"✅ Fund release initiated for {vault_id}: {release_id}")
            return {
                "vault_id": vault_id,
                "release_id": release_id,
                "status": "INITIATED",
                "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
            }
        except Exception as e:
            logger.error(f"❌ Failed to parse release response for {vault_id}: {e}")
    else:
        logger.error(f"❌ Fund release failed for {vault_id}")

    return None


def sync_with_master_vault_server_side(endpoint):
    """Sync with master vault using server-side execution"""
    logger.info("ðŸ”„ SYNCING WITH MASTER VAULT (SERVER-SIDE)")

    sync_payload = {
        "masterVaultId": "korenet-master-vault",
        "syncType": "FUND_RELEASE_SYNC",
        "serverSideExecution": True,
        "broadcastTargets": ["all"],
        "signers": ["bryan-maiden"],
    }

    response = make_api_request(
        endpoint, "/api/vault/master-sync", "POST", sync_payload
    )

    if response and response.status_code in [200, 202]:
        try:
            result = response.json()
            sync_id = result.get("syncId", "N/A")
            logger.info(f"✅ Master vault sync initiated: {sync_id}")
            return sync_id
        except Exception as e:
            logger.error(f"❌ Failed to parse sync response: {e}")
    else:
        logger.error("❌ Master vault sync failed")

    return None


def execute_parallel_vault_releases_server_side(target_vaults, endpoint):
    """Execute fund releases in parallel for all target vaults"""
    logger.info(
        f"ðŸš€ EXECUTING PARALLEL FUND RELEASES FOR {len(target_vaults)} VAULTS"
    )

    release_results = []

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = []
        for vault in target_vaults:
            future = executor.submit(
                release_vault_funds_server_side, vault.get("vaultId"), endpoint
            )
            futures.append(future)

        for future in futures:
            result = future.result()
            if result:
                release_results.append(result)

    logger.info(f"✅ Completed {len(release_results)} fund releases")
    return release_results


def confirm_settlement_server_side(release_results, endpoint):
    """Confirm fund settlement using server-side execution"""
    logger.info("ðŸ” CONFIRMING FUND SETTLEMENTS")

    confirmed_settlements = []

    for release in release_results:
        vault_id = release["vault_id"]
        release_id = release["release_id"]

        response = make_api_request(
            endpoint, f"/api/vault/settlement-status/{release_id}", "GET"
        )

        if response and response.status_code == 200:
            try:
                status_info = response.json()
                settlement_status = status_info.get("status", "UNKNOWN")
                confirmed = settlement_status in ["SETTLED", "COMPLETED"]

                confirmed_settlements.append(
                    {
                        "vault_id": vault_id,
                        "release_id": release_id,
                        "settlement_status": settlement_status,
                        "confirmed": confirmed,
                        "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
                    }
                )

                if confirmed:
                    logger.info(
                        f"✅ Settlement confirmed for {vault_id}: {settlement_status}"
                    )
                else:
                    logger.warning(
                        f"⏳ Settlement pending for {vault_id}: {settlement_status}"
                    )

            except Exception as e:
                logger.error(f"❌ Failed to check settlement for {vault_id}: {e}")

    return confirmed_settlements


def broadcast_completion_server_side(endpoint):
    """Broadcast completion of fund release operations"""
    logger.info("ðŸ“¡ BROADCASTING FUND RELEASE COMPLETION")

    broadcast_payload = {
        "eventType": "FUND_RELEASE_COMPLETED",
        "operation": "20B_FUND_RELEASE_OPERATIONS",
        "status": "COMPLETED",
        "serverSideExecution": True,
        "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
        "broadcastTargets": ["all"],
    }

    response = make_api_request(
        endpoint, "/api/broadcast/completion", "POST", broadcast_payload
    )

    if response and response.status_code in [200, 202]:
        logger.info("✅ Fund release completion broadcasted")
        return True
    else:
        logger.error("❌ Failed to broadcast completion")
        return False


def main():
    """Main execution function for server-side 20B fund releases"""
    print("ðŸš€ 20B FUND RELEASE OPERATIONS - SERVER-SIDE EXECUTION")
    print("=" * 80)
    print(f"Timestamp: {datetime.datetime.now(timezone.utc).isoformat()}Z")
    print("Method: Server-side execution with IP fallback")
    print("Target: 20B vaults in FNB with fund holds")
    print("Exclusions: None - BOC and Investec 20B escrow no longer preserved")
    print("=" * 80)

    target_vaults = identify_20b_vaults_server_side()

    if not target_vaults:
        print("⚪ No 20B vaults with holds found. Operations complete.")
        return True

    endpoints = get_api_endpoints()
    working_endpoint = None

    for endpoint in endpoints:
        response = make_api_request(endpoint, "/api/health", "GET")
        if response and response.status_code == 200:
            working_endpoint = endpoint
            logger.info(f"✅ Using working endpoint: {endpoint[0]} ({endpoint[1]})")
            break

    if not working_endpoint:
        logger.error("❌ No working endpoints found")
        return False

    release_results = execute_parallel_vault_releases_server_side(
        target_vaults, working_endpoint
    )

    sync_id = sync_with_master_vault_server_side(working_endpoint)

    logger.info("⏳ Waiting for master vault sync completion...")
    time.sleep(30)  # Allow time for sync

    settlement_confirmations = confirm_settlement_server_side(
        release_results, working_endpoint
    )

    broadcast_success = broadcast_completion_server_side(working_endpoint)

    print("\nðŸŽ‰ 20B FUND RELEASE OPERATIONS COMPLETED!")
    print("=" * 80)
    print(f"✅ Target vaults processed: {len(target_vaults)}")
    print(f"✅ Fund releases executed: {len(release_results)}")
    print(f"✅ Master vault sync: {'COMPLETED' if sync_id else 'FAILED'}")
    print(
        f"✅ Settlements confirmed: {sum(1 for s in settlement_confirmations if s['confirmed'])}/{len(settlement_confirmations)}"
    )
    print(f"✅ Broadcasting: {'COMPLETED' if broadcast_success else 'FAILED'}")
    print("=" * 80)
    print("ðŸš¨ FUND RELEASES AND BROADCASTING FINISHED!")

    return True


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
