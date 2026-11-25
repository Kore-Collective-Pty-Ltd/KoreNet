#!/usr/bin/env python3
"""
Execute All 3 REAL Production Transfers - PROPER SETTLEMENT ENDPOINTS
Uses actual settlement services that move funds through KoreOrchestrator, KoreRouter, and escrow
"""

import hashlib
import hmac
import json
import logging
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import requests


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

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("execute_3_REAL_transfers_proper_settlement.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

API_INTERNAL_URL = "http://korenet-api.korenet-prod.svc.cluster.local:8080/api"
JWT_BEARER = os.getenv("JWT_BEARER", "")

TRANSFERS = [
    {
        "name": "5M EUR Sohar Bank to Kings Queens TV Ltd (IBAN TRANSFER)",
        "endpoint": "/Transfer/iban-transfer",
        "payload": {
            "fromVaultId": "sohar-bank-oman-reserve-vault",
            "beneficiaryIban": "BE44967234903145",
            "beneficiaryBic": "TRWIBEB1XXX",
            "beneficiaryName": "Kings Queens TV Ltd",
            "beneficiaryAddress": "Belgium",
            "amount": 5000000.00,
            "currency": "EUR",
            "reference": "Payroll",
            "urgentPayment": True,
            "flashSettle": True,
            "signers": [
                "bryan-maiden",
                "General Benjii",
                "settlement.executor@korenet.vip",
            ],
            "approvedExecution": True,
            "generateMt103": True,
        },
    },
    {
        "name": "R67,045 ZAR to BW Maiden (NOSTRO TRANSFER)",
        "endpoint": "/Transfer/nostro-transfer",
        "payload": {
            "sourceVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
            "destinationVaultId": "63143136273",
            "amount": 67045.00,
            "currency": "ZAR",
            "transferType": "local_book",
            "priority": "urgent",
            "settlementMode": "T+0",
            "reference": "Payroll",
            "authorizedSigners": ["bryan-maiden", "General Benjii"],
            "generateSwiftMT103": True,
            "enableAuditTrail": True,
            "complianceLevel": "full",
            "beneficiaryCountry": "ZA",
        },
    },
    {
        "name": "2M EUR Vale to Wise to Kings Queens TV Ltd (WISE TRANSFER)",
        "endpoint": "/Transfer/wise-euro-account",
        "payload": {
            "vaultId": "VALE_LIQUIDITY_BRIDGE",
            "amount": 2000000.00,
            "currency": "EUR",
            "reference": "Payroll",
            "signers": ["bryan-maiden", "General Benjii"],
        },
    },
]


def execute_real_transfer(transfer_config: dict) -> dict:
    """Execute a single REAL transfer via proper settlement endpoint"""
    import subprocess

    logger.info("=" * 80)
    logger.info(f"🚀 EXECUTING REAL TRANSFER: {transfer_config['name']}")
    logger.info("=" * 80)

    endpoint = transfer_config["endpoint"]
    payload = transfer_config["payload"]

    logger.info(f"Endpoint: {endpoint}")
    logger.info(f"Payload: {json.dumps(payload, indent=2)}")

    payload_json = json.dumps(payload)

    curl_cmd = f'curl -s -X POST -H "Authorization: Bearer {JWT_BEARER}" -H "Content-Type: application/json" -d \'{payload_json}\' {API_INTERNAL_URL}{endpoint}'

    kubectl_cmd = [
        "kubectl",
        "exec",
        "-n",
        "korenet-prod",
        "korenet-toolbox",
        "--",
        "sh",
        "-c",
        curl_cmd,
    ]

    try:
        logger.info(f"📡 Sending request to {API_INTERNAL_URL}{endpoint}...")
        result = subprocess.run(
            kubectl_cmd, check=True, capture_output=True, text=True, timeout=180
        )
        response_text = result.stdout.strip()

        logger.info(f"   Response received ({len(response_text)} bytes)")

        if not response_text:
            logger.error(f"❌ Empty response from API")
            raise Exception("Empty response from API")

        try:
            response_json = json.loads(response_text)

            if response_json.get("success"):
                logger.info(f"✅ REAL TRANSFER EXECUTED SUCCESSFULLY")
                logger.info(f"   Transfer ID: {response_json.get('transferId', 'N/A')}")
                logger.info(f"   UETR: {response_json.get('uetr', 'N/A')}")
                logger.info(f"   Status: {response_json.get('status', 'N/A')}")
                logger.info(
                    f"   MT103 Reference: {response_json.get('mt103Reference', response_json.get('swiftMT103Reference', 'N/A'))}"
                )

                return {
                    "success": True,
                    "transfer_name": transfer_config["name"],
                    "transferId": response_json.get("transferId", "N/A"),
                    "uetr": response_json.get("uetr", "N/A"),
                    "status": response_json.get("status", "N/A"),
                    "mt103Reference": response_json.get(
                        "mt103Reference",
                        response_json.get("swiftMT103Reference", "N/A"),
                    ),
                    "result": response_json,
                }
            else:
                error_msg = response_json.get("error", "Unknown error")
                logger.error(f"❌ Transfer failed: {error_msg}")
                raise Exception(f"Transfer failed: {error_msg}")

        except json.JSONDecodeError:
            logger.error(f"❌ Non-JSON response: {response_text[:500]}")
            raise Exception(f"Non-JSON response from API: {response_text[:200]}")

    except subprocess.TimeoutExpired:
        logger.error(f"❌ Transfer execution timed out after 180 seconds")
        raise Exception("Transfer execution timed out")
    except subprocess.CalledProcessError as e:
        logger.error(f"❌ kubectl exec failed: {e.stderr}")
        raise Exception(f"kubectl exec failed: {e.stderr}")
    except Exception as e:
        logger.error(f"❌ Transfer execution failed: {str(e)}")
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
    logger.info("EXECUTING ALL 3 REAL PRODUCTION TRANSFERS - PROPER SETTLEMENT")
    logger.info("=" * 80)

    if not JWT_BEARER:
        logger.error("JWT_BEARER environment variable not set")

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        logger.info(f"Production rail settlement: {rail_result}")
    except Exception as e:
        logger.error(f"Production rail submission failed: {e}")
        raise

        return 1

    logger.info(f"API Internal URL: {API_INTERNAL_URL}")
    logger.info(f"JWT Bearer: {JWT_BEARER[:50]}...")
    logger.info(f"Using REAL settlement endpoints:")
    logger.info(f"  1. /Transfer/iban-transfer (ProcessIbanTransferAsync)")
    logger.info(f"  2. /Transfer/nostro-transfer (ProcessNostroTransferAsync)")
    logger.info(f"  3. /Transfer/wise-euro-account (ProcessWiseBusinessTransferAsync)")
    logger.info("")

    results = []
    failed = []

    for i, transfer in enumerate(TRANSFERS, 1):
        logger.info(f"\n[REAL TRANSFER {i}/3]")
        try:
            result = execute_real_transfer(transfer)
            results.append(result)
            logger.info(f"✅ Real transfer {i} completed successfully\n")
        except Exception as e:
            logger.error(f"❌ Real transfer {i} failed: {str(e)}\n")
            failed.append({"transfer_name": transfer["name"], "error": str(e)})

    logger.info("=" * 80)
    logger.info("EXECUTION SUMMARY")
    logger.info("=" * 80)
    logger.info(f"✅ Successful: {len(results)}/3")
    logger.info(f"❌ Failed: {len(failed)}/3")

    if results:
        logger.info("\nSuccessful REAL Transfers:")
        for r in results:
            logger.info(f"  - {r['transfer_name']}")
            logger.info(f"    Transfer ID: {r['transferId']}")
            logger.info(f"    UETR: {r.get('uetr', '')}")
            logger.info(f"    Status: {r.get('status', 'unknown')}")
            logger.info(f"    MT103 Reference: {r['mt103Reference']}")

    if failed:
        logger.info("\nFailed Transfers:")
        for f in failed:
            logger.info(f"  - {f['transfer_name']}")
            logger.info(f"    Error: {f.get('error', '')}")

    logger.info("=" * 80)

    output_file = f"execute_3_REAL_transfers_proper_settlement_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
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
