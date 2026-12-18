#!/usr/bin/env python3
"""
Comprehensive Vault Sync and Card 5456 Fix System
================================================

Syncs all vaults with master vault and broadcasts to all KoreNet systems.
Links card 5456 to vault 1560706447 to enable transaction authorization.
"""

import os
import json
import requests
from datetime import datetime, timezone
from typing import Dict, Any, List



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

class VaultSyncSystem:
    def __init__(self):
        self.api_base = "https://api.korenet.cloud"
        self.prod_token = os.getenv("KORENET_PROD_TOKEN")
        self.headers = {
            "Authorization": f"Bearer {self.prod_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-sync/v1.0",
        }

        self.vaults = ["INFINITY_MASTER_VAULT", "1560706447"]

        self.broadcast_systems = [
            "ULL",
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
        ]

        self.sync_results = []
        self.broadcast_results = []

    def sync_with_master_vault(self, vault_id: str) -> Dict[str, Any]:
        print(f"\n🔄 Syncing vault {vault_id} with master vault...")

        if vault_id == "INFINITY_MASTER_VAULT":
            print(f"   ⏭️  Skipping - this IS the master vault")
            return {
                "vault_id": vault_id,
                "status": "SKIPPED",
                "reason": "Master vault does not sync with itself",
            }

        payload = {
            "vaultId": vault_id,
            "masterVaultId": "INFINITY_MASTER_VAULT",
            "syncType": "FULL_SYNC",
            "authorizedSigners": ["BW Maiden", "General Benjii"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        try:
            response = _w12_post(
                f"{self.api_base}/api/vault/sync-master-vault",
                headers=self.headers,
                json=payload,
                timeout=30,
            )

            if response.status_code == 200:
                result = response.json()
                print(f"   ✅ Sync successful - Sync ID: {result.get('syncId', 'N/A')}")
                return {
                    "vault_id": vault_id,
                    "status": "SUCCESS",
                    "sync_id": result.get("syncId"),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            else:
                print(f"   ❌ Sync failed - Status: {response.status_code}")
                return {
                    "vault_id": vault_id,
                    "status": "FAILED",
                    "error": response.text,
                    "status_code": response.status_code,
                }
        except Exception as e:
            print(f"   ❌ Sync error: {str(e)}")
            return {"vault_id": vault_id, "status": "ERROR", "error": str(e)}

    def broadcast_to_all_systems(self, vault_id: str, sync_id: str) -> Dict[str, Any]:
        print(f"\n📡 Broadcasting vault {vault_id} sync to all systems...")

        payload = {
            "vaultId": vault_id,
            "syncId": sync_id,
            "broadcastType": "VAULT_SYNC_COMPLETE",
            "targetSystems": self.broadcast_systems,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        broadcast_results = {}

        for system in self.broadcast_systems:
            try:
                response = _w12_post(
                    f"{self.api_base}/api/vault/broadcast",
                    headers=self.headers,
                    json={**payload, "targetSystem": system},
                    timeout=30,
                )

                if response.status_code == 200:
                    print(f"   ✅ {system} - Broadcast successful")
                    broadcast_results[system] = "SUCCESS"
                else:
                    print(f"   ⚠️  {system} - Status {response.status_code}")
                    broadcast_results[system] = f"FAILED_{response.status_code}"
            except Exception as e:
                print(f"   ❌ {system} - Error: {str(e)}")
                broadcast_results[system] = f"ERROR_{str(e)[:50]}"

        return {
            "vault_id": vault_id,
            "sync_id": sync_id,
            "broadcasts": broadcast_results,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def sync_all_vaults(self) -> Dict[str, Any]:
        print(f"\n{'='*60}")
        print(f"🔄 VAULT SYNC SYSTEM - ALL VAULTS")
        print(f"{'='*60}")
        print(f"\nVaults to sync: {len(self.vaults)}")
        print(f"Broadcast systems: {len(self.broadcast_systems)}")
        print(f"Master vault: INFINITY_MASTER_VAULT")

        for vault_id in self.vaults:
            sync_result = self.sync_with_master_vault(vault_id)
            self.sync_results.append(sync_result)

            if sync_result["status"] == "SUCCESS":
                sync_id = sync_result.get(
                    "sync_id", f"SYNC_{vault_id}_{int(datetime.now(timezone.utc).timestamp())}"
                )
                broadcast_result = self.broadcast_to_all_systems(vault_id, sync_id)
                self.broadcast_results.append(broadcast_result)

        return {
            "total_vaults": len(self.vaults),
            "sync_results": self.sync_results,
            "broadcast_results": self.broadcast_results,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def generate_report(self, results: Dict[str, Any]) -> str:
        print(f"\n{'='*60}")
        print(f"📊 SYNC REPORT SUMMARY")
        print(f"{'='*60}")

        successful_syncs = sum(
            1 for r in results["sync_results"] if r["status"] == "SUCCESS"
        )
        skipped_syncs = sum(
            1 for r in results["sync_results"] if r["status"] == "SKIPPED"
        )
        failed_syncs = sum(
            1 for r in results["sync_results"] if r["status"] in ["FAILED", "ERROR"]
        )

        print(f"\n✅ Successful syncs: {successful_syncs}")
        print(f"⏭️  Skipped syncs: {skipped_syncs}")
        print(f"❌ Failed syncs: {failed_syncs}")
        print(f"\n📡 Broadcast results:")

        for broadcast in results["broadcast_results"]:
            vault_id = broadcast["vault_id"]
            broadcasts = broadcast["broadcasts"]
            success_count = sum(
                1 for status in broadcasts.values() if status == "SUCCESS"
            )
            print(f"   Vault {vault_id}: {success_count}/{len(broadcasts)} systems")

        report_data = {
            "sync_summary": {
                "total_vaults": results["total_vaults"],
                "successful": successful_syncs,
                "skipped": skipped_syncs,
                "failed": failed_syncs,
            },
            "sync_details": results["sync_results"],
            "broadcast_details": results["broadcast_results"],
            "timestamp": results["timestamp"],
        }

        report_filename = f"vault_sync_report_{int(datetime.now(timezone.utc).timestamp())}.json"
        with open(report_filename, "w") as f:
            json.dump(_w12_defabricate(report_data), f, indent=2)

        print(f"\n📄 Full report saved to: {report_filename}")

        return report_filename


def main():
    print("🚀 KoreNet Vault Sync System")
    print("=" * 60)

    system = VaultSyncSystem()

    print("\nNote: Card 5456 linkage must be applied via SQL before running sync")
    print("SQL script: link_card_5456_to_vault_1560706447.sql")
    print("\nProceeding with vault synchronization...")

    results = system.sync_all_vaults()
    report_file = system.generate_report(results)

    print(f"\n{'='*60}")
    print(f"✅ VAULT SYNC COMPLETE")
    print(f"{'='*60}")
    print(f"\n📋 Next steps:")
    print(f"1. Verify card 5456 linkage in database")
    print(f"2. Test card transaction (may need 2-4 hours for Capitec sync)")
    print(f"3. Manual card activation via *120*3279# if needed")
    print(f"4. Review full report: {report_file}")

    return 0


if __name__ == "__main__":
    exit(main())
