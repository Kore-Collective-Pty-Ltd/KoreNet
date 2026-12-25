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
import math
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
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
    hex_value = value[2:] if value.startswith(("0x", "0X")) else value
    if (
        hex_value
        and len(hex_value) % 2 == 0
        and re.fullmatch(r"[0-9a-fA-F]+", hex_value)
    ):
        try:
            return bytes.fromhex(hex_value)
        except ValueError:
            pass
    try:
        return base64.b64decode(value, validate=True)
    except Exception:
        return value.encode("utf-8")


def decode_lick_key(raw: str) -> Optional[bytes]:
    """Decode a LICK key supplied as hex, base64, or raw text."""
    return _decode_lick_key(raw)


def _canonical_json(body: Optional[Dict[str, Any]]) -> str:
    if body is None:
        return ""
    return json.dumps(body, separators=(",", ":"), ensure_ascii=False)


class HeartbeatConfigurationError(ValueError):
    """Raised when a heartbeat cannot be authenticated or identified."""


@dataclass(frozen=True)
class AgentHeartbeatConfig:
    agent_id: str = ""
    lick_key: str = ""
    api_base: str = ""
    servicebus_connection_string: str = ""
    servicebus_namespace_fqdn: str = ""
    servicebus_topic: str = "sentinel-events"
    interval_seconds: float = 120.0
    lick_key_vault_secret_name: str = ""
    keyvault_url: str = ""
    agent_key: str = ""

    @classmethod
    def from_environment(
        cls, env: Optional[Mapping[str, str]] = None
    ) -> "AgentHeartbeatConfig":
        values = dict(env if env is not None else os.environ)
        agent_key = _first_env(
            values, "FLEET_AGENT_KEY", "AGENT_KEY", "KORENET_AGENT_KEY"
        )
        agent_id = _first_env(
            values,
            "FLEET_AGENT_ID",
            "AGENT_BOT_ID",
            "KORENET_AGENT_ID",
            default=agent_key,
        )
        agent_key = agent_key or agent_id
        suffix = _agent_env_suffix(agent_key)
        lick_key = _first_env(
            values,
            f"LICK_KEY_{suffix}",
            f"AGENT_LICK_HMAC_KEY_{suffix}",
            "AGENT_LICK_HMAC_KEY",
            "KORE_LICK_HMAC_KEY",
            "LICK_HMAC_KEY",
            "LICK__HmacKey",
        )
        return cls(
            agent_id=agent_id,
            lick_key=lick_key,
            api_base=_first_env(
                values,
                "KORENET_API_BASE",
                "FLEET_API_BASE_URL",
                "KORENET_API_URL",
                default="http://fastapi:8080",
            ).rstrip("/"),
            servicebus_connection_string=_first_env(
                values,
                "FLEET_HEARTBEAT_SERVICEBUS_CONNECTION_STRING",
                "AZURE_SERVICEBUS_BOND_CONNECTION_STRING",
                "SERVICEBUS_CONNECTION_STRING",
                "Fleet__ServiceBusConnectionString",
                "AZURE_SERVICEBUS_CONNECTION_STRING",
                "AZURE_SERVICE_BUS_CONNECTION_STRING",
                "SERVICE_BUS_CONNECTION_STRING",
                "KORENET_SERVICEBUS_CONNECTION",
            ),
            servicebus_namespace_fqdn=_first_env(
                values,
                "Fleet__ServiceBusNamespaceFqdn",
                "SERVICE_BUS_NAMESPACE_FQDN",
                "AZURE_SERVICEBUS_FQDN",
            ),
            servicebus_topic=_first_env(
                values, "Fleet__HeartbeatTopic", default="sentinel-events"
            ),
            interval_seconds=float(
                _first_env(
                    values, "AGENT_SELF_HEARTBEAT_INTERVAL_SECONDS", default="120"
                )
            ),
            lick_key_vault_secret_name=_first_env(
                values, "FLEET_LICK_KEYVAULT_SECRET_NAME"
            ),
            keyvault_url=_first_env(values, "AZURE_KEYVAULT_URL"),
            agent_key=agent_key,
        )

    def validate(self) -> None:
        if not self.agent_id.strip():
            raise HeartbeatConfigurationError("FLEET_AGENT_ID is required")
        if not decode_lick_key(self.lick_key) and not (
            self.lick_key_vault_secret_name and self.keyvault_url
        ):
            raise HeartbeatConfigurationError(
                "A LICK key or Key Vault secret reference is required"
            )
        if not math.isfinite(self.interval_seconds) or self.interval_seconds <= 0:
            raise HeartbeatConfigurationError(
                "AGENT_SELF_HEARTBEAT_INTERVAL_SECONDS must be positive"
            )


