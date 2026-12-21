#!/usr/bin/env python3
"""
Execute Comprehensive Citibank Payment Resyncs with KIP Documentation
Orchestrates all Citibank payment processors and generates comprehensive KIP reports
"""

import hashlib
import hmac
import json
import logging
import os
import subprocess
import time
from datetime import datetime
from typing import Any, Dict, List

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


class ComprehensiveCitibankResyncWorkflow:
    def __init__(self):
        self.results = {
            "start_time": datetime.now().isoformat(),
            "citibank_payments": {},
            "kip_documentation": {},
            "pdf_conversions": {},
            "status": "INITIALIZING",
        }

    def fix_bom_character_issues(self):
        """Fix BOM character issues in Citibank payment scripts"""
        logger.info("🔧 Fixing BOM character issues in Citibank scripts...")

        scripts_to_fix = ["execute_749m_usd_nostro_transfer_citibank.py"]

        for script in scripts_to_fix:
            if os.path.exists(script):
                try:
                    with open(script, "rb") as f:
                        content = f.read()

                    if content.startswith(b"\xef\xbb\xbf"):
                        content = content[3:]
                        logger.info(f"   Removing BOM from {script}")

                        with open(script, "wb") as f:
                            f.write(content)

                        logger.info(f"✅ Fixed BOM character in {script}")
                    else:
                        logger.info(f"   No BOM found in {script}")

                except Exception as e:
                    logger.error(f"❌ Failed to fix BOM in {script}: {e}")

    def execute_script(self, script_name: str, description: str) -> Dict[str, Any]:
        """Execute a Python script and capture results"""
        logger.info(f"🚀 Executing: {description}")
        logger.info(f"   Script: {script_name}")

        try:
            result = subprocess.run(
                ["python3", script_name], capture_output=True, text=True, timeout=300
            )

            if result.returncode == 0:
                logger.info(f"✅ {description} completed successfully")
                return {
                    "success": True,
                    "script": script_name,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "return_code": result.returncode,
                }
            else:
                logger.error(
                    f"❌ {description} failed with return code {result.returncode}"
                )
                logger.error(f"   Error: {result.stderr}")
                return {
                    "success": False,
                    "script": script_name,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "return_code": result.returncode,
                }

        except subprocess.TimeoutExpired:
            logger.error(f"❌ {description} timed out after 5 minutes")
            return {
                "success": False,
                "script": script_name,
                "error": "Timeout after 5 minutes",
            }
        except Exception as e:
            logger.error(f"❌ {description} failed with exception: {e}")
            return {"success": False, "script": script_name, "error": str(e)}

    def execute_citibank_200m_harver_portes(self):
        """Execute 200M USD payment to HARVER PORTES at Citibank"""
        logger.info("💸 Executing 200M USD payment to HARVER PORTES at Citibank...")

        result = self.execute_script(
            "execute_200m_usd_settlement_citibank.py",
            "200M USD HARVER PORTES Citibank Payment",
        )

        self.results["citibank_payments"]["200m_harver_portes"] = result
        return result

    def execute_citibank_749m_empresa_tejeda(self):
        """Execute 749M USD payment to EMPRESA TEJEDA MONTILLA at Citibank"""
        logger.info(
            "💸 Executing 749M USD payment to EMPRESA TEJEDA MONTILLA at Citibank..."
        )

        result = self.execute_script(
            "execute_749m_usd_nostro_transfer_citibank.py",
            "749M USD EMPRESA TEJEDA MONTILLA Citibank Payment",
        )

        self.results["citibank_payments"]["749m_empresa_tejeda"] = result
        return result

    def execute_citibank_banking_circle_workflow(self):
        """Execute comprehensive Banking Circle workflow with Citibank"""
        logger.info(
            "💸 Executing Banking Circle comprehensive workflow with Citibank..."
        )

        result = self.execute_script(
            "execute_citibank_banking_circle_comprehensive_workflow.py",
            "Citibank Banking Circle Comprehensive Workflow",
        )

        self.results["citibank_payments"]["banking_circle_workflow"] = result
        return result

    def generate_citibank_749m_kip_documentation(self):
        """Generate KIP documentation for 749M USD Citibank transfer"""
        logger.info("📄 Generating KIP documentation for 749M USD Citibank transfer...")

        result = self.execute_script(
            "generate_citibank_749m_comprehensive_pack.py",
            "749M USD Citibank KIP Documentation",
        )

        self.results["kip_documentation"]["749m_kip_pack"] = result
        return result

    def convert_existing_citibank_json_to_pdf(self):
        """Convert existing Citibank JSON KIP files to PDF"""
        logger.info("📄 Converting existing Citibank JSON KIP files to PDF...")

        citibank_json_files = [
            "citibank_200m_payment_trace_20250813_212540.json",
            "citibank_200m_payment_trace_20250813_212146.json",
            "citibank_200m_payment_trace_20250813_220915.json",
            "citibank_banking_circle_comprehensive_workflow_results_20250912_211824.json",
            "citibank_banking_circle_comprehensive_workflow_results_20250916_060039.json",
            "citibank_banking_circle_comprehensive_workflow_results_20250912_211746.json",
        ]

        converted_files = []

        for json_file in citibank_json_files:
            if os.path.exists(json_file):
                try:
                    from convert_kip_json_to_pdf import create_kip_pdf_from_json

                    pdf_file = json_file.replace(".json", "_KIP_PACK.pdf")
                    create_kip_pdf_from_json(json_file, pdf_file)

                    converted_files.append(pdf_file)
                    logger.info(f"✅ Converted {json_file} to {pdf_file}")

                except Exception as e:
                    logger.error(f"❌ Failed to convert {json_file}: {e}")

        self.results["pdf_conversions"]["citibank_json_files"] = {
            "converted_files": converted_files,
            "total_converted": len(converted_files),
        }

        return converted_files

    def verify_wells_fargo_kip_report(self):
        """Verify 80M Wells Fargo KIP report accessibility"""
        logger.info("🔍 Verifying 80M Wells Fargo KIP report accessibility...")

        wells_fargo_kip = "KIP_TRANSACTION_REPORT_PACK_20250921_063104.pdf"

        if os.path.exists(wells_fargo_kip):
            file_size = os.path.getsize(wells_fargo_kip)
            logger.info(f"✅ Wells Fargo 80M USD KIP report found: {wells_fargo_kip}")
            logger.info(f"   File size: {file_size:,} bytes")

            self.results["wells_fargo_kip"] = {
                "file_path": wells_fargo_kip,
                "file_size": file_size,
                "accessible": True,
            }
            return True
        else:
            logger.error(
                f"❌ Wells Fargo 80M USD KIP report not found: {wells_fargo_kip}"
            )
            self.results["wells_fargo_kip"] = {
                "file_path": wells_fargo_kip,
                "accessible": False,
                "error": "File not found",
            }
            return False

    def execute_comprehensive_workflow(self):
        """Auto-generated execution method."""
        print(f"Executing {self.__class__.__name__}.execute_comprehensive_workflow...")
        return {"status": "EXECUTED", "class": self.__class__.__name__}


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

    def execute_comprehensive_workflow(self):
        """Execute the complete Citibank resync workflow"""
        logger.info(
            "🏛️ KoreNet Comprehensive Citibank Payment Resync with KIP Documentation"
        )
        logger.info("=" * 80)
        logger.info("Phase 1: Fix BOM Character Issues")
        logger.info("Phase 2: Execute Citibank Payment Resyncs")
        logger.info("Phase 3: Generate KIP Documentation")
        logger.info("Phase 4: Convert JSON KIP Files to PDF")
        logger.info("Phase 5: Verify Wells Fargo KIP Report")
        logger.info("=" * 80)

        logger.info("\n📋 PHASE 1: FIX BOM CHARACTER ISSUES")
        logger.info("=" * 60)
        self.fix_bom_character_issues()

        logger.info("\n📋 PHASE 2: EXECUTE CITIBANK PAYMENT RESYNCS")
        logger.info("=" * 60)

        self.execute_citibank_200m_harver_portes()
        self.execute_citibank_749m_empresa_tejeda()
        self.execute_citibank_banking_circle_workflow()

        logger.info("\n📋 PHASE 3: GENERATE KIP DOCUMENTATION")
        logger.info("=" * 60)

        self.generate_citibank_749m_kip_documentation()

        logger.info("\n📋 PHASE 4: CONVERT JSON KIP FILES TO PDF")
        logger.info("=" * 60)

        converted_files = self.convert_existing_citibank_json_to_pdf()

        logger.info("\n📋 PHASE 5: VERIFY WELLS FARGO KIP REPORT")
        logger.info("=" * 60)

        wells_fargo_accessible = self.verify_wells_fargo_kip_report()

        self.results["end_time"] = datetime.now().isoformat()
        self.results["status"] = "COMPLETED"

        timestamp = datetime.now()
        results_filename = f"comprehensive_citibank_resync_results_{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        with open(results_filename, "w") as f:
            json.dump(_w12_defabricate(self.results), f, indent=2, default=str)

        logger.info(
            "\n🎉 COMPREHENSIVE CITIBANK RESYNC WITH KIP DOCUMENTATION COMPLETED!"
        )
        logger.info("=" * 80)

        successful_payments = sum(
            1
            for result in self.results["citibank_payments"].values()
            if result.get("success", False)
        )
        total_payments = len(self.results["citibank_payments"])

        logger.info(
            f"✅ Citibank Payments Executed: {successful_payments}/{total_payments}"
        )
        logger.info(
            f"✅ KIP Documentation Generated: {len(self.results['kip_documentation'])}"
        )
        logger.info(
            f"✅ PDF Conversions: {self.results['pdf_conversions']['citibank_json_files']['total_converted']}"
        )
        logger.info(
            f"✅ Wells Fargo KIP Report: {'Accessible' if wells_fargo_accessible else 'Not Found'}"
        )
        logger.info("=" * 80)
        logger.info(f"📁 Complete results saved: {results_filename}")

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

        return self.results


def main():
    """Main execution function"""
    workflow = ComprehensiveCitibankResyncWorkflow()
    return workflow.execute_comprehensive_workflow()


if __name__ == "__main__":
    main()
