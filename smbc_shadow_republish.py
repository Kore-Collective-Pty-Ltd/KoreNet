import sys, uuid, json
sys.path.insert(0, "/app")
import shadow_ledger, schemas, sqlserver
from eventbus import EventPublisher

rows = [
    ("937f737f-e10a-4834-bcd9-f1d32eb8ddd6", "XNG-MXURD2ZB-9F71F6BD"),
    ("603ed4aa-7d06-46e9-8d9e-1400d02319be", "XNG-MXURD310-FE538A29"),
]
publisher = EventPublisher()
store = shadow_ledger.LedgerStore()
with store._connect() as conn, conn.cursor() as cur:
    for shadow_id, crossing in rows:
        cur.execute("SELECT idempotency_key, canonical_payload, raw_payload_sha256 FROM railsync.bank_shadow_ledger WHERE shadow_id=?", (shadow_id,))
        idem, canonical_json, raw_hash = cur.fetchone()
        canonical = json.loads(canonical_json)
        event = schemas.build_event(
            event_type=schemas.LEDGER_TRANSACTION_CANONICALIZED,
            producer="smbc-shadow-replay",
            environment="production",
            bank_id="SMBC",
            node_id="bankface.smbc.production.southafricanorth",
            correlation_id=str(uuid.uuid4()),
            payload={
                "shadowId": shadow_id,
                "idempotencyKey": idem,
                "canonical": canonical,
                "rawPayloadSha256": raw_hash,
                "crossingId": crossing,
            },
        )
        publisher.publish(event, message_id=idem)
        print(crossing, "REPUBLISHED with GUID envelope correlation")
