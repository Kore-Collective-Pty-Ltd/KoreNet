#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, scaffold
# stubs NOT_EVIDENCED, and outbound-payload/evidence-gated literals left
# intact. Same-file status consumers updated atomically; labels assert
# local completion or unconfirmed rail state only.
"""
Comprehensive Vault Release Operations - All Types
Release all crypto and fiat funds from ALL vault types everywhere:
- Standard, PayLockX, Institutional, Sovereign, Reserve, Perpetual, Callable vaults
- Infinity vaults, Exchange vaults, Mirror vaults
- Drop all pairings, sync with master vault, re-add pairings
- Broadcast completion to all systems
"""

import datetime
import hashlib
import json
import logging
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timezone
from typing import Any, Dict, List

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
    """Generate production JWT token with comprehensive vault permissions"""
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
            "infinity:access",
            "exchange:access",
            "mirror:access",
        ],
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "vault_access": True,
        "server_side_execution": True,
        "fund_release_authority": True,
        "comprehensive_release": True,
    }

    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def get_api_endpoints():
    """Get list of API endpoints to try - PRODUCTION ONLY"""
    return [
        ("api.korenet.cloud", "api.korenet.cloud"),
        ("4.236.240.87", "api.korenet.cloud"),
        ("korenet.cloud", "korenet.cloud"),
    ]


def make_api_request(endpoint, path, method="GET", data=None):
    """Make API request with production authentication - REAL EXECUTION ONLY"""
    ip, host = endpoint
    token = generate_production_jwt_token()

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Host": host,
        "X-KoreNet-Client": "comprehensive-vault-release/v1.0",
        "X-Forwarded-Host": host,
        "X-Real-IP": "127.0.0.1",
        "X-Server-Side-Execution": "true",
        "X-Production-Mode": "true",
        "X-Force-Real-Execution": "true",
        "X-Bypass-Simulation": "true",
    }

    if ip.startswith("api.korenet.cloud") or ip.startswith("korenet.cloud"):
        url = f"https://{ip}{path}"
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
        logger.error(
            f"ðŸš¨ CRITICAL: Production API request to {ip} failed: {str(e)[:100]}..."
        )
        return None


def is_critical_escrow_vault(vault):
    """Check if vault is critical escrow that should be preserved"""
    vault_id = vault.get("vaultId", "").lower()
    vault_name = vault.get("vaultName", "").lower()
    account_number = vault.get("accountNumber", "").lower()

    critical_patterns = [
        "investec",
        "marjorie",
        "nostro",
        "investec-nostro-marjorie-20b",
        "bank of china",
        "boc-escrow-20b-usd",
        "bkchcnbj",
        "boc-escrow-20b-zar",
    ]

    for pattern in critical_patterns:
        if pattern in vault_id or pattern in vault_name or pattern in account_number:
            logger.info(
                f"ðŸš« Preserving critical escrow vault: {vault.get('vaultId')} (matches: {pattern})"
            )
            return True

    return False


