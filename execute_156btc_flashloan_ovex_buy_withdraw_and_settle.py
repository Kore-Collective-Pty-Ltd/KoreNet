import json
import os
import sys
import time
import uuid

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






API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
KORENET_ROOT_URL = os.getenv("KORENET_ROOT_URL", "https://api.korenet.cloud")
FLASHLOAN_API_BASE = os.getenv(
    "KORENET_FLASHLOAN_API_URL", "https://flashloan.korenet.cloud"
)
ENVIRONMENT = os.getenv("ENVIRONMENT", "production")
BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")
BITCOIN_NETWORK = os.getenv("BITCOIN_NETWORK", "mainnet")

TARGET_WITHDRAW_ADDRESS = os.getenv(
    "TARGET_WITHDRAW_ADDRESS", "bc1q2s8yyhd0mqquu3kaszmpwzdxv7jz5k900zs5y3"
)
DISSOLVE_WALLET_ADDRESS = os.getenv(
    "DISSOLVE_WALLET_ADDRESS", "12PpzLTHNWCLsHPgHMNd9ebj7bwbTxs33u"
)

FLASH_LOAN_AMOUNT_BTC = float(os.getenv("FLASH_LOAN_AMOUNT_BTC", "156"))
OVEX_PURCHASE_AMOUNT_BTC = float(os.getenv("OVEX_PURCHASE_AMOUNT_BTC", "155"))

REPORT_PATH = os.getenv(
    "OPERATION_REPORT_PATH", "./operation_report_156btc_flashloan_ovex.json"
)

FLASHLOAN_INITIATE_PATH = os.getenv("FLASHLOAN_INITIATE_PATH")
FLASHLOAN_SETTLE_PATH = os.getenv("FLASHLOAN_SETTLE_PATH")
FLASHLOAN_HOST_HEADER = os.getenv("FLASHLOAN_HOST_HEADER")
SKIP_TLS_VERIFY = (os.getenv("SKIP_TLS_VERIFY", "false") or "").lower() in (
    "1",
    "true",
    "yes",
)
VERIFY_SSL = not SKIP_TLS_VERIFY


def auth_headers(url=None):
    token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if not token:
        token = os.getenv("JWT_BEARER", "")
    headers = {
        "Authorization": f"Bearer {token}",
        "X-KoreNet-Client": "flashloan-ovex/1.0",
        "Content-Type": "application/json",
    }
    if (
        url
        and FLASHLOAN_HOST_HEADER
        and (
            url.startswith(FLASHLOAN_API_BASE)
            or url.startswith("https://" + FLASHLOAN_HOST_HEADER)
            or url.startswith("http://" + FLASHLOAN_HOST_HEADER)
        )
    ):
        headers["Host"] = FLASHLOAN_HOST_HEADER
    return headers


def post(url, payload, timeout=60):
    try:
        r = _w12_post(
            url,
            headers=auth_headers(url),
            json=payload,
            timeout=timeout,
            verify=VERIFY_SSL,
        )
        return r
    except RequestException as e:
        err = str(e)

        class Resp:
            status_code = 0

            def json(self_inner):
                return {"error": f"request_exception: {err}"}

            @property
            def text(self_inner):
                return f"request_exception: {err}"

        return Resp()


def get(url, timeout=30):
    try:
        r = requests.get(
            url, headers=auth_headers(url), timeout=timeout, verify=VERIFY_SSL
        )
        return r
    except RequestException as e:
        err = str(e)

        class Resp:
            status_code = 0

            def json(self_inner):
                return {"error": f"request_exception: {err}"}

            @property
            def text(self_inner):
                return f"request_exception: {err}"

        return Resp()


def first_2xx_response(urls, payload=None, timeout=60, method="POST"):
    for u in urls:
        try:
            if method == "POST":
                r = post(u, payload, timeout=timeout)
            else:
                r = get(u, timeout=timeout)
        except Exception:
            continue
        if getattr(r, "status_code", 0) and 200 <= r.status_code < 300:
            return r, u
    if method == "POST":
        last = post(urls[-1], payload or {}, timeout=timeout)
    else:
        last = get(urls[-1], timeout=timeout)
    return last, urls[-1]


