"""Opt-in transactional NCD change notifications and bounded at-least-once relay."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone

LOGGER = logging.getLogger(__name__)
TOPIC = "ncd-instruments"
MAX_ATTEMPTS = 5
LEASE_SECONDS = 120
DDL = """
CREATE TABLE IF NOT EXISTS ncd_event_outbox (
    message_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'LEASED', 'DISPATCHED', 'DEAD')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    available_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    lease_until TIMESTAMPTZ,
    lease_token UUID,
    last_error_type TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    dispatched_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_ncd_outbox_pending
    ON ncd_event_outbox (tenant_id, available_at, created_at)
    WHERE status IN ('PENDING', 'LEASED');
CREATE TABLE IF NOT EXISTS ncd_event_inbox (
    tenant_id UUID NOT NULL,
    consumer_id TEXT NOT NULL,
    message_id UUID NOT NULL,
    payload_sha256 TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, consumer_id, message_id)
);
"""


def enabled() -> bool:
    value = os.environ.get("NCD_EVENT_OUTBOX_ENABLED", "false").strip().lower()
    if value not in ("true", "false"):
        raise ValueError("NCD_EVENT_OUTBOX_ENABLED must be true or false")
    return value == "true"


def tenant_id() -> str:
    return str(uuid.UUID(os.environ["NCD_EVENT_TENANT_ID"]))


def stage_change(cursor, operation: str, instrument: dict) -> None:
    if not enabled():
        return
    tenant = tenant_id()
    for field in ("tenant_id", "tenantId"):
        recorded_tenant = instrument.get(field)
        if (
            recorded_tenant is not None
            and str(uuid.UUID(str(recorded_tenant))) != tenant
        ):
            raise ValueError("NCD outbox tenant mismatch")
    if operation not in ("INSERT", "UPDATE", "DELETE"):
        raise ValueError("Unsupported NCD change operation")
    if not instrument.get("ncd_id") or not instrument.get("instrument_kore_id"):
        raise ValueError("NCD change requires instrument identity")
    snapshot = json.dumps(
        instrument, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    message_id = str(uuid.uuid4())
    correlation = instrument.get("correlationId") or message_id
    payload = {
        "schemaVersion": 1,
        "eventType": "NCD.RegistryChanged",
        "messageId": message_id,
        "tenantId": tenant,
        "correlationId": correlation,
        "causationId": instrument.get("causationId") or correlation,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "source": "ncd-portal",
        "operation": operation,
        "ncdId": instrument["ncd_id"],
        "instrumentKoreId": instrument["instrument_kore_id"],
        "snapshotSha256": hashlib.sha256(snapshot.encode("utf-8")).hexdigest(),
    }
    cursor.execute(
        ("INSERT INTO ncd.EventOutbox (message_id, tenant_id, payload) VALUES (?, ?, ?)"
         if _sql_enabled() else "INSERT INTO ncd_event_outbox (message_id, tenant_id, payload) VALUES (%s, %s, %s::jsonb)"),
        (message_id, tenant, json.dumps(payload, allow_nan=False)),
    )


def _sql_enabled():
    return bool(os.environ.get("NCD_SQL_WRITER_CONNECTION_STRING", "").strip())


def _sql_query(connect, statement, parameters, *, one=False):
    connection = connect()
    try:
        cursor = connection.cursor()
        cursor.execute("SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL READ COMMITTED;")
        cursor.execute(statement, parameters)
        result = cursor.fetchone() if one else cursor.fetchall()
        connection.commit()
        return result
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def provision(connect) -> None:
    if _sql_enabled():
        raise RuntimeError("Provision NCD SQL using the versioned migration artifact, never runtime DDL")
    connection = connect()
    try:
        with connection, connection.cursor() as cursor:
            cursor.execute(DDL)
    finally:
        connection.close()


def consume_once(connect, consumer_id: str, payload: dict, handler) -> bool:
    """Deduplicate effects made with this cursor; external effects are not atomic."""
    tenant = tenant_id()
    if (
        not isinstance(consumer_id, str)
        or not consumer_id.strip()
        or len(consumer_id) > 128
    ):
        raise ValueError("A bounded consumer identity is required")
    if (
        payload.get("tenantId") != tenant
        or payload.get("eventType") != "NCD.RegistryChanged"
    ):
        raise ValueError("Unexpected NCD event tenant or type")
    message_id = str(uuid.UUID(payload["messageId"]))
    digest = hashlib.sha256(
        json.dumps(
            payload, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    ).hexdigest()
    connection = connect()
    try:
        if _sql_enabled():
            try:
                cursor = connection.cursor()
                cursor.execute("SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;")
                cursor.execute("SELECT payload_sha256 FROM ncd.EventInbox WITH (UPDLOCK,HOLDLOCK) WHERE tenant_id=? AND consumer_id=? AND message_id=?",
                               (tenant, consumer_id, message_id))
                prior = cursor.fetchone()
                if prior:
                    if prior[0] != digest:
                        raise ValueError("Duplicate NCD message has different content")
                    connection.rollback()
                    return False
                cursor.execute("INSERT ncd.EventInbox (tenant_id,consumer_id,message_id,payload_sha256) VALUES (?,?,?,?)",
                               (tenant, consumer_id, message_id, digest))
                handler(cursor, payload)
                connection.commit()
                return True
            except Exception:
                connection.rollback()
                raise
        with connection, connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO ncd_event_inbox
                       (tenant_id, consumer_id, message_id, payload_sha256)
                   VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING""",
                (tenant, consumer_id, message_id, digest),
            )
            if cursor.rowcount == 0:
                cursor.execute(
                    """SELECT payload_sha256 FROM ncd_event_inbox
                        WHERE tenant_id = %s AND consumer_id = %s AND message_id = %s""",
                    (tenant, consumer_id, message_id),
                )
                if cursor.fetchone() != (digest,):
                    raise ValueError("Duplicate NCD message has different content")
                return False
            handler(cursor, payload)
            return True
    finally:
        connection.close()


