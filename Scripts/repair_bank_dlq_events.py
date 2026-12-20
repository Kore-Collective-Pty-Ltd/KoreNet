"""Repair DLQ'd bank-bound broadcasts for governed replay to rail-events.

Reconciliation-first repair of the 12 broadcast messages dead-lettered on
korenet-bond-servicebus/ledger-events/*-ledger-sync:

  * preserves original eventId / correlationId / causationId (economic
    and audit identity immutable; replay adds a NEW execution-attempt id);
  * wraps each body in the canonical KoreNet event envelope
    (eventId/eventType/schemaVersion/timestamp/producer/environment/
    bankId/nodeId/correlationId/payload/payloadHash);
  * resolves RTN (SA universal branch code) + beneficiary bank for every
    payroll/escrow item from escrow.EscrowSettlements;
  * mints a hash-chained QGM anchor per repaired event
    (qgm.QGMAnchors / qgm.QGMAnchorLinks, GlobalReplayRunId-bound) and
    stamps qgmAnchorId into the delivered body;
  * emits repaired-events.json for the in-cluster publisher
    (korenet-servicebus-premium/rail-events -> {bank}-ledger-sync -> ICI).

No financial posting is implied: these are evidence requests and audit
records. DLQ originals are only completed after delivery is verified.
"""

from __future__ import annotations

import hashlib
import json
import os
import struct
import subprocess
import sys
import uuid
from datetime import datetime, timezone

import pyodbc

RUN_ID = os.environ.get(
    "REPLAY_RUN_ID", "SBR-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
)
SOURCE_NS = "korenet-bond-servicebus"
SOURCE_TOPIC = "ledger-events"
TARGET_NS = "korenet-servicebus-premium"
TARGET_TOPIC = "rail-events"
SCHEMA_VERSION = "korenet.bank-event.v1"
PRODUCER = "sb-dlq-repair"

# SA universal branch codes — public constants, the "rtn" for domestic rails.
SA_UNIVERSAL_RTN = {
    "absa": "632005",
    "absa bank": "632005",
    "fnb": "250655",
    "first national bank": "250655",
    "standard bank": "051001",
    "standard bank of south africa": "051001",
    "sbsa": "051001",
    "nedbank": "198765",
    "capitec": "470010",
    "capitec bank": "470010",
    "bidvest": "462005",
    "bidvest bank": "462005",
    "investec": "580105",
    "discovery": "679000",
    "discovery bank": "679000",
    "tymebank": "678910",
    "african bank": "430000",
    "tyme bank": "678910",
    "bank zero": "670002",
    "zero bank": "670002",
    "mutual bank": "581000",
    "capitec business": "470010",
}


def canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def connect():
    tok = (
        subprocess.check_output(
            [
                "az.cmd",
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
        "Driver={ODBC Driver 17 for SQL Server};"
        "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
        "Database=KoreNetProd;Encrypt=yes;Connection Timeout=15"
    )
    attrs = {1256: struct.pack("=i", len(tok) * 2) + tok.encode("utf-16-le")}
    return pyodbc.connect(conn, attrs_before=attrs, autocommit=True)


def resolve_rtn(cur, items):
    """Join escrow items to EscrowSettlements -> bank name -> universal RTN."""
    ids = [
        i.get("escrowId") for i in items if isinstance(i, dict) and i.get("escrowId")
    ]
    found = {}
    for off in range(0, len(ids), 200):
        chunk = ids[off : off + 200]
        marks = ",".join("?" * len(chunk))
        cur.execute(
            "SELECT EscrowId, BeneficiaryBankName, BeneficiaryRoutingNumber, "
            "BeneficiaryAccountNumber, FinalStatus FROM escrow.EscrowSettlements "
            f"WHERE EscrowId IN ({marks})",
            chunk,
        )
        for r in cur.fetchall():
            found[r[0]] = dict(bank=r[1], dbRtn=r[2], acct=r[3], status=r[4])
    enriched, unresolved = [], []
    for it in items:
        eid = it.get("escrowId") if isinstance(it, dict) else None
        row = found.get(eid)
        bank = (row or {}).get("bank")
        rtn = (row or {}).get("dbRtn") or SA_UNIVERSAL_RTN.get((bank or "").lower(), "")
        it2 = dict(it)
        it2["bank"] = bank
        it2["rtn"] = rtn
        it2["rtnSource"] = (
            "escrow.db"
            if (row or {}).get("dbRtn")
            else "sa-universal-branch-code" if rtn else "unresolved"
        )
        it2["escrowStatus"] = (row or {}).get("status")
        enriched.append(it2)
        if not bank:
            unresolved.append(eid)
    return enriched, unresolved


def main() -> None:
    src_file = sys.argv[1] if len(sys.argv) > 1 else "dlq-absa-12.json"
    out_file = sys.argv[2] if len(sys.argv) > 2 else "repaired-bank-events.json"
    src = json.load(open(src_file))
    db = connect()
    cur = db.cursor()
    cur.execute(
        "SELECT TOP 1 QGMAnchorId, AnchorHash FROM qgm.QGMAnchors "
        "WHERE GlobalReplayRunId=? ORDER BY AnchoredAt DESC",
        RUN_ID,
    )
    prev = cur.fetchone()
    prev_id, prev_hash = (prev[0], prev[1]) if prev else (None, None)

    repaired, anchors = [], []
    for idx, m in enumerate(src):
        b = dict(m["body"])
        # RTN enrichment for item-carrying messages (payroll + evidence request)
        if isinstance(b.get("items"), list):
            b["items"], unres = resolve_rtn(cur, b["items"])
            b["rtnResolution"] = {
                "resolved": len(b["items"]) - len(unres),
                "unresolved": len(unres),
                "method": "escrow.EscrowSettlements->SA universal branch code",
            }
            if unres:
                b["rtnUnresolvedEscrowIds"] = unres[:20]
        # canonical envelope completion (preserve existing fields)
        payload = {
            k: v
            for k, v in b.items()
            if k
            not in (
                "eventId",
                "eventType",
                "schemaVersion",
                "timestamp",
                "producer",
                "environment",
                "bankId",
                "nodeId",
                "correlationId",
                "causationId",
                "payloadHash",
            )
        }
        env = {
            "eventId": b.get("eventId") or str(m.get("id")),
            "eventType": b.get("eventType"),
            "schemaVersion": b.get("schemaVersion") or SCHEMA_VERSION,
            "timestamp": b.get("timestamp")
            or b.get("timestampUtc")
            or m.get("enqueued"),
            "producer": b.get("producer") or PRODUCER,
            "environment": b.get("environment") or "prod",
            "bankId": b.get("bankId"),
            "nodeId": b.get("nodeId") or PRODUCER,
            "correlationId": b.get("correlationId"),
            "causationId": b.get("causationId"),
            "payload": payload,
            "payloadHash": hashlib.sha256(canon(payload).encode()).hexdigest(),
            # replay lineage — execution-attempt identity is new; economic is preserved
            "replayId": str(uuid.uuid4()),
            "replayedFrom": {
                "namespace": SOURCE_NS,
                "topic": SOURCE_TOPIC,
                "subscription": "*-ledger-sync",
                "deadLetterSeq": m["seq"],
                "dlqReason": m.get("dlqReason"),
                "dlqDescription": str(m.get("dlqDesc"))[:200],
            },
            "replayReason": "bank-evidence broadcast misrouted to strict "
            "ledger-events schema; repaired to canonical envelope "
            "and republished to rail-events (bank-agent channel)",
            "replayRunId": RUN_ID,
            "rtnCallbackPath": "/api/settlement/callback/rtn",
        }
        # QGM anchor — hash-chained within this replay run
        anchor_hash = hashlib.sha256(
            (canon(env) + "|" + (prev_hash or "GENESIS")).encode()
        ).hexdigest()
        anchor_id = "QGM-" + anchor_hash[:24].upper()
        env["qgmAnchorId"] = anchor_id
        anchors.append(
            dict(
                QGMAnchorId=anchor_id,
                ReplayAttemptId=env["replayId"],
                OriginalPaymentId=(
                    env["payload"].get("canonicalPaymentId")
                    or ",".join(env["payload"].get("canonicalPaymentIds") or [])
                    or env["eventId"]
                ),
                PreviousAnchorId=prev_id,
                PreviousAnchorHash=prev_hash,
                SourceLedgerHash=env["payloadHash"],
                DestinationEvidenceHash=None,
                FinalState="DLQ_REPAIRED_REPLAYED",
                AnchorHash=anchor_hash,
            )
        )
        prev_id, prev_hash = anchor_id, anchor_hash
        repaired.append(env)

    for a in anchors:
        cur.execute(
            "IF NOT EXISTS (SELECT 1 FROM qgm.QGMAnchors WHERE QGMAnchorId=?) "
            "INSERT INTO qgm.QGMAnchors (QGMAnchorId, GlobalReplayRunId, "
            "ReplayAttemptId, OriginalPaymentId, PreviousAnchorId, "
            "PreviousAnchorHash, SourceLedgerHash, DestinationEvidenceHash, "
            "CurrentFinalState, AnchorHash) VALUES (?,?,?,?,?,?,?,?,?,?)",
            a["QGMAnchorId"],
            a["QGMAnchorId"],
            RUN_ID,
            a["ReplayAttemptId"],
            str(a["OriginalPaymentId"])[:128],
            a["PreviousAnchorId"],
            a["PreviousAnchorHash"],
            a["SourceLedgerHash"],
            a["DestinationEvidenceHash"],
            a["FinalState"],
            a["AnchorHash"],
        )
        if a["PreviousAnchorId"]:
            cur.execute(
                "IF NOT EXISTS (SELECT 1 FROM qgm.QGMAnchorLinks WHERE "
                "QGMAnchorId=? AND PreviousAnchorId=? AND LinkKind='DLQ_REPLAY') "
                "INSERT INTO qgm.QGMAnchorLinks (QGMAnchorId, PreviousAnchorId, "
                "LinkKind) VALUES (?,?,'DLQ_REPLAY')",
                a["QGMAnchorId"],
                a["PreviousAnchorId"],
                a["QGMAnchorId"],
                a["PreviousAnchorId"],
            )

    out = out_file
    with open(out, "w", encoding="utf-8") as f:
        json.dump(repaired, f)
    print(f"RUN_ID={RUN_ID}")
    print(f"repaired={len(repaired)} anchors_minted={len(anchors)}")
    print("chain:", anchors[0]["QGMAnchorId"], "->", anchors[-1]["QGMAnchorId"])
    for e in repaired:
        rr = e["payload"].get("rtnResolution")
        print(
            " ",
            e["eventId"][:36],
            "|",
            e["eventType"],
            "| qgm:",
            e["qgmAnchorId"][:20],
            ("| rtn:" + str(rr) if rr else ""),
        )


if __name__ == "__main__":
    sys.exit(main())
