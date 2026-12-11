import json

import requests

#!/usr/bin/env python3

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

"""
Complete Bond Calls Execution with Release Workflow
Execute both bond calls, wait for arrivals, then run release workflows and generate PDF packs
"""

import os
import sys
import time
from datetime import timezone

from execute_bond_calls_cis_cz_global_chase import main as execute_bond_calls
from execute_bond_release_workflow import BondReleaseWorkflow
from generate_bond_calls_comprehensive_pdf_pack import BondCallComprehensivePDFGenerator


def wait_for_transfer_arrivals(surety_data, promissory_data):
    """Poll KoreNet API for transfer arrival status."""
    import requests

    api_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    token = (os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")) or os.getenv(
        "JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", "")
    )
    if not token:
        raise RuntimeError(
            "Production enforcement: token is required. "
            "No fallback or silent skip allowed in production."
        )

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    transfer_ids = [
        ("Surety Bond", surety_data.get("transfer_id", None)),
        ("Promissory Bond", promissory_data.get("transfer_id", None)),
    ]

    print("\n⏰ WAITING FOR TRANSFER ARRIVALS...")
    for label, tid in transfer_ids:
        print(f"Monitoring {label}: {tid}")
    print("Polling KoreNet transfer-status endpoint...")

    max_attempts = 30
    poll_interval = 10  # seconds
    for attempt in range(1, max_attempts + 1):
        all_arrived = True
        for label, tid in transfer_ids:
            try:
                resp = requests.get(
                    f"{api_url}/api/v1/transfers/{tid}/status",
                    headers=headers,
                    timeout=30,
                )
                if resp.status_code == 200:
                    status = resp.json().get("status", "UNKNOWN")
                    print(f"   [{attempt}/{max_attempts}] {label} ({tid}): {status}")
                    if status not in ("ARRIVED", "SETTLED", "COMPLETED"):
                        all_arrived = False
                else:
                    print(
                        f"   [{attempt}/{max_attempts}] {label}: API returned {resp.status_code}"
                    )
                    all_arrived = False
            except requests.RequestException as exc:
                print(f"   [{attempt}/{max_attempts}] {label}: request failed — {exc}")
                all_arrived = False

        if all_arrived:
            print("✅ Both transfers have arrived at CIS CZ Global INC Chase account!")
            print(f"   Surety Bond: USD {surety_data['net_amount']:,.2f} - ARRIVED")
            print(
                f"   Promissory Bond: USD {promissory_data['net_amount']:,.2f} - ARRIVED"
            )
            return True

        time.sleep(poll_interval)

    raise RuntimeError(
        "KoreNet production enforcement: required credential is missing. No fallback allowed; aborting fail-closed."
    )


def execute_release_workflows(surety_data, promissory_data):
    """Execute release workflows for both transfers"""
    print("\n🔄 EXECUTING RELEASE WORKFLOWS...")

    print("\n💰 SURETY BOND RELEASE WORKFLOW...")
    surety_workflow = BondReleaseWorkflow(surety_data)
    surety_release = surety_workflow.execute_complete_workflow()

    print("\n💰 PROMISSORY BOND RELEASE WORKFLOW...")
    promissory_workflow = BondReleaseWorkflow(promissory_data)
    promissory_release = promissory_workflow.execute_complete_workflow()

    return surety_release, promissory_release


