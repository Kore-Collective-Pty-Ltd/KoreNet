#!/usr/bin/env python3
"""One-shot: (1) correct payer_bic/corridor KOREZAJJ->LISAZAJJ on the four
RB-USD-NOSTRO-3BANK-BOC-001 canonical_payment rows; (2) pull current evidence
for the R7,777,777.77 Standard Bank -> Bryan Wayne Maiden leg."""
import json, sys, os
sys.path.insert(0, "/app/Scripts")
from _sql_env import connect, try_sql_connection_string

cs = try_sql_connection_string("KORENET_SQL_CONNECTION_STRING") or try_sql_connection_string("SQL_CONNECTION_STRING")
conn = connect(cs)
out = {"update": {}, "evidence": {}}
cur = conn.dict_cursor()

# 1) BIC correction on the four runbook legs
uetrs = ["ad98ec8424d1c0a9b0ac821be58b2434", "a73a9c0f724438c6f9faea6bd49821a1",
         "9abf2c64b1874376627beca85d173639", "1b2fcc30a267ab51997b9c4f93d733d1"]
cur.execute(
    "UPDATE railsync.canonical_payment SET payer_bic='LISAZAJJ', "
    "corridor=REPLACE(corridor,'KOREZAJJ','LISAZAJJ'), updated_at=SYSUTCDATETIME() "
    "WHERE uetr IN (%s)" % ",".join("'%s'" % u for u in uetrs))
out["update"]["rows_updated"] = cur.rowcount
conn.commit()

# 2) evidence for the 7.77M SBSA -> BW Maiden leg
cur.execute("""SELECT id, kore_id, uetr, corridor, expected_gross_amount, currency,
  payer_name, payer_account, payer_bic, payee_name, payee_account, payee_bic,
  classification, risk_flags, finality_state, economic_finality, rail_sync_state,
  source_rail, nostro_account_id, nostro_posted, gl_posted, subledger_posted,
  reconciliation_status, created_at, updated_at, metadata_json
  FROM railsync.canonical_payment
  WHERE expected_gross_amount IN (7777777.77, 7777777,77) OR expected_gross_amount = 7777777.77""")
rows = cur.fetchall()
out["evidence"]["canonical_payment"] = [dict(r) for r in rows]
ids = [str(r["id"]) for r in rows]
uets = [r["uetr"] for r in rows if r.get("uetr")]
kores = [r["kore_id"] for r in rows if r.get("kore_id")]

def tryq(name, sql, *params):
    try:
        cur.execute(sql, params)
        out["evidence"][name] = [dict(r) for r in cur.fetchall()]
    except Exception as e:
        out["evidence"][name] = {"unavailable": str(e)[:200]}
        conn.rollback()

if ids:
    ph = ",".join("?" for _ in ids)
    tryq("ledger_finality.transactions",
         "SELECT * FROM ledger_finality.transactions WHERE canonical_payment_id IN (" + ph + ") "
         "OR CAST(canonical_payment_id AS NVARCHAR(64)) IN (" + ",".join("'%s'" % i for i in ids) + ")", *ids)
    tryq("settlement.bank_acknowledgements",
         "SELECT * FROM settlement.bank_acknowledgements WHERE canonical_payment_id IN (" + ph + ")", *ids)
if uets:
    phu = ",".join("?" for _ in uets)
    tryq("ledger_finality.by_uetr",
         "SELECT * FROM ledger_finality.transactions WHERE uetr IN (" + phu + ")", *uets)
    tryq("mt910.by_uetr",
         "SELECT * FROM settlement.bank_acknowledgements WHERE uetr IN (" + phu + ")", *uets)
    tryq("ack_by_uetr",
         "SELECT * FROM settlement.bank_acknowledgements WHERE uetr IN (" + phu + ") "
         "OR reference IN (" + phu + ")", *uets)
    tryq("korechain_anchor",
         "SELECT * FROM dlt.anchors WHERE reference IN (" + phu + ")", *uets)
if kores:
    phk = ",".join("?" for _ in kores)
    tryq("fabric_mirror",
         "SELECT * FROM fabric.ledger_mirror WHERE kore_id IN (" + phk + ")", *kores)

print(json.dumps(out, indent=2, default=str))
conn.close()