def initiate_flash_loan(amount_btc, operation_id):
    payload = {
        "amountBTC": amount_btc,
        "currency": "BTC",
        "operationId": operation_id,
        "feesSource": "LOAN_PROCEEDS",
        "repaymentSource": "VAULT_DISSOLUTION",
        "blockchainMode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "priority": "high",
    }
    attempt_paths = []
    if FLASHLOAN_INITIATE_PATH:
        attempt_paths.append(FLASHLOAN_INITIATE_PATH)
    attempt_paths.extend(
        [
            "/api/flashloan/initiate",
            "/flashloan/initiate",
            "/initiate",
        ]
    )
    urls = [f"{FLASHLOAN_API_BASE.rstrip('/')}{p}" for p in attempt_paths] + [
        f"{API_BASE_URL}/flashloan/initiate",
        f"{API_BASE_URL}/v1/flashloan/initiate",
    ]
    r, used = first_2xx_response(urls, payload, timeout=90, method="POST")
    return r, used


def settle_flash_loan(loan_id, operation_id):
    payload = {
        "loanId": loan_id,
        "operationId": operation_id,
        "blockchainMode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "priority": "high",
    }
    attempt_paths = []
    if FLASHLOAN_SETTLE_PATH:
        attempt_paths.append(FLASHLOAN_SETTLE_PATH)
    attempt_paths.extend(
        [
            "/api/flashloan/settle",
            "/flashloan/settle",
            "/settle",
        ]
    )
    urls = [f"{FLASHLOAN_API_BASE.rstrip('/')}{p}" for p in attempt_paths] + [
        f"{API_BASE_URL}/flashloan/settle",
        f"{API_BASE_URL}/v1/flashloan/settle",
    ]
    r, used = first_2xx_response(urls, payload, timeout=90, method="POST")
    return r, used


def execute_ovex_purchase(amount_btc, operation_id):
    payload = {
        "provider": "OVEX",
        "side": "BUY",
        "asset": "BTC",
        "amountBTC": amount_btc,
        "operationId": operation_id,
        "blockchainMode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "priority": "high",
        "fundingSource": "FLASH_LOAN",
    }
    urls = [
        f"{API_BASE_URL}/ovex/execute-purchase",
        f"{API_BASE_URL}/v1/ovex/execute-purchase",
        f"{API_BASE_URL}/ovex/purchase",
    ]
    r, used = first_2xx_response(urls, payload, timeout=120, method="POST")
    return r, used


def withdraw_ovex_to_external(amount_btc, to_address, operation_id):
    payload_primary = {
        "provider": "OVEX",
        "asset": "BTC",
        "amountBTC": amount_btc,
        "toAddress": to_address,
        "priority": "high",
        "operationId": operation_id,
        "blockchainMode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "fundingSource": "FLASH_LOAN",
        "Signers": ["bryan-maiden", "general-benjii"],
    }
    urls_primary = [
        f"{API_BASE_URL}/ovex/withdraw-bitcoin",
        f"{API_BASE_URL}/v1/ovex/withdraw-bitcoin",
    ]
    r, used = first_2xx_response(
        urls_primary, payload_primary, timeout=120, method="POST"
    )
    if getattr(r, "status_code", 0) and 200 <= r.status_code < 300:
        return r, used
    payload_fallback = {
        "currency": "BTC",
        "fromAccount": "OVEX",
        "toAddress": to_address,
        "amountBTC": amount_btc,
        "priority": "high",
        "operationId": operation_id,
        "blockchainMode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "fundingSource": "FLASH_LOAN",
        "Signers": ["bryan-maiden", "general-benjii"],
    }
    urls_fallback = [
        f"{API_BASE_URL}/Transfer/bitcoin-transfer",
        f"{API_BASE_URL}/v1/Transfer/bitcoin-transfer",
    ]
    r2, used2 = first_2xx_response(
        urls_fallback, payload_fallback, timeout=120, method="POST"
    )
    return r2, used2


