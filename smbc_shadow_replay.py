import sys, uuid
sys.path.insert(0, "/app")
import shadow_ledger, schemas
from eventbus import EventPublisher

SRC = "bankface.smbc.production.southafricanorth"
DST = "korenet.bank-rail.smbc.production.southafricanorth"

events = [
    {
        "label": "MF",
        "raw": {
            "bankTransactionId": "SMBC-CR-XNG-MXURD2ZB-9F71F6BD",
            "uetr": "f34ff06a-121a-4df4-b249-6f67e6798cb6",
            "correlationId": "XNG-MXURD2ZB-9F71F6BD",
            "externalReference": "JPN-SWEEP-MF-100T-NODEDESK-20261219",
            "endToEndId": "JPN-SWEEP-MF-100T-NODEDESK-20261219",
            "accountId": "4108061",
            "valueDate": "2026-12-19",
            "amount": "100000000000000",
            "currency": "EUR",
            "direction": "CREDIT",
            "bankState": "DELIVERED",
            "eventTimestamp": "2026-12-19T23:44:55+00:00",
        },
    },
    {
        "label": "KT",
        "raw": {
            "bankTransactionId": "SMBC-CR-XNG-MXURD310-FE538A29",
            "uetr": "de56b3b4-3f71-4e73-8f50-8932457bd42e",
            "correlationId": "XNG-MXURD310-FE538A29",
            "externalReference": "JPN-SWEEP-KT-100T-NODEDESK-20261219",
            "endToEndId": "JPN-SWEEP-KT-100T-NODEDESK-20261219",
            "accountId": "226-5267429",
            "valueDate": "2026-12-19",
            "amount": "100000000000000",
            "currency": "EUR",
            "direction": "CREDIT",
            "bankState": "DELIVERED",
            "eventTimestamp": "2026-12-19T23:45:02+00:00",
        },
    },
]

store = shadow_ledger.LedgerStore()
print("store configured:", store.configured())
publisher = EventPublisher()

for ev in events:
    raw = ev["raw"]
    corr = raw["correlationId"]
    canonical = shadow_ledger.canonicalize(
        raw, bank_id="SMBC", environment="production",
        source_node_id=SRC, destination_node_id=DST,
    )
    idem = shadow_ledger.derive_idempotency_key(canonical)
    stored = store.record_observation(
        canonical, raw_hash=shadow_ledger.raw_payload_hash(raw),
        idempotency_key=idem, correlation_id=str(uuid.uuid4()),
    )
    print(ev["label"], "stored:", stored)
    if stored.get("duplicate") and not stored.get("conflict"):
        print(ev["label"], "already present — skipping publish")
        continue
    event = schemas.build_event(
        event_type=schemas.LEDGER_TRANSACTION_CANONICALIZED,
        producer="smbc-shadow-replay",
        environment="production",
        bank_id="SMBC",
        node_id=SRC,
        correlation_id=corr,
        payload={
            "shadowId": stored["shadowId"],
            "idempotencyKey": idem,
            "canonical": {**canonical, "eventTimestamp": canonical["eventTimestamp"].isoformat()},
            "rawPayloadSha256": shadow_ledger.raw_payload_hash(raw),
        },
    )
    try:
        publisher.publish(event, message_id=idem)
        print(ev["label"], "PUBLISHED to ledger-events")
    except Exception as exc:
        print(ev["label"], "publish failed:", type(exc).__name__, str(exc)[:300])