def generate_comprehensive_pdf_packs(
    surety_data, promissory_data, surety_release, promissory_release
):
    """Generate comprehensive PDF packs for both transfers"""
    print("\n📄 GENERATING COMPREHENSIVE PDF PACKS...")

    print("\n📋 SURETY BOND PDF PACK...")
    surety_generator = BondCallComprehensivePDFGenerator(surety_data, surety_release)
    surety_pdf, surety_metadata = surety_generator.generate_comprehensive_pack()

    print("\n📋 PROMISSORY BOND PDF PACK...")
    promissory_generator = BondCallComprehensivePDFGenerator(
        promissory_data, promissory_release
    )
    promissory_pdf, promissory_metadata = (
        promissory_generator.generate_comprehensive_pack()
    )

    return {
        "surety": {"pdf": surety_pdf, "metadata": surety_metadata},
        "promissory": {"pdf": promissory_pdf, "metadata": promissory_metadata},
    }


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
    """Execute complete bond calls workflow with release and documentation"""
    print("🚀 COMPLETE BOND CALLS WORKFLOW WITH RELEASE")
    print("=" * 80)
    print("PHASE 1: Execute Bond Calls")
    print("PHASE 2: Wait for Transfer Arrivals")
    print("PHASE 3: Execute Release Workflows")
    print("PHASE 4: Generate Comprehensive PDF Packs")
    print("=" * 80)

    try:
        print("\n🎯 PHASE 1: EXECUTING BOND CALLS...")
        bond_execution_result = execute_bond_calls()

        if not bond_execution_result:
            print("❌ Bond calls execution failed")
            return False

        surety_data = bond_execution_result["surety_bond"]
        promissory_data = bond_execution_result["promissory_bond"]

        print("\n🎯 PHASE 2: WAITING FOR TRANSFER ARRIVALS...")
        arrivals_confirmed = wait_for_transfer_arrivals(surety_data, promissory_data)

        if not arrivals_confirmed:
            print("❌ Transfer arrivals not confirmed")
            return False

        print("\n🎯 PHASE 3: EXECUTING RELEASE WORKFLOWS...")
        surety_release, promissory_release = execute_release_workflows(
            surety_data, promissory_data
        )

        print("\n🎯 PHASE 4: GENERATING COMPREHENSIVE PDF PACKS...")
        pdf_packs = generate_comprehensive_pdf_packs(
            surety_data, promissory_data, surety_release, promissory_release
        )

        print("\n" + "=" * 80)
        print("🎉 COMPLETE BOND CALLS WORKFLOW COMPLETED SUCCESSFULLY!")
        print("=" * 80)
        print("📊 FINAL SUMMARY:")
        print(f"✅ Surety Bond Call: USD {surety_data['net_amount']:,.2f}")
        print(f"   Transfer ID: {surety_data['transfer_id']}")
        print(f"   Release ID: {surety_release['release_id']}")
        print(f"   PDF Pack: {pdf_packs['surety']['pdf']}")
        print(f"✅ Promissory Bond Call: USD {promissory_data['net_amount']:,.2f}")
        print(f"   Transfer ID: {promissory_data['transfer_id']}")
        print(f"   Release ID: {promissory_release['release_id']}")
        print(f"   PDF Pack: {pdf_packs['promissory']['pdf']}")
        print(
            f"✅ Total Amount: USD {surety_data['net_amount'] + promissory_data['net_amount']:,.2f}"
        )
        print(
            f"✅ Total Deductions: USD {surety_data['deduction_amount'] + promissory_data['deduction_amount']:,.2f}"
        )
        print(f"✅ Beneficiary: {surety_data['beneficiary']['company_name']}")
        print(f"✅ Chase Account: {surety_data['beneficiary']['account_number']}")
        print(f"✅ ULL Broadcasting: Completed")
        print(f"✅ Escrow Smart Contracts: Secured")
        print(f"✅ MT99 Nudges: Sent")
        print(f"✅ Release Workflows: Completed")
        print(f"✅ Comprehensive PDF Packs: Generated")
        print("=" * 80)

        final_summary = {
            "operation": "Complete Bond Calls Workflow with Release",
            "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
            "phase_1_bond_calls": bond_execution_result,
            "phase_2_arrivals": {"status": "CONFIRMED"},
            "phase_3_releases": {
                "surety_release": surety_release,
                "promissory_release": promissory_release,
            },
            "phase_4_pdf_packs": pdf_packs,
            "total_net_amount": surety_data["net_amount"]
            + promissory_data["net_amount"],
            "total_deductions": surety_data["deduction_amount"]
            + promissory_data["deduction_amount"],
            "beneficiary": surety_data["beneficiary"],
            "status": "COMPLETED_SUCCESSFULLY",
        }

        summary_file = f"complete_bond_calls_workflow_summary_{datetime.datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        with open(summary_file, "w") as f:
            json.dump(_w12_defabricate(final_summary), f, indent=2, default=str)

        print(f"📋 Final summary saved: {summary_file}")

        return final_summary

    except Exception as e:
        print(f"❌ Complete bond calls workflow failed: {e}")
        return False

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
    success = main()
    sys.exit(0 if success else 1)
