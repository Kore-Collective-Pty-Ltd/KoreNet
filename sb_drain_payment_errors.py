"""Batch-drain korenet-payment-errors subscriptions.

Archives every message body to per-subscription NDJSON under the drain
evidence dir, then deletes (RECEIVE_AND_DELETE). Preserves an audit copy
locally; mirrors what the error-archiver would have done, at batch speed.

Usage: SB_CONN=<conn string> python sb_drain_payment_errors.py
"""
import json
import os
import sys
import time
from pathlib import Path

from azure.servicebus import ServiceBusClient, TransportType

TOPIC = "korenet-payment-errors"
OUTDIR = Path("deployments/sovereign_evidence/sb-drain-korenet-payment-errors-20261021")
BATCH = 400
IDLE_ROUNDS = 3

SUBSCRIPTIONS = [
    "alert-dispatcher", "control-plane", "error-archiver", "fleet-intel-consumer",
    "koreops-autorem", "mcp-eventbus", "mcp-korenet", "ops-integration",
    "pnr-error-consumer", "scribe-audit", "sentinel-consumer",
    "sentinel-monitor", "teams-notification",
]

def main() -> int:
    conn = os.environ.get("SB_CONN")
    if not conn:
        print("SB_CONN env required", file=sys.stderr)
        return 2
    subs = sys.argv[1:] or SUBSCRIPTIONS
    OUTDIR.mkdir(parents=True, exist_ok=True)
    client = ServiceBusClient.from_connection_string(
        conn, transport_type=TransportType.AmqpOverWebsocket
    )
    total = 0
    for sub in subs:
        out = OUTDIR / f"{sub}.ndjson"
        n = 0
        idle = 0
        t0 = time.time()
        for _attempt in range(200):
            if idle >= IDLE_ROUNDS:
                break
            try:
                recv_ctx = client.get_subscription_receiver(
                    topic_name=TOPIC,
                    subscription_name=sub,
                    prefetch_count=BATCH,
                )
            except Exception as e:
                print(f"{sub}: connect error {type(e).__name__} — retry 30s", flush=True)
                time.sleep(30)
                continue
            try:
                with recv_ctx as recv:
                    backoff = 2
                    while idle < IDLE_ROUNDS:
                        try:
                            msgs = recv.receive_messages(max_message_count=BATCH, max_wait_time=8)
                        except Exception as e:
                            print(f"{sub}: recv error {type(e).__name__} — backoff {backoff}s", flush=True)
                            time.sleep(backoff)
                            backoff = min(backoff * 2, 120)
                            continue
                        backoff = 2
                        if not msgs:
                            idle += 1
                            continue
                        idle = 0
                        with out.open("ab") as f:
                            for m in msgs:
                                body = b"".join(bytes(b) for b in m.body)
                                rec = {
                                    "sub": sub,
                                    "messageId": m.message_id,
                                    "enqueuedTime": str(m.enqueued_time_utc),
                                    "correlationId": m.correlation_id,
                                    "subject": m.subject,
                                    "contentType": m.content_type,
                                    "deliveryCount": m.delivery_count,
                                    "bodyB64": __import__("base64").b64encode(body).decode(),
                                }
                                f.write(json.dumps(rec).encode() + b"\n")
                        for m in msgs:
                            try:
                                recv.complete_message(m)
                            except Exception:
                                pass
                        n += len(msgs)
                        total += len(msgs)
                        if n % (BATCH * 10) == 0:
                            print(f"{sub}: {n} drained ({n/(time.time()-t0):.0f}/s)", flush=True)
            except Exception as e:
                print(f"{sub}: receiver error {type(e).__name__} — reconnect 30s", flush=True)
                time.sleep(30)
        print(f"DONE {sub}: {n} messages -> {out}", flush=True)
    print(f"TOTAL drained: {total}", flush=True)
    return 0

if __name__ == "__main__":
    sys.exit(main())
