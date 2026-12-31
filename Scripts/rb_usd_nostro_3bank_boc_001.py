#!/usr/bin/env python3
"""RB-USD-NOSTRO-3BANK-BOC-001 — sealed instruction-record handler.

Records FOUR authorised USD instructions (KoreNet-side ledger records only;
bankInstructionSent=false for every leg; PENDING_BANK_CHANNEL until a live
bank channel posts):

  leg1 OMEGA777-NOSTRO-USD -> Dev Bank of Maldives nostro      $100,000,000
  leg2 OMEGA777-NOSTRO-USD -> Bangladesh Bank nostro           $100,000,000
  leg3 OMEGA777-NOSTRO-USD -> Global Bank of Commerce nostro   $100,000,000
  leg4 OMEGA777-NOSTRO-USD -> BOC London (correspondent)
         -> Development Bank of Maldives                    $10,000,000,000
       (SINGLE $10B — acquisition payment; do NOT double-book)

Owner confirmation phrase required (see PHRASE). Idempotent per-leg UETR.
"""
from __future__ import annotations
import hashlib, json, os, sys
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK = "RB-USD-NOSTRO-3BANK-BOC-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"

LEGS = [
    dict(leg="DBM-NOSTRO-100M", amount="100000000", currency="USD", payee="Development Bank of Maldives Ltd",
         bic="DMADMVMV", juris="MV", via=None, purpose="nostro hydration — acquired bank"),
    dict(leg="BBLB-NOSTRO-100M", amount="100000000", currency="USD", payee="Bangladesh Bank",
         bic="BBLBBDDH", juris="BD", via=None, purpose="corridor funding"),
    dict(leg="GBCL-NOSTRO-100M", amount="100000000", currency="USD", payee="Global Bank of Commerce, Ltd.",
         bic="GBCLAGAG", juris="AG", via=None, purpose="free-zone / sovereignty structure"),
    dict(leg="DBM-ACQ-10B-VIA-BCEY", amount="10000000000", currency="USD",
         payee="Development Bank of Maldives Ltd", bic="DMADMVMV", juris="MV",
         via="BCEYGB2L", purpose="acquisition — bank + construction exclusivity + clear funds passage"),
]

