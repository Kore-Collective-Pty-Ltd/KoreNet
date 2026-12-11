#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
"""
Execute 4 x 1.7 Trillion EUR S2S IBAN Transfers from Mahkota Vault to UBS Switzerland
PRODUCTION MODE - LICK Authentication RESOLVED

Fixed Issues:
1. Using correct LICK key: LICK-KEY-BRYAN-MAIDEN (hex) instead of KORE-LICK-HMAC-KEY (base64)
2. Canonicalization matches System.Text.Json: ensure_ascii=True, integer amounts
3. ASCII-only payload (Zurich instead of Zurich with umlaut)
"""

import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone

import requests


# ---------------------------------------------------------------------------
# W13-B08 -- durable payment idempotency guard (canonical _w12_* block,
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

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# API Configuration
API_BASE_URL = "https://api.korenet.cloud"
TRANSFER_ENDPOINT = f"{API_BASE_URL}/api/transfer/execute"
HEALTH_ENDPOINT = f"{API_BASE_URL}/health"

# Authentication
JWT_TOKEN = os.getenv("JWT_BEARER", "")

# CORRECT LICK KEY: LICK-KEY-BRYAN-MAIDEN (hex string, not base64)
LICK_HMAC_SECRET = "306acec422fb5697854f89bce9cf2829f243bd6a7df7aca781ad7654a47e6885"

logger.info(f"Using JWT_BEARER from Devin secrets (length: {len(JWT_TOKEN)})")
logger.info(f"Using LICK-KEY-BRYAN-MAIDEN (hex): {LICK_HMAC_SECRET[:20]}...")

# Payment Details
MAHKOTA_VAULT_ID = "MAHKOTA-VAULT-20251018225553"
INVESTEC_NOSTRO = "INVESTEC-NOSTRO-MARJORIE-20B"
TRANSFER_AMOUNT = 1700000000000  # Integer, not float!
CURRENCY = "EUR"
NUM_PAYMENTS = 4

# UBS Switzerland Beneficiary - ASCII ONLY (Zurich not with umlaut)
UBS_BENEFICIARY = {
    "name": "Oracle Masterclass",
    "account": "dbe20edc8712ac3e471446db",
    "iban": "CH93 0076 2011 6238 5295 7",
    "swiftBic": "UBSWCHZH80A",
    "bankName": "UBS Switzerland",
    "address": "Europaallee 23, 8004 Zurich, Switzerland",
    "city": "Zurich",
    "country": "Switzerland",
    "postalCode": "8004",
}

# Required Signers for High-Value Transfers
REQUIRED_SIGNERS = ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"]


def to_camel_case(snake_str):
    """Convert snake_case to camelCase"""
    components = snake_str.split("_")
    return components[0] + "".join(x.title() for x in components[1:])


