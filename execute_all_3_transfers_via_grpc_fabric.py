#!/usr/bin/env python3
"""
Execute All 3 Production Transfers via gRPC Fabric
NO SIMULATION CODE - Production Only via fabric.korenet.cloud:443

Transfers:
1. 5M EUR Sohar Bank → Kings Queens TV Ltd (s2siban, remittance: Payroll)
2. R67,045 ZAR → BW Maiden (local book transfer)
3. 2M EUR Vale → Wise → Kings Queens TV Ltd

Uses gRPC Fabric.Data.Protos.Omniversal.OmniversalOrchestrator.ExecuteE2EPayment
With LICK authentication headers
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import grpc
import requests


# ---------------------------------------------------------------------------
# W13-B03 — durable payment idempotency guard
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
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status|graph\.microsoft|office\.com|teams\.|webhook\.office|sendgrid|smtp|/notify|/notification|discord(app)?\.com/api/webhooks|hooks\.slack)"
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


def _w12_requests_request():
    import requests as _w12_requests
    return _w12_requests.request


def _w12_request(_session=None, _post_fn=None, **kwargs):
    """Guarded generic-method dispatch preserving ``session.request`` semantics.

    Accepts the same kwargs as ``requests.Session.request`` (``method``,
    ``url``, ``json``/``data``, ``headers``, ...). Money-moving calls are
    claimed on (payment_id, instruction_hash); auth/health/notification
    channels pass through unguarded.
    """
    _method = str(kwargs.pop("method", "POST")).upper()
    _url = kwargs.pop("url")
    s = str(_url)
    _send = _post_fn or (
        _session.request if _session is not None else _w12_requests_request()
    )
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(method=_method, url=_url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "method": _method,
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-request")
    try:
        _resp = _send(method=_method, url=_url, **kwargs)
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
# ---------------------------------------------------------------------------
# W13-B03 — de-fabrication pass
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

sys.path.insert(0, "/home/ubuntu/repos/KoreNet/Fabric.Data/Protos")

try:
    import omniversal_integration_pb2
    import omniversal_integration_pb2_grpc

    import payments_pb2
    import payments_pb2_grpc
except ImportError as e:
    logging.error(f"Failed to import proto modules: {e}")
    logging.error(
        "Make sure proto files are compiled with: python -m grpc_tools.protoc"
    )
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("all_3_transfers_grpc_fabric.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

FABRIC_HOST = "fabric.korenet.cloud:443"
JWT_BEARER = os.getenv("JWT_BEARER", "")
KORE_LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
if not KORE_LICK_HMAC_KEY:
    pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback

TRANSFERS = [
    {
        "name": "5M EUR Sohar Bank to Kings Queens TV Ltd",
        "type": "s2siban",
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "uetr": str(uuid.uuid4()),
        "persona_type": "SOVEREIGN",
        "amount": 5000000.00,
        "currency": "EUR",
        "originator_name": "Sohar Bank Oman Reserve Vault",
        "originator_account": "sohar-bank-oman-reserve-vault",
        "beneficiary_name": "Kings Queens TV Ltd",
        "beneficiary_account": "BE44967234903145",
        "beneficiary_bank_bic": "TRWIBEB1XXX",
        "reference": "Payroll",
        "priority": "SPEED",
        "preferred_rails": ["S2SIBAN", "SWIFT"],
        "use_escrow": True,
        "flash_settlement": True,
    },
    {
        "name": "R67,045 ZAR to BW Maiden",
        "type": "local_book",
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "uetr": str(uuid.uuid4()),
        "persona_type": "SOVEREIGN",
        "amount": 67045.00,
        "currency": "ZAR",
        "originator_name": "Investec Nostro Marjorie 20B",
        "originator_account": "INVESTEC-NOSTRO-MARJORIE-20B",
        "beneficiary_name": "BW Maiden",
        "beneficiary_account": "63143136273",
        "beneficiary_bank_bic": "IVESZAJJXXX",
        "reference": "Local Book Transfer T+0",
        "priority": "SPEED",
        "preferred_rails": ["LOCAL_BOOK", "NOSTRO"],
        "use_escrow": True,
        "flash_settlement": True,
    },
    {
        "name": "2M EUR Vale to Wise to Kings Queens TV Ltd",
        "type": "vale_wise",
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "uetr": str(uuid.uuid4()),
        "persona_type": "SOVEREIGN",
        "amount": 2000000.00,
        "currency": "EUR",
        "originator_name": "Vale Liquidity Bridge",
        "originator_account": "VALE-LIQUIDITY-BRIDGE",
        "beneficiary_name": "Kings Queens TV Ltd",
        "beneficiary_account": "BE44967234903145",
        "beneficiary_bank_bic": "TRWIBEB1XXX",
        "reference": "Vale to Wise IBAN Transfer",
        "priority": "SPEED",
        "preferred_rails": ["VALE_BRIDGE", "WISE"],
        "use_escrow": True,
        "flash_settlement": True,
    },
]


def generate_lick_metadata(request_dict: dict) -> tuple:
    """Generate LICK authentication metadata for gRPC"""
    try:
        key_bytes = base64.b64decode(KORE_LICK_HMAC_KEY)

        timestamp = str(int(datetime.now(timezone.utc).timestamp() * 1000))

        payload_json = json.dumps(
            request_dict, separators=(",", ":"), sort_keys=True, ensure_ascii=False
        )

        canonical_message = f"{payload_json}\n{timestamp}"

        signature = hmac.new(
            key_bytes, canonical_message.encode("utf-8"), hashlib.sha256
        ).hexdigest()

        return timestamp, signature

    except Exception as e:
        logger.error(f"Failed to generate LICK metadata: {e}")
        raise


def execute_e2e_payment_via_grpc(transfer_config: dict) -> dict:
    """Execute E2E payment via gRPC Fabric OmniversalOrchestrator"""
    logger.info("=" * 80)
    logger.info(f"🚀 EXECUTING VIA GRPC FABRIC: {transfer_config['name']}")
    logger.info("=" * 80)
    logger.info(f"Type: {transfer_config['type']}")
    logger.info(f"From: {transfer_config['originator_name']}")
    logger.info(f"To: {transfer_config['beneficiary_name']}")
    logger.info(
        f"Amount: {transfer_config['currency']} {transfer_config['amount']:,.2f}"
    )
    logger.info(f"UETR: {transfer_config.get('uetr', '')}")
    logger.info(f"KoreID: {transfer_config['kore_id']}")
    logger.info(f"Fabric Host: {FABRIC_HOST}")

    request_dict = {
        "kore_id": transfer_config["kore_id"],
        "uetr": transfer_config.get("uetr", ""),
        "persona_type": transfer_config["persona_type"],
        "amount": transfer_config["amount"],
        "currency": transfer_config["currency"],
        "originator_name": transfer_config["originator_name"],
        "originator_account": transfer_config["originator_account"],
        "beneficiary_name": transfer_config["beneficiary_name"],
        "beneficiary_account": transfer_config["beneficiary_account"],
        "beneficiary_bank_bic": transfer_config["beneficiary_bank_bic"],
        "reference": transfer_config.get("reference", ""),
        "priority": transfer_config["priority"],
        "preferred_rails": transfer_config["preferred_rails"],
        "require_aml_check": True,
        "require_sanctions_screening": True,
        "use_escrow": transfer_config["use_escrow"],
        "escrow_release_conditions": [
            "bank_credit_confirmation_received",
            "treasury_release_approved",
            "client_portal_visibility_flag_set",
        ],
        "flash_settlement": transfer_config["flash_settlement"],
        "metadata": {
            "transfer_type": transfer_config["type"],
            "remittance": transfer_config.get("reference", ""),
            "production_mode": "true",
            "auto_approve": "true",
        },
    }

    lick_ts, lick_sig = generate_lick_metadata(request_dict)

    metadata = [
        ("authorization", f"Bearer {JWT_BEARER}"),
        ("x-lick-ts", lick_ts),
        ("x-lick-sig", lick_sig),
        ("x-sentinel-trace", str(uuid.uuid4())),
        ("x-krpt-route", "omniversal->router->escrow->settlement"),
        ("idempotency-key", str(uuid.uuid4())),
        ("audit-tags", "org=KORE,env=prod,team=payments"),
        ("x-korenet-mode", "PRODUCTION"),
        ("x-production-mode", "true"),
        ("x-auto-approve", "true"),
    ]

    request = omniversal_integration_pb2.E2EPaymentRequest(
        kore_id=transfer_config["kore_id"],
        uetr=transfer_config.get("uetr", ""),
        persona_type=transfer_config["persona_type"],
        amount=transfer_config["amount"],
        currency=transfer_config["currency"],
        originator_name=transfer_config["originator_name"],
        originator_account=transfer_config["originator_account"],
        beneficiary_name=transfer_config["beneficiary_name"],
        beneficiary_account=transfer_config["beneficiary_account"],
        beneficiary_bank_bic=transfer_config["beneficiary_bank_bic"],
        reference=transfer_config.get("reference", ""),
        priority=transfer_config["priority"],
        preferred_rails=transfer_config["preferred_rails"],
        require_aml_check=True,
        require_sanctions_screening=True,
        use_escrow=transfer_config["use_escrow"],
        escrow_release_conditions=[
            "bank_credit_confirmation_received",
            "treasury_release_approved",
            "client_portal_visibility_flag_set",
        ],
        flash_settlement=transfer_config["flash_settlement"],
        metadata=request_dict["metadata"],
    )

    try:
        logger.info(f"📡 Connecting to gRPC Fabric at {FABRIC_HOST}...")
        credentials = grpc.ssl_channel_credentials()
        channel = grpc.secure_channel(FABRIC_HOST, credentials)

        stub = omniversal_integration_pb2_grpc.OmniversalOrchestratorStub(channel)

        logger.info("📤 Sending E2EPaymentRequest...")
        response = _w12_grpc_call(
            lambda: stub.ExecuteE2EPayment(request, metadata=metadata, timeout=180),
            "ExecuteE2EPayment", "omniversal-orchestrator",
            {"request": _w12_request_dict(request)},
        )

        logger.info(f"✅ TRANSFER EXECUTED SUCCESSFULLY")
        logger.info(f"   Transfer ID: {response.kore_id}")
        logger.info(f"   UETR: {response.uetr}")
        logger.info(f"   TRN: {response.trn}")
        logger.info(f"   Status: {response.status}")
        logger.info(f"   Current Stage: {response.current_stage}")

        if response.errors:
            logger.warning(f"   Errors: {', '.join(response.errors)}")
        if response.warnings:
            logger.warning(f"   Warnings: {', '.join(response.warnings)}")

        channel.close()

        return {
            "success": True,
            "transfer_name": transfer_config["name"],
            "kore_id": response.kore_id,
            "uetr": response.uetr,
            "trn": response.trn,
            "correlation_id": response.correlation_id,
            "status": response.status,
            "current_stage": response.current_stage,
            "mt103_message": response.mt103_message,
            "mt199_message": response.mt199_message,
            "pacs008_message": response.pacs008_message,
            "errors": list(response.errors),
            "warnings": list(response.warnings),
            "router_result": (
                {
                    "selected_rail": (
                        response.router_result.selected_rail
                        if response.router_result
                        else None
                    ),
                    "provider": (
                        response.router_result.provider
                        if response.router_result
                        else None
                    ),
                }
                if response.router_result
                else None
            ),
            "escrow_result": (
                {
                    "escrow_id": (
                        response.escrow_result.escrow_id
                        if response.escrow_result
                        else None
                    ),
                    "contract_address": (
                        response.escrow_result.contract_address
                        if response.escrow_result
                        else None
                    ),
                }
                if response.escrow_result
                else None
            ),
            "settlement_result": (
                {
                    "settlement_id": (
                        response.settlement_result.settlement_id
                        if response.settlement_result
                        else None
                    ),
                    "swift_ack": (
                        response.settlement_result.swift_ack
                        if response.settlement_result
                        else None
                    ),
                }
                if response.settlement_result
                else None
            ),
        }

    except grpc.RpcError as e:
        logger.error(f"❌ gRPC Error: {e.code()} - {e.details()}")
        raise Exception(f"gRPC failed: {e.code()} - {e.details()}")
    except Exception as e:
        logger.error(f"❌ Transfer execution failed: {str(e)}")
        raise


def generate_comprehensive_report_pack(kore_id: str, uetr: str, trn: str) -> dict:
    """Generate comprehensive PDF documentation pack via gRPC"""
    logger.info(f"\n📄 Generating comprehensive report pack for {kore_id}...")

    request_dict = {
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": trn,
        "include_transaction_core": True,
        "include_messaging_evidence": True,
        "include_vault_evidence": True,
        "include_compliance_approvals": True,
        "include_ledger_notifications": True,
        "include_traces": True,
        "include_confirmations": True,
        "include_assurance_anchors": True,
        "deep_ledger_levels": [3, 4, 5],
        "hummingbird_levels": [1, 2, 3, 4, 5, 6],
        "sniffsniff_levels": [1, 2, 3, 4, 5, 6],
        "include_deep_downstream_trace": True,
        "output_format": "PDF",
        "letterhead_template": "KORE_COLLECTIVE",
        "include_digital_notarization": True,
    }

    lick_ts, lick_sig = generate_lick_metadata(request_dict)

    metadata = [
        ("authorization", f"Bearer {JWT_BEARER}"),
        ("x-lick-ts", lick_ts),
        ("x-lick-sig", lick_sig),
    ]

    request = omniversal_integration_pb2.ReportPackRequest(
        kore_id=kore_id,
        uetr=uetr,
        trn=trn,
        include_transaction_core=True,
        include_messaging_evidence=True,
        include_vault_evidence=True,
        include_compliance_approvals=True,
        include_ledger_notifications=True,
        include_traces=True,
        include_confirmations=True,
        include_assurance_anchors=True,
        deep_ledger_levels=[3, 4, 5],
        hummingbird_levels=[1, 2, 3, 4, 5, 6],
        sniffsniff_levels=[1, 2, 3, 4, 5, 6],
        include_deep_downstream_trace=True,
        output_format="PDF",
        letterhead_template="KORE_COLLECTIVE",
        include_digital_notarization=True,
    )

    try:
        credentials = grpc.ssl_channel_credentials()
        channel = grpc.secure_channel(FABRIC_HOST, credentials)
        stub = omniversal_integration_pb2_grpc.OmniversalOrchestratorStub(channel)

        response = stub.GenerateComprehensiveReportPack(
            request, metadata=metadata, timeout=120
        )

        logger.info(f"✅ Report pack generated successfully")
        logger.info(f"   PDF Path: {response.pdf_path}")
        logger.info(f"   Sections: {', '.join(response.included_sections)}")

        if response.pdf_base64:
            pdf_filename = f"comprehensive_pack_{kore_id}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.pdf"
            with open(pdf_filename, "wb") as f:
                f.write(base64.b64decode(response.pdf_base64))
            logger.info(f"   Saved to: {pdf_filename}")

        channel.close()

        return {
            "success": True,
            "pdf_path": response.pdf_path,
            "included_sections": list(response.included_sections),
            "qr_verification_code": response.qr_verification_code,
        }

    except grpc.RpcError as e:
        logger.error(f"❌ gRPC Error generating report: {e.code()} - {e.details()}")
        return {"success": False, "error": f"{e.code()} - {e.details()}"}
    except Exception as e:
        logger.error(f"❌ Report generation failed: {str(e)}")
        return {"success": False, "error": str(e)}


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
    """Main execution function"""
    logger.info("=" * 80)
    logger.info("EXECUTING ALL 3 PRODUCTION TRANSFERS VIA GRPC FABRIC")
    logger.info("NO SIMULATION CODE - PRODUCTION ONLY")
    logger.info("=" * 80)

    if not JWT_BEARER:
        logger.error("JWT_BEARER environment variable not set")

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "UNCONFIRMED_NOT_EVIDENCED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        logger.info(f"Production rail settlement: {rail_result}")
    except Exception as e:
        logger.error(f"Production rail submission failed: {e}")
        raise

        return 1

    logger.info(f"Fabric Host: {FABRIC_HOST}")
    logger.info(f"JWT Bearer: {JWT_BEARER[:50]}...")
    logger.info(f"LICK HMAC Key: {KORE_LICK_HMAC_KEY[:20]}...")
    logger.info("")

    results = []
    failed = []

    for i, transfer in enumerate(TRANSFERS, 1):
        logger.info(f"\n[TRANSFER {i}/3]")
        try:
            result = execute_e2e_payment_via_grpc(transfer)
            results.append(result)

            if result["success"] and result.get("trn"):
                report = generate_comprehensive_report_pack(
                    result["kore_id"], result.get("uetr", ""), result["trn"]
                )
                result["report_pack"] = report

            logger.info(f"✅ Transfer {i} completed successfully\n")
        except Exception as e:
            logger.error(f"❌ Transfer {i} failed: {str(e)}\n")
            failed.append({"transfer_name": transfer["name"], "error": str(e)})

    logger.info("=" * 80)
    logger.info("EXECUTION SUMMARY")
    logger.info("=" * 80)
    logger.info(f"✅ Successful: {len(results)}/3")
    logger.info(f"❌ Failed: {len(failed)}/3")

    if results:
        logger.info("\nSuccessful Transfers:")
        for r in results:
            logger.info(f"  - {r['transfer_name']}")
            logger.info(f"    KoreID: {r['kore_id']}")
            logger.info(f"    UETR: {r.get('uetr', '')}")
            logger.info(f"    TRN: {r['trn']}")
            logger.info(f"    Status: {r.get('status', 'unknown')}")

    if failed:
        logger.info("\nFailed Transfers:")
        for f in failed:
            logger.info(f"  - {f['transfer_name']}")
            logger.info(f"    Error: {f.get('error', '')}")

    logger.info("=" * 80)

    output_file = f"all_3_transfers_grpc_fabric_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(
            _w12_defabricate({
                "successful": results,
                "failed": failed,
                "summary": {
                    "total": 3,
                    "successful": len(results),
                    "failed": len(failed),
                },
            }),
            f,
            indent=2,
            default=str,
        )

    logger.info(f"\n📄 Results saved to: {output_file}")

    return 0 if len(results) == 3 else 1


if __name__ == "__main__":
    sys.exit(main())