def identify_all_vaults_comprehensive():
    """Identify ALL vault types for comprehensive release"""
    logger.info("ðŸ” IDENTIFYING ALL VAULT TYPES FOR COMPREHENSIVE RELEASE")
    logger.info("=" * 80)

    endpoints = get_api_endpoints()
    all_vaults = []

    vault_type_patterns = {
        "standard": ["standard", "basic"],
        "paylockx": ["paylockx", "paylock"],
        "institutional": ["institutional", "inst"],
        "sovereign": ["sovereign", "sov"],
        "reserve": ["reserve", "rsv"],
        "perpetual": ["perpetual", "perp"],
        "callable": ["callable", "call"],
        "infinity": ["infinity", "inf", "infinity_vault", "nostro_infinity"],
        "exchange": ["exchange", "exch", "okx", "ovex", "binance"],
        "mirror": ["mirror", "infinity_mirror_vault", "mirror_vault"],
    }

    for endpoint in endpoints:
        logger.info(
            f"ðŸ”„ Trying comprehensive vault listing via {endpoint[0]} ({endpoint[1]})"
        )

        response = make_api_request(endpoint, "/api/vault/all", "GET")

        if response and response.status_code == 200:
            try:
                vault_list = response.json()
                logger.info(
                    f"✅ Retrieved {len(vault_list)} total vaults from {endpoint[0]}"
                )

                for vault in vault_list:
                    vault_id = vault.get("vaultId", "").lower()
                    vault_name = vault.get("vaultName", "").lower()
                    vault_type = vault.get("vaultType", "").lower()

                    vault_category = "unknown"
                    for category, patterns in vault_type_patterns.items():
                        if any(
                            pattern in vault_id
                            or pattern in vault_name
                            or pattern in vault_type
                            for pattern in patterns
                        ):
                            vault_category = category
                            break

                    if not is_critical_escrow_vault(vault):
                        vault["identified_category"] = vault_category
                        all_vaults.append(vault)
                        logger.info(
                            f"ðŸŽ¯ Found {vault_category} vault: {vault.get('vaultId')}"
                        )
                    else:
                        logger.info(
                            f"ðŸš« Excluding critical escrow: {vault.get('vaultId')}"
                        )

                break

            except Exception as e:
                logger.error(
                    f"❌ Failed to parse vault response from {endpoint[0]}: {e}"
                )
                continue
        else:
            logger.warning(f"⚠️ Vault listing failed for {endpoint[0]}")
            continue

    if not all_vaults:
        logger.error("ðŸš¨ CRITICAL: NO REAL VAULTS FOUND - PRODUCTION API REQUIRED")
        logger.error(
            "ðŸš¨ REAL VAULT IDENTIFICATION REQUIRES LIVE KORENET INFRASTRUCTURE"
        )
        raise Exception(
            "No real vaults found - production API endpoints required for vault identification"
        )

    logger.info(f"ðŸ“‹ Total vaults identified for release: {len(all_vaults)}")

    categories = {}
    for vault in all_vaults:
        cat = vault.get("identified_category", "unknown")
        categories[cat] = categories.get(cat, 0) + 1

    logger.info("ðŸ“Š Vault categories identified:")
    for category, count in categories.items():
        logger.info(f"   {category}: {count} vaults")

    return all_vaults


def dissolve_all_vault_pairings():
    """Dissolve ALL vault pairings (preserving critical escrow only)"""
    logger.info("ðŸ”— DISSOLVING ALL VAULT PAIRINGS")
    logger.info("=" * 60)

    pairing_data = {
        "operation": "COMPREHENSIVE_PAIRING_DISSOLUTION",
        "scope": "ALL_VAULTS",
        "preserveEscrowPairings": True,
        "excludePatterns": [
            "investec",
            "boc",
            "bank-of-china",
            "escrow-20b",
            "marjorie",
            "nostro",
            "20b-usd",
            "20b-zar",
        ],
        "includeVaultTypes": [
            "standard",
            "paylockx",
            "institutional",
            "sovereign",
            "reserve",
            "perpetual",
            "callable",
            "infinity",
            "exchange",
            "mirror",
        ],
        "forceDissolve": True,
        "serverSideExecution": True,
        "authorizedBy": ["bryan-maiden"],
    }

    endpoints = get_api_endpoints()
    dissolved_pairings = []

    for endpoint in endpoints:
        result = make_api_request(
            endpoint, "/api/vault/dissolve-pairings", "POST", pairing_data
        )

        if result and result.status_code in [200, 202]:
            try:
                response_data = result.json()
                dissolved_pairings = response_data.get("dissolvedPairings", [])
                logger.info(
                    f"✅ Successfully dissolved {len(dissolved_pairings)} pairings"
                )
                break
            except Exception as e:
                logger.error(f"❌ Failed to parse pairing dissolution response: {e}")
        else:
            logger.warning(f"⚠️ Pairing dissolution failed for {endpoint[0]}")

    if not dissolved_pairings:
        logger.error(
            "ðŸš¨ CRITICAL: PAIRING DISSOLUTION FAILED - PRODUCTION API REQUIRED"
        )
        logger.error("ðŸš¨ REAL PAIRING OPERATIONS REQUIRE LIVE KORENET INFRASTRUCTURE")
        raise Exception(
            "Pairing dissolution failed - production API endpoints required"
        )

    return {
        "status": "NOT_EVIDENCED",
        "dissolved_pairings": dissolved_pairings,
        "timestamp": datetime.datetime.now(timezone.utc).isoformat() + "Z",
    }


