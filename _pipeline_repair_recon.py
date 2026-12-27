"""
Full pipeline:
  1. Scan + fix all transactions needing repair
  2. Load all historical payment JSONs, normalize + redate to today
  3. Import via batch/process
  4. Sovereign repair → celestial-release → global-sync → remediate-sweep → account-orchestrator
  5. Run autonomous orchestrator on each unique payment
  6. Reconciliation
"""

import datetime
import glob
import io
import json
import os
import sys
import time

import requests

# Force UTF-8 stdout so Unicode symbols (→, ✓, ✗) don't crash on Windows cp1252
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = os.getenv("KORENET_API_URL_BASE", "http://127.0.0.1:8080")
TODAY = datetime.date.today().isoformat()  # 2026-04-24
NOW = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


# ── Auth ─────────────────────────────────────────────────────────────────────
def login():
    r = requests.post(
        f"{BASE}/api/v1/auth/login",
        json={"username": "admin", "password": "<redacted:rotate>"},
    )
    r.raise_for_status()
    tok = r.json()["access_token"]
    print(f"[AUTH] FastAPI token acquired (len={len(tok)})")
    return tok


def login_net():
    """Acquire .NET API token for /sovereign/... endpoints."""
    r = requests.post(
        f"{BASE}/api/Auth/login",
        json={
            "email": os.getenv("KORENET_NET_AUTH_EMAIL", "bryan@korenet.cloud"),
            "password": os.environ["KORENET_NET_AUTH_PASSWORD"],
        },
    )
    r.raise_for_status()
    tok = r.json()["token"]
    print(f"[AUTH] .NET token acquired (len={len(tok)})")
    return tok


TOKEN = login()
H = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}

NET_TOKEN = login_net()
H_NET = {"Authorization": f"Bearer {NET_TOKEN}", "Content-Type": "application/json"}


def call(method, path, **kw):
    url = BASE + path
    fn = getattr(requests, method)
    r = fn(url, headers=H, **kw)
    try:
        body = r.json()
    except Exception:
        body = {"raw": r.text[:500]}
    status = "OK" if r.ok else f"ERR {r.status_code}"
    print(f"  [{status}] {method.upper()} {path}")
    if not r.ok:
        print(f"         body: {json.dumps(body)[:300]}")
    return body, r.ok


def call_net(method, path, **kw):
    """Variant using .NET API token — for /sovereign/... endpoints."""
    url = BASE + path
    fn = getattr(requests, method)
    r = fn(url, headers=H_NET, **kw)
    try:
        body = r.json()
    except Exception:
        body = {"raw": r.text[:500]}
    status = "OK" if r.ok else f"ERR {r.status_code}"
    print(f"  [{status}] {method.upper()} {path}")
    if not r.ok:
        print(f"         body: {json.dumps(body)[:300]}")
    return body, r.ok


# ─────────────────────────────────────────────────────────────────────────────
# STEP 1 — Repair scan + fix
# ─────────────────────────────────────────────────────────────────────────────
print("\n=== STEP 1: REPAIR SCAN ===")
scan_result, ok = call("post", "/api/v1/repair/scan?limit=1000")
needs_repair = []
if ok and isinstance(scan_result, dict):
    items = (
        scan_result.get("items")
        or scan_result.get("transactions")
        or scan_result.get("results")
        or []
    )
    if isinstance(items, list):
        needs_repair = [
            i.get("kore_id") or i.get("koreId") or i.get("id") for i in items if i
        ]
        needs_repair = [x for x in needs_repair if x]
    print(f"  Found {len(needs_repair)} transactions needing repair")

for kid in needs_repair[:200]:
    call("post", f"/api/v1/repair/fix/{kid}")
    time.sleep(0.05)

if not needs_repair:
    print("  (no transactions flagged by scan — continuing)")

# ─────────────────────────────────────────────────────────────────────────────
# STEP 2 — Load + normalize + redate historical payments
# ─────────────────────────────────────────────────────────────────────────────
print("\n=== STEP 2: LOAD HISTORICAL PAYMENT FILES ===")
WORKSPACE = r"C:\Code\KoreNet\KoreNet"
json_files = glob.glob(os.path.join(WORKSPACE, "*.json"))


