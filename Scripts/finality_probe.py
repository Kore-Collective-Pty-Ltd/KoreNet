#!/usr/bin/env python3
"""READ-ONLY probe against KoreNetProd for the finality resync.

Locates:
  * finality.payment_finality rows (all states)
  * fabric.kore_id_anchors ACK/PAYMENT anchors
  * named transactions (1.101T legs, Inohtrah 2.72, Emirates 477M)
  * uetr_sync_ledger non-SYNCED rows
"""
from __future__ import annotations

import base64
import json
import struct
import subprocess
import sys

NS = "default"
SECRET = "korenet-sql-connection"
KEY = "KORENET_SQL_CONNECTION_STRING"


def conn_string() -> str:
    b64 = subprocess.run(
        ["kubectl", "--context", "akskoreneet", "-n", NS, "get", "secret",
         SECRET, "-o", f"jsonpath={{.data.{KEY}}}"],
        capture_output=True, text=True, check=True).stdout
    raw = base64.b64decode(b64).decode()
    out = []
    for seg in raw.split(";"):
        if not seg.strip():
            continue
        k = seg.split("=", 1)[0].strip().lower()
        if k == "authentication":
            continue
        if k == "encrypt":
            seg = "Encrypt=yes"
        if k == "trustservercertificate":
            seg = "TrustServerCertificate=no"
        out.append(seg)
    return ("DRIVER={ODBC Driver 17 for SQL Server};"
            + ";".join(out).replace("Server=tcp:", "Server="))


def connect():
    import pyodbc
    from azure.identity import DefaultAzureCredential
    tok = DefaultAzureCredential().get_token(
        "https://database.windows.net/.default").token
    attrs = {1256: struct.pack("=i", len(tok) * 2) + tok.encode("utf-16-le")}
    return pyodbc.connect(conn_string(), attrs_before=attrs, timeout=15)


def q(cur, label, sql, params=()):
    print(f"\n===== {label} =====")
    try:
        rows = cur.execute(sql, params).fetchall()
        cols = [d[0] for d in cur.description]
        print(" | ".join(cols))
        for r in rows:
            print(" | ".join("" if v is None else str(v) for v in r))
        print(f"({len(rows)} rows)")
    except Exception as e:
        print(f"ERROR: {e}")


def main() -> int:
    conn = connect()
    cur = conn.cursor()

    q(cur, "finality.payment_finality — all rows",
      "SELECT kore_id, uetr, current_state, amount, currency, sender, receiver, "
      "interbank_settled, nostro_confirmed, treasury_booked, gl_posted, "
      "subledger_posted, reconciled, economically_final, legal_ownership_ref, "
      "created_at, updated_at FROM finality.payment_finality ORDER BY created_at DESC")

    q(cur, "kore_id_anchors — ACK/PAYMENT",
      "SELECT anchor_type, kore_id, uetr, settlement_reference, amount, currency, "
      "source_system, anchor_status, created_at FROM fabric.kore_id_anchors "
      "WHERE anchor_type IN ('PAYMENT','ACK_POSTING_ACCEPTED','ACK_BENEFICIARY_CREDITED','ACK_INTERNAL_POSTING_ACCEPTED') "
      "ORDER BY created_at DESC")

    q(cur, "TreasuryTransfers — recent",
      "SELECT TOP 30 TransferId, FromVaultId, ToRecipientCode, Amount, Currency, "
      "Status, Provider, Method, Uetr, CreatedAt, MovementStatus "
      "FROM fabric.TreasuryTransfers ORDER BY CreatedAt DESC")

    q(cur, "settlement_transactions — large/recent",
      "SELECT TOP 40 trn, uetr, amount, currency, status, customer_name, bank_name, "
      "bank_swift, gl_posted, created_at FROM fabric.settlement_transactions "
      "ORDER BY created_at DESC")

    q(cur, "name hunt — inohtrah / emirates",
      "SELECT 'settlement_transactions' src, trn, uetr, amount, currency, status, "
      "customer_name, bank_name FROM fabric.settlement_transactions "
      "WHERE customer_name LIKE '%inohtrah%' OR customer_name LIKE '%emirates%' "
      "   OR bank_name LIKE '%emirates%' OR bank_name LIKE '%inohtrah%' "
      "UNION ALL "
      "SELECT 'TreasuryTransfers', CAST(TransferId AS varchar(40)), Uetr, Amount, "
      "Currency, Status, ToRecipientCode, DestinationDetails "
      "FROM fabric.TreasuryTransfers "
      "WHERE ToRecipientCode LIKE '%inoh%' OR DestinationDetails LIKE '%inoh%' "
      "   OR ToRecipientCode LIKE '%emir%' OR DestinationDetails LIKE '%emir%'")

    q(cur, "amount hunt — 1.101T / 2.72 / 477M",
      "SELECT 'settlement_transactions' src, trn, uetr, amount, currency, status, "
      "customer_name FROM fabric.settlement_transactions "
      "WHERE amount >= 400000000 OR amount IN (2720000000.0, 477000000.0) "
      "UNION ALL "
      "SELECT 'TreasuryTransfers', CAST(TransferId AS varchar(40)), Uetr, Amount, "
      "Currency, Status, ToRecipientCode FROM fabric.TreasuryTransfers "
      "WHERE Amount >= 400000000")

    q(cur, "uetr_sync_ledger — non-SYNCED",
      "SELECT uetr, service_name, sync_status, created_at FROM fabric.uetr_sync_ledger "
      "WHERE sync_status <> 'SYNCED' ORDER BY created_at DESC")

    q(cur, "payment_finality schema check",
      "SELECT c.name, t.name FROM sys.columns c JOIN sys.types t ON c.user_type_id=t.user_type_id "
      "JOIN sys.tables tb ON c.object_id=tb.object_id JOIN sys.schemas s ON tb.schema_id=s.schema_id "
      "WHERE s.name='finality' AND tb.name='payment_finality' ORDER BY c.column_id")

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