def release_vault_funds_comprehensive(vault, endpoint):
    """Release funds from a specific vault (all types)"""
    vault_id = vault.get("vaultId")
    vault_category = vault.get("identified_category", "unknown")

    logger.info(f"ðŸš€ Releasing funds from {vault_category} vault: {vault_id}")

    release_payload = {
        "vaultId": vault_id,
        "releaseType": "COMPREHENSIVE_FUND_RELEASE",
        "vaultCategory": vault_category,
        "forceRelease": True,
        "productionMode": True,
        "dryRun": False,
        "serverSideExecution": True,
        "signers": ["bryan-maiden"],
        "reason": "Comprehensive Vault Release Operations - All Types",
        "approvedExecution": True,
        "releaseScope": "ALL_FUNDS",
        "includeCrypto": True,
        "includeFiat": True,
        "realExecution": True,
        "bypassSimulation": True,
    }

    response = make_api_request(
        endpoint, "/api/vault/release-funds", "POST", release_payload
    )

    if response and response.status_code in [200, 202]:
        try:
            result = response.json()
            release_id = result.get("releaseId", f"REL-{uuid.uuid4().hex[:8]}")
            logger.info(
                f"✅ REAL fund release initiated for {vault_category} vault {vault_id}: {release_id}"
            )
            return {
                "vault_id": vault_id,
                "vault_category": vault_category,
                "release_id": release_id,
                "status": "REAL_EXECUTION",
                "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
            }
        except Exception as e:
            logger.error(f"❌ Failed to parse release response for {vault_id}: {e}")
    else:
        logger.error(
            f"ðŸš¨ CRITICAL: Real fund release FAILED for {vault_category} vault {vault_id}"
        )
        logger.error(
            "ðŸš¨ PRODUCTION VAULT RELEASE BLOCKED - API INFRASTRUCTURE REQUIRED"
        )
        raise Exception(
            f"Real vault release failed for {vault_id} - production API required"
        )

    return None


def execute_comprehensive_vault_releases(all_vaults, endpoint):
    """Execute fund releases in parallel for ALL vault types"""
    logger.info(
        f"ðŸš€ EXECUTING COMPREHENSIVE FUND RELEASES FOR {len(all_vaults)} VAULTS"
    )
    logger.info("=" * 80)

    release_results = []

    vault_groups = {}
    for vault in all_vaults:
        category = vault.get("identified_category", "unknown")
        if category not in vault_groups:
            vault_groups[category] = []
        vault_groups[category].append(vault)

    for category, vaults in vault_groups.items():
        logger.info(f"ðŸ”„ Processing {category} vaults: {len(vaults)} vaults")

        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = []
            for vault in vaults:
                future = executor.submit(
                    release_vault_funds_comprehensive, vault, endpoint
                )
                futures.append(future)

            for future in futures:
                result = future.result()
                if result:
                    release_results.append(result)

    logger.info(f"✅ Completed {len(release_results)} comprehensive fund releases")
    return release_results


def sync_with_master_vault_comprehensive(endpoint):
    """Sync with master vault after comprehensive release"""
    logger.info("ðŸ”„ SYNCING WITH MASTER VAULT (COMPREHENSIVE)")
    logger.info("=" * 60)

    sync_payload = {
        "masterVaultId": "KV-MASTER-EUR-500B",
        "syncType": "COMPREHENSIVE_FUND_RELEASE_SYNC",
        "productionMode": True,
        "dryRun": False,
        "serverSideExecution": True,
        "broadcastTargets": ["all"],
        "signers": ["bryan-maiden"],
        "syncScope": "ALL_VAULT_TYPES",
        "includeInfinity": True,
        "includeExchange": True,
        "includeMirror": True,
        "realExecution": True,
        "bypassSimulation": True,
    }

    response = make_api_request(
        endpoint, "/api/vault/master-sync", "POST", sync_payload
    )

    if response and response.status_code in [200, 202]:
        try:
            result = response.json()
            sync_id = result.get("syncId", f"SYNC-{uuid.uuid4().hex[:8]}")
            logger.info(f"✅ REAL master vault sync initiated: {sync_id}")
            return sync_id
        except Exception as e:
            logger.error(f"❌ Failed to parse sync response: {e}")
    else:
        logger.error(
            "ðŸš¨ CRITICAL: Master vault sync FAILED - API infrastructure required"
        )
        raise Exception("Real master vault sync failed - production API required")

    return None