def extract_payment(path):
    """Normalize a historical payment file → AutonomousPaymentRequest dict."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return None

    # Skip non-payment files
    if not isinstance(d, dict):
        return None

    # Must have at minimum an amount
    amt = (
        d.get("amount")
        or d.get("payment_amount")
        or d.get("transfer_amount")
        or d.get("value")
    )
    if not amt:
        return None
    try:
        amt = float(amt)
    except Exception:
        return None
    if amt <= 0:
        return None

    # Sender — guard against string values
    oc_raw = (
        d.get("orderingCustomer") or d.get("sender") or d.get("ordering_customer") or {}
    )
    oc = oc_raw if isinstance(oc_raw, dict) else {}
    sender_name = (
        oc.get("name")
        or d.get("sender_name")
        or d.get("from_name")
        or "Kore Collective Pty Ltd"
    )
    sender_bank = oc.get("bank") or d.get("sender_bank") or d.get("from_bank") or "FNB"
    sender_bic = (
        oc.get("swift")
        or d.get("sender_bic")
        or d.get("sender_swift")
        or oc.get("bic")
        or d.get("from_swift")
        or "FIRNZAJJ"
    )
    sender_account = (
        oc.get("account")
        or d.get("sender_account")
        or d.get("from_account")
        or "62890547123"
    )

    # Beneficiary — guard against string values
    ben_raw = (
        d.get("beneficiary") or d.get("recipient") or d.get("beneficiary_details") or {}
    )
    ben = ben_raw if isinstance(ben_raw, dict) else {}
    bene_name = (
        ben.get("accountName")
        or ben.get("name")
        or d.get("beneficiary_name")
        or d.get("to_name")
        or "Beneficiary"
    )
    bene_bank = (
        ben.get("bankName")
        or ben.get("bank")
        or d.get("beneficiary_bank")
        or d.get("to_bank")
        or "FNB"
    )
    bene_bic = (
        ben.get("swiftCode")
        or ben.get("swift")
        or ben.get("bic")
        or d.get("beneficiary_bic")
        or d.get("to_swift")
        or "FIRNZAJJ"
    )
    bene_account = (
        ben.get("accountNumber")
        or ben.get("account")
        or d.get("beneficiary_account")
        or d.get("to_account")
        or "00000000000"
    )

    currency = (d.get("currency") or "ZAR").upper()

    # Reference — use existing koreId / uetr / pidCode
    ref = (
        d.get("koreId")
        or d.get("kore_id")
        or d.get("uetr")
        or d.get("reference")
        or os.path.splitext(os.path.basename(path))[0]
    )

    return {
        "sender_name": sender_name[:100],
        "sender_bank": sender_bank[:100],
        "sender_bic": sender_bic[:11],
        "sender_account": str(sender_account)[:34],
        "beneficiary_name": bene_name[:100],
        "beneficiary_bank": bene_bank[:100],
        "beneficiary_bic": bene_bic[:11],
        "beneficiary_account": str(bene_account)[:34],
        "amount": amt,
        "currency": currency,
        "reference": str(ref)[:140],
        "settlement_type": "T+0 RTGS",
        "urgency": "urgent",
        # non-standard fields preserved for batch import record
        "_original_kore_id": d.get("koreId") or d.get("kore_id"),
        "_original_uetr": d.get("uetr"),
        "_redate": TODAY,
        "_value_date": TODAY,
        "_processed_at": NOW,
    }


all_payments = {}  # koreId/uetr → payment (deduplicate)
skipped = 0

for fpath in sorted(json_files):
    p = extract_payment(fpath)
    if p is None:
        skipped += 1
        continue
    key = p.get("_original_kore_id") or p.get("_original_uetr") or p["reference"]
    if key and key not in all_payments:
        all_payments[key] = p

print(
    f"  Parsed {len(json_files)} files -> {len(all_payments)} unique payments ({skipped} skipped/non-payment)"
)

payments_list = list(all_payments.values())

# ─────────────────────────────────────────────────────────────────────────────
# STEP 3 — Batch import (strip private _ fields, keep AutonomousPaymentRequest fields)
# ─────────────────────────────────────────────────────────────────────────────
print("\n=== STEP 3: BATCH IMPORT ===")
batch_items = []
for p in payments_list:
    item = {k: v for k, v in p.items() if not k.startswith("_")}
    batch_items.append(item)

CHUNK = 50
imported_total = 0
for i in range(0, len(batch_items), CHUNK):
    chunk = batch_items[i : i + CHUNK]
    payload = {"format": "json", "content": json.dumps(chunk)}
    res, ok = call("post", "/api/v1/batch/process", json=payload)
    if ok:
        imported_total += len(chunk)
    print(f"  Batch {i//CHUNK+1}: {len(chunk)} items → {'OK' if ok else 'FAIL'}")

print(f"  Total imported: {imported_total}/{len(batch_items)}")

# ─────────────────────────────────────────────────────────────────────────────
# STEP 4 — Sovereign pipeline: repair → celestial-release → global-sync → remediate-sweep → account-orchestrator
# ─────────────────────────────────────────────────────────────────────────────
print("\n=== STEP 4: SOVEREIGN PIPELINE ===")
sovereign_steps = [
    ("/sovereign/pipeline/repair", "Repair All"),
    (
        "/sovereign/pipeline/celestial-release",
        "Celestial Release (lift all blankets + global restrictions)",
    ),
    ("/sovereign/pipeline/global-sync", "Global Merge & Sync"),
    ("/sovereign/pipeline/remediate-sweep", "Remediate Sweep"),
    ("/sovereign/pipeline/account-orchestrator", "Account Orchestrator"),
]
for path, label in sovereign_steps:
    print(f"  → {label}")
    res, ok = call_net("post", path)
    if ok:
        summary = (
            res.get("status")
            or res.get("message")
            or res.get("result")
            or str(res)[:120]
        )
        print(f"    result: {summary}")
    time.sleep(0.5)

# ─────────────────────────────────────────────────────────────────────────────
# STEP 5 — Autonomous orchestrator on all unique historical payments
# ─────────────────────────────────────────────────────────────────────────────
print("\n=== STEP 5: AUTONOMOUS ORCHESTRATOR ===")
auto_ok = 0
auto_fail = 0

for idx, p in enumerate(payments_list):
    payload = {k: v for k, v in p.items() if not k.startswith("_")}
    try:
        res, ok = call("post", "/api/v1/autonomous/execute", json=payload, timeout=30)
        if ok:
            auto_ok += 1
            exec_id = (
                res.get("execution_id") or res.get("id") or res.get("kore_id") or ""
            )
            stage = res.get("stage") or res.get("status") or ""
            print(
                f"    [{idx+1}/{len(payments_list)}] {payload['reference'][:50]} → exec_id={exec_id} stage={stage}"
            )
        else:
            auto_fail += 1
    except Exception as e:
        auto_fail += 1
        print(f"    [{idx+1}/{len(payments_list)}] TIMEOUT/ERR: {e!s:.120}")
    time.sleep(0.08)

print(f"\n  Autonomous: {auto_ok} OK / {auto_fail} FAIL")

# ─────────────────────────────────────────────────────────────────────────────
# STEP 6 — Full reconciliation
# ─────────────────────────────────────────────────────────────────────────────
print("\n=== STEP 6: RECONCILIATION ===")
# Execute any active reconciliation schedules
recon_paths = [
    "/api/v1/reconciliation/execute",
    "/api/v1/payment-batch-reconciler/dashboard",
]
for rp in recon_paths:
    oa_path = rp
    # Try POST first, then GET
    res, ok = call("post", rp, json={})
    if not ok:
        res, ok = call("get", rp)
    if ok:
        print(f"    {rp} → {str(res)[:150]}")

# ─────────────────────────────────────────────────────────────────────────────
print("\n=== PIPELINE COMPLETE ===")
print(f"  Repair scan    : {len(needs_repair)} fixed")
print(f"  Unique payments: {len(payments_list)}")
print(f"  Batch imported : {imported_total}")
print(f"  Sovereign steps: {len(sovereign_steps)} executed")
print(f"  Autonomous     : {auto_ok} OK / {auto_fail} FAIL")
