# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""SQL Server evidence archive. Apply schema.sql before starting receivers.

SQL_SERVER, SQL_DATABASE and ARCHIVE_TENANT_ID are mandatory. SQL authentication
defaults to an Entra token from DefaultAzureCredential (including Workload Identity).
No PostgreSQL DSN fallback and no runtime DDL are supported.
"""

import hashlib
import json
import logging
import os
import re
import struct
import threading
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from urllib.request import Request, urlopen

import pyodbc
from azure.identity import DefaultAzureCredential, ManagedIdentityCredential
from azure.servicebus import (
    AutoLockRenewer,
    ServiceBusClient,
    ServiceBusMessage,
    ServiceBusReceiveMode,
    ServiceBusSubQueue,
)
from azure.servicebus.amqp import AmqpMessageBodyType

SERVICE_NAME = os.environ.get("SERVICE_NAME", "sb-event-archiver")
READY_FILE = os.environ.get("READY_FILE", "/tmp/archiver-ready")
HEARTBEAT_EVERY = int(os.environ.get("HEARTBEAT_SECONDS", "60"))
DIAG_THROTTLE_SECONDS = float(os.environ.get("ARCHIVER_DIAG_THROTTLE_SECONDS", "60"))
logger = logging.getLogger(SERVICE_NAME)
stats = {}
stats_lock = threading.Lock()
diag_last_sent = {}
diag_lock = threading.Lock()
_teams_state = {"warned": False}
sql_credential = DefaultAzureCredential()

SELECT_SQL = """
SELECT message_id, enqueued_time_text, subject, correlation_id, content_type,
       app_props, body, body_sha256
FROM railsync.sb_event_archive
WHERE tenant_id = ? AND namespace_fqdn = ? AND topic = ?
  AND subscription = ? AND sequence_number = ?
"""
DURABILITY_SQL = (
    "SELECT delayed_durability_desc FROM sys.databases WHERE database_id = DB_ID()"
)
INSERT_SQL = """
INSERT INTO railsync.sb_event_archive
  (tenant_id, namespace_fqdn, topic, subscription, sequence_number,
   message_id, enqueued_time_text, subject, correlation_id, content_type,
   app_props, body, body_sha256, enqueued_time)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CONVERT(datetimeoffset(7), ?, 127))
"""

# 13 parameters per row; SQL Server caps a statement at 2100 parameters,
# so chunks of 100 rows (1300 parameters) stay well under the ceiling.
WRITE_CHUNK = 100
SQL_CONNECT_TIMEOUT = int(os.environ.get("SQL_CONNECT_TIMEOUT_SECONDS", "60"))
SQL_STATEMENT_TIMEOUT = int(os.environ.get("SQL_STATEMENT_TIMEOUT_SECONDS", "120"))
SQL_CONNECT_PARALLELISM = int(os.environ.get("SQL_CONNECT_PARALLELISM", "2"))
_sql_connect_semaphore = threading.BoundedSemaphore(SQL_CONNECT_PARALLELISM)

# One set-based round trip per chunk instead of a SELECT+INSERT pair per row.
# The correlated NOT EXISTS probe keeps the write idempotent under redelivery;
# OUTPUT tells us which keys were fresh so pre-existing rows can be verified
# for evidence identity in a single follow-up SELECT.
BATCH_INSERT_HEAD = """
INSERT INTO railsync.sb_event_archive
  (tenant_id, namespace_fqdn, topic, subscription, sequence_number,
   message_id, enqueued_time_text, subject, correlation_id, content_type,
   app_props, body, body_sha256, enqueued_time)
OUTPUT inserted.sequence_number
SELECT v.tenant_id, v.namespace_fqdn, v.topic, v.subscription, v.sequence_number,
   v.message_id, v.enqueued_time_text, v.subject, v.correlation_id, v.content_type,
   v.app_props, v.body, v.body_sha256,
   CONVERT(datetimeoffset(7), v.enqueued_time_text, 127)
FROM (VALUES {value_rows}) AS v(tenant_id, namespace_fqdn, topic, subscription, sequence_number,
   message_id, enqueued_time_text, subject, correlation_id, content_type, app_props, body, body_sha256)