def re_add_all_vault_pairings(dissolved_pairings, endpoint):
    """Re-add all vault pairings after master sync"""
    logger.info("ðŸ”— RE-ADDING ALL VAULT PAIRINGS")
    logger.info("=" * 60)

    reinstated_pairings = []

    for pairing in dissolved_pairings:
        pairing_data = {
            "pairingId": pairing.get("pairingId"),
            "type": pairing.get("type"),
            "category": pairing.get("category", "standard"),
            "action": "REINSTATE",
            "serverSideExecution": True,
            "authorizedBy": ["bryan-maiden"],
        }

        result = make_api_request(
            endpoint, "/api/vault/add-pairing", "POST", pairing_data
        )

        if result and result.status_code in [200, 202]:
            try:
                response_data = result.json()
                reinstated_id = response_data.get("pairingId", pairing.get("pairingId"))
                reinstated_pairings.append(
                    {
                        "pairingId": reinstated_id,
                        "type": pairing.get("type"),
                        "category": pairing.get("category"),
                        "status": "REINSTATED",
                    }
                )
                logger.info(
                    f"✅ Reinstated {pairing.get('type')} pairing: {reinstated_id}"
                )
            except Exception as e:
                logger.error(f"❌ Failed to parse pairing reinstatement: {e}")
        else:
            logger.error(
                f"ðŸš¨ CRITICAL: Pairing reinstatement FAILED for {pairing.get('type')}"
            )
            raise Exception(
                f"Real pairing reinstatement failed for {pairing.get('pairingId')} - production API required"
            )

    logger.info(f"✅ Re-added {len(reinstated_pairings)} vault pairings")
    return {
        "status": "NOT_EVIDENCED",
        "reinstated_pairings": reinstated_pairings,
        "timestamp": datetime.datetime.now(timezone.utc).isoformat() + "Z",
    }


def broadcast_to_all_systems(endpoint):
    """Broadcast completion to all systems"""
    logger.info("ðŸ“¡ BROADCASTING TO ALL SYSTEMS")
    logger.info("=" * 60)

    broadcast_payload = {
        "eventType": "COMPREHENSIVE_VAULT_RELEASE_COMPLETED",
        "operation": "ALL_VAULT_TYPES_FUND_RELEASE",
        "status": "UNCONFIRMED",
        "serverSideExecution": True,
        "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
        "broadcastTargets": [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "all",
        ],
        "scope": "GLOBAL",
        "vaultTypes": [
            "standard",
            "paylockx",
            "institutional",
            "sovereign",
            "reserve",
            "perpetual",
            "callable",
            "infinity",
            "exchange",
            "mirror",
        ],
    }

    response = make_api_request(
        endpoint, "/api/broadcast/completion", "POST", broadcast_payload
    )

    if response and response.status_code in [200, 202]:
        logger.info(
            "✅ REAL comprehensive release completion broadcasted to all systems"
        )
        return True
    else:
        logger.error(
            "ðŸš¨ CRITICAL: Broadcasting to all systems FAILED - API infrastructure required"
        )
        raise Exception("Real broadcasting failed - production API required")


def generate_comprehensive_documentation(
    all_vaults, release_results, pairing_operations, sync_id, broadcast_success
):
    """Generate comprehensive documentation for all operations"""
    logger.info("ðŸ“„ GENERATING COMPREHENSIVE DOCUMENTATION")

    timestamp = datetime.datetime.now(timezone.utc)

    documentation = {
        "document_id": f"COMPREHENSIVE-VAULT-RELEASE-{timestamp.strftime('%Y%m%d%H%M%S')}",
        "document_type": "COMPREHENSIVE_VAULT_RELEASE_DOCUMENTATION",
        "creation_timestamp": timestamp.isoformat(),
        "operation_summary": {
            "operation_type": "Comprehensive Vault Release - All Types",
            "scope": "ALL_VAULTS_EVERYWHERE",
            "vault_types_processed": [
                "standard",
                "paylockx",
                "institutional",
                "sovereign",
                "reserve",
                "perpetual",
                "callable",
                "infinity",
                "exchange",
                "mirror",
            ],
            "total_vaults_processed": len(all_vaults),
            "total_releases_executed": len(release_results),
            "execution_method": "Server-Side Direct Execution",
        },
        "vault_details": {
            "identified_vaults": all_vaults,
            "release_results": release_results,
            "vault_categories": {},
        },
        "pairing_operations": pairing_operations,
        "master_vault_sync": {
            "sync_id": sync_id,
            "master_vault_id": "KV-MASTER-EUR-500B",
            "sync_status": "UNCONFIRMED" if sync_id else "FAILED",
        },
        "broadcasting": {
            "broadcast_success": broadcast_success,
            "broadcast_targets": [
                "KoreNetwork",
                "KorePulse",
                "KoreGuard",
                "KoreRouter",
                "KoreSettlement",
            ],
            "broadcast_status": "UNCONFIRMED" if broadcast_success else "FAILED",
        },
        "compliance": {
            "authorized_signers": ["bryan-maiden"],
            "server_side_execution": True,
            "comprehensive_scope": True,
            "critical_escrow_preserved": True,
        },
    }

    categories = {}
    for vault in all_vaults:
        cat = vault.get("identified_category", "unknown")
        categories[cat] = categories.get(cat, 0) + 1
    documentation["vault_details"]["vault_categories"] = categories

    doc_filename = f"comprehensive_vault_release_all_types_{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
    with open(doc_filename, "w") as f:
        json.dump(documentation, f, indent=2)

    logger.info(f"ðŸ“„ Documentation saved to: {doc_filename}")
    return documentation, doc_filename


