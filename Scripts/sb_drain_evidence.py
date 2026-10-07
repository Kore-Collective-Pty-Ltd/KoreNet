"""Evidence-preserving Service Bus subscription drain.

Peek + receive+complete every message on the target topic/subscription pairs,
writing a JSONL evidence record per message BEFORE settling it. Dead-letter
messages are drained separately with action="dlq-complete".

Never drains without a Service Bus connection string in SB_CONN.
Usage: python sb_drain_evidence.py <out.jsonl> topic=sub1,sub2 topic2=sub3 ...
"""
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

from azure.servicebus import ServiceBusClient

CONN = os.environ.get("SB_CONN") or os.environ.get(
    "KORENET_SERVICE_BUS_CONNECTION_STRING"
)
if not CONN:
    sys.exit("SB_CONN required")


def rec(m, action):
    body = b"".join(bytes(b) for b in m.body) if m.body else b""
    return {
        "action": action,
        "messageId": m.message_id,
        "sequenceNumber": m.sequence_number,
        "enqueuedTime": (
            m.enqueued_time_utc.isoformat() if m.enqueued_time_utc else None
        ),
        "subject": m.subject,
        "correlationId": m.correlation_id,
        "deliveryCount": m.delivery_count,
        "contentType": m.content_type,
        "appProps": {
            str(k): str(v) for k, v in (m.application_properties or {}).items()
        },
        "bodySha256": hashlib.sha256(body).hexdigest(),
        "body": body.decode("utf-8", "replace"),
    }


def drain(client, out, topic, sub, deadletter=False):
    try:
        rx = client.get_subscription_receiver(
            topic, sub,
            sub_queue=(
                __import__("azure.servicebus", fromlist=["x"])
                .ServiceBusSubQueue.DEAD_LETTER
                if deadletter else None
            ),
            max_wait_time=5,
        )
        n = 0
        with rx:
            while True:
                msgs = rx.receive_messages(max_message_count=100,
                                           max_wait_time=3)
                if not msgs:
                    break
                for m in msgs:
                    out.write(json.dumps(
                        rec(m, "dlq-complete" if deadletter else "complete"),
                        default=str) + "\n")
                    rx.complete_message(m)
                    n += 1
        return n
    except Exception as exc:  # noqa: BLE001 - record and continue other subs
        out.write(json.dumps({
            "action": "drain-error", "topic": topic, "subscription": sub,
            "deadletter": deadletter, "error": f"{type(exc).__name__}: {exc}",
        }) + "\n")
        return -1


def main():
    out_path = sys.argv[1]
    started = datetime.now(timezone.utc).isoformat()
    client = ServiceBusClient.from_connection_string(CONN)
    summary = {"started": started, "targets": []}
    with client, open(out_path, "w", encoding="utf-8") as out:
        out.write(json.dumps({"action": "drain-start", "at": started}) + "\n")
        for spec in sys.argv[2:]:
            topic, _, subs = spec.partition("=")
            for sub in subs.split(","):
                a = drain(client, out, topic, sub)
                d = drain(client, out, topic, sub, deadletter=True)
                summary["targets"].append({
                    "topic": topic, "subscription": sub,
                    "completed": a, "dlqCompleted": d,
                })
                print(f"{topic}/{sub}: completed={a} dlq={d}")
        out.write(json.dumps({"action": "drain-end",
                              "at": datetime.now(timezone.utc).isoformat()}) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