BOUND = {"sourceVaultId": "OMEGA777-NOSTRO-USD", "currency": "USD", "legCount": "4"}
REPO = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parent.parent))
EVIDENCE_DIR = Path(os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", REPO / "deployments" / "sovereign_evidence"))

def fail(msg): print(f"FAIL-CLOSED: {msg}", file=sys.stderr); sys.exit(2)

def main() -> int:
    if os.environ.get("KORENET_RUNBOOK_ID", "") != RUNBOOK: fail("runbook id mismatch")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE", "") != PHRASE: fail("confirmation phrase mismatch")
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc: fail(f"parameters not JSON: {exc}")
    mism = {k: (params.get(k), v) for k, v in BOUND.items() if str(params.get(k, "")) != v}
    if mism: fail(f"parameter binding mismatch: {mism}")
    corr = os.environ.get("KORENET_CORRELATION_ID", "") or hashlib.sha256(RUNBOOK.encode()).hexdigest()[:32]

    import sys as _s, pathlib as _p
    for d in [*_p.Path(__file__).resolve().parents, _p.Path.cwd()]:
        if (d / "Scripts" / "_sql_env.py").exists(): _s.path.insert(0, str(d / "Scripts")); break
    from _sql_env import connect as _conn, try_sql_connection_string as _cs
    cs = _cs("KORENET_SQL_CONNECTION_STRING") or _cs("SQL_CONNECTION_STRING")
    if not cs: fail("no SQL connection string in environment")

    conn = _conn(cs); conn.autocommit = False
    results = []
    try:
        with conn.dict_cursor() as cur:
            cur.execute("DECLARE @lk INT; EXEC @lk = sp_getapplock @Resource=?, "
                        "@LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=60000; "
                        "SELECT @lk AS lock_rc", (RUNBOOK,))
            if int(cur.fetchone()["lock_rc"]) < 0: fail("could not acquire runbook applock")
            for L in LEGS:
                uetr = hashlib.sha256(f"{RUNBOOK}:{L['leg']}".encode()).hexdigest()[:32]
                cur.execute("SELECT id, finality_state FROM railsync.canonical_payment WHERE uetr=?", (uetr,))
                ex = cur.fetchone()
                if ex:
                    results.append({"leg": L["leg"], "status": "IDEMPOTENT", "id": str(ex["id"])})
                    continue
                kore_id = f"NOSTRO-{L['bic']}-{uetr.replace('-','')}"
                cur.execute(
                    """INSERT INTO railsync.canonical_payment
                      (id, kore_id, uetr, direction, corridor,
                       expected_gross_amount, expected_net_amount, currency,
                       payer_identifier, payer_name, payer_account, payer_bic,
                       payee_identifier, payee_name, payee_account, payee_bic,
                       sending_account, receiving_account,
                       created_at, value_date_expected,
                       classification, risk_flags,
                       finality_state, economic_finality, rail_sync_state,
                       source_rail, nostro_account_id,
                       nostro_posted, gl_posted, subledger_posted,
                       reconciliation_status, updated_at, metadata_json)
                    OUTPUT INSERTED.id VALUES
                      (NEWID(), %(k)s, %(u)s, 'outbound', %(corr)s,
                       %(amt)s, %(amt)s, 'USD',
                       'OMEGA777-NOSTRO-USD', 'KoreNet OMEGA777 USD Sovereign Vault',
                       'OMEGA777-NOSTRO-USD', 'LISAZAJJ',
                       %(pid)s, %(pn)s, %(pn)s, %(bic)s,
                       'OMEGA777-NOSTRO-USD', %(pn)s,
                       SYSUTCDATETIME(), CURRENT_DATE,
                       'MANUAL_PLACEMENT_PENDING', 'DUAL_APPROVAL_REQUIRED',
                       'INSTRUCTION_RECORDED', 0, 'NOT_SYNCED',
                       'INTERNAL', %(nostro)s, 0, 0, 0,
                       'PENDING_EVIDENCE', SYSUTCDATETIME(), %(meta)s)""",
                    {"k": kore_id, "u": uetr, "corr": f"LISAZAJJ-{L['bic']}-{L['juris']}",
                     "amt": L["amount"], "pid": f"NOSTRO-{L['bic']}", "pn": L["payee"],
                     "bic": L["bic"], "nostro": f"OMEGA777-NOSTRO-{L['bic']}-USD",
                     "meta": json.dumps({"runbookId": RUNBOOK, "correlationId": corr,
                        "legId": L["leg"], "viaCorrespondent": L["via"], "purpose": L["purpose"],
                        "sourceVaultId": "OMEGA777-NOSTRO-USD", "bankInstructionSent": False,
                        "placementMode": "manual-operator-bank-channel",
                        "evidenceContract": "bank-ack-required-before-credit",
                        "honestState": "PENDING_BANK_CHANNEL",
                        "note": "single $10B via BCEYGB2L" if L["leg"].startswith("DBM-ACQ") else ""})})
                results.append({"leg": L["leg"], "status": "INSTRUCTION_RECORDED",
                                "id": str(cur.fetchone()["id"]), "uetr": uetr})
        conn.commit()
    except Exception:
        conn.rollback(); raise
    finally:
        conn.close()

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    ev = {"runbookId": RUNBOOK, "correlationId": corr, "legs": results,
          "totalUsd": 10300000000, "executionStatus": "INSTRUCTION_RECORDED",
          "bankInstructionSent": False, "honestState": "PENDING_BANK_CHANNEL",
          "at": datetime.now(timezone.utc).isoformat()}
    (EVIDENCE_DIR / f"{RUNBOOK}-{corr[:12]}.json").write_text(json.dumps(ev, indent=2))
    print(json.dumps(ev, indent=2)); return 0

if __name__ == "__main__":
    sys.exit(main())