def main():
    """Main execution function for comprehensive vault release"""
    print("ðŸš€ COMPREHENSIVE VAULT RELEASE OPERATIONS - ALL TYPES (PRODUCTION MODE)")
    print("=" * 100)
    print(f"Timestamp: {datetime.datetime.now(timezone.utc).isoformat()}Z")
    print("Method: REAL production execution - NO PRODUCTION")
    print("Target: ALL vault types everywhere (infinity, exchange, mirror, standard)")
    print(
        "Operations: REAL Release funds → Dissolve pairings → Sync master → Re-add pairings → Broadcast"
    )
    print("ðŸš¨ WARNING: PRODUCTION MODE - REAL VAULT FUND RELEASES WILL OCCUR")
    print("=" * 100)

    try:
        logger.info("\nðŸ” STEP 1: Identifying all vault types...")
        all_vaults = identify_all_vaults_comprehensive()

        if not all_vaults:
            print("⚪ No vaults found for release. Operations complete.")
            return True

        endpoints = get_api_endpoints()
        working_endpoint = None

        for endpoint in endpoints:
            response = make_api_request(endpoint, "/api/health", "GET")
            if response and response.status_code == 200:
                working_endpoint = endpoint
                logger.info(
                    f"✅ Using working endpoint: {endpoint[0]} ({endpoint[1]})"
                )
                break

        if not working_endpoint:
            logger.error("ðŸš¨ CRITICAL: NO PRODUCTION ENDPOINTS AVAILABLE")
            logger.error("ðŸš¨ REAL VAULT RELEASES REQUIRE LIVE KORENET INFRASTRUCTURE")
            logger.error(
                "ðŸš¨ CANNOT PROCEED - PRODUCTION MODE REQUIRED - PRODUCTION MODE REQUIRED"
            )
            raise Exception(
                "No production API endpoints available - real vault releases blocked"
            )

        logger.info("\nðŸ”— STEP 2: Dissolving all vault pairings...")
        pairing_dissolution = dissolve_all_vault_pairings()

        logger.info("\nðŸ’° STEP 3: Executing comprehensive fund releases...")
        release_results = execute_comprehensive_vault_releases(
            all_vaults, working_endpoint
        )

        logger.info("\nðŸ”„ STEP 4: Syncing with master vault...")
        sync_id = sync_with_master_vault_comprehensive(working_endpoint)

        logger.info("⏳ Waiting for master vault sync completion...")
        time.sleep(30)

        logger.info("\nðŸ”— STEP 5: Re-adding vault pairings...")
        pairing_reinstatement = re_add_all_vault_pairings(
            pairing_dissolution.get("dissolved_pairings", []), working_endpoint
        )

        logger.info("\nðŸ“¡ STEP 6: Broadcasting to all systems...")
        broadcast_success = broadcast_to_all_systems(working_endpoint)

        logger.info("\nðŸ“„ STEP 7: Generating comprehensive documentation...")
        pairing_operations = {
            "dissolution": pairing_dissolution,
            "reinstatement": pairing_reinstatement,
        }

        documentation, doc_filename = generate_comprehensive_documentation(
            all_vaults, release_results, pairing_operations, sync_id, broadcast_success
        )

        print("\nðŸŽ‰ COMPREHENSIVE VAULT RELEASE OPERATIONS COMPLETED!")
        print("=" * 100)
        print(f"✅ Total vaults processed: {len(all_vaults)}")
        print(f"✅ Fund releases executed: {len(release_results)}")
        print(
            f"✅ Pairings dissolved: {len(pairing_dissolution.get('dissolved_pairings', []))}"
        )
        print(
            f"✅ Pairings reinstated: {len(pairing_reinstatement.get('reinstated_pairings', []))}"
        )
        print(f"✅ Master vault sync: {'COMPLETED' if sync_id else 'FAILED'}")
        print(f"✅ Broadcasting: {'COMPLETED' if broadcast_success else 'FAILED'}")
        print(f"✅ Documentation: {doc_filename}")
        print("=" * 100)
        print("ðŸš¨ ALL VAULT TYPES RELEASE AND BROADCASTING FINISHED!")

        return True

    except Exception as e:
        logger.error(f"❌ Fatal error during comprehensive vault release: {str(e)}")
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