def queue_status(connect) -> dict:
    tenant = tenant_id()
    if _sql_enabled():
        rows = _sql_query(connect,
            "SELECT status,COUNT(*),MIN(created_at),SUM(CASE WHEN status='LEASED' AND lease_until<=SYSUTCDATETIME() THEN 1 ELSE 0 END) FROM ncd.EventOutbox WHERE tenant_id=? GROUP BY status", (tenant,))
        return {"tenantId": tenant, "deliveryScope": "BROKER_ACKNOWLEDGMENT_ONLY",
                "consumerDeliveryVerified": False, "counts": {status: next((row[1] for row in rows if row[0] == status), 0) for status in ("PENDING", "LEASED", "DISPATCHED", "DEAD")},
                "oldestCreatedAt": {row[0]: str(row[2]) for row in rows}, "expiredLeases": sum(row[3] for row in rows)}
    connection = connect()
    try:
        with connection, connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.execute(
                """SELECT status, COUNT(*), MIN(created_at),
                          COUNT(*) FILTER (WHERE status = 'LEASED' AND lease_until <= NOW())
                     FROM ncd_event_outbox WHERE tenant_id = %s GROUP BY status""",
                (tenant,),
            )
            rows = cursor.fetchall()
    finally:
        connection.close()
    result = {
        "tenantId": tenant,
        "deliveryScope": "BROKER_ACKNOWLEDGMENT_ONLY",
        "consumerDeliveryVerified": False,
        "counts": {status: 0 for status in ("PENDING", "LEASED", "DISPATCHED", "DEAD")},
        "oldestCreatedAt": {},
        "expiredLeases": 0,
    }
    for status, count, oldest, expired in rows:
        result["counts"][status] = count
        result["oldestCreatedAt"][status] = oldest.isoformat()
        result["expiredLeases"] += expired
    return result


def _claim(connect, tenant: str):
    if _sql_enabled():
        token = str(uuid.uuid4())
        row = _sql_query(connect,
            "WITH candidate AS (SELECT TOP (1) * FROM ncd.EventOutbox WITH (UPDLOCK,READPAST,ROWLOCK) WHERE tenant_id=? AND attempts<? AND ((status='PENDING' AND available_at<=SYSUTCDATETIME()) OR (status='LEASED' AND lease_until<=SYSUTCDATETIME())) ORDER BY created_at,message_id) UPDATE candidate SET status='LEASED',attempts=attempts+1,lease_token=?,lease_until=DATEADD(second,?,SYSUTCDATETIME()) OUTPUT inserted.message_id,inserted.payload,inserted.attempts;",
            (tenant, MAX_ATTEMPTS, token, LEASE_SECONDS), one=True)
        return (str(row[0]), json.loads(row[1]), row[2], token) if row else None
    connection = connect()
    token = str(uuid.uuid4())
    try:
        with connection, connection.cursor() as cursor:
            cursor.execute(
                """WITH candidate AS (
                    SELECT message_id FROM ncd_event_outbox
                    WHERE tenant_id = %s AND attempts < %s
                      AND ((status = 'PENDING' AND available_at <= NOW())
                        OR (status = 'LEASED' AND lease_until <= NOW()))
                    ORDER BY created_at, message_id
                    FOR UPDATE SKIP LOCKED LIMIT 1
                )
                UPDATE ncd_event_outbox AS event
                   SET status = 'LEASED', attempts = attempts + 1,
                       lease_token = %s, lease_until = NOW() + %s * INTERVAL '1 second'
                  FROM candidate WHERE event.message_id = candidate.message_id
                RETURNING event.message_id, event.payload, event.attempts""",
                (tenant, MAX_ATTEMPTS, token, LEASE_SECONDS),
            )
            row = cursor.fetchone()
            return (*row, token) if row else None
    finally:
        connection.close()


