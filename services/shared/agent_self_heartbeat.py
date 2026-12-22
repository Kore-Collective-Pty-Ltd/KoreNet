"""Shared fleet agent self-heartbeat emitter.

Each embedding service reports its own fleet identity instead of relying on the
msteams-notification roster sweep. The emitter publishes the same heartbeat on
both planes required by the LIFE program:

* HTTP POST /api/v1/fleet/agents/{agent}/heartbeat with LICK authentication
* Service Bus sentinel-events message with subject ``agent.heartbeat`` and
  ``publisherAgentId`` in both the JSON envelope and application properties

The module is deliberately optional-at-runtime: missing bus packages or bus
configuration disable only that plane; HTTP remains available. A heartbeat is
operational telemetry, so emitter failures are logged and never break the host
service. Credentials are read from environment/CSI-mounted secrets only.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Mapping, Optional


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _truthy(value: object, default: bool = False) -> bool:
    if value is None or str(value).strip() == "":
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _first_env(env: Mapping[str, str], *names: str, default: str = "") -> str:
    for name in names:
        value = str(env.get(name, "") or "").strip()
        if value:
            return value
    return default


def _agent_env_suffix(agent_key: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", agent_key.upper()).strip("_")


def _decode_lick_key(raw: str) -> Optional[bytes]:
    value = (raw or "").strip()
    if not value:
        return None
    if value.lower().startswith("0x"):
        try:
            return bytes.fromhex(value[2:]) or None
        except ValueError:
            return None
    if re.fullmatch(r"[0-9a-fA-F]{64}", value):
        return bytes.fromhex(value)
    try:
        return base64.b64decode(value, validate=True)
    except Exception:
        return value.encode("utf-8")


def _canonical_json(body: Optional[Dict[str, Any]]) -> str:
    if body is None:
        return ""
    return json.dumps(body, separators=(",", ":"), ensure_ascii=False)


@dataclass(frozen=True)
class AgentHeartbeatIdentity:
    agent_key: str
    agent_id: str
    display_name: str
    manifest_path: str = ""


@dataclass(frozen=True)
class AgentSelfHeartbeatConfig:
    enabled: bool
    identity: AgentHeartbeatIdentity
    api_base_url: str
    service_bus_namespace_fqdn: str
    service_bus_connection_string: str
    service_bus_topic: str
    interval_seconds: float
    lick_key: Optional[bytes]
    lick_key_scope: str
    error_count: int = 0
    current_load: float = 0.05


class AgentSelfHeartbeatEmitter:
    """Small embeddable dual-plane heartbeat emitter."""

    def __init__(
        self,
        config: AgentSelfHeartbeatConfig,
        *,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self.config = config
        self.log = logger or logging.getLogger("korenet.agent_self_heartbeat")
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._bus_client: Any = None
        self._bus_sender: Any = None
        self._bus_failed = False

    @classmethod
    def from_env(
        cls,
        service_name: str,
        *,
        env: Optional[Mapping[str, str]] = None,
        logger: Optional[logging.Logger] = None,
    ) -> "AgentSelfHeartbeatEmitter":
        return cls(load_config_from_env(service_name, env=env), logger=logger)

    def start(self) -> bool:
        """Start the background heartbeat loop. Returns False when disabled."""
        if not self.config.enabled:
            self._log("agent self-heartbeat disabled", enabled=False)
            return False
        if self._thread is not None and self._thread.is_alive():
            return True
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run,
            name=f"heartbeat-{self.config.identity.agent_key}",
            daemon=True,
        )
        self._thread.start()
        return True

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
        self._close_bus()

    def _run(self) -> None:
        # Small startup delay lets the host service bind its HTTP surface first.
        self._stop.wait(min(5.0, self.config.interval_seconds))
        while not self._stop.is_set():
            self.emit_once()
            self._stop.wait(self.config.interval_seconds)

    def emit_once(self) -> Dict[str, Any]:
        """Emit one heartbeat on both planes and return delivery details."""
        envelope = self._envelope()
        result: Dict[str, Any] = {
            "agentId": envelope["agentId"],
            "publisherAgentId": envelope["publisherAgentId"],
            "correlationId": envelope["correlationId"],
            "http": {"attempted": bool(self.config.api_base_url), "ok": False},
            "bus": {"attempted": self._bus_configured(), "ok": False},
        }
        if self.config.api_base_url:
            result["http"] = self._post_http(envelope)
        if self._bus_configured():
            result["bus"] = self._publish_bus(envelope)
        self._log(
            "agent self-heartbeat emitted",
            correlationId=envelope["correlationId"],
            http=result["http"],
            bus=result["bus"],
        )
        return result

    def _envelope(self) -> Dict[str, Any]:
        identity = self.config.identity
        return {
            "agentId": identity.agent_id,
            "agentKey": identity.agent_key,
            "displayName": identity.display_name,
            "source": "self",
            "publisherAgentId": identity.agent_id,
            "errorCount": self.config.error_count,
            "currentLoad": self.config.current_load,
            "reportedAt": _utcnow_iso(),
            "correlationId": uuid.uuid4().hex,
        }

    def _lick_headers(self, body: Dict[str, Any]) -> Dict[str, str]:
        if not self.config.lick_key:
            return {}
        canonical = _canonical_json(body)
        timestamp = str(int(time.time()))
        signature = hmac.new(
            self.config.lick_key,
            f"{canonical}\n{timestamp}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest().lower()
        nonce = uuid.uuid4().hex
        return {
            "x-lick-ts": timestamp,
            "x-lick-sig": signature,
            "x-lick-signer": self.config.identity.agent_key,
            "X-Kore-LICK-Signature": signature,
            "X-Kore-LICK-Timestamp": timestamp,
            "X-Kore-LICK-Nonce": nonce,
        }

    def _post_http(self, envelope: Dict[str, Any]) -> Dict[str, Any]:
        agent = urllib.parse.quote(self.config.identity.agent_id, safe="")
        url = f"{self.config.api_base_url.rstrip('/')}/api/v1/fleet/agents/{agent}/heartbeat"
        body: Dict[str, Any] = {}
        payload = json.dumps(body, separators=(",", ":")).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Correlation-Id": envelope["correlationId"],
            "X-Heartbeat-Source": "self",
            "X-Agent-Error-Count": str(self.config.error_count),
            "X-Agent-Key": self.config.identity.agent_key,
            "X-Publisher-Agent-Id": self.config.identity.agent_id,
        }
        headers.update(self._lick_headers(body))
        request = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                response.read()
                return {"attempted": True, "ok": 200 <= response.status < 300, "status": response.status}
        except urllib.error.HTTPError as exc:
            return {"attempted": True, "ok": False, "status": exc.code, "error": exc.reason}
        except Exception as exc:  # noqa: BLE001 - telemetry must not harm host service
            return {"attempted": True, "ok": False, "status": 0, "error": str(exc)}

    def _bus_configured(self) -> bool:
        return bool(self.config.service_bus_namespace_fqdn or self.config.service_bus_connection_string)

    def _get_bus_sender(self) -> Any:
        if self._bus_failed:
            return None
        if self._bus_sender is not None:
            return self._bus_sender
        try:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            if self.config.service_bus_connection_string:
                self._bus_client = ServiceBusClient.from_connection_string(
                    self.config.service_bus_connection_string
                )
            else:
                self._bus_client = ServiceBusClient(
                    self.config.service_bus_namespace_fqdn,
                    DefaultAzureCredential(),
                )
            self._bus_sender = self._bus_client.get_topic_sender(
                topic_name=self.config.service_bus_topic
            )
            return self._bus_sender
        except Exception as exc:  # noqa: BLE001 - bus plane is best-effort
            self._bus_failed = True
            self._log("agent self-heartbeat bus unavailable", error=str(exc))
            return None

    def _publish_bus(self, envelope: Dict[str, Any]) -> Dict[str, Any]:
        sender = self._get_bus_sender()
        if sender is None:
            return {"attempted": True, "ok": False, "error": "bus sender unavailable"}
        try:
            from azure.servicebus import ServiceBusMessage

            message = ServiceBusMessage(
                json.dumps(envelope, separators=(",", ":")),
                subject="agent.heartbeat",
                content_type="application/json",
                message_id=envelope["correlationId"],
                application_properties={
                    "agentId": envelope["agentId"],
                    "publisherAgentId": envelope["publisherAgentId"],
                    "heartbeat": "true",
                },
            )
            sender.send_messages(message)
            return {"attempted": True, "ok": True}
        except Exception as exc:  # noqa: BLE001 - telemetry must not harm host service
            return {"attempted": True, "ok": False, "error": str(exc)}

    def _close_bus(self) -> None:
        for resource in (self._bus_sender, self._bus_client):
            if resource is None:
                continue
            try:
                close = getattr(resource, "close", None)
                if close is not None:
                    close()
            except Exception:
                pass
        self._bus_sender = None
        self._bus_client = None

    def _log(self, message: str, **fields: Any) -> None:
        record = {
            "eventType": "fleet.agent.self_heartbeat",
            "message": message,
            "agentKey": self.config.identity.agent_key,
            "agentId": self.config.identity.agent_id,
            **fields,
        }
        self.log.info(json.dumps(record, separators=(",", ":"), default=str))


def _load_manifest_identity(path: Path, fallback_key: str) -> Optional[AgentHeartbeatIdentity]:
    try:
        if path.is_dir():
            path = path / "manifest.json"
        if not path.is_file():
            return None
        if path.name == "manifest.json":
            doc = json.loads(path.read_text(encoding="utf-8-sig"))
            bot_id = ""
            bots = doc.get("bots") or []
            if bots and isinstance(bots, list):
                bot_id = str(bots[0].get("botId") or "").strip()
            agent_id = str(doc.get("id") or bot_id or "").strip()
            name_doc = doc.get("name") or {}
            display = ""
            if isinstance(name_doc, dict):
                display = str(name_doc.get("short") or name_doc.get("full") or "").strip()
            elif isinstance(name_doc, str):
                display = name_doc.strip()
            if agent_id:
                return AgentHeartbeatIdentity(
                    agent_key=fallback_key,
                    agent_id=agent_id,
                    display_name=display or fallback_key,
                    manifest_path=str(path),
                )
        else:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            name = fallback_key
            match = re.search(r"^name:\s*(.+)$", text, flags=re.MULTILINE)
            if match:
                name = match.group(1).strip()
            return AgentHeartbeatIdentity(
                agent_key=fallback_key,
                agent_id=fallback_key,
                display_name=name,
                manifest_path=str(path),
            )
    except Exception:
        return None
    return None


def resolve_identity(service_name: str, env: Mapping[str, str]) -> AgentHeartbeatIdentity:
    agent_key = _first_env(
        env,
        "FLEET_AGENT_KEY",
        "AGENT_KEY",
        "KORENET_AGENT_KEY",
        default=service_name,
    )
    manifest_raw = _first_env(env, "FLEET_AGENT_MANIFEST", "AGENT_MANIFEST_PATH")
    if manifest_raw:
        manifest = _load_manifest_identity(Path(manifest_raw), agent_key)
        if manifest is not None:
            agent_id = _first_env(
                env,
                "FLEET_AGENT_ID",
                "AGENT_BOT_ID",
                "KORENET_AGENT_ID",
                default=manifest.agent_id,
            )
            return AgentHeartbeatIdentity(
                agent_key=agent_key,
                agent_id=agent_id,
                display_name=manifest.display_name,
                manifest_path=manifest.manifest_path,
            )
    agent_id = _first_env(
        env,
        "FLEET_AGENT_ID",
        "AGENT_BOT_ID",
        "KORENET_AGENT_ID",
        default=agent_key,
    )
    display_name = _first_env(env, "FLEET_AGENT_DISPLAY_NAME", default=agent_key)
    return AgentHeartbeatIdentity(agent_key=agent_key, agent_id=agent_id, display_name=display_name)


def load_config_from_env(
    service_name: str,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> AgentSelfHeartbeatConfig:
    values = dict(env if env is not None else os.environ)
    identity = resolve_identity(service_name, values)
    suffix = _agent_env_suffix(identity.agent_key)
    per_agent_key = _first_env(
        values,
        f"LICK_KEY_{suffix}",
        f"AGENT_LICK_HMAC_KEY_{suffix}",
        "AGENT_LICK_HMAC_KEY",
    )
    key_scope = "agent"
    if not per_agent_key:
        per_agent_key = _first_env(
            values,
            "LICK__HmacKey",
            "LICK_HMAC_KEY",
            "KORE_LICK_HMAC_KEY",
            "UNIVERSAL_LICK_HMAC_KEY",
        )
        key_scope = "shared-fallback"
    return AgentSelfHeartbeatConfig(
        enabled=_truthy(values.get("AGENT_SELF_HEARTBEAT_ENABLED"), default=True),
        identity=identity,
        api_base_url=_first_env(
            values,
            "FLEET_API_BASE_URL",
            "Fleet__ApiBaseUrl",
            "KORENET_API_URL",
            default="http://fastapi:8080",
        ),
        service_bus_namespace_fqdn=_first_env(
            values,
            "Fleet__ServiceBusNamespaceFqdn",
            "SERVICE_BUS_NAMESPACE_FQDN",
            "AZURE_SERVICEBUS_FQDN",
        ),
        service_bus_connection_string=_first_env(
            values,
            "Fleet__ServiceBusConnectionString",
            "AZURE_SERVICEBUS_CONNECTION_STRING",
            "AZURE_SERVICE_BUS_CONNECTION_STRING",
            "SERVICEBUS_CONNECTION_STRING",
            "SERVICE_BUS_CONNECTION_STRING",
            "KORENET_SERVICEBUS_CONNECTION",
        ),
        service_bus_topic=_first_env(values, "Fleet__HeartbeatTopic", default="sentinel-events"),
        interval_seconds=float(_first_env(values, "AGENT_SELF_HEARTBEAT_INTERVAL_SECONDS", default="120")),
        lick_key=_decode_lick_key(per_agent_key),
        lick_key_scope=key_scope if per_agent_key else "missing",
    )


def start_agent_self_heartbeat(
    service_name: str,
    *,
    logger: Optional[logging.Logger] = None,
    env: Optional[Mapping[str, str]] = None,
) -> AgentSelfHeartbeatEmitter:
    """Create and start an emitter for a FastAPI/Flask service."""
    emitter = AgentSelfHeartbeatEmitter.from_env(service_name, env=env, logger=logger)
    emitter.start()
    return emitter


# Compatibility contract retained for existing integrations and regression tests.
# These helpers perform no delivery; the live emitter above remains authoritative.
class HeartbeatConfigurationError(RuntimeError):
    """The heartbeat identity or signing configuration is incomplete."""


@dataclass(frozen=True)
class AgentHeartbeatConfig:
    """Legacy configuration-only interface for self-heartbeat callers."""

    agent_id: str
    api_base: str = "http://korenet-api.default.svc.cluster.local:8080"
    interval_seconds: int = 60
    timeout_seconds: float = 10.0
    lick_key: str = field(default="", repr=False)
    servicebus_connection_string: str = field(default="", repr=False)
    heartbeat_topic: str = "sentinel-events"
    error_count: int = 0
    current_load: float = 0.0
    verify_tls: bool = True
    client_cert: str = ""
    client_key: str = field(default="", repr=False)
    lick_key_vault_secret_name: str = ""
    key_vault_url: str = ""

    @classmethod
    def from_environment(
        cls,
        env: Optional[Mapping[str, str]] = None,
        *,
        agent_id: str = "",
    ) -> "AgentHeartbeatConfig":
        e = os.environ if env is None else env
        return cls(
            agent_id=(
                agent_id or _first_env(e, "FLEET_AGENT_ID", "KORENET_AGENT_ID", "AGENT_ID")
            ).strip(),
            api_base=_first_env(
                e, "KORENET_API_BASE", "FLEET_API_BASE_URL", default=cls.api_base
            ).rstrip("/"),
            interval_seconds=int(
                _first_env(e, "FLEET_HEARTBEAT_INTERVAL_SECONDS", default="60")
            ),
            timeout_seconds=float(
                _first_env(e, "FLEET_HEARTBEAT_TIMEOUT_SECONDS", default="10.0")
            ),
            lick_key=_first_env(
                e,
                "KORE_LICK_HMAC_KEY",
                "UNIVERSAL_LICK_HMAC_KEY",
                "LICK_HMAC_KEY",
                "LICK_HMAC_SECRET",
                "LICK__HmacKey",
            ),
            servicebus_connection_string=_first_env(
                e,
                "FLEET_HEARTBEAT_SERVICEBUS_CONNECTION_STRING",
                "AZURE_SERVICEBUS_BOND_CONNECTION_STRING",
                "SERVICEBUS_CONNECTION_STRING",
                "AZURE_SERVICEBUS_CONNECTION_STRING",
                "AZURE_SERVICE_BUS_CONNECTION_STRING",
                "SERVICE_BUS_CONNECTION_STRING",
            ),
            heartbeat_topic=_first_env(
                e, "FLEET_HEARTBEAT_TOPIC", default="sentinel-events"
            ),
            error_count=int(_first_env(e, "FLEET_AGENT_ERROR_COUNT", default="0")),
            current_load=float(_first_env(e, "FLEET_AGENT_CURRENT_LOAD", default="0")),
            client_cert=_first_env(e, "FLEET_HEARTBEAT_CLIENT_CERT"),
            client_key=_first_env(e, "FLEET_HEARTBEAT_CLIENT_KEY"),
            lick_key_vault_secret_name=_first_env(
                e, "FLEET_LICK_KEYVAULT_SECRET_NAME", "LICK_KEYVAULT_SECRET_NAME"
            ),
            key_vault_url=_first_env(e, "AZURE_KEYVAULT_URL", "AZURE_KEYVAULT_URI"),
        )

    def validate(self) -> None:
        if not self.agent_id.strip():
            raise HeartbeatConfigurationError(
                "FLEET_AGENT_ID/KORENET_AGENT_ID/AGENT_ID is required"
            )
        if not self.lick_key and not self.lick_key_vault_secret_name:
            raise HeartbeatConfigurationError(
                "A per-agent LICK HMAC key or Key Vault reference is required"
            )
        if self.interval_seconds < 15:
            raise HeartbeatConfigurationError("heartbeat interval must be at least 15 seconds")
        if not self.verify_tls:
            raise HeartbeatConfigurationError("TLS verification cannot be disabled")


def decode_lick_key(secret: str) -> bytes:
    """Decode raw, Base64, or hex LICK material with a fail-closed empty key."""
    key = _decode_lick_key(secret)
    if not key:
        raise HeartbeatConfigurationError("LICK HMAC key is empty or invalid")
    return key


def lick_headers_for_empty_body(
    secret: str, agent_id: str, *, timestamp: Optional[int] = None
) -> Dict[str, str]:
    """Return the historical empty-body LICK canonical signature headers."""
    ts = int(time.time()) if timestamp is None else int(timestamp)
    if not agent_id.strip():
        raise HeartbeatConfigurationError("AGENT_ID is required")
    signature = hmac.new(
        decode_lick_key(secret), f"\n{ts}".encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return {
        "x-lick-sig": signature,
        "x-lick-ts": str(ts),
        "x-lick-agent": agent_id,
    }


def heartbeat_envelope(
    config: AgentHeartbeatConfig, correlation_id: str
) -> Dict[str, Any]:
    """Construct legacy self-reported telemetry; never emit or attest delivery."""
    return {
        "agentId": config.agent_id,
        "source": f"agent-self:{config.agent_id}",
        "errorCount": config.error_count,
        "currentLoad": config.current_load,
        "reportedAt": _utcnow_iso(),
        "correlationId": correlation_id,
    }
