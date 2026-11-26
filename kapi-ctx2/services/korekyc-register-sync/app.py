"""korekyc-register-sync — event-driven KoreKYC decision -> KoreBank register listener.

Subscribes to the dedicated `korenet-kyc-decisions` Service Bus topic
(subscription `korebank-register`) emitted by the KoreKYC service whenever a
case reaches a decided state (review approved/rejected/changes-requested or
withdrawn). Each message carries a privacy-minimal decision payload; this
service maps it onto the `korebank-kyc-register` secret the banking portal
reads on every pre-spend evaluation.

The listener never fabricates evidence: PASS is written only where the
decision payload carries the corresponding evidence kind and an approved
outcome. Every write is audited to stdout with the source correlationId.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

from azure.servicebus import ServiceBusClient
from azure.servicebus.exceptions import ServiceBusError
from kubernetes import client as k8s_client
from kubernetes import config as k8s_config
from register_sync import (
    migrate_register,
    normalize_decision,
    register_record,
    stamp_metadata,
)

TOPIC = os.getenv("KYC_DECISIONS_TOPIC", "korenet-kyc-decisions")
SUBSCRIPTION = os.getenv("KYC_DECISIONS_SUBSCRIPTION", "korebank-register")
NAMESPACE = os.getenv("KOREBANK_NAMESPACE", "default")
SECRET = os.environ["KOREBANK_KYC_REGISTER_SECRET"]
SECRET_KEY = os.getenv("KOREBANK_KYC_REGISTER_KEY", "kyc-register.json")
HEALTH_PORT = int(os.getenv("HEALTH_PORT", "8080"))
RESYNC_SECONDS = int(os.getenv("RESYNC_SECONDS", "900"))

logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(message)s")
log = logging.getLogger("korekyc-register-sync")


def emit(event: str, correlation_id: str, **fields) -> None:
    log.info(
        json.dumps(
            {
                "timestamp": datetime.now(timezone.utc)
                .isoformat()
                .replace("+00:00", "Z"),
                "source": "korekyc-register-sync",
                "severity": "LOW",
                "eventType": event,
                "correlationId": correlation_id,
                **fields,
            }
        )
    )


class RegisterStore:
    """Read-modify-write the korebank-kyc-register secret via the in-cluster API."""

    def __init__(self) -> None:
        try:
            k8s_config.load_incluster_config()
        except k8s_config.ConfigException:
            k8s_config.load_kube_config()
        self.core = k8s_client.CoreV1Api()

    def load(self) -> dict:
        secret = self.core.read_namespaced_secret(SECRET, NAMESPACE)
        raw = (secret.data or {}).get(SECRET_KEY)
        if not raw:
            return {"employees": {}}
        return json.loads(base64.b64decode(raw))

    def store(self, register: dict) -> None:
        encoded = base64.b64encode(json.dumps(register).encode()).decode()
        self.core.patch_namespaced_secret(
            SECRET, NAMESPACE, {"data": {SECRET_KEY: encoded}}
        )


def apply_decision(store: RegisterStore, payload: dict, correlation_id: str) -> str:
    fields = normalize_decision(payload)
    email = (fields.get("email") or "").strip().lower()
    if not email:
        emit(
            "kyc.register.decision_skipped",
            correlation_id,
            reason="owner_email_absent",
            caseId=fields.get("id"),
        )
        return "skipped"
    if fields.get("status") is None:
        emit(
            "kyc.register.decision_skipped",
            correlation_id,
            reason="status_absent",
            caseId=fields.get("id"),
        )
        return "skipped"
    register = store.load()
    employees = register.setdefault("employees", {})
    migrate_register(register)
    employees[email] = register_record(fields, email, employees.get(email, {}))
    stamp_metadata(register, "services/korekyc-register-sync", str(uuid.uuid4()))
    store.store(register)
    emit(
        "kyc.register.updated",
        correlation_id,
        state=employees[email]["state"],
        caseId=fields.get("id"),
    )
    return employees[email]["state"]


def run_health_server() -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            if self.path in ("/healthz", "/health/live", "/health/traffic"):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, *_args):
            return

    HTTPServer(("0.0.0.0", HEALTH_PORT), Handler).serve_forever()


def main() -> int:
    connection = os.getenv("SERVICEBUS_CONNECTION_STRING", "").strip()
    if not connection:
        emit("startup.failed", str(uuid.uuid4()), code="servicebus_connection_missing")
        return 1
    threading.Thread(target=run_health_server, daemon=True).start()
    store = RegisterStore()
    bus = ServiceBusClient.from_connection_string(connection)
    emit("startup.ready", str(uuid.uuid4()), topic=TOPIC, subscription=SUBSCRIPTION)
    with bus:
        receiver = bus.get_subscription_receiver(
            topic_name=TOPIC, subscription_name=SUBSCRIPTION, max_wait_time=30
        )
        with receiver:
            while True:
                try:
                    messages = receiver.receive_messages(
                        max_message_count=8, max_wait_time=RESYNC_SECONDS
                    )
                    if not messages:
                        emit("listener.idle", str(uuid.uuid4()))
                        continue
                    for message in messages:
                        correlation = getattr(message, "correlation_id", None) or str(
                            uuid.uuid4()
                        )
                        try:
                            body = json.loads(b"".join(message.body).decode())
                            decision = (body.get("data") or {}).get("decision")
                            if not decision:
                                emit(
                                    "kyc.register.event_ignored",
                                    correlation,
                                    eventType=body.get("eventType"),
                                )
                                receiver.complete_message(message)
                                continue
                            apply_decision(store, decision, correlation)
                            receiver.complete_message(message)
                        except Exception as error:
                            emit(
                                "kyc.register.failed",
                                correlation,
                                error=type(error).__name__,
                            )
                            try:
                                receiver.dead_letter_message(
                                    message,
                                    reason="processing_failed",
                                    error_description=str(error)[:200],
                                )
                            except ServiceBusError:
                                receiver.abandon_message(message)
                except ServiceBusError as error:
                    emit(
                        "listener.servicebus_error",
                        str(uuid.uuid4()),
                        error=type(error).__name__,
                    )
                    time.sleep(10)


if __name__ == "__main__":
    raise SystemExit(main())