def _finish(connect, tenant, message_id, token, attempts, error_type=None):
    status = (
        "DISPATCHED"
        if error_type is None
        else ("DEAD" if attempts >= MAX_ATTEMPTS else "PENDING")
    )
    if _sql_enabled():
        row = _sql_query(connect,
            "UPDATE ncd.EventOutbox SET status=?,last_error_type=?,available_at=DATEADD(second,?,SYSUTCDATETIME()),dispatched_at=CASE WHEN ?='DISPATCHED' THEN SYSUTCDATETIME() ELSE dispatched_at END,lease_token=NULL,lease_until=NULL OUTPUT inserted.message_id WHERE message_id=? AND tenant_id=? AND lease_token=? AND status='LEASED' AND lease_until>SYSUTCDATETIME()",
            (status, error_type, min(300, 2**attempts), status, str(message_id), tenant, token), one=True)
        if row is None:
            raise RuntimeError("NCD outbox lease lost; delivery may be ambiguous")
        return status
    connection = connect()
    try:
        with connection, connection.cursor() as cursor:
            cursor.execute(
                """UPDATE ncd_event_outbox
                      SET status = %s, last_error_type = %s,
                          available_at = NOW() + %s * INTERVAL '1 second',
                          dispatched_at = CASE WHEN %s = 'DISPATCHED' THEN NOW()
                                               ELSE dispatched_at END,
                          lease_token = NULL, lease_until = NULL
                    WHERE message_id = %s AND tenant_id = %s AND lease_token = %s
                      AND status = 'LEASED' AND lease_until > NOW()""",
                (
                    status,
                    error_type,
                    min(300, 2**attempts),
                    status,
                    str(message_id),
                    tenant,
                    token,
                ),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("NCD outbox lease lost; delivery may be ambiguous")
    finally:
        connection.close()
    return status


def _expire_exhausted(connect, tenant):
    if _sql_enabled():
        rows = _sql_query(connect,
            "WITH expired AS (SELECT TOP (100) * FROM ncd.EventOutbox WITH (UPDLOCK,READPAST,ROWLOCK) WHERE tenant_id=? AND status='LEASED' AND attempts>=? AND lease_until<=SYSUTCDATETIME() ORDER BY created_at) UPDATE expired SET status='DEAD',last_error_type='LeaseExpired',lease_token=NULL,lease_until=NULL OUTPUT inserted.payload;",
            (tenant, MAX_ATTEMPTS))
        return [json.loads(row[0]) for row in rows]
    connection = connect()
    try:
        with connection, connection.cursor() as cursor:
            cursor.execute(
                """WITH expired AS (
                    SELECT message_id FROM ncd_event_outbox
                    WHERE tenant_id = %s AND status = 'LEASED'
                      AND attempts >= %s AND lease_until <= NOW()
                    ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 100
                )
                UPDATE ncd_event_outbox AS event
                   SET status = 'DEAD', last_error_type = 'LeaseExpired',
                       lease_token = NULL, lease_until = NULL
                  FROM expired WHERE event.message_id = expired.message_id
                RETURNING event.payload""",
                (tenant, MAX_ATTEMPTS),
            )
            return [row[0] for row in cursor.fetchall()]
    finally:
        connection.close()


def _report_failure(payload, error_type, report_error):
    event = {
        "eventType": "NCD.OutboxDeliveryFailed",
        "correlationId": payload["correlationId"],
        "causationId": payload["messageId"],
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "source": "ncd-outbox-relay",
        "severity": "HIGH",
        "exceptionType": error_type,
    }
    LOGGER.error(json.dumps(event))
    try:
        report_error(event)
    except Exception as error:
        LOGGER.error(
            json.dumps(
                {
                    **event,
                    "eventType": "NCD.OutboxErrorRoutingFailed",
                    "exceptionType": type(error).__name__,
                }
            )
        )
        raise RuntimeError("NCD outbox alert routing failed") from None


def relay_batch(connect, publish, report_error, *, limit=20) -> dict:
    if not enabled():
        raise RuntimeError("NCD outbox relay is not enabled")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("NCD outbox batch limit must be 1..100")
    tenant = tenant_id()
    result = {"dispatched": 0, "pending": 0, "dead": 0}
    for payload in _expire_exhausted(connect, tenant):
        result["dead"] += 1
        _report_failure(payload, "LeaseExpired", report_error)
    for _ in range(limit):
        claim = _claim(connect, tenant)
        if claim is None:
            break
        message_id, payload, attempts, token = claim
        try:
            if publish(payload) is not True:
                raise RuntimeError("Broker acknowledgment not received")
        except Exception as error:
            status = _finish(
                connect, tenant, message_id, token, attempts, type(error).__name__
            )
            result[status.lower()] += 1
            _report_failure(payload, type(error).__name__, report_error)
        else:
            _finish(connect, tenant, message_id, token, attempts)
            result["dispatched"] += 1
            LOGGER.info(
                json.dumps(
                    {
                        "eventType": "NCD.OutboxBrokerAcknowledged",
                        "correlationId": payload["correlationId"],
                        "causationId": payload["messageId"],
                        "timestampUtc": datetime.now(timezone.utc).isoformat(),
                        "source": "ncd-outbox-relay",
                        "severity": "INFO",
                        "attempts": attempts,
                    }
                )
            )
    return result


def _send(topic, payload):
    namespace = os.environ["NCD_EVENT_SERVICEBUS_NAMESPACE"].strip()
    if not re.fullmatch(r"[a-z0-9-]+\.servicebus\.windows\.net", namespace):
        raise ValueError(
            "NCD_EVENT_SERVICEBUS_NAMESPACE must be a Service Bus hostname"
        )
    if topic not in (TOPIC, "korenet-infrastructure-errors"):
        raise ValueError("Unsupported NCD outbox topic")
    body = json.dumps(payload, allow_nan=False)
    message_id = payload.get("messageId") or payload.get("causationId")
    for value in (message_id, payload.get("correlationId"), payload.get("eventType")):
        if not isinstance(value, str) or not value.strip() or len(value) > 128:
            raise ValueError(
                "NCD event requires bounded message, correlation and type identifiers"
            )

    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    with DefaultAzureCredential() as credential:
        with ServiceBusClient(namespace, credential, retry_total=2) as client:
            with client.get_topic_sender(topic_name=topic, socket_timeout=5) as sender:
                sender.send_messages(
                    ServiceBusMessage(
                        body,
                        content_type="application/json",
                        message_id=message_id,
                        correlation_id=payload["correlationId"],
                        subject=payload["eventType"],
                    ),
                    timeout=10,
                )
    return True


def render_relay_job(
    *,
    image,
    namespace,
    service_account,
    database_secret,
    database_secret_key,
    database,
    tenant,
    servicebus_namespace,
):
    if not re.fullmatch(
        r"korenetsacr\.azurecr\.io/korenet/ncd-portal@sha256:[0-9a-f]{64}", image
    ):
        raise ValueError("Relay image must be the immutable NCD Portal digest")
    for value in (namespace, service_account, database_secret):
        if (
            not isinstance(value, str)
            or len(value) > 63
            or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", value)
        ):
            raise ValueError("Relay Kubernetes resource name is invalid")
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,253}", database_secret_key):
        raise ValueError("Relay database secret key is invalid")
    if not re.fullmatch(r"[A-Za-z0-9_]{1,63}", database):
        raise ValueError("Relay database name is invalid")
    if not re.fullmatch(r"[a-z0-9-]+\.servicebus\.windows\.net", servicebus_namespace):
        raise ValueError("Relay Service Bus namespace is invalid")
    tenant = str(uuid.UUID(tenant))
    return {
        "apiVersion": "batch/v1",
        "kind": "CronJob",
        "metadata": {"name": "ncd-event-outbox-relay", "namespace": namespace},
        "spec": {
            "schedule": "* * * * *",
            "suspend": True,
            "concurrencyPolicy": "Forbid",
            "startingDeadlineSeconds": 60,
            "successfulJobsHistoryLimit": 1,
            "failedJobsHistoryLimit": 3,
            "jobTemplate": {
                "spec": {
                    "backoffLimit": 0,
                    "activeDeadlineSeconds": 90,
                    "template": {
                        "metadata": {"labels": {"azure.workload.identity/use": "true"}},
                        "spec": {
                            "serviceAccountName": service_account,
                            "restartPolicy": "Never",
                            "securityContext": {
                                "runAsNonRoot": True,
                                "runAsUser": 1002,
                                "seccompProfile": {"type": "RuntimeDefault"},
                            },
                            "containers": [
                                {
                                    "name": "relay",
                                    "image": image,
                                    "imagePullPolicy": "IfNotPresent",
                                    "command": [
                                        "python",
                                        "-B",
                                        "-m",
                                        "korenet_infrastructure.persistence.ncd_event_outbox",
                                    ],
                                    "args": ["--limit", "5"],
                                    "securityContext": {
                                        "allowPrivilegeEscalation": False,
                                        "readOnlyRootFilesystem": True,
                                        "capabilities": {"drop": ["ALL"]},
                                    },
                                    "resources": {
                                        "requests": {"cpu": "50m", "memory": "128Mi"},
                                        "limits": {"cpu": "250m", "memory": "256Mi"},
                                    },
                                    "env": [
                                        {
                                            "name": "NCD_EVENT_OUTBOX_ENABLED",
                                            "value": "true",
                                        },
                                        {
                                            "name": "NCD_EVENT_TENANT_ID",
                                            "value": tenant,
                                        },
                                        {
                                            "name": "NCD_EVENT_SERVICEBUS_NAMESPACE",
                                            "value": servicebus_namespace,
                                        },
                                        {
                                            "name": "KORENET_DASHBOARD_DB",
                                            "value": database,
                                        },
                                        {
                                            "name": "KORENET_PG_CONNECTION_STRING",
                                            "valueFrom": {
                                                "secretKeyRef": {
                                                    "name": database_secret,
                                                    "key": database_secret_key,
                                                }
                                            },
                                        },
                                    ],
                                }
                            ],
                        },
                    },
                }
            },
        },
    }


