"""Durable Service Bus subscription archiver.

Peek-lock consumes every configured topic/subscription pair, persists each
message idempotently into railsync.sb_event_archive, then completes it.
Nothing is completed until the row is durably written; DB failure abandons
the message so it is redelivered.

Env:
  SERVICE_BUS_NAMESPACE_FQDN / KORENET_SERVICEBUS_NAMESPACE   WI endpoint
  ServiceBusConnectionString                                  SAS fallback
  AZURE_CLIENT_ID                                             WI client id
  KORENET_PG_CONNECTION_STRING / pgConnectionString           archive DSN
  ARCHIVE_TARGETS                                             `;`-separated
      `topic:subscription` entries, `|DLQ` suffix for dead-letter receivers
  SERVICE_NAME                                                log/heartbeat label
  READY_FILE                                                  readiness marker
"""

import hashlib
import json
import os
import threading
import time
import traceback

import psycopg2
import psycopg2.extras

from azure.servicebus import ServiceBusClient, ServiceBusSubQueue
from azure.identity import DefaultAzureCredential, ManagedIdentityCredential

SERVICE_NAME = os.environ.get("SERVICE_NAME", "sb-event-archiver")
READY_FILE = os.environ.get("READY_FILE", "/tmp/archiver-ready")
HEARTBEAT_EVERY = int(os.environ.get("HEARTBEAT_SECONDS", "60"))

stats = {}
stats_lock = threading.Lock()


def _pg_dsn():
    raw = os.environ.get("KORENET_PG_CONNECTION_STRING") or os.environ.get(
        "pgConnectionString"
    )
    if not raw:
        raise RuntimeError("no postgres connection string configured")
    if "=" not in raw:
        return raw
    kv = {}
    for part in raw.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            kv[k.strip().lower()] = v
    host = kv.get("host") or kv.get("server")
    db = kv.get("database") or kv.get("initial catalog")
    user = kv.get("username") or kv.get("user id")
    if not (host and db and user):
        return raw
    pwd = kv.get("password", "")
    port = kv.get("port", "5432")
    return (
        f"host={host} dbname={db} user={user} password={pwd} "
        f"port={port} sslmode=prefer connect_timeout=15"
    )


def _sb_client():
    sas = os.environ.get("ServiceBusConnectionString") or os.environ.get(
        "SERVICEBUS_CONNECTION_STRING"
    )
    if sas:
        return ServiceBusClient.from_connection_string(sas)
    fqdn = os.environ.get("SERVICE_BUS_NAMESPACE_FQDN") or os.environ.get(
        "KORENET_SERVICEBUS_NAMESPACE"
    )
    if not fqdn:
        raise RuntimeError("no service bus namespace configured")
    if "." not in fqdn:
        fqdn = f"{fqdn}.servicebus.windows.net"
    cid = os.environ.get("AZURE_CLIENT_ID")
    cred = (
        ManagedIdentityCredential(client_id=cid)
        if cid
        else DefaultAzureCredential()
    )
    return ServiceBusClient(fully_qualified_namespace=fqdn, credential=cred)


def _norm_props(msg):
    props = {}
    ap = getattr(msg, "application_properties", None) or {}
    for k, v in ap.items():
        key = k.decode() if isinstance(k, bytes) else str(k)
        if isinstance(v, bytes):
            try:
                v = v.decode()
            except Exception:
                v = v.hex()
        props[key] = v
    return props


def _rows(batch, topic, sub):
    rows = []
    for msg in batch:
        body = b"".join(bytes(b) for b in msg.body)
        rows.append(
            (
                topic,
                sub,
                str(msg.message_id) if msg.message_id is not None else None,
                msg.sequence_number,
                msg.enqueued_time_utc,
                msg.subject,
                msg.correlation_id,
                msg.content_type,
                json.dumps(_norm_props(msg)),
                psycopg2.Binary(body),
                hashlib.sha256(body).hexdigest(),
            )
        )
    return rows


INSERT_SQL = """
INSERT INTO railsync.sb_event_archive
  (topic, subscription, message_id, sequence_number, enqueued_time,
   subject, correlation_id, content_type, app_props, body, body_sha256)
VALUES %s
ON CONFLICT (topic, subscription, sequence_number) DO NOTHING
"""


def _consume(target, sb):
    topic, _, rest = target.partition(":")
    sub_name, _, dlq = rest.partition("|")
    is_dlq = dlq.upper() == "DLQ"
    label = f"{topic}/{sub_name}{'|DLQ' if is_dlq else ''}"
    with stats_lock:
        stats[label] = 0
    dsn = _pg_dsn()
    while True:
        try:
            receiver = sb.get_subscription_receiver(
                topic_name=topic,
                subscription_name=sub_name,
                sub_queue=(
                    ServiceBusSubQueue.DEAD_LETTER if is_dlq else None
                ),
                max_wait_time=10,
                prefetch_count=200,
            )
            with receiver:
                while True:
                    conn = None
                    batch = receiver.receive_messages(
                        max_message_count=200, max_wait_time=10
                    )
                    if not batch:
                        continue
                    try:
                        conn = psycopg2.connect(dsn)
                        with conn:
                            with conn.cursor() as cur:
                                psycopg2.extras.execute_values(
                                    cur, INSERT_SQL,
                                    _rows(batch, topic, sub_name + ("|DLQ" if is_dlq else "")),
                                    page_size=200,
                                )
                        for m in batch:
                            receiver.complete_message(m)
                        with stats_lock:
                            stats[label] += len(batch)
                    except Exception:
                        print(f"[{SERVICE_NAME}] archive-write failed for {label}", flush=True)
                        traceback.print_exc()
                        for m in batch:
                            try:
                                receiver.abandon_message(m)
                            except Exception:
                                pass
                        time.sleep(5)
                    finally:
                        if conn:
                            conn.close()
        except Exception:
            print(f"[{SERVICE_NAME}] receiver error on {label}", flush=True)
            traceback.print_exc()
            time.sleep(15)


def _heartbeat():
    while True:
        time.sleep(HEARTBEAT_EVERY)
        with stats_lock:
            snap = dict(stats)
        total = sum(snap.values())
        hot = {k: v for k, v in snap.items() if v}
        print(
            f"[{SERVICE_NAME}] archived_total={total} active_subs={len(hot)} detail={hot}",
            flush=True,
        )


def main():
    raw = os.environ.get("ARCHIVE_TARGETS", "")
    targets = [t.strip() for t in raw.replace("\n", ";").split(";") if t.strip()]
    if not targets:
        raise RuntimeError("ARCHIVE_TARGETS empty")

    conn = psycopg2.connect(_pg_dsn())
    conn.close()
    sb = _sb_client()

    for t in targets:
        threading.Thread(target=_consume, args=(t, sb), daemon=True).start()
    threading.Thread(target=_heartbeat, daemon=True).start()

    with open(READY_FILE, "w") as f:
        f.write(f"{SERVICE_NAME} targets={len(targets)}\n")
    print(f"[{SERVICE_NAME}] consuming {len(targets)} subscriptions", flush=True)

    threading.Event().wait()


if __name__ == "__main__":
    main()