WHERE NOT EXISTS (SELECT 1 FROM railsync.sb_event_archive AS a
  WHERE a.tenant_id = v.tenant_id AND a.namespace_fqdn = v.namespace_fqdn
    AND a.topic = v.topic AND a.subscription = v.subscription
    AND a.sequence_number = v.sequence_number)
"""

PROBE_SQL = """
SELECT sequence_number, message_id, enqueued_time_text, subject, correlation_id,
       content_type, app_props, body, body_sha256
FROM railsync.sb_event_archive
WHERE tenant_id = ? AND namespace_fqdn = ? AND topic = ?
  AND subscription = ? AND sequence_number IN ({sequences})
"""


def _batch_insert(chunk):
    """Build the set-based insert for a chunk of rows; returns (sql, params)."""
    value_rows = ",".join("(?,?,?,?,?,?,?,?,?,?,?,?,?)" for _ in chunk)
    params = []
    for row in chunk:
        params.extend(row[:13])
    return BATCH_INSERT_HEAD.format(value_rows=value_rows), params


class EvidenceConflict(RuntimeError):
    pass


def _odbc_value(value):
    return "{" + value.replace("}", "}}") + "}"


def _sql_dsn():
    server = os.environ.get("SQL_SERVER")
    database = os.environ.get("SQL_DATABASE")
    if not server or not database:
        raise RuntimeError("SQL_SERVER and SQL_DATABASE are required")
    authentication = os.environ.get("SQL_AUTHENTICATION", "ActiveDirectoryToken")
    if authentication not in {
        "ActiveDirectoryToken",
        "ActiveDirectoryMsi",
        "ActiveDirectoryServicePrincipal",
        "SqlPassword",
    }:
        raise ValueError("unsupported SQL_AUTHENTICATION")
    values = {
        "Driver": "ODBC Driver 18 for SQL Server",
        "Server": server,
        "Database": database,
        "Encrypt": "yes",
        "TrustServerCertificate": "no",
        "APP": SERVICE_NAME,
    }
    if authentication != "ActiveDirectoryToken":
        values["Authentication"] = authentication
    user = os.environ.get("SQL_USER")
    password = os.environ.get("SQL_PASSWORD")
    if authentication in {"ActiveDirectoryServicePrincipal", "SqlPassword"} and (
        not user or not password
    ):
        raise RuntimeError(
            "SQL_USER and SQL_PASSWORD are required for selected authentication"
        )
    if authentication in {"ActiveDirectoryToken", "ActiveDirectoryMsi"} and password:
        raise ValueError("SQL_PASSWORD is not permitted for managed identity")
    if authentication == "ActiveDirectoryToken" and user:
        raise ValueError("use AZURE_CLIENT_ID, not SQL_USER, for token authentication")
    if user:
        values["UID"] = user
    if password:
        values["PWD"] = password
    return (
        ";".join(key + "=" + _odbc_value(value) for key, value in values.items()) + ";"
    )


def _connect_sql():
    dsn = _sql_dsn()
    options = {"autocommit": False, "timeout": SQL_CONNECT_TIMEOUT}
    if (
        os.environ.get("SQL_AUTHENTICATION", "ActiveDirectoryToken")
        == "ActiveDirectoryToken"
    ):
        token = sql_credential.get_token(
            "https://database.windows.net/.default"
        ).token.encode("utf-16-le")
        options["attrs_before"] = {1256: struct.pack("<I", len(token)) + token}
    with _sql_connect_semaphore:
        return pyodbc.connect(dsn, **options)


def _tenant_id():
    return str(uuid.UUID(os.environ["ARCHIVE_TENANT_ID"]))


def _namespace():
    value = os.environ.get("SERVICE_BUS_NAMESPACE_FQDN") or os.environ.get(
        "KORENET_SERVICEBUS_NAMESPACE"
    )
    if not value:
        raise RuntimeError("explicit service bus namespace is required")
    return value.lower() if "." in value else value.lower() + ".servicebus.windows.net"


def _sb_client():
    fqdn = _namespace()
    sas = os.environ.get("ServiceBusConnectionString") or os.environ.get(
        "SERVICEBUS_CONNECTION_STRING"
    )
    if sas:
        client = ServiceBusClient.from_connection_string(sas)
        if client.fully_qualified_namespace.lower() != fqdn:
            client.close()
            raise ValueError(
                "Service Bus namespace does not match archive configuration"
            )
        return client
    client_id = os.environ.get("AZURE_CLIENT_ID")
    credential = (
        ManagedIdentityCredential(client_id=client_id)
        if client_id
        else DefaultAzureCredential()
    )
    return ServiceBusClient(fully_qualified_namespace=fqdn, credential=credential)


def _typed(value):
    if isinstance(value, bytes):
        return {"type": "bytes", "value": value.hex()}
    if isinstance(value, uuid.UUID):
        return {"type": "uuid", "value": str(value)}
    if isinstance(value, datetime):
        return {"type": "datetime", "value": value.isoformat()}
    if isinstance(value, Decimal):
        return {"type": "decimal", "value": str(value)}
    if value is None or isinstance(value, (str, bool, int, float)):
        return {"type": type(value).__name__, "value": value}
    if isinstance(value, (list, tuple)):
        return {"type": type(value).__name__, "value": [_typed(item) for item in value]}
    if isinstance(value, dict):
        entries = [[_typed(key), _typed(item)] for key, item in value.items()]
        entries.sort(key=lambda entry: _json(entry[0]))
        return {"type": "dict", "value": entries}
    raise ValueError("unsupported AMQP evidence type")


def _json(value):
    return json.dumps(
        value, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":")
    )


def _norm_props(msg):
    return _typed(getattr(msg, "application_properties", None))


def _validate_tenant(message, tenant_id):
    properties = getattr(message, "application_properties", None) or {}
    for key in ("tenantId", "tenant_id", b"tenantId", b"tenant_id"):
        if key in properties:
            value = properties[key]
            if isinstance(value, bytes):
                value = value.decode("ascii")
            if value is None or str(value) == "":
                continue
            if str(uuid.UUID(str(value))) != tenant_id:
                raise ValueError("message tenant does not match archive tenant")


def _rows(batch, topic, sub):
    rows = []
    tenant_id = _tenant_id()
    for message in batch:
        _validate_tenant(message, tenant_id)
        if message.body_type != AmqpMessageBodyType.DATA:
            raise ValueError("only lossless AMQP DATA bodies are supported")
        sequence = message.sequence_number
        if (
            isinstance(sequence, bool)
            or not isinstance(sequence, int)
            or not 0 <= sequence <= 9223372036854775807
        ):
            raise ValueError("invalid sequence number")
        timestamp = message.enqueued_time_utc
        if not isinstance(timestamp, datetime) or timestamp.utcoffset() is None:
            raise ValueError("timezone-aware enqueue timestamp is required")
        timestamp_text = timestamp.isoformat(timespec="microseconds")
        body = b"".join(message.body)
        rows.append(
            (
                tenant_id,
                _namespace(),
                topic,
                sub,
                sequence,
                _json(_typed(message.message_id)),
                timestamp_text,
                _json(_typed(message.subject)),
                _json(_typed(message.correlation_id)),
                _json(_typed(message.content_type)),
                _json(_norm_props(message)),
                body,
                hashlib.sha256(body).hexdigest(),
            )
        )
    return rows


_sql_local = threading.local()


def _sql_connection():
    # Reuse one connection per consumer thread: a fresh login per batch costs
    # seconds against a saturated instance and multiplies login-worker pressure.
    # Any failure discards the cached connection so the next batch reconnects.
    connection = getattr(_sql_local, "connection", None)
    if connection is None:
        connection = _connect_sql()
        connection.timeout = SQL_STATEMENT_TIMEOUT
        _sql_local.connection = connection
    return connection


def _discard_sql_connection():
    connection = getattr(_sql_local, "connection", None)
    if connection is not None:
        _sql_local.connection = None
        try:
            connection.close()
        except Exception:
            pass


def _archive_batch(batch, topic, sub):
    rows = _rows(batch, topic, sub)
    connection = _sql_connection()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute("SET XACT_ABORT ON;")
            cursor.execute(DURABILITY_SQL)
            durability = cursor.fetchone()
            if durability is None or durability[0] not in {"DISABLED", "ALLOWED"}:
                raise RuntimeError("SQL Server durable commits are not guaranteed")
            # In-memory dedupe: identical key+evidence collapses, identical key
            # with different evidence is a conflict before SQL is even touched.
            unique = {}
            for row in rows:
                prior = unique.get(row[4])
                if prior is not None and tuple(prior[5:13]) != tuple(row[5:13]):
                    raise EvidenceConflict(
                        "batch contains duplicate archive key with different evidence"
                    )
                unique[row[4]] = row
            rows = list(unique.values())
            # Probe once per chunk under READ COMMITTED with no lock hints.
            # Archive rows are immutable, so evidence read here cannot change
            # underneath us; the primary key is the atomicity backstop for the
            # probe/insert race (a concurrent insert of the same key produces a
            # key violation, the batch rolls back, and redelivery reconciles).
            existing = {}
            for start in range(0, len(rows), WRITE_CHUNK):
                chunk = rows[start : start + WRITE_CHUNK]
                sequences = ",".join("?" for _ in chunk)
                cursor.execute(
                    PROBE_SQL.format(sequences=sequences),
                    rows[0][0],
                    rows[0][1],
                    rows[0][2],
                    rows[0][3],
                    *[row[4] for row in chunk],
                )
                for record in cursor.fetchall():
                    existing[record[0]] = tuple(record[1:])
            fresh = []
            for row in rows:
                evidence = existing.get(row[4])
                if evidence is None:
                    fresh.append(row)
                elif evidence != tuple(row[5:13]):
                    raise EvidenceConflict(
                        "duplicate archive key contains different evidence"
                    )
            for start in range(0, len(fresh), WRITE_CHUNK):
                chunk = fresh[start : start + WRITE_CHUNK]
                sql, params = _batch_insert(chunk)
                cursor.execute(sql, *params)
                cursor.fetchall()
            connection.commit()
        finally:
            cursor.close()
    except Exception:
        try:
            connection.rollback()
        except Exception:
            pass
        _discard_sql_connection()
        raise


def _safe_error_details(error):
    details = {"errorType": type(error).__name__}
    if type(error).__module__ != "pyodbc":
        return details
    args = getattr(error, "args", ())
    if args and isinstance(args[0], str) and re.fullmatch(r"[A-Z0-9]{5}", args[0]):
        details["sqlState"] = args[0]
    recognized = {
        208,
        229,
        1205,
        4060,
        10928,
        10929,
        18456,
        40197,
        40501,
        40613,
        49918,
        49919,
        49920,
    }
    native_codes = set()
    for value in args:
        if isinstance(value, str):
            native_codes.update(
                int(code)
                for code in re.findall(r"\((\d{1,5})\)", value[:8192])
                if int(code) in recognized
            )
    details["sqlNativeCodes"] = sorted(native_codes)
    if details.get("sqlState") == "HYT00":
        text = " ".join(str(value).lower() for value in args)
        if "login timeout" in text:
            details["sqlTimeoutPhase"] = "login"
        elif "query timeout" in text or "execution timeout" in text:
            details["sqlTimeoutPhase"] = "query"
    return details


def _report_error(sb, code, message=None, *, error=None, topic=None, subscription=None):
    properties = getattr(message, "application_properties", None) or {}
    correlation = getattr(message, "correlation_id", None)
    payload = {
        "source": SERVICE_NAME,
        "eventType": code,
        "severity": "HIGH",
        "tenantId": os.environ.get("ARCHIVE_TENANT_ID"),
        "correlationId": (
            str(correlation) if correlation is not None else str(uuid.uuid4())
        ),
        "causationId": (
            str(message.message_id)
            if message is not None and message.message_id is not None
            else None
        ),
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
    }
    if error is not None:
        payload.update(_safe_error_details(error))
    if topic is not None:
        payload["archiveTopic"] = topic
    if subscription is not None:
        payload["archiveSubscription"] = subscription
    logger.error(_json(payload))
    if properties.get("archiverDiagnostic") or properties.get(b"archiverDiagnostic"):
        return
    diag_key = (code, topic or "", subscription or "")
    now = time.monotonic()
    with diag_lock:
        if now - diag_last_sent.get(diag_key, 0.0) < DIAG_THROTTLE_SECONDS:
            return
        diag_last_sent[diag_key] = now
    try:
        with sb.get_topic_sender(topic_name="korenet-infrastructure-errors") as sender:
            sender.send_messages(
                ServiceBusMessage(
                    _json(payload), application_properties={"archiverDiagnostic": True}
                )
            )
    except Exception:
        logger.error(_json({**payload, "eventType": "ARCHIVER_ERROR_ROUTING_FAILED"}))
    webhook = os.environ.get("ARCHIVER_TEAMS_WEBHOOK_URL")
    if webhook:
        try:
            if not webhook.startswith("https://"):
                raise ValueError("Teams webhook requires HTTPS")
            request = Request(
                webhook,
                data=_json({"text": _json(payload)}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=10) as response:
                if response.status >= 300:
                    raise RuntimeError("Teams notification failed")
        except Exception:
            logger.error(
                _json({**payload, "eventType": "ARCHIVER_TEAMS_ROUTING_FAILED"})
            )
    elif not _teams_state["warned"]:
        _teams_state["warned"] = True
        logger.warning(_json({**payload, "eventType": "ARCHIVER_TEAMS_NOT_CONFIGURED"}))


def _abandon(receiver, message, sb):
    try:
        receiver.abandon_message(message)
    except Exception as error:
        _report_error(sb, "ARCHIVER_ABANDON_FAILED", message, error=error)


def _process_batch(receiver, batch, topic, sub, sb):
    try:
        _archive_batch(batch, topic, sub)
    except Exception as error:
        code = (
            "ARCHIVER_EVIDENCE_CONFLICT"
            if isinstance(error, EvidenceConflict)
            else "ARCHIVER_WRITE_FAILED"
        )
        for message in batch:
            _abandon(receiver, message, sb)
            _report_error(sb, code, message, error=error, topic=topic, subscription=sub)
        return 0
    completed = 0
    for message in batch:
        try:
            receiver.complete_message(message)
            completed += 1
        except Exception as error:
            _abandon(receiver, message, sb)
            _report_error(
                sb,
                "ARCHIVER_COMPLETE_FAILED",
                message,
                error=error,
                topic=topic,
                subscription=sub,
            )
    return completed


def _target(target):
    topic, separator, rest = target.partition(":")
    subscription, suffix_separator, suffix = rest.partition("|")
    if (
        not separator
        or not topic
        or not subscription
        or ":" in rest
        or (suffix_separator and suffix.upper() != "DLQ")
        or len(topic) > 260
        or len(subscription) > 260
        or topic != topic.strip()
        or subscription != subscription.strip()
    ):
        raise ValueError("invalid ARCHIVE_TARGETS entry")
    return topic, subscription, bool(suffix_separator)


def _pump(receiver_factory, topic, archive_sub):
    label = topic + "/" + archive_sub
    with stats_lock:
        stats[label] = 0
    while True:
        sb = None
        try:
            with _sb_client() as sb:
                with AutoLockRenewer(max_lock_renewal_duration=300) as renewer:
                    with receiver_factory(sb, renewer) as receiver:
                        while True:
                            batch = receiver.receive_messages(
                                max_message_count=WRITE_CHUNK, max_wait_time=10
                            )
                            if not batch:
                                continue
                            completed = _process_batch(
                                receiver, batch, topic, archive_sub, sb
                            )
                            with stats_lock:
                                stats[label] += completed
                            if not completed:
                                time.sleep(5)
        except Exception as error:
            _report_error(
                sb,
                "ARCHIVER_RECEIVER_FAILED",
                error=error,
                topic=topic,
                subscription=archive_sub,
            )
            time.sleep(15)


def _consume(target):
    topic, subscription, is_dlq = _target(target)
    archive_sub = subscription + ("|DLQ" if is_dlq else "")

    def receiver_factory(sb, renewer):
        return sb.get_subscription_receiver(
            topic_name=topic,
            subscription_name=subscription,
            sub_queue=ServiceBusSubQueue.DEAD_LETTER if is_dlq else None,
            receive_mode=ServiceBusReceiveMode.PEEK_LOCK,
            max_wait_time=10,
            prefetch_count=0,
            auto_lock_renewer=renewer,
        )

    _pump(receiver_factory, topic, archive_sub)


def _queue_target(target):
    queue, separator, suffix = target.partition("|")
    if (
        not queue
        or ":" in queue
        or len(queue) > 240
        or queue != queue.strip()
        or (separator and suffix.upper() != "DLQ")
    ):
        raise ValueError("invalid ARCHIVE_QUEUE_TARGETS entry")
    return queue, bool(separator)


def _consume_queue(target):
    queue, is_dlq = _queue_target(target)
    topic = "queue:" + queue
    archive_sub = "queue" + ("|DLQ" if is_dlq else "")

    def receiver_factory(sb, renewer):
        return sb.get_queue_receiver(
            queue_name=queue,
            sub_queue=ServiceBusSubQueue.DEAD_LETTER if is_dlq else None,
            receive_mode=ServiceBusReceiveMode.PEEK_LOCK,
            max_wait_time=10,
            prefetch_count=0,
            auto_lock_renewer=renewer,
        )

    _pump(receiver_factory, topic, archive_sub)


def _heartbeat():
    while True:
        time.sleep(HEARTBEAT_EVERY)
        with stats_lock:
            snapshot = dict(stats)
        logger.info(
            _json(
                {
                    "source": SERVICE_NAME,
                    "eventType": "ARCHIVER_HEARTBEAT",
                    "correlationId": None,
                    "severity": "INFO",
                    "timestampUtc": datetime.now(timezone.utc).isoformat(),
                    "completed": snapshot,
                }
            )
        )


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if os.path.exists(READY_FILE):
        os.remove(READY_FILE)
    _tenant_id()
    _namespace()
    raw = os.environ.get("ARCHIVE_TARGETS", "")
    targets = list(
        dict.fromkeys(
            target.strip()
            for target in raw.replace("\n", ";").split(";")
            if target.strip()
        )
    )
    if not targets:
        raise RuntimeError("ARCHIVE_TARGETS empty")
    for target in targets:
        _target(target)
    connection = _connect_sql()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(SELECT_SQL, _tenant_id(), _namespace(), "", "", 0)
            cursor.fetchone()
            connection.rollback()
        finally:
            cursor.close()
    finally:
        connection.close()
    queue_targets = list(
        dict.fromkeys(
            target.strip()
            for target in os.environ.get("ARCHIVE_QUEUE_TARGETS", "")
            .replace("\n", ";")
            .split(";")
            if target.strip()
        )
    )
    for target in queue_targets:
        _queue_target(target)

    def delayed_consume(target):
        delay = (int(hashlib.sha256(target.encode()).hexdigest()[:4], 16) % 100) / 10
        time.sleep(delay)
        _consume(target)

    def delayed_consume_queue(target):
        delay = (
            int(hashlib.sha256(("queue:" + target).encode()).hexdigest()[:4], 16) % 100
        ) / 10
        time.sleep(delay)
        _consume_queue(target)

    for target in targets:
        threading.Thread(target=delayed_consume, args=(target,), daemon=True).start()
    for target in queue_targets:
        threading.Thread(
            target=delayed_consume_queue, args=(target,), daemon=True
        ).start()
    threading.Thread(target=_heartbeat, daemon=True).start()
    with open(READY_FILE, "w") as marker:
        marker.write(
            f"{SERVICE_NAME} targets={len(targets)} queueTargets={len(queue_targets)}\n"
        )
    threading.Event().wait()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        _report_error(None, "ARCHIVER_STARTUP_FAILED", error=error)
        raise SystemExit(1) from None