def main():
    from korenet_infrastructure.persistence.ncd_dashboard_store import (
        _connect,
        pg_enabled,
    )

    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--provision", action="store_true")
    mode.add_argument("--render-job", action="store_true")
    mode.add_argument("--status", action="store_true")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    metadata = {
        "correlationId": str(uuid.uuid4()),
        "causationId": "ncd-outbox-cli",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "source": "ncd-outbox-relay",
        "severity": "INFO",
    }
    try:
        if args.render_job:
            manifest = render_relay_job(
                image=os.environ["NCD_OUTBOX_IMAGE"],
                namespace=os.environ["NCD_OUTBOX_NAMESPACE"],
                service_account=os.environ["NCD_OUTBOX_SERVICE_ACCOUNT"],
                database_secret=os.environ["NCD_OUTBOX_DB_SECRET_NAME"],
                database_secret_key=os.environ["NCD_OUTBOX_DB_SECRET_KEY"],
                database=os.environ["KORENET_DASHBOARD_DB"],
                tenant=tenant_id(),
                servicebus_namespace=os.environ["NCD_EVENT_SERVICEBUS_NAMESPACE"],
            )
            print(json.dumps(manifest, indent=2))
            return 0
        if _sql_enabled():
            from ncd_sql_store import from_env
            connect = from_env().connect
        elif os.environ.get("NCD_PERSISTENCE_TEST_MODE") == "true" and pg_enabled():
            connect = _connect
        else:
            raise RuntimeError("NCD outbox requires the configured MSSQL store")
        if args.status:
            print(
                json.dumps(
                    {
                        **metadata,
                        "eventType": "NCD.OutboxStatus",
                        **queue_status(connect),
                    }
                )
            )
            return 0
        if args.provision:
            provision(connect)
            LOGGER.info(
                json.dumps({**metadata, "eventType": "NCD.OutboxSchemaProvisioned"})
            )
            return 0
        result = relay_batch(
            connect,
            lambda payload: _send(TOPIC, payload),
            lambda event: _send("korenet-infrastructure-errors", event),
            limit=args.limit,
        )
        LOGGER.info(
            json.dumps({**metadata, "eventType": "NCD.OutboxBatchCompleted", **result})
        )
        return 0
    except Exception as error:
        event = {
            **metadata,
            "eventType": "NCD.OutboxWorkerFailed",
            "severity": "HIGH",
            "exceptionType": type(error).__name__,
        }
        LOGGER.error(json.dumps(event))
        if not args.render_job:
            try:
                _send("korenet-infrastructure-errors", event)
            except Exception as routing_error:
                LOGGER.error(
                    json.dumps(
                        {
                            **event,
                            "eventType": "NCD.OutboxErrorRoutingFailed",
                            "exceptionType": type(routing_error).__name__,
                        }
                    )
                )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
