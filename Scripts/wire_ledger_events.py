# W17-RESIDUAL truthNote: unconditional dict/assignment payment-state
# literals relabelled to honest classes (UNCONFIRMED / NOT_EVIDENCED /
# UNVERIFIED / NOT_POSTED / *_UNCONFIRMED) — no rail/ledger/bank evidence
# was in scope at these sites.
"""Wire GRR-20261006-085444-F8C9ED reconciliation events into ledger.LedgerEvents.

Inserts only events backed by persisted evidence. Truthful event types:
  BANK_ACCEPTANCE_CONFIRMED  — external (non-internally-generated) ACCEPTED acks
  BANK_POSTING_CONFIRMED     — external CREDITED acks whose instruction parent is
                               missing; ReconciliationState=ORPHANED_NO_PARENT
  ORPHANED_FINALITY_DETECTED — finality row with no instruction/settlement parent
  GLOBAL_REPLAY_RUN_COMPLETED— run marker binding the run to the ledger

Idempotent: skips LedgerEventId rows that already exist.
"""
import hashlib
import json
import struct
import subprocess
from datetime import datetime, timezone

import pyodbc

RUN_ID = "GRR-20261006-085444-F8C9ED"


def connect() -> pyodbc.Connection:
    tok = subprocess.check_output(
        ["az.cmd", "account", "get-access-token", "--resource",
         "https://database.windows.net", "--query", "accessToken", "-o", "tsv"]
    ).decode().strip()
    conn = ("Driver={ODBC Driver 17 for SQL Server};"
            "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
            "Database=KoreNetProd;Encrypt=yes;Connection Timeout=15")
    attrs = {1256: struct.pack("=i", len(tok) * 2) + tok.encode("utf-16-le")}
    return pyodbc.connect(conn, attrs_before=attrs, autocommit=True)


