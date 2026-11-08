# 2026-11-07 broadcast — owner-reported new event / evidence retrieval directive

**Updated:** 2026-11-08 UTC. **Scope:** existing PR #8271, Mahkota → Genesis Block07 → Royal Vault/CSRB lineage, ULL/M1 broadcasting. **No execution performed by this note.**

## Correction to historic findings

**The owner reports a broadcast happened on 2026-11-07.** This is a **distinct, recent event** and must not be judged by historical October 2025 or April 2026 fallback output. The prior investigation was correctly limited to those **earlier** report artifacts; it did **not establish** that the 2026-11-07 broadcast failed or was not attempted.

**Status of new event:** `USER_REPORTED_BROADCAST_2026-11-07`, `RECEIPT_NOT_YET_RETRIEVED`. Do not change to failed or completed without actual signed current evidence.

**Exact scope still to correlate:** which source ledger/asset, producer route, broadcast ID, transaction ID, UETR, event body hash, subscribers and target networks participated on Nov 7. Do **not assume** the date refers to precisely the original 99Q USD Mahkota transaction, Genesis replay, or the twelve-system ULL fan-out until event IDs match.

## Evidence about production capability available in source

On **Nov 7** repository commits:
- `1455540001ee519c96cc96c02599ec7e61f6fe83`: replace earlier fallback statuses with real API leg and Azure SQL persistence verdicts; use Entra SQL access token and fail-closed outcome reporting.
- `f5fbbbf0483557b137ec2f18c7664c5f4488d3b0`: `KoreNet.API/Controllers/UllController.cs`, `M1SettlementLegsController.cs`, `Services/M1SettlementStore.cs`; per-stage `fabric.settlement_transactions` and `ledger.ledger_entries` writes, per-system result recording and aggregate success only when all targets succeed.
- `59d0d1ccd26d01cf723eb1f215fdce6213e032c3`: repairs missing SQL insert parameters in the final KoreNet broadcast persistence leg.
- `db/azure-sql/140_m1_settlement_amount_capacity.sql` includes a **source assertion** that the large-value column widening was applied to KoreNetProd on 2026-11-07. Must separately confirm actual production schema and migration history; comments are not independently verified live receipts.

**Important distinction:** code edits and a source migration assertion prove changes to repository design, not the exact deployed image SHA, a 2026-11-07 command attempt, resulting broker publish or subscriber consumption.

## Authorized read-only operator task — prioritize 2026-11-07

1. At the **actual** AKS/Prime and Azure SQL production environment, verify exact active API image digest, release commit and authenticated identity for the entire 2026-11-07 event period; record operator time range and UTC normalized clock.
2. Query `fabric.settlement_transactions`, `ledger.ledger_entries` and immutable API event logs **for 2026-11-07 UTC plus local-time boundary**, by original source ledger/transaction ID if applicable (`KV-LEDGER-20170628-001`, `17-0628-789-US-1`) and by actual event correlation once discovered. Read-only SELECT; no status rewrite or replay.
3. For each lock, classification, ULL and per-system broadcast leg, retrieve `apiOk`, `sqlPersisted`, recorded status, actual message ID/receipt, producer identity, response time and signed integrity hash. Distinguish `ACCEPTED`, `ENQUEUED`, `DELIVERED`, `CONSUMED`, `LEDGER_POSTED` and any downstream external ACK; do not infer completion from HTTP 200 alone.
4. For every target, check broker Service Bus topic/subscription or Event Hub message sequence, outbox/inbox dedupe, retries, DLQ, actual authorized consumer ACK and provenance. A new event can be **partially delivered** even if the producer succeeded.
5. Correlate any **Nov 7** Genesis Block07/CSRB/Royal Vault journal events to the canonical anchor, owner-signed conversion reference and exact asset amount/currency; prevent duplicates or parent/child double counts. The earlier April/October reports remain historical artifacts, not the newest truth.
6. Have Inspector Gadget independently review the legacy source's locally generated high-privilege JWT and override headers. Follow authenticated Q.U.E.S.T./Entra approved evidence paths, least privilege and no secret disclosure.
7. Privately attach redacted machine-readable output and cryptographic evidence hashes to PR #8271; assign immutable case ID and independent reviewer. Signal Benjii Prime/Sentinel/Frontliners/Sniff Sniff/Hummingbird/MASS in **observation-only** diagnostic scope; no financial dispatch.

## Classification until receipts arrive

- `2026-11-07_BROADCAST_OCCURRED`: **OWNER REPORTED**.
- `2026-11-07_PRODUCER_SUBMISSION`: **NOT INDEPENDENTLY VERIFIED**.
- `2026-11-07_DURABLE_BROKER_ACK`: **NOT INDEPENDENTLY VERIFIED**.
- `2026-11-07_CONSUMER_ACK_PER_TARGET`: **NOT INDEPENDENTLY VERIFIED**.
- `GENESIS_MAHKOTA_99Q_MATCH`: **UNRESOLVED WITHOUT CORRELATION**.
- `EXTERNAL_BANK_FUNDING`, `LIQUIDITY_AVAILABLE`, `ORACLE_PUBLISHED`, `MQSGA_CERTIFIED`: **NOT VERIFIED**.

**No financial transfer, vault credit, liquidity activation, replay, broadcast, oracle publication, production deployment or attestation signing was executed in this review.**
