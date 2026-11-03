#!/usr/bin/env python3
"""Append provenance-failed events for the 7.777M SBSA / JPM ledger events.

LE-GRR-20261006-085444-F8C9ED-0003 / -0004 record BANK_POSTING_CONFIRMED with
AuthorityBasis EXTERNAL_CLAIMED. The provenance report traced both MT910s to a
KoreNet loopback POST (no bank boundary crossed), and the owner-uploaded SBSA
statement SBSA-10277185279-20261010 shows no such credit. Ledger events are
immutable, so this appends one PROVENANCE_FAILED event per original instead of
editing it. Evidence-only: no settlement, balance or instruction state changes.

Dry run by default. Writing requires --apply, the confirmation phrase and an
ARMED autonomy latch. Idempotent on LedgerEventId.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ORIGINAL_RUN = "GRR-20261006-085444-F8C9ED"
RUN_ID = "PROV-7777M-20261101"
CONFIRM_PHRASE = "SUPERSEDE 7777M LEDGER EVENTS"
PROVENANCE_REPORT = "docs/omegafinal/BANK-CONFIRMATION-PROVENANCE-REPORT.md"

_ORIGINALS = [
    dict(
        original=f"LE-{ORIGINAL_RUN}-0003",
        CorrelationId="MIG-6d79fcc62d6348b0493a0bcce318daa4",
        UETR="1819cd40-a549-476f-80c3-d62dbfe42683",
        Currency="ZAR",
        Amount=7777777.77,
        evidence=f"{PROVENANCE_REPORT}+SBSA-10277185279-20261010",
        ReconciliationState="STATE_CONFLICT",
    ),
    dict(
        original=f"LE-{ORIGINAL_RUN}-0004",
        CorrelationId="MIG-96fe398760c9611f62cc6c3ee4ed68cb",
        UETR="f3787b54-0ac9-4c2c-957f-fe44281d1729",
        Currency="USD",
        Amount=7777777.77,
        evidence=PROVENANCE_REPORT,
        ReconciliationState="EVIDENCE_REQUIRED",
    ),
]


def ev_hash(payload: str) -> str:
    return hashlib.sha256(payload.encode()).hexdigest()


def build_events() -> List[Dict[str, Any]]:
    events = []
    for i, o in enumerate(_ORIGINALS, start=1):
        events.append(
            dict(
                LedgerEventId=f"LE-{RUN_ID}-{i:04d}",
                CorrelationId=o["CorrelationId"],
                UETR=o["UETR"],
                ExternalReference=o["original"],
                EventType="PROVENANCE_FAILED",
                Currency=o["Currency"],
                Amount=o["Amount"],
                SourceAuthorityLevel=0,
                ClaimedAuthorityLevel=1,
                AuthorityBasis="KORENET_INTERNAL_LOOPBACK",
                EvidenceType="PROVENANCE_REPORT",
                EvidenceReference=o["evidence"],
                ReconciliationState=o["ReconciliationState"],
                ConfirmationState="UNVERIFIED",
                SettlementState="UNKNOWN",
                FinalityState="BLOCKED_EXTERNAL",
                RawPayloadReference=o["original"],
            )
        )
    return events


INSERT = """
INSERT INTO ledger.LedgerEvents
 (LedgerEventId, CorrelationId, UETR, InstructionId, PaymentId, SettlementId,
  ExternalReference, KoreId, TenantId, InstitutionId, AccountId, LedgerId,
  LedgerType, SourceSystem, SourceNode, SourceAgent, SourceJurisdiction,
  EventType, DebitCreditIndicator, Currency, Asset, Amount,
  ValueDate, BookingDate, TransactionTimestamp, EventTimestamp, ReceivedTimestamp,
  SourceAuthorityLevel, ClaimedAuthorityLevel, AuthorityBasis, Channel, SourceId,
  EvidenceType, EvidenceReference, ReconciliationState, ConfirmationState,
  SettlementState, FinalityState, ConfidenceScore, RawPayloadReference,
  PayloadHash, Signature, AuditId)
VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
"""


def connect():
    import pyodbc

    az = shutil.which("az") or shutil.which("az.cmd") or "az"
    tok = (
        subprocess.check_output(
            [
                az,
                "account",
                "get-access-token",
                "--resource",
                "https://database.windows.net",
                "--query",
                "accessToken",
                "-o",
                "tsv",
            ]
        )
        .decode()
        .strip()
    )
    conn = (
        "Driver={ODBC Driver 18 for SQL Server};"
        "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
        "Database=KoreNetProd;Encrypt=yes;Connection Timeout=15"
    )
    tb = tok.encode("utf-16-le")
    attrs = {1256: struct.pack("<i", len(tb)) + tb}
    return pyodbc.connect(conn, attrs_before=attrs)


def apply(events: List[Dict[str, Any]]) -> int:
    from korenet_infrastructure.gates.autonomy_latch import require_autonomy

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    conn = connect()
    inserted = 0
    with conn.cursor() as cur:
        require_autonomy(cur, "supersede_7777m_ledger_events", dialect="mssql")
        for ev in events:
            lid = ev["LedgerEventId"]
            orig = ev["RawPayloadReference"]
            if not cur.execute(
                "SELECT COUNT(*) FROM ledger.LedgerEvents WHERE LedgerEventId=?", orig
            ).fetchone()[0]:
                raise SystemExit(f"original {orig} not found; refusing to append")
            if cur.execute(
                "SELECT COUNT(*) FROM ledger.LedgerEvents WHERE LedgerEventId=?", lid
            ).fetchone()[0]:
                print(f"skip existing {lid}")
                continue
            payload = json.dumps(ev, sort_keys=True)
            cur.execute(
                INSERT,
                lid,
                ev["CorrelationId"],
                ev["UETR"],
                None,
                None,
                None,
                ev["ExternalReference"],
                None,
                None,
                None,
                None,
                "PROVENANCE",
                "RECONCILIATION",
                "BANK_CONFIRMATION_PROVENANCE",
                "mssql-discovery",
                "provenance-closure",
                "ZA",
                ev["EventType"],
                "NA",
                ev["Currency"],
                ev["Currency"],
                ev["Amount"],
                None,
                now,
                now,
                now,
                now,
                ev["SourceAuthorityLevel"],
                ev["ClaimedAuthorityLevel"],
                ev["AuthorityBasis"],
                "MSSQL",
                "KoreNetProd",
                ev["EvidenceType"],
                ev["EvidenceReference"],
                ev["ReconciliationState"],
                ev["ConfirmationState"],
                ev["SettlementState"],
                ev["FinalityState"],
                1.0,
                ev["RawPayloadReference"],
                ev_hash(payload),
                None,
                f"AUD-{lid}",
            )
            inserted += 1
            print(f"inserted {lid} supersedes {orig}")
    conn.commit()
    print("total inserted:", inserted)
    return 0


def main(argv: List[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--apply", action="store_true")
    p.add_argument("--confirm", default="")
    args = p.parse_args(argv)
    events = build_events()
    if not args.apply:
        print(json.dumps(events, indent=2))
        print("dry run: nothing written")
        return 0
    if args.confirm != CONFIRM_PHRASE:
        print(f"refusing: --confirm must be '{CONFIRM_PHRASE}'", file=sys.stderr)
        return 2
    return apply(events)


if __name__ == "__main__":
    sys.exit(main())