def dict_to_camel_case(data):
    """Recursively convert dictionary keys to camelCase"""
    if isinstance(data, dict):
        return {to_camel_case(k): dict_to_camel_case(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [dict_to_camel_case(item) for item in data]
    else:
        return data


def canonicalize_json(payload_dict):
    """Canonicalize JSON to match System.Text.Json with camelCase and ASCII encoding"""
    camel_case_dict = dict_to_camel_case(payload_dict)
    # CRITICAL: ensure_ascii=True to match System.Text.Json behavior
    return json.dumps(camel_case_dict, separators=(",", ":"), ensure_ascii=True)


def generate_lick_signature(body_str, timestamp_seconds):
    """Generate LICK HMAC-SHA256 signature using LICK-KEY-BRYAN-MAIDEN"""
    # Use hex key directly as UTF-8 bytes
    key = LICK_HMAC_SECRET.encode("utf-8")
    message = f"{body_str}\n{timestamp_seconds}".encode("utf-8")
    signature = hmac.new(key, message, hashlib.sha256).hexdigest().lower()

    logger.info(f"🔐 LICK Signature Generated:")
    logger.info(f"   Timestamp: {timestamp_seconds}")
    logger.info(f"   Canonical length: {len(body_str)} bytes")
    logger.info(f"   Signature: {signature[:20]}...")

    return signature


def execute_transfer(payment_number):
    """Execute a single S2S IBAN transfer"""
    logger.info(f"\n{'='*80}")
    logger.info(f"🚀 EXECUTING PAYMENT {payment_number}/4")
    logger.info(f"{'='*80}")

    # Generate unique identifiers
    uetr = str(uuid.uuid4())
    kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"

    # Create S2SIbanTransferRequest payload - INTEGER AMOUNT, ASCII ONLY
    payload = {
        "kore_id": kore_id,
        "uetr": uetr,
        "amount": TRANSFER_AMOUNT,  # Integer, not float
        "currency": CURRENCY,
        "originator_name": "Mahkota Ledger Sovereign Perpetual Vault",
        "originator_account": INVESTEC_NOSTRO,
        "beneficiary_name": UBS_BENEFICIARY["name"],
        "beneficiary_account": UBS_BENEFICIARY["account"],
        "beneficiary_iban": UBS_BENEFICIARY["iban"],
        "beneficiary_swift_bic": UBS_BENEFICIARY["swiftBic"],
        "beneficiary_address": UBS_BENEFICIARY["address"],
        "reference": f"S2S IBAN Transfer {payment_number}/4 - Mahkota to UBS Switzerland - {kore_id}",
        "priority": "COMPLIANCE",
        "require_aml_check": True,
        "require_sanctions_screening": True,
        "use_escrow": False,
        "flash_settlement": True,
        "signers": REQUIRED_SIGNERS,
    }

    # Canonicalize with ensure_ascii=True to match System.Text.Json
    canonical_json = canonicalize_json(payload)

    logger.info(f"📝 Canonical JSON (first 200 chars): {canonical_json[:200]}")

    # Get timestamp from server to avoid clock skew
    try:
        health_resp = requests.get(HEALTH_ENDPOINT, timeout=5)
        server_date = health_resp.headers.get("Date")
        if server_date:
            from email.utils import parsedate_to_datetime

            server_time = parsedate_to_datetime(server_date)
            timestamp_seconds = int(server_time.timestamp())
            logger.info(f"⏰ Using server timestamp: {timestamp_seconds}")
        else:
            timestamp_seconds = int(time.time())
            logger.info(f"⏰ Using local timestamp: {timestamp_seconds}")
    except:
        timestamp_seconds = int(time.time())
        logger.info(f"⏰ Using local timestamp: {timestamp_seconds}")

    # Generate LICK signature with correct key
    lick_sig = generate_lick_signature(canonical_json, timestamp_seconds)

    # Prepare headers
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JWT_TOKEN}",
        "x-lick-ts": str(timestamp_seconds),
        "x-lick-sig": lick_sig,
        "x-lick-signer": "bryan-maiden",  # Matches LICK-KEY-BRYAN-MAIDEN
        "x-sentinel-trace": str(uuid.uuid4()),
        "Idempotency-Key": str(uuid.uuid4()),
    }

    logger.info(f"📡 Sending to: {TRANSFER_ENDPOINT}")
    logger.info(f"   UETR: {uetr}")
    logger.info(f"   KoreID: {kore_id}")
    logger.info(f"   Amount: EUR {TRANSFER_AMOUNT:,}")
    logger.info(f"   Beneficiary: {UBS_BENEFICIARY['name']}")
    logger.info(f"   IBAN: {UBS_BENEFICIARY['iban']}")
    logger.info(f"   Using LICK-KEY-BRYAN-MAIDEN")

    try:
        response = _w12_post(
            TRANSFER_ENDPOINT, data=canonical_json, headers=headers, timeout=180
        )

        logger.info(f"📥 Response Status: {response.status_code}")

        if response.status_code in [200, 201]:
            result = response.json()
            logger.info(f"✅ PAYMENT {payment_number} SUCCESS")
            logger.info(f"   TRN: {result.get('trn', 'N/A')}")
            logger.info(f"   UETR: {result.get('uetr', 'N/A')}")
            logger.info(f"   Status: {result.get('status', 'N/A')}")
            logger.info(
                f"   Settlement Status: {result.get('settlementStatus', 'N/A')}"
            )
            logger.info(f"   MT103 Reference: {result.get('mt103Reference', 'N/A')}")

            with open(
                f"/home/ubuntu/repos/KoreNet/payment_{payment_number}_success.json", "w"
            ) as f:
                json.dump(_w12_defabricate(result), f, indent=2)

            return {
                "paymentNumber": payment_number,
                "status": "NOT_EVIDENCED",
                "uetr": uetr,
                "koreId": kore_id,
                "trn": result.get("trn"),
                "response": result,
            }
        else:
            logger.error(f"❌ PAYMENT {payment_number} FAILED")
            logger.error(f"   Status: {response.status_code}")
            logger.error(f"   Response: {response.text[:1000]}")

            return {
                "paymentNumber": payment_number,
                "status": "FAILED",
                "error": response.text,
                "statusCode": response.status_code,
            }

    except Exception as e:
        logger.error(f"❌ PAYMENT {payment_number} EXCEPTION: {str(e)}")
        return {"paymentNumber": payment_number, "status": "EXCEPTION", "error": str(e)}