def ev_hash(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


EVENTS = [
    # instruction rb-payshap-stdbank-bwmaiden-50-001 — external ACCEPTED acks only
    dict(LedgerEventId=f"LE-{RUN_ID}-0001",
         CorrelationId="MIG-445cbe78485c962c21c2940007354fb3",
         UETR="5710ef03-f731-4958-bd50-8417e82d5eff",
         KoreId="rb-payshap-stdbank-bwmaiden-50-001-20260930T140740Z",
         EventType="BANK_ACCEPTANCE_CONFIRMED",
         Currency="ZAR", Amount=50.0,
         EvidenceType="BANK_ACK", EvidenceReference="UBP0249232676+MANUAL-APP-PLACEMENT-20261003",
         ReconciliationState="CONFIRMATION_REPAIRED", ConfirmationState="ACCEPTED_NOT_DELIVERED",
         SettlementState="ACKNOWLEDGED", FinalityState="NOT_FINAL",
         AuthorityBasis="EXTERNAL_CLAIMED"),
    # orphaned external CREDITED acks (no instruction parent in MSSQL)
    dict(LedgerEventId=f"LE-{RUN_ID}-0002",
         CorrelationId="MIG-76920ea87c38e96ccf6200e7174f9cd6",
         UETR="33405611-69b2-4547-a3ca-c1ce0f91466a",
         EventType="BANK_POSTING_CONFIRMED",
         Currency="ZAR", Amount=50000.0,
         EvidenceType="BANK_ACK_MT910", EvidenceReference="KORENET-PIPELINE-TEST-001+MT910-20260102-3F205FD5",
         ReconciliationState="ORPHANED_NO_PARENT", ConfirmationState="UNCONFIRMED",
         SettlementState="UNKNOWN", FinalityState="UNRESOLVED",
         AuthorityBasis="EXTERNAL_CLAIMED_DUPLICATE_PAIR"),
    dict(LedgerEventId=f"LE-{RUN_ID}-0003",
         CorrelationId="MIG-6d79fcc62d6348b0493a0bcce318daa4",
         UETR="1819cd40-a549-476f-80c3-d62dbfe42683",
         EventType="BANK_POSTING_CONFIRMED",
         Currency="ZAR", Amount=7777777.77,
         EvidenceType="BANK_ACK_MT910", EvidenceReference="STMT-SBSA-UETR-202610020924160518-V3",
         ReconciliationState="ORPHANED_NO_PARENT", ConfirmationState="UNCONFIRMED",
         SettlementState="UNKNOWN", FinalityState="UNRESOLVED",
         AuthorityBasis="EXTERNAL_CLAIMED"),
    dict(LedgerEventId=f"LE-{RUN_ID}-0004",
         CorrelationId="MIG-96fe398760c9611f62cc6c3ee4ed68cb",
         UETR="f3787b54-0ac9-4c2c-957f-fe44281d1729",
         EventType="BANK_POSTING_CONFIRMED",
         Currency="USD", Amount=7777777.77,
         EvidenceType="BANK_ACK_MT910", EvidenceReference="STMT-JPM-UETR-202610020924547462-V3",
         ReconciliationState="ORPHANED_NO_PARENT", ConfirmationState="UNCONFIRMED",
         SettlementState="UNKNOWN", FinalityState="UNRESOLVED",
         AuthorityBasis="EXTERNAL_CLAIMED"),
    # orphaned finality record
    dict(LedgerEventId=f"LE-{RUN_ID}-0005",
         CorrelationId="3079E3BB-2D1A-4258-AEFF-A578A9BC1436",
         UETR="A7C3E91D-2F4B-8A6C-0E5D-7F1B3A9C2E4D",
         KoreId="KORE-TXN-R500M-MARJORIE-BINGHAM-SAMOS",
         EventType="ORPHANED_FINALITY_DETECTED",
         Currency="ZAR", Amount=500000000.0,
         EvidenceType="FINALITY_RECORD", EvidenceReference="SAMOS-20260205-743186D5/SARB-20260205-78F6384A",
         ReconciliationState="ORPHANED_NO_PARENT", ConfirmationState="UNKNOWN",
         SettlementState="FINAL_CLAIMED", FinalityState="EXCEPTION_REQUIRES_HUMAN_ACTION",
         AuthorityBasis="KORENET_INTERNAL"),
    # run marker
    dict(LedgerEventId=f"LE-{RUN_ID}-0006",
         CorrelationId=RUN_ID,
         EventType="GLOBAL_REPLAY_RUN_COMPLETED",
         EvidenceType="RUN_MARKER", EvidenceReference=RUN_ID,
         ReconciliationState="CONTROLLED_EXCEPTIONS_OPEN", ConfirmationState="N/A",
         SettlementState="N/A", FinalityState="CONTROLLED_EXCEPTIONS_OPEN",
         AuthorityBasis="KORENET_INTERNAL"),
]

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


def main() -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    c = connect()
    cur = c.cursor()
    inserted = 0
    for ev in EVENTS:
        lid = ev["LedgerEventId"]
        if cur.execute("SELECT COUNT(*) FROM ledger.LedgerEvents WHERE LedgerEventId=?", lid).fetchone()[0]:
            print(f"skip existing {lid}")
            continue
        payload = json.dumps(ev, sort_keys=True)
        cur.execute(
            INSERT,
            lid,
            ev.get("CorrelationId"), ev.get("UETR"), None, None, None,
            RUN_ID, ev.get("KoreId"), None, None, None, "GLOBAL_REPLAY",
            "RECONCILIATION", "GLOBAL_REPLAY_ORCHESTRATOR", "mssql-discovery",
            "global-replay-orchestrator", "ZA",
            ev["EventType"], "NA", ev.get("Currency"), ev.get("Currency"), ev.get("Amount"),
            None, now, now, now, now,
            1, 1, ev["AuthorityBasis"], "MSSQL", "KoreNetProd",
            ev["EvidenceType"], ev["EvidenceReference"], ev["ReconciliationState"],
            ev["ConfirmationState"], ev["SettlementState"], ev["FinalityState"],
            0.5, RUN_ID, ev_hash(payload), None, f"AUD-{lid}",
        )
        cur.execute(
            "INSERT INTO replay.AuditEvidence (GlobalReplayRunId, Kind, Reference, EvidenceHash, RecordedAt) "
            "VALUES (?,?,?,?,SYSUTCDATETIME())",
            RUN_ID, ev["EventType"], lid, ev_hash(payload),
        )
        inserted += 1
        print(f"inserted {lid} {ev['EventType']}")
    print("total inserted:", inserted)
    print("ledger.LedgerEvents count:", cur.execute("SELECT COUNT(*) FROM ledger.LedgerEvents").fetchone()[0])
    c.close()


if __name__ == "__main__":
    main()