def heartbeat_envelope(
    config: AgentHeartbeatConfig, correlation_id: str
) -> Dict[str, Any]:
    if not config.agent_id.strip():
        raise HeartbeatConfigurationError("FLEET_AGENT_ID is required")
    return {
        "agentId": config.agent_id,
        "publisherAgentId": config.agent_id,
        "source": f"agent-self:{config.agent_id}",
        "errorCount": 0,
        "currentLoad": 0.05,
        "reportedAt": _utcnow_iso(),
        "correlationId": correlation_id,
    }


def lick_headers_for_empty_body(
    lick_key: str, agent_id: str, *, timestamp: Optional[int] = None
) -> Dict[str, str]:
    key_bytes = decode_lick_key(lick_key)
    if not key_bytes:
        return {}
    timestamp_text = str(int(time.time()) if timestamp is None else timestamp)
    signature = hmac.new(
        key_bytes, f"\n{timestamp_text}".encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return {
        "x-lick-sig": signature,
        "x-lick-ts": timestamp_text,
        "x-lick-agent": agent_id,
    }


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


@dataclass(frozen=True)
class HeartbeatEmitResult:
    succeeded: bool
    http_error: Optional[str] = None
    bus_error: Optional[str] = None


def emit_once(config: AgentHeartbeatConfig) -> HeartbeatEmitResult:
    """Emit using the shared dual-plane implementation for the adapter API."""
    config.validate()
    lick_key = decode_lick_key(config.lick_key)
    if not lick_key:
        raise HeartbeatConfigurationError(
            "The configured LICK key is not hydrated; refusing an unsigned heartbeat"
        )
    agent_key = config.agent_key or config.agent_id
    runtime_config = AgentSelfHeartbeatConfig(
        enabled=True,
        identity=AgentHeartbeatIdentity(
            agent_key=agent_key,
            agent_id=config.agent_id,
            display_name=config.agent_id,
        ),
        api_base_url=config.api_base,
        service_bus_namespace_fqdn=config.servicebus_namespace_fqdn,
        service_bus_connection_string=config.servicebus_connection_string,
        service_bus_topic=config.servicebus_topic,
        interval_seconds=config.interval_seconds,
        lick_key=lick_key,
        lick_key_scope="agent",
    )
    result = AgentSelfHeartbeatEmitter(runtime_config).emit_once()
    http = result["http"]
    bus = result["bus"]
    attempted = [plane for plane in (http, bus) if plane["attempted"]]
    return HeartbeatEmitResult(
        succeeded=bool(attempted) and all(plane["ok"] for plane in attempted),
        http_error=http.get("error") if not http["ok"] else None,
        bus_error=bus.get("error") if bus["attempted"] and not bus["ok"] else None,
    )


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
        signature = (
            hmac.new(
                self.config.lick_key,
                f"{canonical}\n{timestamp}".encode("utf-8"),
                hashlib.sha256,
            )
            .hexdigest()
            .lower()
        )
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
        request = urllib.request.Request(
            url, data=payload, headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                response.read()
                return {
                    "attempted": True,
                    "ok": 200 <= response.status < 300,
                    "status": response.status,
                }
        except urllib.error.HTTPError as exc:
            return {
                "attempted": True,
                "ok": False,
                "status": exc.code,
                "error": exc.reason,
            }
        except Exception as exc:  # noqa: BLE001 - telemetry must not harm host service
            return {"attempted": True, "ok": False, "status": 0, "error": str(exc)}

    def _bus_configured(self) -> bool:
        return bool(
            self.config.service_bus_namespace_fqdn
            or self.config.service_bus_connection_string
        )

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


def _load_manifest_identity(
    path: Path, fallback_key: str
) -> Optional[AgentHeartbeatIdentity]:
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
                display = str(
                    name_doc.get("short") or name_doc.get("full") or ""
                ).strip()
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


def resolve_identity(
    service_name: str, env: Mapping[str, str]
) -> AgentHeartbeatIdentity:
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
    return AgentHeartbeatIdentity(
        agent_key=agent_key, agent_id=agent_id, display_name=display_name
    )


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
        service_bus_topic=_first_env(
            values, "Fleet__HeartbeatTopic", default="sentinel-events"
        ),
        interval_seconds=float(
            _first_env(values, "AGENT_SELF_HEARTBEAT_INTERVAL_SECONDS", default="120")
        ),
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
