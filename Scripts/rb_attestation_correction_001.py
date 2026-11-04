#!/usr/bin/env python3
"""RB-ATTESTATION-CORRECTION-001 — fix misclassified sovereign attestations.

Two corrections, both idempotent and fully transitioned:

A) CONFIRMED sovereign attestations on external legs still awaiting bank
   finality (MIGRATED/DISPATCHED, no settlement row) become PENDING demands
   against the real creditor bank — matching the canonical demand shape.

B) CONFIRMED sovereign attestations on voided / dissolved /
   verification-rejected instructions are withdrawn: the finality txn gets a
   signed INITIATED->REJECTED state transition and the attestation becomes
   REFUSED with an explicit reason statement.

Nothing here asserts settlement that did not happen.
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import sys
import uuid

CORRELATION_ID = os.environ.get("CORRELATION_ID") or str(uuid.uuid4())
NOW = dt.datetime.now(dt.timezone.utc).replace(microsecond=0, tzinfo=None)
NAMESPACE = uuid.UUID("7f1a2b3c-4d5e-6f70-8a9b-0c1d2e3f4a5b")

INITIATED, ACKNOWLEDGED, SETTLED, POSTED = 0, 1, 2, 3
REJECTED = 7
ATT_PENDING, ATT_CONFIRMED, ATT_REFUSED = 0, 1, 2

VOID_STATUSES = (
    "DUPLICATE_PENDING_VOID",
    "CANCELLED_11M_VOID",
    "ERRONEOUS_PENDING_VOID",
    "REJECTED_VERIFICATION_LEG",
)

DEMAND_MAP = {
    "BCEYMVMV-BENEFICIARY-DELTA-RESORTS-001": ("BCEYMVMV", "DELTA RESORTS (PVT) LTD"),
    "BEN-BOFA-138135116634": ("BOFAUS3N", "Bank of America"),
    "CSRB-ALLOC-169-USD": ("CHASUS33", "JPMorgan Chase Bank N.A."),
}

DISSOLVED = {"CSRB-ALLOC-148", "CSRB-ALLOC-149"}

from korenet_infrastructure.gates.autonomy_latch import require_autonomy
from korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator import (
    resolve_sql_connection_string,
)
from korenet_infrastructure.persistence.sync_ledger_schema import pyodbc_connect

LATCH_ACTION = "attestation_correction"


def lick_key(domain="LICK_SOVEREIGN"):
    key = os.environ.get(f"{domain}_SECRET_KEY")
    if key:
        return key
    master = os.environ.get("LICK_MASTER_SECRET")
    if master:
        derived = hmac.new(master.encode(), domain.encode(), hashlib.sha256).digest()
        return base64.b64encode(derived).decode()
    key = os.environ.get("LICK_HMAC_KEY")
    if not key:
        raise RuntimeError("No LICK signing material in environment")
    return key


def lick_sign(data, variant="standard", domain="LICK_SOVEREIGN"):
    key = lick_key(domain)
    ts = str(int(dt.datetime.now(dt.timezone.utc).timestamp()))
    nonce = os.urandom(16).hex()
    sig = base64.b64encode(
        hmac.new(key.encode(), f"{ts}|{nonce}|{data}".encode(), hashlib.sha256).digest()
    ).decode()
    return f"{variant}.{ts}.{nonce}.{sig}"


def sha256_hex(s):
    return hashlib.sha256(s.encode()).hexdigest()


def net_dt(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S.%f") + "0+00:00"


def det_uuid(seed):
    return str(uuid.uuid5(NAMESPACE, seed)).upper()


def main():
    conn = pyodbc_connect(resolve_sql_connection_string())
    conn.timeout = 30
    cur = conn.cursor()
    # Each commit ends the transaction holding the latch lock, so the latch is
    # re-read at the start of every transaction that writes.
    require_autonomy(cur, LATCH_ACTION, dialect="mssql")

    # ---------- A) external legs: CONFIRMED -> PENDING demand ----------
    dem = 0
    for kore, (bic, name) in DEMAND_MAP.items():
        rc = cur.execute(
            "UPDATE a SET a.Status=?, a.BankCode=?, a.BankName=?, "
            "a.IssuerType='SYSTEM', a.IssuerId=NULL, a.IssuerName=NULL, "
            "a.Statement=NULL, a.BankSignature=NULL, a.RespondedAt=NULL, "
            "a.RawResponseJson=NULL, a.WithinSla=NULL, a.UpdatedAt=? "
            "FROM ledger_finality.posting_attestations a "
            "JOIN ledger_finality.transactions t ON t.Id = a.TransactionId "
            "WHERE t.KoreId = ? AND a.Status = ? AND a.IssuerType = 'SOVEREIGN' "
            "AND NOT EXISTS (SELECT 1 FROM fabric.settlement_transactions s "
            "WHERE s.uetr COLLATE DATABASE_DEFAULT = t.Uetr "
            "OR s.settlement_reference COLLATE DATABASE_DEFAULT = t.KoreId)",
            ATT_PENDING,
            bic,
            name,
            NOW,
            kore,
            ATT_CONFIRMED,
        ).rowcount
        if rc:
            dem += rc
            print(f"  demand: {kore} -> {bic} ({name})")
    conn.commit()
    require_autonomy(cur, LATCH_ACTION, dialect="mssql")

    # ---------- B) voided/dissolved: txn -> REJECTED, attestation -> REFUSED ----------
    cur.execute(
        "SELECT DISTINCT t.Id, t.KoreId, t.StateChainHash, i.status "
        "FROM ledger_finality.transactions t "
        "JOIN payments.payment_instructions i ON "
        "  i.uetr COLLATE DATABASE_DEFAULT = t.Uetr "
        "  OR i.kore_id COLLATE DATABASE_DEFAULT = t.KoreId "
        "JOIN ledger_finality.posting_attestations a ON a.TransactionId = t.Id "
        f"WHERE t.CurrentState = {INITIATED} AND a.Status = {ATT_CONFIRMED} "
        "AND i.status IN ('DUPLICATE_PENDING_VOID','CANCELLED_11M_VOID',"
        "'ERRONEOUS_PENDING_VOID','REJECTED_VERIFICATION_LEG','MIGRATED') "
        "AND NOT EXISTS (SELECT 1 FROM fabric.settlement_transactions s "
        "WHERE s.uetr COLLATE DATABASE_DEFAULT = t.Uetr "
        "OR s.settlement_reference COLLATE DATABASE_DEFAULT = t.KoreId) "
        "AND (i.status <> 'MIGRATED' OR t.KoreId IN ('CSRB-ALLOC-148','CSRB-ALLOC-149'))"
    )
    targets = cur.fetchall()
    print(f"  voided/dissolved targets: {len(targets)}")

    rej = 0
    for txid, kore_id, chain, istatus in targets:
        dissolved = kore_id in DISSOLVED
        etype = (
            "ALLOCATION_DISSOLVED_V1.22"
            if dissolved
            else (
                "VERIFICATION_REJECTED"
                if istatus == "REJECTED_VERIFICATION_LEG"
                else "INSTRUCTION_VOIDED"
            )
        )
        evidence = (
            "Allocation dissolved by sealed amendment v1.22; vaults locked/zeroed"
            if dissolved
            else f"Payment instruction status {istatus}; never executed"
        )
        data = f"{txid}|{INITIATED}|{REJECTED}|{net_dt(NOW)}|{kore_id}"
        thash = sha256_hex(data + (chain or ""))
        tid = det_uuid(f"transition:{txid}:{INITIATED}->{REJECTED}:correction")
        if not cur.execute(
            "SELECT 1 FROM ledger_finality.state_transitions WHERE Id=?", tid
        ).fetchone():
            cur.execute(
                "INSERT INTO ledger_finality.state_transitions (Id, TransactionId, "
                "FromState, ToState, TransitionedAt, EvidenceType, TriggerEvidence, "
                "KoreId, TransitionHash, PreviousTransitionHash, WithinSla, "
                "LickSignature) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                tid,
                txid,
                INITIATED,
                REJECTED,
                NOW,
                etype,
                f"{evidence}; correlationId={CORRELATION_ID}",
                kore_id,
                thash,
                chain,
                1,
                lick_sign(data),
            )
        cur.execute(
            "UPDATE ledger_finality.transactions SET PreviousState=CurrentState, "
            "CurrentState=?, StateVersion=StateVersion+1, UpdatedAt=?, "
            "StateChainHash=? WHERE Id=? AND CurrentState=?",
            REJECTED,
            NOW,
            thash,
            txid,
            INITIATED,
        )
        statement = (
            "Sovereign attestation withdrawn: allocation dissolved by sealed "
            "amendment v1.22"
            if dissolved
            else f"Sovereign attestation withdrawn: instruction {istatus}; no "
            "settlement occurred"
        )
        cur.execute(
            "UPDATE a SET a.Status=?, a.Statement=?, a.RespondedAt=?, "
            "a.WithinSla=0, a.UpdatedAt=? "
            "FROM ledger_finality.posting_attestations a "
            "WHERE a.TransactionId=? AND a.Status=?",
            ATT_REFUSED,
            statement,
            NOW,
            NOW,
            txid,
            ATT_CONFIRMED,
        )
        rej += 1
        if rej % 100 == 0:
            conn.commit()
            print(f"  ...rejected {rej}/{len(targets)}", flush=True)
            require_autonomy(cur, LATCH_ACTION, dialect="mssql")
    conn.commit()

    # ---------- reconcile ----------
    cur.execute(
        "SELECT Status, COUNT(*) FROM ledger_finality.posting_attestations "
        "GROUP BY Status"
    )
    print("  attestations:", cur.fetchall())
    cur.execute(
        "SELECT CurrentState, COUNT(*) FROM ledger_finality.transactions "
        "GROUP BY CurrentState ORDER BY CurrentState"
    )
    print("  txn states:", cur.fetchall())
    print(f"  CORRECTED: demands={dem} rejected={rej} corr={CORRELATION_ID}")


if __name__ == "__main__":
    main()