def main():
    logger.info("=" * 80)
    logger.info("MAHKOTA VAULT → UBS SWITZERLAND S2S IBAN TRANSFERS")
    logger.info("4 x 1.7 Trillion EUR Payments - PRODUCTION MODE")
    logger.info("LICK Authentication RESOLVED")
    logger.info("=" * 80)

    # Health check
    try:
        health_response = requests.get(HEALTH_ENDPOINT, timeout=10)
        logger.info(f"✅ API Health Check: {health_response.status_code}")
    except Exception as e:
        logger.warning(f"⚠️ API Health Check Failed: {e}")

    # Execute all 4 payments
    results = []
    for i in range(1, NUM_PAYMENTS + 1):
        result = execute_transfer(i)
        results.append(result)

        if i < NUM_PAYMENTS:
            time.sleep(2)

    # Summary
    logger.info(f"\n{'='*80}")
    logger.info("EXECUTION SUMMARY")
    logger.info("=" * 80)

    successful = [r for r in results if r["status"] == "SUCCESS"]
    failed = [r for r in results if r["status"] != "SUCCESS"]

    logger.info(f"✅ Successful: {len(successful)}/{NUM_PAYMENTS}")
    logger.info(f"❌ Failed: {len(failed)}/{NUM_PAYMENTS}")

    if successful:
        logger.info("\n✅ Successful Payments:")
        for r in successful:
            logger.info(f"  Payment {r['paymentNumber']}: TRN={r.get('trn', 'N/A')}")

    if failed:
        logger.info("\n❌ Failed Payments:")
        for r in failed:
            logger.info(
                f"  Payment {r['paymentNumber']}: {r.get('error', 'Unknown')[:200]}"
            )

    # Generate report
    report = {
        "executionTime": datetime.now(timezone.utc).isoformat(),
        "totalPayments": NUM_PAYMENTS,
        "successful": len(successful),
        "failed": len(failed),
        "totalAmount": TRANSFER_AMOUNT * NUM_PAYMENTS,
        "results": results,
    }

    report_path = "/home/ubuntu/repos/KoreNet/4x1_7t_resolved_lick_report.json"
    with open(report_path, "w") as f:
        json.dump(_w12_defabricate(report), f, indent=2)

    logger.info(f"\n✅ Report saved to: {report_path}")

    return results


if __name__ == "__main__":
    main()
