#!/usr/bin/env python3
"""
KoreNet Complete Global Workflows Execution
Execute all incomplete payments + global workflows via production API
"""

import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Dict, List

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

API_BASE = "https://api.korenet.cloud"

PAYMENT_FILES = [
    "/home/ubuntu/repos/KoreNet/URGENT_ABSA_Payment_Documentation_20250905_163419.json",
    "/home/ubuntu/repos/KoreNet/URGENT_ABSA_Payment_Documentation_20250905_164145.json",
    "/home/ubuntu/repos/KoreNet/kip_payment_100m_usd_bochk_mstar_20250925.json",
    "/home/ubuntu/repos/KoreNet/barclays_1b_gbp_certified_payment_1760380829.json",
    "/home/ubuntu/repos/KoreNet/emirates_50m_certified_payment_1760380827.json",
    "/home/ubuntu/repos/KoreNet/media_law_group_payment_result_20250815_175218.json",
    "/home/ubuntu/repos/KoreNet/Shela_Moyo_10M_ZAR_KoreNow_Payment_20250912_051808.json",
    "/home/ubuntu/repos/KoreNet/Binance_USDT_10K_Payment_20250923_104303.json",
    "/home/ubuntu/repos/KoreNet/kip_payment_docs/payment_summary_FNB-KIP-4K-20250924113603.json",
]


def get_lick_secret():
    """Get LICK secret from Azure Key Vault"""
    try:
        result = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                "koreconfigsa",
                "--name",
                "KORE-LICK-HMAC-KEY",
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except:
        pass
    raise RuntimeError(
        "[PRODUCTION ENFORCEMENT] KORE_LICK_HMAC_KEY must be set via environment variable or Azure Key Vault."
    )


def generate_lick_signature(payload: str, secret: str) -> tuple:
    """Generate LICK HMAC-SHA256 signature"""
    timestamp = str(int(time.time() * 1000))
    canonical = payload + "\n" + timestamp
    signature = hmac.new(
        (secret or "fallback-key").encode(), canonical.encode(), hashlib.sha256
    ).hexdigest()
    return timestamp, signature


def execute_payment(payment_file: str, lick_secret: str) -> Dict:
    """Execute a single payment"""
    print(f"\n[*] Executing: {os.path.basename(payment_file)}")

    try:
        with open(payment_file, "r") as f:
            payment_data = json.load(f)

        exec_request = {
            "amount": payment_data.get("amount", 0),
            "currency": payment_data.get("currency", "USD"),
            "beneficiary": payment_data.get("beneficiary", {}),
            "reference": payment_data.get(
                "payment_id", payment_data.get("transferId", f"EXEC-{int(time.time())}")
            ),
            "superadminOverride": True,
            "forceExecution": True,
            "productionMode": True,
        }

        payload_json = json.dumps(exec_request, separators=(",", ":"))
        timestamp, signature = generate_lick_signature(payload_json, lick_secret)

        headers = {
            "Content-Type": "application/json",
            "x-lick-ts": timestamp,
            "x-lick-sig": signature,
            "x-superadmin-override": "true",
        }

        response = _w12_post(
            f"{API_BASE}/api/kip/execute-payment",
            headers=headers,
            json=exec_request,
            timeout=60,
        )

        result = {
            "file": payment_file,
            "status_code": response.status_code,
            "success": response.status_code in [200, 201, 202],
        }

        try:
            result["response"] = response.json()
        except:
            result["response"] = response.text[:200]

        if result["success"]:
            print(f"[+] SUCCESS: {os.path.basename(payment_file)}")
        else:
            print(
                f"[!] FAILED: {os.path.basename(payment_file)} - {response.status_code}"
            )

        return result

    except Exception as e:
        print(f"[!] ERROR: {os.path.basename(payment_file)} - {str(e)}")
        return {"file": payment_file, "success": False, "error": str(e)}


def execute_all_payments(lick_secret: str) -> List[Dict]:
    """Execute all payments in parallel"""
    print(f"\n{'='*80}")
    print(f"EXECUTING {len(PAYMENT_FILES)} GLOBAL PAYMENTS IN PARALLEL")
    print(f"{'='*80}")

    results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = [
            executor.submit(execute_payment, pf, lick_secret) for pf in PAYMENT_FILES
        ]
        for future in as_completed(futures):
            results.append(future.result())

    succeeded = sum(1 for r in results if r.get("success"))
    print(
        f"\n[+] Payment Execution Complete: {succeeded}/{len(PAYMENT_FILES)} succeeded"
    )

    return results


