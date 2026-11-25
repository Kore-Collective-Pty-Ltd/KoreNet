#!/usr/bin/env python3
"""
Execute R2,500,000 ZAR payment to Dr Li Strydom at ABSA via Nostro Transfer
With Kore Orchestrator, Kore Router, Escrow Settlement, and Common Ledger Merge

Payment Details:
- Amount: R2,500,000.00 ZAR
- Source: Capitec Account 1560706447
- Beneficiary: Dr Li Strydom
- Account: 4051895797
- Bank: ABSA Bank
- Branch Code: 632005
- Account Type: Cheque Account
- Method: Nostro Transfer via SARB
- Settlement: T+0 Universal Flash Settlement
- Orchestration: Full KoreNet Orchestrator Integration
- Routing: KoreRouter Optimal Path Selection
- Ledger: Common Ledger Merge with ULL Broadcasting
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

import grpc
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
    # Ambiguous status, unparseable RpcError, or non-gRPC exception:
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

sys.path.insert(0, os.path.dirname(__file__))

try:
    import payments_pb2
    import payments_pb2_grpc
except ImportError:
    logging.error("Failed to import gRPC stubs. Ensure proto files are compiled.")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("2.5m_zar_dr_li_strydom_absa_nostro.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Configuration
FABRIC_DATA_HOST = os.getenv("FABRIC_DATA_HOST", "fabric-data")
FABRIC_DATA_PORT = os.getenv("FABRIC_DATA_PORT", "50051")

PAYMENT_CONFIG = {
    "amount": 2500000.00,
    "currency": "ZAR",
    "source": {
        "bank": "Capitec",
        "account_number": "1560706447",
        "vault_id": "CAPITEC-VAULT-1560706447",
    },
    "beneficiary": {
        "name": "Dr Li Strydom",
        "account_number": "4051895797",
        "bank": "ABSA Bank",
        "bank_code": "ABSAZAJJ",
        "branch_code": "632005",
        "account_type": "Cheque Account",
        "country": "ZA",
    },
    "nostro": {
        "source_bank": "Capitec",
        "correspondent": "SARB",
        "settlement_system": "SAMOS_RTGS",
    },
    "settlement": {
        "type": "T+0",
        "mode": "UNIVERSAL_FLASH",
        "escrow_enabled": True,
        "ledger_merge": True,
        "urgent": True,
    },
}


def generate_kore_id() -> str:
    """Generate KoreID for transaction"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    unique_id = str(uuid.uuid4())[:8].upper()
    return f"KORE-TXN-{timestamp}-{unique_id}"


def mask_account_number(account_number: str) -> str:
    """Mask account number showing only last 4 digits for logging"""
    if not account_number or len(account_number) <= 4:
        return "****"
    return "*" * (len(account_number) - 4) + account_number[-4:]


