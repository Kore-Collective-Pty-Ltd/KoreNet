"""Explicitly enabled, pinned SGB H2H channel checks; no payment operations."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import importlib
import json
import logging
import os
import re
import socket
import stat
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping
from uuid import uuid4

logger = logging.getLogger("KoreNet.BankingRails.SgbdBh")
_PREFIX = "SGBD_BH_H2H_"
_TIMEOUT = 10.0
_FIELDS = (
    "ENABLED",
    "CHANNEL",
    "HOST",
    "PORT",
    "USERNAME",
    "PASSWORD",
    "HOST_KEY_SHA256",
    "INBOUND_DIR",
    "OUTBOUND_DIR",
)


def _publish_event(event: dict) -> None:
    shared_path = str(Path(__file__).resolve().parents[2] / "services" / "shared")
    if shared_path not in sys.path:
        sys.path.insert(0, shared_path)
    bus_module = importlib.import_module("benjii_eventbus")
    domain_module = importlib.import_module("benjii_runtime_domain")
    envelope = domain_module.EventEnvelope.create(
        topic=event["topic"],
        event_type=event["eventType"],
        payload=event,
        correlation_id=event["correlationId"],
        causation_id=event["causationId"],
        source=event["source"],
        severity=event["severity"],
    )
    publisher = bus_module.ServiceBusEventBus(
        os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
    )
    try:
        publisher.publish(envelope)
    finally:
        publisher.close()


def _pin_digest(value: str) -> bytes:
    if re.fullmatch(r"[a-fA-F0-9]{64}", value):
        return bytes.fromhex(value)
    if not re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}=?", value):
        raise ValueError("Invalid host key pin")
    encoded = value.removeprefix("SHA256:")
    digest = base64.b64decode(encoded.rstrip("=") + "=", validate=True)
    if len(digest) != 32 or base64.b64encode(digest).decode().rstrip(
        "="
    ) != encoded.rstrip("="):
        raise ValueError("Invalid host key pin")
    return digest


class SgbdBhConnector:
    """Attest authenticated read-only directory access, never bank/payment readiness.

    ``connect`` accepts full SGBD_BH_H2H_* setting names overriding environment
    values. A true result attests this short-lived channel check only; all
    socket, SSH and SFTP resources are closed before returning.
    """

    def __init__(self) -> None:
        self._connectivity_status = "NOT_CHECKED"
        self._check_status = "NOT_CHECKED"
        self._audit_delivered = False
        self._checked_at = None
        self._correlation_id = ""
        self._causation_id = ""

    def readiness(self) -> dict:
        return {
            "status": self._connectivity_status,
            "checkStatus": self._check_status,
            "auditDelivered": self._audit_delivered,
            "connected": self._connectivity_status == "CHANNEL_AUTH_VERIFIED_READ_ONLY"
            and self._audit_delivered,
            "financialReadinessAttested": False,
            "correlationId": self._correlation_id,
            "causationId": self._causation_id,
            "timestampUtc": self._checked_at,
        }

    def _report(self, status: str, fields: tuple[str, ...] = ()) -> bool:
        self._connectivity_status = status
        self._check_status = status
        self._audit_delivered = False
        verified = status == "CHANNEL_AUTH_VERIFIED_READ_ONLY"
        timestamp = datetime.now(timezone.utc).isoformat()
        self._checked_at = timestamp
        topic = (
            "korenet-infrastructure-status"
            if verified or status == "CONFIG_DISABLED"
            else (
                "korenet-vault-errors"
                if status in {"HOST_KEY_MISMATCH", "AUTH_FAILED"}
                else "korenet-infrastructure-errors"
            )
        )
        event = {
            "eventType": "bank.channel.readiness.checked",
            "source": "banking-rails-sgbd-bh",
            "topic": topic,
            "severity": "INFO" if verified or status == "CONFIG_DISABLED" else "HIGH",
            "correlationId": self._correlation_id,
            "causationId": self._causation_id,
            "timestamp": timestamp,
            "timestampUtc": timestamp,
            "status": status,
            "scope": "authenticated-read-only-channel",
            "financialReadinessAttested": False,
            "fields": fields,
        }
        logger.log(
            logging.INFO if event["severity"] == "INFO" else logging.ERROR,
            json.dumps(event),
        )
        try:
            _publish_event(event)
            self._audit_delivered = True
        except Exception:
            logger.error(
                json.dumps(
                    {
                        **event,
                        "eventType": "bank.channel.event_delivery.failed",
                        "severity": "HIGH",
                        "status": "EVENT_DELIVERY_UNCONFIRMED",
                    }
                )
            )
            self._connectivity_status = "EVENT_DELIVERY_UNCONFIRMED"
            return False
        return verified

    def connect(self, credentials: Mapping[str, str]) -> bool:
        self._correlation_id = os.environ.get("KORENET_CORRELATION_ID") or str(uuid4())
        self._causation_id = (
            os.environ.get("KORENET_CAUSATION_ID") or self._correlation_id
        )
        if not isinstance(credentials, Mapping):
            return self._report("CONFIG_INVALID")
        settings = {
            field: credentials.get(_PREFIX + field, os.environ.get(_PREFIX + field, ""))
            for field in _FIELDS
        }
        invalid = tuple(
            _PREFIX + field
            for field, value in settings.items()
            if not isinstance(value, str)
        )
        if invalid:
            return self._report("CONFIG_INVALID", invalid)
        enabled = settings["ENABLED"].strip().lower()
        if enabled in {"", "false", "0", "no", "off"}:
            return self._report("CONFIG_DISABLED")
        if enabled not in {"true", "1", "yes", "on"}:
            return self._report("CONFIG_INVALID", (_PREFIX + "ENABLED",))
        missing = tuple(
            _PREFIX + field for field, value in settings.items() if not value.strip()
        )
        if missing:
            return self._report("CONFIG_MISSING", missing)
        if settings["CHANNEL"].strip().upper() != "SFTP":
            return self._report("CHANNEL_UNSUPPORTED", (_PREFIX + "CHANNEL",))
        raw_port = settings["PORT"].strip()
        if not re.fullmatch(r"[0-9]{1,5}", raw_port) or not 1 <= int(raw_port) <= 65535:
            return self._report("CONFIG_INVALID", (_PREFIX + "PORT",))
        try:
            expected_pin = _pin_digest(settings["HOST_KEY_SHA256"].strip())
        except (ValueError, binascii.Error):
            return self._report("CONFIG_INVALID", (_PREFIX + "HOST_KEY_SHA256",))
        invalid = tuple(
            _PREFIX + field
            for field in ("HOST", "USERNAME", "INBOUND_DIR", "OUTBOUND_DIR")
            if any(
                ord(character) < 32 or ord(character) == 127
                for character in settings[field]
            )
        )
        if invalid:
            return self._report("CONFIG_INVALID", invalid)
        try:
            paramiko = importlib.import_module("paramiko")
        except ImportError:
            return self._report("TRANSPORT_DEPENDENCY_MISSING")
        connection = transport = channel = sftp = deadline = None
        status = "TRANSPORT_FAILED"
        try:
            connection = socket.create_connection(
                (settings["HOST"].strip(), int(raw_port)), timeout=_TIMEOUT
            )
            connection.settimeout(_TIMEOUT)
            transport = paramiko.Transport(connection)
            transport.banner_timeout = _TIMEOUT
            transport.auth_timeout = _TIMEOUT
            transport.channel_timeout = _TIMEOUT
            deadline = threading.Timer(_TIMEOUT, transport.close)
            deadline.daemon = True
            deadline.start()
            transport.start_client(timeout=_TIMEOUT)
            actual_pin = hashlib.sha256(
                transport.get_remote_server_key().asbytes()
            ).digest()
            if not hmac.compare_digest(actual_pin, expected_pin):
                status = "HOST_KEY_MISMATCH"
            else:
                transport.auth_password(
                    settings["USERNAME"].strip(), settings["PASSWORD"], fallback=False
                )
                if not transport.is_authenticated():
                    status = "AUTH_FAILED"
                else:
                    channel = transport.open_session(timeout=_TIMEOUT)
                    channel.settimeout(_TIMEOUT)
                    channel.invoke_subsystem("sftp")
                    sftp = paramiko.SFTPClient(channel)
                    status = "DIRECTORY_CHECK_FAILED"
                    for field in ("INBOUND_DIR", "OUTBOUND_DIR"):
                        if not stat.S_ISDIR(sftp.stat(settings[field]).st_mode):
                            break
                    else:
                        status = "CHANNEL_AUTH_VERIFIED_READ_ONLY"
        except paramiko.AuthenticationException:
            status = "AUTH_FAILED"
        except Exception:
            if status != "DIRECTORY_CHECK_FAILED":
                status = "TRANSPORT_FAILED"
        finally:
            if deadline is not None:
                deadline.cancel()
            for resource in (sftp, channel, transport, connection):
                if resource is not None:
                    try:
                        resource.close()
                    except Exception:
                        self._report("RESOURCE_CLEANUP_FAILED")
                        status = "RESOURCE_CLEANUP_FAILED"
        return self._report(status)