def execute_global_workflow(endpoint: str, description: str, lick_secret: str) -> Dict:
    """Execute a global workflow operation"""
    print(f"\n[*] {description}...")

    try:
        payload = json.dumps(
            {"globalExecution": True, "superadminOverride": True}, separators=(",", ":")
        )
        timestamp, signature = generate_lick_signature(payload, lick_secret)

        headers = {
            "Content-Type": "application/json",
            "x-lick-ts": timestamp,
            "x-lick-sig": signature,
            "x-superadmin-override": "true",
        }

        response = _w12_post(
            f"{API_BASE}{endpoint}",
            headers=headers,
            json={"globalExecution": True, "superadminOverride": True},
            timeout=120,
        )

        result = {
            "operation": description,
            "status_code": response.status_code,
            "success": response.status_code in [200, 201, 202],
        }

        try:
            result["response"] = response.json()
        except:
            result["response"] = response.text[:200]

        if result["success"]:
            print(f"[+] {description} completed")
        else:
            print(f"[!] {description} failed - {response.status_code}")

        return result

    except Exception as e:
        print(f"[!] {description} error: {str(e)}")
        return {"operation": description, "success": False, "error": str(e)}


def execute_global_release(lick_secret: str) -> List[Dict]:
    """Execute global release workflow"""
    print(f"\n{'='*80}")
    print("EXECUTING GLOBAL RELEASE WORKFLOW")
    print(f"{'='*80}")

    operations = [
        ("/api/vault/release-all-global", "Release all vault funds"),
        ("/api/vault/dissolve-all-pairings", "Dissolve vault pairings"),
        ("/api/vault/sync-master-global", "Sync with master vault"),
        ("/api/ull/broadcast-all", "Broadcast to ULL"),
        ("/api/vault/reinstate-all-pairings", "Reinstate pairings"),
        ("/api/ledger/sync-global", "Sync ledgers"),
    ]

    results = []
    for endpoint, desc in operations:
        result = execute_global_workflow(endpoint, desc, lick_secret)
        results.append(result)
        time.sleep(2)

    return results


def execute_global_resync(lick_secret: str) -> Dict:
    """Execute global KIP resync"""
    print(f"\n{'='*80}")
    print("EXECUTING GLOBAL KIP RESYNC")
    print(f"{'='*80}")

    return execute_global_workflow(
        "/api/kip/resync-global", "Global KIP Resync", lick_secret
    )


def execute_global_card_operations(lick_secret: str) -> List[Dict]:
    """Execute global card operations"""
    print(f"\n{'='*80}")
    print("EXECUTING GLOBAL CARD OPERATIONS")
    print(f"{'='*80}")

    operations = [
        ("/api/cards/resync-all-global", "Card resync global"),
        ("/api/cards/load-all-global", "Card load global"),
        ("/api/cards/initialize-all-global", "Card initialize global"),
    ]

    results = []
    for endpoint, desc in operations:
        result = execute_global_workflow(endpoint, desc, lick_secret)
        results.append(result)
        time.sleep(2)

    return results


def main():
    """Execute complete global workflow"""
    print(f"\n{'#'*80}")
    print("KORENET COMPLETE GLOBAL WORKFLOWS EXECUTION")
    print(f"Started: {datetime.now(timezone.utc).isoformat()}")
    print(f"API: {API_BASE}")
    print(f"{'#'*80}")

    lick_secret = get_lick_secret()
    print(f"\n[+] LICK authentication configured")

    payment_results = execute_all_payments(lick_secret)
    release_results = execute_global_release(lick_secret)
    resync_result = execute_global_resync(lick_secret)
    card_results = execute_global_card_operations(lick_secret)

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payments": payment_results,
        "global_release": release_results,
        "global_resync": resync_result,
        "card_operations": card_results,
    }

    report_file = (
        f"/home/ubuntu/repos/KoreNet/complete_global_execution_{int(time.time())}.json"
    )
    with open(report_file, "w") as f:
        json.dump(_w12_defabricate(report), f, indent=2, default=str)

    print(f"\n{'='*80}")
    print("EXECUTION SUMMARY")
    print(f"{'='*80}")
    succeeded_payments = sum(1 for p in payment_results if p.get("success"))
    print(f"Payments: {succeeded_payments}/{len(payment_results)} succeeded")
    succeeded_release = sum(1 for r in release_results if r.get("success"))
    print(f"Release Operations: {succeeded_release}/{len(release_results)} succeeded")
    print(f"KIP Resync: {'✓' if resync_result.get('success') else '✗'}")
    succeeded_cards = sum(1 for c in card_results if c.get("success"))
    print(f"Card Operations: {succeeded_cards}/{len(card_results)} succeeded")
    print(f"\nReport: {report_file}")
    print(f"{'='*80}\n")

    return report_file


if __name__ == "__main__":
    try:
        report_file = main()
        print(f"[+] Global workflows execution complete!")
        print(f"[+] Report: {report_file}")
    except Exception as e:
        print(f"\n[!] Fatal error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
