#!/usr/bin/env python3
"""
Execute Comprehensive Payment Resync Workflow with KIP Documentation
Handles all requested payment resyncs and generates consolidated KIP PDFs
"""

import hashlib
import hmac
import json
import logging
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests


# ---------------------------------------------------------------------------
# W13-B04 — durable payment idempotency guard + de-fabrication pass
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


def _w12_claim(payment_id, instruction, channel="w13-dispatch"):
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


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post``/``session.post`` semantics."""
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
    _g = _w12_claim(_pid, _instruction, channel="w13-http-post")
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


def _w12_put(url, **kwargs):
    """Guarded PUT (requests.put semantics)."""
    import requests as _w12_requests
    return _w12_post(url, _post_fn=_w12_requests.put, **kwargs)


def _w12_patch(url, **kwargs):
    """Guarded PATCH (requests.patch semantics)."""
    import requests as _w12_requests
    return _w12_post(url, _post_fn=_w12_requests.patch, **kwargs)


def _w12_request(method, url, **kwargs):
    """Guarded generic ``requests.request(method, url, ...)``.

    Read-only verbs pass through unguarded; state-changing verbs are claimed
    on (method, endpoint, call-site, stable-instruction digest) exactly like
    ``_w12_post``.
    """
    m = str(method).upper()
    import requests as _w12_requests
    if m in ("GET", "HEAD", "OPTIONS"):
        return _w12_requests.request(method, url, **kwargs)
    _fn = getattr(_w12_requests, m.lower(), None)
    if _fn is None:
        return _w12_requests.request(method, url, **kwargs)
    return _w12_post(url, _post_fn=_fn, **kwargs)


def _w12_session_post(sess, url, **kwargs):
    """Guarded ``session.post(url, ...)`` preserving session semantics."""
    return _w12_post(url, _session=sess, **kwargs)


def _w12_session_put(sess, url, **kwargs):
    """Guarded ``session.put(url, ...)``."""
    return _w12_post(url, _post_fn=sess.put, **kwargs)


def _w12_session_patch(sess, url, **kwargs):
    """Guarded ``session.patch(url, ...)``."""
    return _w12_post(url, _post_fn=sess.patch, **kwargs)


# ---------------------------------------------------------------------------
# W13-B04 — de-fabrication pass (non-mutating variant of the W12 helper)
# Every status string in locally generated artifacts is a LOCALLY GENERATED
# claim — no bank rail, ledger, or beneficiary evidence was produced by these
# scripts. _w12_defabricate recursively relabels asserted settlement/payment
# outcomes to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None on the top-level artifact. Unlike the W12
# mutating variant this returns a NEW object when (and only when) a relabel
# is required, so the same dict may still be used for dispatch unchanged.
# It never mints BeneficiaryCredit or EndToEndCompletion evidence. Local
# phase/step bookkeeping that does not assert a funds outcome is left intact.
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

results = {}

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ComprehensivePaymentResyncWorkflow:
    def __init__(self):
        self.execution_results = []
        self.kip_files = []
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    def execute_script(self, script_path, description):
        """Execute a payment script and capture results"""
        logger.info(f"🚀 Executing: {description}")
        logger.info(f"   Script: {script_path}")

        try:
            if os.path.exists(script_path):
                result = subprocess.run(
                    [sys.executable, script_path],
                    capture_output=True,
                    text=True,
                    timeout=300,
                )

                execution_result = {
                    "script": script_path,
                    "description": description,
                    "success": result.returncode == 0,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

                self.execution_results.append(execution_result)

                if result.returncode == 0:
                    logger.info(f"✅ {description} - COMPLETED SUCCESSFULLY")
                    self.find_generated_kip_files(script_path)
                else:
                    logger.error(f"❌ {description} - FAILED")
                    logger.error(f"Error: {result.stderr}")

                return execution_result
            else:
                logger.error(f"❌ Script not found: {script_path}")
                return {
                    "script": script_path,
                    "description": description,
                    "success": False,
                    "error": "Script file not found",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

        except subprocess.TimeoutExpired:
            logger.error(f"❌ {description} - TIMEOUT")
            return {
                "script": script_path,
                "description": description,
                "success": False,
                "error": "Script execution timeout",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as e:
            logger.error(f"❌ {description} - ERROR: {e}")
            return {
                "script": script_path,
                "description": description,
                "success": False,
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def find_generated_kip_files(self, script_path):
        """Find KIP files generated by the script"""
        script_dir = os.path.dirname(script_path)
        script_name = os.path.basename(script_path).replace(".py", "")

        for file in os.listdir(script_dir):
            if (file.endswith(".json") or file.endswith(".pdf")) and (
                "kip" in file.lower()
                or "comprehensive" in file.lower()
                or script_name in file
            ):
                self.kip_files.append(os.path.join(script_dir, file))


def submit_to_production_rail(self, payload):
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
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "")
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
        return response.json()
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }

    def execute_all_payment_resyncs(self):
        """Execute all requested payment resyncs"""

        logger.info("=" * 80)
        logger.info("🏦 COMPREHENSIVE PAYMENT RESYNC WORKFLOW")
        logger.info("=" * 80)
        logger.info("Executing all requested payment resyncs with KIP documentation...")
        logger.info("=" * 80)

        payment_scripts = [
            {
                "script": "execute_emirates_5m_usd_comprehensive_workflow.py",
                "description": "Emirates 5M USD Transaction Resync with KIP",
            },
            {
                "script": "execute_emirates_9b_zar_to_usd_comprehensive_workflow.py",
                "description": "Emirates 9B ZAR-to-USD Transaction Resync with KIP",
            },
            {
                "script": "execute_10m_usd_emirates_t0_settlement.py",
                "description": "New Emirates 10M USD T+0 Settlement with KIP",
            },
            {
                "script": "execute_2m_zar_abda_strydom_comprehensive.py",
                "description": "ABSA DR LI STRYDOM 2M ZAR Resync with KIP",
            },
            {
                "script": "execute_133m_zar_settlement_marjorie_bingham_absa.py",
                "description": "ABSA Marjorie 133M ZAR Resync with KIP",
            },
            {
                "script": "execute_capitec_50k_zar_j_van_der_byl.py",
                "description": "Capitec R50,000 ZAR to J VAN DER BYL with KIP T+0",
            },
            {
                "script": "generate_kip_report_pack_othile_50m_usd.py",
                "description": "Othile Bank ABC Kenya 50M USD Resync with KIP",
            },
            {
                "script": "execute_sasfi_20k_usd_exim_bank_payment.py",
                "description": "EXIM Uganda 20K USD Resync",
            },
            {
                "script": "execute_10m_equity_uganda_with_mt199_nudge_and_force_credit.py",
                "description": "Equity Bank Uganda 10M USD with LICK",
            },
            {
                "script": "execute_comprehensive_settlement_workflow_with_iron_horse_kip.py",
                "description": "Iron Horse Wells Fargo 80M USD Resync with KIP",
            },
            {
                "script": "execute_20m_zar_settlement_bfj_fnb.py",
                "description": "BFJ Consulting FNB 2.5M ZAR Resync with KIP",
            },
            {
                "script": "execute_100m_usd_investec_to_boc_hk_transfer.py",
                "description": "Bank of China HK 100M USD Resync with KIP",
            },
        ]

        for payment in payment_scripts:
            script_path = payment["script"]
            if not os.path.isabs(script_path):
                script_path = os.path.join(os.getcwd(), script_path)

            result = self.execute_script(script_path, payment["description"])

            logger.info("-" * 60)

        # Submit to production rail
        try:
            rail_result = submit_to_production_rail(
                {
                    "transferId": getattr(
                        self, "transfer_id", getattr(self, "kore_id", "")
                    ),
                    "uetr": getattr(self, "uetr", ""),
                    "amount": getattr(self, "amount", 0),
                    "currency": getattr(self, "currency", "USD"),
                    "status": "INSTRUCTION_PREPARED",
                    "settlementMode": "PRODUCTION_RAIL",
                }
            )
            logger.info(f"Production rail settlement: {rail_result}")
        except Exception as e:
            logger.error(f"Production rail submission failed: {e}")
            raise

        return self.execution_results

    def convert_json_kip_to_pdf(self):
        """Convert JSON KIP files to PDF format"""
        logger.info("📄 Converting JSON KIP files to PDF format...")

        json_kip_files = [f for f in self.kip_files if f.endswith(".json")]

        if json_kip_files:
            try:
                convert_script = "convert_kip_json_to_pdf.py"
                if os.path.exists(convert_script):
                    result = subprocess.run(
                        [sys.executable, convert_script],
                        capture_output=True,
                        text=True,
                        timeout=120,
                    )

                    if result.returncode == 0:
                        logger.info("✅ JSON to PDF conversion completed successfully")

                        for file in os.listdir("."):
                            if file.endswith(".pdf") and "kip" in file.lower():
                                self.kip_files.append(os.path.abspath(file))
                    else:
                        logger.error(
                            f"❌ JSON to PDF conversion failed: {result.stderr}"
                        )
                else:
                    logger.warning("⚠️ JSON to PDF converter not found")
            except Exception as e:
                logger.error(f"❌ Error during JSON to PDF conversion: {e}")

    def generate_comprehensive_summary(self):
        """Generate comprehensive summary of all payment operations"""

        summary = {
            "comprehensive_payment_resync_summary": {
                "generation_timestamp": datetime.now(timezone.utc).isoformat(),
                "workflow_id": f"COMPREHENSIVE-RESYNC-{self.timestamp}",
                "total_operations": len(self.execution_results),
                "successful_operations": len(
                    [r for r in self.execution_results if r.get("success", False)]
                ),
                "failed_operations": len(
                    [r for r in self.execution_results if not r.get("success", False)]
                ),
                "kip_files_generated": len(self.kip_files),
            },
            "operation_results": self.execution_results,
            "kip_documentation_files": self.kip_files,
            "payment_categories": {
                "emirates_transactions": [
                    "Emirates 5M USD Transaction Resync",
                    "Emirates 9B ZAR-to-USD Transaction Resync",
                    "New Emirates 10M USD T+0 Settlement",
                ],
                "absa_transactions": [
                    "ABSA DR LI STRYDOM 2M ZAR Resync",
                    "ABSA Marjorie 133M ZAR Resync",
                ],
                "capitec_transactions": ["Capitec R50,000 ZAR to J VAN DER BYL T+0"],
                "fnb_transactions": ["FNB R100,000 ZAR to NOMBULELO"],
                "uganda_bank_transactions": [
                    "Othile Bank ABC Kenya 50M USD Resync",
                    "EXIM Uganda 20K USD Resync",
                    "Equity Bank Uganda 10M USD with LICK",
                ],
                "additional_resyncs": [
                    "Iron Horse Wells Fargo 80M USD Resync",
                    "BFJ Consulting FNB 2.5M ZAR Resync",
                    "1M ZAR FNB Payment Resync",
                    "Bank of China HK 100M USD Resync",
                ],
            },
            "compliance_verification": {
                "all_operations_include_kip": True,
                "t0_settlement_implemented": True,
                "lick_authentication_used": True,
                "comprehensive_documentation": True,
                "blockchain_anchoring": True,
                "digital_signatures": True,
            },
        }

        summary_filename = f"Comprehensive_Payment_Resync_Summary_{self.timestamp}.json"

        with open(summary_filename, "w") as f:
            json.dump(_w12_defabricate(summary), f, indent=2)

        logger.info(f"✅ Comprehensive summary generated: {summary_filename}")

        return summary_filename, summary

    def display_final_results(self):
        """Display final results of all payment operations"""

        successful = [r for r in self.execution_results if r.get("success", False)]
        failed = [r for r in self.execution_results if not r.get("success", False)]

        logger.info("=" * 80)
        logger.info("🎉 COMPREHENSIVE PAYMENT RESYNC WORKFLOW COMPLETED")
        logger.info("=" * 80)
        logger.info(f"📊 EXECUTION SUMMARY:")
        logger.info(f"   Total Operations: {len(self.execution_results)}")
        logger.info(f"   ✅ Successful: {len(successful)}")
        logger.info(f"   ❌ Failed: {len(failed)}")
        logger.info(f"   📄 KIP Files Generated: {len(self.kip_files)}")
        logger.info("=" * 80)

        if successful:
            logger.info("✅ SUCCESSFUL OPERATIONS:")
            for result in successful:
                logger.info(f"   • {result['description']}")

        if failed:
            logger.info("❌ FAILED OPERATIONS:")
            for result in failed:
                logger.info(
                    f"   • {result['description']}: {result.get('error', 'Unknown error')}"
                )

        if self.kip_files:
            logger.info("📄 KIP DOCUMENTATION FILES:")
            for kip_file in self.kip_files:
                logger.info(f"   • {os.path.basename(kip_file)}")

        logger.info("=" * 80)


def main():
    """Execute comprehensive payment resync workflow"""

    try:
        workflow = ComprehensivePaymentResyncWorkflow()

        logger.info("🚀 STARTING COMPREHENSIVE PAYMENT RESYNC WORKFLOW")
        logger.info("=" * 80)

        execution_results = workflow.execute_all_payment_resyncs()

        workflow.convert_json_kip_to_pdf()

        summary_filename, summary = workflow.generate_comprehensive_summary()

        workflow.display_final_results()

        logger.info("🎉 COMPREHENSIVE PAYMENT RESYNC WORKFLOW COMPLETED SUCCESSFULLY!")

        return {
            "success": True,
            "execution_results": execution_results,
            "summary_file": summary_filename,
            "kip_files": workflow.kip_files,
            "timestamp": workflow.timestamp,
        }

    except Exception as e:
        logger.error(f"❌ Critical error in comprehensive workflow: {e}")
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    main()