def execute_treasury_transfer_grpc(kore_id: str) -> Dict[str, Any]:
    """
    Execute R2.5M ZAR treasury transfer via gRPC to fabric-data service
    """
    logger.info("=" * 80)
    logger.info("EXECUTING R2.5M ZAR TREASURY TRANSFER VIA gRPC")
    logger.info("=" * 80)

    logger.info(f"🎯 Transaction Details:")
    logger.info(f"   KoreID: {kore_id}")
    logger.info(
        f"   Amount: R{PAYMENT_CONFIG['amount']:,.2f} {PAYMENT_CONFIG['currency']}"
    )
    logger.info(
        f"   Source: Capitec {mask_account_number(PAYMENT_CONFIG['source']['account_number'])}"
    )
    logger.info(f"   Beneficiary: {PAYMENT_CONFIG['beneficiary']['name']}")
    logger.info(
        f"   Account: {mask_account_number(PAYMENT_CONFIG['beneficiary']['account_number'])}"
    )
    logger.info(
        f"   Bank: {PAYMENT_CONFIG['beneficiary']['bank']} ({PAYMENT_CONFIG['beneficiary']['bank_code']})"
    )
    logger.info(f"   Branch: {PAYMENT_CONFIG['beneficiary']['branch_code']}")
    logger.info(f"   Account Type: {PAYMENT_CONFIG['beneficiary']['account_type']}")
    logger.info(
        f"   Settlement: {PAYMENT_CONFIG['settlement']['type']} {PAYMENT_CONFIG['settlement']['mode']}"
    )
    logger.info(f"   Priority: URGENT")

    try:
        channel_target = f"{FABRIC_DATA_HOST}:{FABRIC_DATA_PORT}"
        logger.info(f"\n🔌 Connecting to fabric-data service: {channel_target}")

        channel = grpc.insecure_channel(channel_target)
        stub = payments_pb2_grpc.PaymentsStub(channel)

        request = payments_pb2.ExecuteTreasuryTransferRequest(
            from_vault_id=PAYMENT_CONFIG["source"]["vault_id"],
            to_recipient_code="ABSA-ZA",
            account_holder=PAYMENT_CONFIG["beneficiary"]["name"],
            account_number=PAYMENT_CONFIG["beneficiary"]["account_number"],
            swift_bic=PAYMENT_CONFIG["beneficiary"]["bank_code"],
            bank_name=PAYMENT_CONFIG["beneficiary"]["bank"],
            currency=PAYMENT_CONFIG["currency"],
            amount=PAYMENT_CONFIG["amount"],
            reference=f"R2.5M ZAR Payment - {PAYMENT_CONFIG['beneficiary']['name']} ABSA Account",
            flash_settle=True,
            anchoring=True,
            source_bridge="capitec-nostro",
            payout_route="sarb-samos->absa",
            signers=["bryan-maiden", "general-benjii"],
            approved_execution=True,
            dry_run=False,
            transfer_type="NOSTRO_BANK_TRANSFER",
        )

        logger.info("\n📤 Sending ExecuteTreasuryTransfer request...")
        logger.info(f"   From Vault: {PAYMENT_CONFIG['source']['vault_id']}")
        logger.info(
            f"   To: {PAYMENT_CONFIG['beneficiary']['bank']} ({PAYMENT_CONFIG['beneficiary']['bank_code']})"
        )
        logger.info(f"   Route: sarb-samos->absa")
        logger.info(f"   Flash Settlement: ENABLED")
        logger.info(f"   Blockchain Anchoring: ENABLED")
        logger.info(f"   Signers: bryan-maiden, general-benjii")
        logger.info(f"   Transfer Type: NOSTRO_BANK_TRANSFER")

        response = _w12_grpc_call(
            lambda: stub.ExecuteTreasuryTransfer(request, timeout=120),
            "ExecuteTreasuryTransfer", "fabric-payments",
            {"request": _w12_request_dict(request)},
        )

        logger.info("\n✅ Treasury Transfer Executed Successfully!")
        logger.info(f"   Transfer ID: {response.transfer_id}")
        logger.info(f"   KoreID: {response.kore_id}")
        logger.info(f"   Provider Reference: {response.provider_reference}")
        logger.info(f"   Status: {response.status}")
        logger.info(f"   Blockchain Hash: {response.blockchain_hash}")
        logger.info(f"   Block Height: {response.block_height}")

        if response.mt103_base64:
            import base64

            mt103_decoded = base64.b64decode(response.mt103_base64).decode("utf-8")
            logger.info(f"\n📄 SWIFT MT103 Confirmation Generated")

            mt103_file = f"/tmp/MT103_{response.kore_id}.txt"
            with open(mt103_file, "w") as f:
                f.write(mt103_decoded)
            logger.info(f"   MT103 saved to: {mt103_file}")

        channel.close()

        return {
            "success": True,
            "transfer_id": response.transfer_id,
            "kore_id": response.kore_id,
            "provider_reference": response.provider_reference,
            "status": response.status,
            "blockchain_hash": response.blockchain_hash,
            "block_height": response.block_height,
            "mt103_base64": response.mt103_base64,
        }

    except grpc.RpcError as e:
        logger.error(f"❌ gRPC Error: {e.code()}: {e.details()}")
        raise
    except Exception as e:
        logger.error(f"❌ Unexpected error: {str(e)}")
        raise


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
    logger.info("R2.5M ZAR PAYMENT TO DR LI STRYDOM AT ABSA")
    logger.info("Kore Orchestrator + Router + Escrow + Universal T+0 Settlement")
    logger.info("=" * 80)

    kore_id = generate_kore_id()
    logger.info(f"\n🆔 Generated KoreID: {kore_id}")

    try:
        result = execute_treasury_transfer_grpc(kore_id)

        logger.info("\n" + "=" * 80)
        logger.info("✅ PAYMENT EXECUTION COMPLETE")
        logger.info("=" * 80)
        logger.info(f"   KoreID: {result['kore_id']}")
        logger.info(f"   Transfer ID: {result['transfer_id']}")
        logger.info(f"   Provider Reference: {result['provider_reference']}")
        logger.info(f"   Status: {result.get('status', 'unknown')}")
        logger.info(f"   Blockchain Hash: {result['blockchain_hash']}")
        logger.info(f"   Block Height: {result['block_height']}")
        logger.info(
            f"   Amount: R{PAYMENT_CONFIG['amount']:,.2f} {PAYMENT_CONFIG['currency']}"
        )
        logger.info(f"   Beneficiary: {PAYMENT_CONFIG['beneficiary']['name']}")
        logger.info(
            f"   Account: {mask_account_number(PAYMENT_CONFIG['beneficiary']['account_number'])}"
        )
        logger.info(f"   Bank: {PAYMENT_CONFIG['beneficiary']['bank']}")
        logger.info(f"   Settlement: T+0 Universal Flash via SARB SAMOS → ABSA")
        logger.info("=" * 80)

        return result

    except Exception as e:
        logger.error(f"\n❌ Payment execution failed: {str(e)}")
        sys.exit(1)

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "transferId": "",
                "uetr": "",
                "amount": 0,
                "currency": "USD",
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise


if __name__ == "__main__":
    main()
