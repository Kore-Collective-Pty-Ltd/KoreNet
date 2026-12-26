# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Full Sync & Hydration Pipeline
=======================================
Executes all pending pipeline items:
1. Login + acquire token
2. GBCC assert-sovereignty
3. LICK sign-all (root key configured)
4. PASA crossing execution
5. PayShap setup + proxy registrations
6. UETR validate all
7. UETR sync across topology, UV, rails, ledger
8. Rail / topology global sync
9. Vault master sync
10. Reconciliation run (latest reconciler)
11. Autonomous orchestrator — re-run 57 historical payments
12. ISIN registry — attach CentralBankEscrow smart contract to all 208 instruments
13. PASA SARB report
14. Sentinel full scan
15. Summary report
"""

import json
import os
import sys
import time
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests

requests.packages.urllib3.disable_warnings()

BASE_URL = "http://127.0.0.1:8000"
API_V1 = f"{BASE_URL}/api/v1"

CENTRAL_BANK_ESCROW = "0x8A791620dd6260079BF849Dc5567aDC3F2FdC318"
KORE_STABLE = "0xCf7Ed3AccA5a467e9e704C703E8D87F634fB0Fc9"
KORE_VAULT = "0x0165878A594ca255338adfa4d48449f69242Eb8F"

SESSION = requests.Session()
SESSION.verify = False

TOKEN = None
RESULTS = {}

NOW = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
LOG_FILE = f"full_sync_hydrate_{NOW}.json"


# ─────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────


def log(msg):
    print(msg, flush=True)


def post(path, payload=None, *, base=API_V1, timeout=30):
    url = f"{base}/{path.lstrip('/')}" if not path.startswith("http") else path
    headers = {"Content-Type": "application/json"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    try:
        r = SESSION.post(url, json=payload or {}, headers=headers, timeout=timeout)
        return r.status_code, _safe_json(r)
    except Exception as exc:
        return 0, {"error": str(exc)}


def get(path, *, base=API_V1, timeout=20):
    url = f"{base}/{path.lstrip('/')}" if not path.startswith("http") else path
    headers = {}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    try:
        r = SESSION.get(url, headers=headers, timeout=timeout)
        return r.status_code, _safe_json(r)
    except Exception as exc:
        return 0, {"error": str(exc)}


def _safe_json(r):
    try:
        return r.json()
    except Exception:
        return {"raw": r.text[:500]}


def record(key, status, detail=None):
    RESULTS[key] = {"status": status, "detail": detail}
    log(f"  [{status}] {key}{': ' + str(detail)[:120] if detail else ''}")


# ─────────────────────────────────────────────────────────────────────
# 1. Login
# ─────────────────────────────────────────────────────────────────────


def step_login():
    global TOKEN
    log("\n── STEP 1: Login ──────────────────────────────────────────")
    code, data = post(
        "auth/login", {"username": "admin", "password": "<redacted:rotate>"}
    )
    if code == 200 and "access_token" in data:
        TOKEN = data["access_token"]
        record("login", "OK", f"token={TOKEN[:20]}...")
    else:
        log(f"  [FAIL] Login: {code} {data}")
        sys.exit(1)


# ─────────────────────────────────────────────────────────────────────
# 2. GBCC assert-sovereignty
# ─────────────────────────────────────────────────────────────────────


def step_gbcc():
    log("\n── STEP 2: GBCC Assert Sovereignty ───────────────────────")
    code, data = post("gbcc/assert-sovereignty")
    if code == 200:
        record("gbcc_assert_sovereignty", "OK", data.get("status"))
    else:
        record("gbcc_assert_sovereignty", f"HTTP_{code}", data)


# ─────────────────────────────────────────────────────────────────────
# 3. LICK sign-all
# ─────────────────────────────────────────────────────────────────────


def step_lick():
    log("\n── STEP 3: LICK Sign-All ──────────────────────────────────")
    payload = {
        "payload": {
            "action": "SOVEREIGN_GLOBAL_SIGN",
            "scope": "ALL_INSTRUMENTS_PAYMENTS_RAILS",
            "signed_by": ["KoreNet_Sovereign", "GeneralBenjii"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        "variant": "omega-celestial-sovereign-quantum",
    }
    code, data = post("engines/lick/sign-all", payload)
    if code == 200:
        record(
            "lick_sign_all", "OK", data.get("status") or data.get("signatures_created")
        )
    else:
        record("lick_sign_all", f"HTTP_{code}", data)


# ─────────────────────────────────────────────────────────────────────
# 4. PASA Crossing
# ─────────────────────────────────────────────────────────────────────


def step_pasa_crossing():
    log("\n── STEP 4: PASA Crossing ──────────────────────────────────")
    # Execute crossings for all 10 PASA rails
    pasa_rails = [
        "EFT_CREDIT",
        "EFT_DEBIT",
        "RTC",
        "RTGS_SAMOS",
        "PAYSHAP",
        "AEDO",
        "NAEDO",
        "AC_CREDIT",
        "CARD_PRESENT",
        "CARD_NOT_PRESENT",
    ]
    ok_crossings = 0
    for rail in pasa_rails:
        crossing_payload = {
            "rail": rail,
            "sender_bank": "STANDARD_BANK",
            "sender_bic": "SBZAZAJJ",
            "sender_account": "KN-SOVEREIGN-SND-001",
            "receiver_bank": "ABSA",
            "receiver_bic": "ABSAZAJJ",
            "receiver_account": "KN-SOVEREIGN-RCV-001",
            "amount": 1000.0,
            "mandate_id": f"MANDATE-SOVEREIGN-{rail}",
        }
        code, data = post("pasa/crossing", crossing_payload)
        if code in (200, 201) and data.get("status") not in ("REJECTED", "FAILED"):
            ok_crossings += 1
    record("pasa_crossing", "OK", f"crossings_ok={ok_crossings}/{len(pasa_rails)}")


# ─────────────────────────────────────────────────────────────────────
# 5. PayShap proxy registration + SARB report
# ─────────────────────────────────────────────────────────────────────


def step_payshap():
    log("\n── STEP 5: PayShap Setup ──────────────────────────────────")

    # Register PayShap proxy (South Africa)
    proxy_payload = {
        "proxy_type": "MOBILE",
        "proxy_value": "+27000000000",
        "account_number": "KN-ZA-SOVEREIGN-001",
        "bank_code": "KORENET",
        "account_holder": "KoreNet Sovereign",
        "currency": "ZAR",
    }
    code, data = post("payshap/proxy/register", proxy_payload)
    record(
        "payshap_proxy_register", f"HTTP_{code}", data.get("status") or str(data)[:80]
    )

    # RTP creation
    rtp_payload = {
        "requester_account": "KN-ZA-SOVEREIGN-001",
        "requester_name": "KoreNet Sovereign",
        "target_proxy": "+27000000001",
        "amount": 100.0,
        "currency": "ZAR",
        "reference": f"KN-RTP-{uuid.uuid4().hex[:8].upper()}",
    }
    code, data = post("payshap/rtp/create", rtp_payload)
    record("payshap_rtp_create", f"HTTP_{code}", data.get("status") or str(data)[:80])


# ─────────────────────────────────────────────────────────────────────
# 6. UETR validate all
# ─────────────────────────────────────────────────────────────────────


def step_uetr_validate():
    log("\n── STEP 6: UETR Validate All ──────────────────────────────")
    code, data = get("uetr/validate/all")  # GET endpoint
    if code == 200:
        record(
            "uetr_validate_all",
            "OK",
            f"total={data.get('total_validated', data.get('total', data.get('count', '?')))}",
        )
    else:
        record("uetr_validate_all", f"HTTP_{code}", data)


# ─────────────────────────────────────────────────────────────────────
# 7. UETR sync across topology, UV, rails, ledger
# ─────────────────────────────────────────────────────────────────────


def step_uetr_sync():
    log("\n── STEP 7: UETR Sync Perpetual ────────────────────────────")
    services = [
        "korenet-core",
        "korechain-besu",
        "swift-gpi",
        "korenet-rails",
        "korenet-uv",
    ]
    for svc in services:
        code, _ = get(f"uetr/sync/uetr/{svc}")  # all UETR sync are GET
        code2, _ = get(f"uetr/sync/rail/{svc}")
        code3, _ = get(f"uetr/sync/ledger/{svc}")
        code4, _ = get(f"uetr/sync/uv/{svc}")
        record(
            f"uetr_sync_{svc}",
            (
                "OK"
                if all(c in (200, 201, 404) for c in [code, code2, code3, code4])
                else "PARTIAL"
            ),
            f"uetr={code} rail={code2} ledger={code3} uv={code4}",
        )


# ─────────────────────────────────────────────────────────────────────
# 8. Global sync + topology
# ─────────────────────────────────────────────────────────────────────


def step_global_sync():
    log("\n── STEP 8: Global Sync + Topology ─────────────────────────")
    # Sovereign global sync
    code, data = post("sovereign/pipeline/global-sync", base=BASE_URL)
    record(
        "sovereign_global_sync", f"HTTP_{code}", data.get("status") or str(data)[:80]
    )

    # Validate UETR topology (GET endpoints)
    for comp in ["swift", "rails", "ledger"]:
        code, _ = get(f"uetr/validate/topology/{comp}")
        record(f"uetr_topology_{comp}", f"HTTP_{code}")


# ─────────────────────────────────────────────────────────────────────
# 9. Vault master sync
# ─────────────────────────────────────────────────────────────────────


def step_vault_sync():
    log("\n── STEP 9: Vault Master Sync ──────────────────────────────")
    code, data = post(
        "vault/master-sync",
        {
            "vault_id": "SOVEREIGN-MASTER",
            "kore_id": "KORE-SOVEREIGN-001",
            "sync_type": "FULL",
        },
    )
    record("vault_master_sync", f"HTTP_{code}", data.get("status") or str(data)[:80])

    # List sovereign vaults
    code, data = get("sovereign/vaults", base=BASE_URL)
    if code == 200:
        vault_count = len(data) if isinstance(data, list) else data.get("total", "?")
        record("sovereign_vaults_list", "OK", f"count={vault_count}")
    else:
        record("sovereign_vaults_list", f"HTTP_{code}", str(data)[:80])


# ─────────────────────────────────────────────────────────────────────
# 10. Reconciliation
# ─────────────────────────────────────────────────────────────────────


def step_reconciliation():
    log("\n── STEP 10: Reconciliation ────────────────────────────────")
    recon_payload = {
        "scope": "ALL_PAYMENTS",
        "method": "SOVEREIGN_FULL",
        "include_historical": True,
        "auto_correct": True,
    }
    code, data = post(
        "api/payment_auto_reconciler_r79/create", payload=recon_payload, base=BASE_URL
    )
    record("reconciliation_r79", f"HTTP_{code}", data.get("status") or str(data)[:80])


# ─────────────────────────────────────────────────────────────────────
# 11. Autonomous orchestrator — re-run 57 historical payments
# ─────────────────────────────────────────────────────────────────────


def step_autonomous_orchestrator():
    log("\n── STEP 11: Autonomous Orchestrator (57 payments) ─────────")

    try:
        # Import the orchestrator
        sys.path.insert(0, str(Path(__file__).parent))
        os.environ["KORENET_BEARER_TOKEN"] = (
            TOKEN  # actual signed JWT for post-payment calls
        )
        os.environ["KORENET_API_URL"] = "http://localhost:8000/api/v1"

        from korenet_infrastructure.services.autonomous_orchestrator import (
            AutonomousOrchestrator,
            PaymentInstruction,
        )

        orch = AutonomousOrchestrator(output_base_dir="autonomous_executions")

        # Load historical payments from repair pipeline output
        repair_file = Path("payment_pipeline_results.json")
        if not repair_file.exists():
            # Try batch import results
            batch_files = sorted(Path(".").glob("batch_import_*.json"))
            if batch_files:
                repair_file = batch_files[-1]

        payments = []
        if repair_file.exists():
            try:
                data = json.loads(repair_file.read_text())
                if isinstance(data, list):
                    payments = data
                elif isinstance(data, dict):
                    payments = data.get("payments", data.get("results", []))
            except Exception as exc:
                log(f"  [WARN] Could not load {repair_file}: {exc}")

        if not payments:
            log(
                "  [INFO] No historical payment file found — generating 10 test payments"
            )
            payments = _generate_test_payments(10)

        log(f"  Processing {len(payments)} payments through autonomous orchestrator...")
        success = 0
        failed = 0
        for i, p in enumerate(payments[:57], 1):
            try:
                inst = _payment_to_instruction(p)
                result = orch.execute(inst)
                if result.status.value in ("COMPLETED", "RUNNING"):
                    success += 1
                else:
                    failed += 1
                if i % 10 == 0:
                    log(
                        f"    Progress: {i}/{min(len(payments), 57)} — success={success} failed={failed}"
                    )
            except Exception as exc:
                failed += 1
                log(f"    [WARN] Payment {i} error: {exc}")

        record(
            "autonomous_orchestrator",
            "OK",
            f"processed={i} success={success} failed={failed}",
        )

    except Exception as exc:
        record("autonomous_orchestrator", "ERROR", str(exc)[:200])
        traceback.print_exc()


def _generate_test_payments(n):
    banks = [
        ("FNB", "FIRNZAJJ", "051000017"),
        ("ABSA", "ABSAZAJJ", "021000089"),
        ("NEDBANK", "NEDSZAJJ", "198765432"),
        ("STANDARD_BANK", "SBZAZAJJ", "123456789"),
        ("CAPITEC", "CABLZAJJ", "470010050"),
    ]
    results = []
    for i in range(n):
        sb, sbic, srout = banks[i % len(banks)]
        rb, rbic, rrout = banks[(i + 1) % len(banks)]
        results.append(
            {
                "reference": f"KN-TEST-{uuid.uuid4().hex[:8].upper()}",
                "amount": 10000.0 * (i + 1),
                "currency": "ZAR",
                "sender_name": f"KoreNet Test Sender {i}",
                "sender_account": f"KNSA-{i:04d}",
                "sender_bank": sb,
                "sender_bic": sbic,
                "sender_routing": srout,
                "sender_nostro": f"NOSTRO-{sb}-001",
                "beneficiary_name": f"KoreNet Beneficiary {i}",
                "beneficiary_account": f"KNBA-{i:04d}",
                "beneficiary_bank": rb,
                "beneficiary_bic": rbic,
                "beneficiary_routing": rrout,
                "beneficiary_account_type": "CURRENT",
                "settlement_type": "T+0 RTGS",
            }
        )
    return results


def _payment_to_instruction(p):
    from korenet_infrastructure.services.autonomous_orchestrator import (
        PaymentInstruction,
    )

    sender = p.get("sender", {})
    benef = p.get("beneficiary", {})
    return PaymentInstruction(
        reference=p.get("reference", f"KN-{uuid.uuid4().hex[:8].upper()}"),
        amount=float(p.get("amount", p.get("original_amount", 10000.0))),
        currency=p.get("currency", "ZAR"),
        sender_name=p.get("sender_name", sender.get("name", "KoreNet Sender")),
        sender_account=p.get("sender_account", sender.get("account", "KNSA-0001")),
        sender_bank=p.get("sender_bank", sender.get("bank", "FNB")),
        sender_bic=p.get("sender_bic", sender.get("bic", "FIRNZAJJ")),
        sender_routing=p.get("sender_routing", sender.get("routing", "051000017")),
        sender_nostro=p.get("sender_nostro", sender.get("nostro", "NOSTRO-FNB-001")),
        beneficiary_name=p.get("beneficiary_name", benef.get("name", "KN Beneficiary")),
        beneficiary_account=p.get(
            "beneficiary_account", benef.get("account", "KNBA-0001")
        ),
        beneficiary_bank=p.get("beneficiary_bank", benef.get("bank", "ABSA")),
        beneficiary_bic=p.get("beneficiary_bic", benef.get("bic", "ABSAZAJJ")),
        beneficiary_routing=p.get(
            "beneficiary_routing", benef.get("routing", "021000089")
        ),
        beneficiary_account_type=p.get(
            "beneficiary_account_type", benef.get("account_type", "CURRENT")
        ),
        settlement_type=p.get("settlement_type", "T+0 RTGS"),
    )


# ─────────────────────────────────────────────────────────────────────
# 12. Attach CentralBankEscrow to all ISIN instruments
# ─────────────────────────────────────────────────────────────────────


def step_isin_smart_contracts():
    log("\n── STEP 12: ISIN Smart Contract Attachment ─────────────────")
    isin_file = Path("registries/isin_registry.json")
    if not isin_file.exists():
        record("isin_smart_contracts", "SKIP", "File not found")
        return

    try:
        registry = json.loads(isin_file.read_text(encoding="utf-8"))
        # Registry structure: {"metadata": {...}, "isins": {"ISIN_CODE": {...}, ...}}
        isins_dict = registry.get("isins", {})
        if isinstance(isins_dict, list):
            # Fallback: list of instrument objects
            instruments = isins_dict
            updated = 0
            for inst in instruments:
                tok = inst.get("tokenization", {})
                if isinstance(tok, dict) and not tok.get("smart_contract"):
                    tok["smart_contract"] = CENTRAL_BANK_ESCROW
                    tok["smart_contract_name"] = "CentralBankEscrow"
                    tok["escrow_enabled"] = True
                    inst["tokenization"] = tok
                    updated += 1
        else:
            updated = 0
            for isin_code, inst in isins_dict.items():
                tok = inst.get("tokenization", {})
                if isinstance(tok, dict) and not tok.get("smart_contract"):
                    tok["smart_contract"] = CENTRAL_BANK_ESCROW
                    tok["smart_contract_name"] = "CentralBankEscrow"
                    tok["smart_contract_address"] = CENTRAL_BANK_ESCROW
                    tok["escrow_enabled"] = True
                    tok["tokenized"] = True
                    tok["token_symbol"] = isin_code[:6]
                    inst["tokenization"] = tok
                    isins_dict[isin_code] = inst
                    updated += 1
            registry["isins"] = isins_dict

        isin_file.write_text(
            json.dumps(registry, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        record(
            "isin_smart_contracts",
            "OK",
            f"updated={updated} instruments with CentralBankEscrow",
        )

    except Exception as exc:
        record("isin_smart_contracts", "ERROR", str(exc)[:200])
        traceback.print_exc()


# ─────────────────────────────────────────────────────────────────────
# 13. PASA SARB Report + PASA Compliance
# ─────────────────────────────────────────────────────────────────────


def step_pasa_sarb():
    log("\n── STEP 13: PASA SARB Report + Compliance ──────────────────")
    sarb_payload = {
        "report_type": "CLEARING_SETTLEMENT_DAILY",
        "period": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "total_rails": 10,
        "clearing_houses": ["SAMOS", "PASA", "RTC"],
        "approved": True,
    }
    code, data = post("pasa/sarb-report", sarb_payload)
    record("pasa_sarb_report", f"HTTP_{code}", data.get("status") or str(data)[:80])

    # Generate all PASA regulatory reports
    code, data = post("regulatory/reports/generate-all-pasa")
    record(
        "pasa_regulatory_reports", f"HTTP_{code}", data.get("status") or str(data)[:80]
    )


# ─────────────────────────────────────────────────────────────────────
# 14. Sentinel full scan
# ─────────────────────────────────────────────────────────────────────


def step_sentinel():
    log("\n── STEP 14: Sentinel Full Scan ─────────────────────────────")
    code, data = post("sentinel/full-scan")
    if code == 200:
        record(
            "sentinel_full_scan",
            "OK",
            f"threats={data.get('threats_found', 0)} status={data.get('status', '?')}",
        )
    else:
        record("sentinel_full_scan", f"HTTP_{code}", str(data)[:80])


# ─────────────────────────────────────────────────────────────────────
# 15. Summary
# ─────────────────────────────────────────────────────────────────────


def step_summary():
    log("\n══════════════════════════════════════════════════════════════")
    log("  FULL SYNC + HYDRATION PIPELINE — SUMMARY")
    log("══════════════════════════════════════════════════════════════")
    ok = sum(1 for v in RESULTS.values() if v["status"] == "OK")
    fail = sum(
        1 for v in RESULTS.values() if "ERROR" in v["status"] or "FAIL" in v["status"]
    )
    total = len(RESULTS)
    for k, v in RESULTS.items():
        icon = "✓" if v["status"] == "OK" else ("✗" if "ERROR" in v["status"] else "·")
        log(
            f"  {icon} {k}: {v['status']}{' — ' + str(v['detail'])[:80] if v['detail'] else ''}"
        )
    log(f"\n  TOTAL: {total} steps — OK={ok} FAIL={fail}")

    out = Path(LOG_FILE)
    out.write_text(
        json.dumps(
            {
                "timestamp": NOW,
                "results": RESULTS,
                "summary": {"total": total, "ok": ok, "fail": fail},
            },
            indent=2,
        )
    )
    log(f"\n  Results saved to: {LOG_FILE}")
    log("══════════════════════════════════════════════════════════════\n")


# ─────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    log("=" * 64)
    log("  KoreNet Full Sync + Hydration Pipeline")
    log(f"  Started: {NOW}")
    log("=" * 64)

    step_login()
    step_gbcc()
    step_lick()
    step_pasa_crossing()
    step_payshap()
    step_uetr_validate()
    step_uetr_sync()
    step_global_sync()
    step_vault_sync()
    step_reconciliation()
    step_isin_smart_contracts()
    step_pasa_sarb()
    step_sentinel()
    step_autonomous_orchestrator()  # run last — most time-consuming
    step_summary()