def dissolve_wallet(address, target_amount_btc, operation_id):
    payload = {
        "walletAddress": address,
        "targetLiquidityBTC": target_amount_btc,
        "retainBalanceBTC": 0,
        "operationId": operation_id,
        "blockchainMode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "priority": "high",
        "module": "LICK",
    }
    urls = [
        f"{API_BASE_URL}/vault/dissolve",
        f"{API_BASE_URL}/v1/vault/dissolve",
    ]
    r, used = first_2xx_response(urls, payload, timeout=180, method="POST")
    return r, used


def save_report(report):
    with open(REPORT_PATH, "w") as f:
        json.dump(report, f, indent=2, default=str)


def ensure_prod_ready():
    s = get(f"{KORENET_ROOT_URL}/btc/node/status", timeout=20)
    return s


def main():
    operation_id = os.getenv("OPERATION_ID", str(uuid.uuid4()))
    report = {
        "operation_id": operation_id,
        "env": ENVIRONMENT,
        "blockchain_mode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "steps": [],
        "success": False,
    }

    try:
        health = ensure_prod_ready()
        report["node_status_code"] = health.status_code
        report["node_status"] = health.text
        if health.status_code != 200:
            save_report(report)
            print("Node status check failed")
            sys.exit(1)

        r1, url1 = initiate_flash_loan(FLASH_LOAN_AMOUNT_BTC, operation_id)
        step1 = {
            "action": "flashloan_initiate",
            "status_code": r1.status_code,
            "url": url1,
        }
        try:
            step1["response"] = r1.json()
        except Exception:
            step1["response"] = r1.text
        report["steps"].append(step1)
        if r1.status_code != 200:
            save_report(report)
            print("Flash loan initiation failed")
            sys.exit(1)
        loan_id = (
            step1.get("response", "").get("loanId")
            if isinstance(step1.get("response", ""), dict)
            else None
        )

        r2, url2 = execute_ovex_purchase(OVEX_PURCHASE_AMOUNT_BTC, operation_id)
        step2 = {"action": "ovex_purchase", "status_code": r2.status_code, "url": url2}
        try:
            step2["response"] = r2.json()
        except Exception:
            step2["response"] = r2.text
        report["steps"].append(step2)
        if r2.status_code != 200:
            save_report(report)
            print("OVEX purchase failed")
            sys.exit(1)

        r3, url3 = withdraw_ovex_to_external(
            OVEX_PURCHASE_AMOUNT_BTC, TARGET_WITHDRAW_ADDRESS, operation_id
        )
        step3 = {"action": "ovex_withdraw", "status_code": r3.status_code, "url": url3}
        try:
            step3["response"] = r3.json()
        except Exception:
            step3["response"] = r3.text
        report["steps"].append(step3)
        if r3.status_code != 200:
            save_report(report)
            print("OVEX withdrawal failed")
            sys.exit(1)
        withdraw_txid = None
        if isinstance(step3.get("response", ""), dict):
            withdraw_txid = step3.get("response", "").get("txid") or step3.get(
                "response", ""
            ).get("transactionId")
        report["withdraw_txid"] = withdraw_txid
        if withdraw_txid:
            report["withdraw_explorer"] = f"https://mempool.space/tx/{withdraw_txid}"

        r4, url4 = dissolve_wallet(
            DISSOLVE_WALLET_ADDRESS, FLASH_LOAN_AMOUNT_BTC, operation_id
        )
        step4 = {"action": "vault_dissolve", "status_code": r4.status_code, "url": url4}
        try:
            step4["response"] = r4.json()
        except Exception:
            step4["response"] = r4.text
        report["steps"].append(step4)
        if r4.status_code != 200:
            save_report(report)
            print("Wallet dissolution failed")
            sys.exit(1)

        r5, url5 = settle_flash_loan(loan_id, operation_id)
        step5 = {
            "action": "flashloan_settle",
            "status_code": r5.status_code,
            "url": url5,
        }
        try:
            step5["response"] = r5.json()
        except Exception:
            step5["response"] = r5.text
        report["steps"].append(step5)
        if r5.status_code != 200:
            save_report(report)
            print("Flash loan settlement failed")
            sys.exit(1)

        report["success"] = True
        save_report(report)
        print(json.dumps(report, indent=2, default=str))
        sys.exit(0)

    except Exception as e:
        report["error"] = str(e)
        save_report(report)
        print(str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
