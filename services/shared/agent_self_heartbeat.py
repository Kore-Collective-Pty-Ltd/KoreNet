"""Shared agent self-heartbeat emitter for the KoreNet fleet.

Each agent emits only for itself. The HTTP path is LICK-authenticated and the
Service Bus path carries no synthetic/proxy marker, so a successful record is
classified as agent-reported liveness rather than roster-swept activity.

Secrets are read from the process environment (Key Vault / Workload Identity
injection is the deployment concern) and are never logged.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

DEFAULT_API_BASE = "http://korenet-api.default.svc.cluster.local:8080"
DEFAULT_HEARTBEAT_TOPIC = "sentinel-events"
DEFAULT_INTERVAL_SECONDS = 60
DEFAULT_TIMEOUT_SECONDS = 10.0

_LICK_ENV_ALIASES = (
    "KORE_LICK_HMAC_KEY",
    "UNIVERSAL_LICK_HMAC_KEY",
    "LICK_HMAC_KEY",
    "LICK_HMAC_SECRET",
    "LICK__HmacKey",
)


class HeartbeatConfigurationError(RuntimeError):
    """Raised when the emitter lacks configuration required to emit truthfully."""


@dataclass(frozen=True)
class AgentHeartbeatConfig:
    agent_id: str
    api_base: str = DEFAULT_API_BASE
    interval_seconds: int = DEFAULT_INTERVAL_SECONDS
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    lick_key: str = ""
    servicebus_connection_string: str = ""
    heartbeat_topic: str = DEFAULT_HEARTBEAT_TOPIC
    error_count: int = 0
    current_load: float = 0.0
    verify_tls: bool = True
    client_cert: str = ""
    client_key: str = ""
    lick_key_vault_secret_name: str = ""
    key_vault_url: str = ""

    @classmethod
    def from_environment(
        cls,
        env: Optional[Dict[str, str]] = None,
        *,
        agent_id: str = "",
    ) -> "AgentHeartbeatConfig":
        e = dict(os.environ if env is None else env)
        resolved_agent_id = (
            agent_id or first_env(e, "FLEET_AGENT_ID", "KORENET_AGENT_ID", "AGENT_ID")
        ).strip()
        return cls(
            agent_id=resolved_agent_id,
            api_base=first_env(
                e, "KORENET_API_BASE", "FLEET_API_BASE_URL", default=DEFAULT_API_BASE
            ).rstrip("/"),
            interval_seconds=int(
                first_env(
                    e,
                    "FLEET_HEARTBEAT_INTERVAL_SECONDS",
                    default=str(DEFAULT_INTERVAL_SECONDS),
                )
            ),
            timeout_seconds=float(
                first_env(
                    e,
                    "FLEET_HEARTBEAT_TIMEOUT_SECONDS",
                    default=str(DEFAULT_TIMEOUT_SECONDS),
                )
            ),
            lick_key=first_env(e, *_LICK_ENV_ALIASES).strip(),
            servicebus_connection_string=first_env(
                e,
                # Dedicated heartbeat wiring wins. In production the API consumer is
                # deliberately bound to the bond namespace; prefer that secret over
                # the legacy generic Service Bus aliases so emitters and consumers
                # remain on the same sentinel-events topic.
                "FLEET_HEARTBEAT_SERVICEBUS_CONNECTION_STRING",
                "AZURE_SERVICEBUS_BOND_CONNECTION_STRING",
                "SERVICEBUS_CONNECTION_STRING",
                "AZURE_SERVICEBUS_CONNECTION_STRING",
                "AZURE_SERVICE_BUS_CONNECTION_STRING",
                "SERVICE_BUS_CONNECTION_STRING",
            ).strip(),
            heartbeat_topic=first_env(
                e, "FLEET_HEARTBEAT_TOPIC", default=DEFAULT_HEARTBEAT_TOPIC
            ).strip()
            or DEFAULT_HEARTBEAT_TOPIC,
            error_count=int(first_env(e, "FLEET_AGENT_ERROR_COUNT", default="0")),
            current_load=float(first_env(e, "FLEET_AGENT_CURRENT_LOAD", default="0")),
            verify_tls=first_env(e, "FLEET_HEARTBEAT_VERIFY_TLS", default="true")
            .strip()
            .lower()
            not in {"0", "false", "no"},
            client_cert=first_env(e, "FLEET_HEARTBEAT_CLIENT_CERT").strip(),
            client_key=first_env(e, "FLEET_HEARTBEAT_CLIENT_KEY").strip(),
            lick_key_vault_secret_name=first_env(
                e, "FLEET_LICK_KEYVAULT_SECRET_NAME", "LICK_KEYVAULT_SECRET_NAME"
            ).strip(),
            key_vault_url=first_env(
                e,
                "AZURE_KEYVAULT_URL",
                "AZURE_KEYVAULT_URI",
                default="https://koreconfigsa.vault.azure.net/",
            ).strip(),
        )

    def validate(self) -> None:
        if not self.agent_id:
            raise HeartbeatConfigurationError(
                "FLEET_AGENT_ID/KORENET_AGENT_ID/AGENT_ID is required for agent self-heartbeats"
            )
        if (
            not self.lick_key
            and not self.lick_key_vault_secret_name
            and not self.servicebus_connection_string
        ):
            raise HeartbeatConfigurationError(
                "agent self-heartbeat requires a LICK HMAC key (or Key Vault secret reference) for HTTP or a Service Bus connection for bus emission"
            )
        if self.interval_seconds < 15:
            raise HeartbeatConfigurationError(
                "heartbeat interval must be at least 15 seconds"
            )


@dataclass
class HeartbeatEmitResult:
    correlation_id: str
    agent_id: str
    http_status: int = 0
    http_error: str = ""
    bus_published: bool = False
    bus_error: str = ""

    @property
    def succeeded(self) -> bool:
        return (200 <= self.http_status < 300) or self.bus_published


def first_env(env: Dict[str, str], *names: str, default: str = "") -> str:
    for name in names:
        value = env.get(name)
        if value:
            return value
    return default


def decode_lick_key(secret: str) -> bytes:
    """Decode LICK key material using the .NET signer's acceptance order.

    Base64 is preferred for normal Key Vault material. Raw UTF-8 remains a
    fallback for existing deployments; hex with a 0x prefix is accepted because
    the repo's Azure bootstrap shim materialises keys in that form.
    """
    value = secret.strip()
    if not value:
        raise HeartbeatConfigurationError("LICK HMAC key is empty")
    if value.lower().startswith("0x"):
        try:
            return bytes.fromhex(value[2:])
        except ValueError as exc:
            raise HeartbeatConfigurationError(
                "hex-encoded LICK HMAC key is invalid"
            ) from exc
    if len(value) == 64 and all(c in "0123456789abcdefABCDEF" for c in value):
        return bytes.fromhex(value)
    try:
        decoded = base64.b64decode(value, validate=True)
        if decoded:
            return decoded
    except Exception:
        pass
    return value.encode("utf-8")


def lick_headers_for_empty_body(
    secret: str, agent_id: str, *, timestamp: Optional[int] = None
) -> Dict[str, str]:
    """Build LICK headers expected by KoreNet.API's ServiceCaller policy.

    The heartbeat POST has no body. The .NET canonicaliser maps an empty body to
    an empty canonical string, so the signature input is exactly "\\n<unix-ts>".
    """
    ts = int(time.time()) if timestamp is None else int(timestamp)
    key = decode_lick_key(secret)
    canonical = "" + "\n" + str(ts)
    signature = hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
    return {
        "x-lick-sig": signature,
        "x-lick-ts": str(ts),
        "x-lick-agent": agent_id,
    }


def heartbeat_envelope(
    config: AgentHeartbeatConfig, correlation_id: str
) -> Dict[str, Any]:
    return {
        "agentId": config.agent_id,
        "source": f"agent-self:{config.agent_id}",
        "errorCount": config.error_count,
        "currentLoad": config.current_load,
        "reportedAt": datetime.now(timezone.utc).isoformat(),
        "correlationId": correlation_id,
    }


def _ssl_context(config: AgentHeartbeatConfig) -> Optional[ssl.SSLContext]:
    if not config.api_base.lower().startswith("https"):
        return None
    context = ssl.create_default_context()
    if not config.verify_tls:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    if config.client_cert:
        context.load_cert_chain(config.client_cert, config.client_key or None)
    return context


_KEYVAULT_LICK_CACHE: Dict[str, tuple[float, str]] = {}


def resolve_lick_key(config: AgentHeartbeatConfig) -> str:
    """Resolve direct or Key Vault-referenced LICK material without logging it."""
    # An explicit per-agent vault reference wins over the legacy fleet-wide
    # inline environment key. If vault resolution fails, do not silently
    # downgrade to the legacy key: fail closed and suppress the heartbeat.
    secret_name = config.lick_key_vault_secret_name
    if secret_name:
        cache_key = f"{config.key_vault_url}|{secret_name}"
        now = time.time()
        cached = _KEYVAULT_LICK_CACHE.get(cache_key)
        if cached and cached[0] > now:
            return cached[1]
        try:
            from azure.identity import WorkloadIdentityCredential
            from azure.keyvault.secrets import SecretClient
        except ImportError as exc:
            raise HeartbeatConfigurationError(
                "azure-identity and azure-keyvault-secrets are required for Key Vault LICK resolution"
            ) from exc
        client = SecretClient(
            config.key_vault_url.rstrip("/") + "/", WorkloadIdentityCredential()
        )
        value = client.get_secret(secret_name).value
        _KEYVAULT_LICK_CACHE[cache_key] = (now + 300, value)
        return value
    if config.lick_key:
        return config.lick_key
    return ""


def post_http_heartbeat(config: AgentHeartbeatConfig, correlation_id: str) -> int:
    lick_key = resolve_lick_key(config)
    if not lick_key:
        raise HeartbeatConfigurationError(
            "LICK HMAC key is required for HTTP heartbeat emission"
        )

    agent_segment = urllib.parse.quote(config.agent_id, safe="")
    url = f"{config.api_base}/api/v1/fleet/agents/{agent_segment}/heartbeat"
    headers = {
        "X-Correlation-Id": correlation_id,
        "X-Heartbeat-Source": f"agent-self:{config.agent_id}",
        "X-Agent-Error-Count": str(config.error_count),
        "User-Agent": "korenet-agent-self-heartbeat/1.0",
        **lick_headers_for_empty_body(lick_key, config.agent_id),
    }
    request = urllib.request.Request(url, method="POST", headers=headers)
    try:
        with urllib.request.urlopen(
            request,
            timeout=config.timeout_seconds,
            context=_ssl_context(config),
        ) as response:
            return int(response.status)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:240]
        raise RuntimeError(f"heartbeat HTTP {exc.code}: {detail}") from exc


def publish_bus_heartbeat(config: AgentHeartbeatConfig, correlation_id: str) -> bool:
    if not config.servicebus_connection_string:
        return False
    try:
        from azure.servicebus import ServiceBusClient, ServiceBusMessage
    except ImportError as exc:
        raise RuntimeError("azure-servicebus package is not installed") from exc

    envelope = heartbeat_envelope(config, correlation_id)
    key_material = resolve_lick_key(config)
    if not key_material:
        raise HeartbeatConfigurationError(
            "LICK HMAC key is required for signed bus heartbeat emission"
        )
    lick_ts = str(int(time.time()))
    lick_key = decode_lick_key(key_material)
    lick_sig = hmac.new(
        lick_key,
        f"{config.agent_id}\n{lick_ts}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    envelope["lickAgent"] = config.agent_id
    envelope["lickTs"] = lick_ts
    envelope["lickSig"] = lick_sig
    message = ServiceBusMessage(
        json.dumps(envelope, separators=(",", ":")),
        subject="agent.heartbeat",
        content_type="application/json",
        message_id=str(uuid.uuid4()),
        correlation_id=correlation_id,
        application_properties={
            "agentId": config.agent_id,
            "heartbeat": "true",
            "source": envelope["source"],
        },
    )
    with ServiceBusClient.from_connection_string(
        config.servicebus_connection_string
    ) as client:
        with client.get_topic_sender(config.heartbeat_topic) as sender:
            sender.send_messages(message)
    return True


def emit_once(
    config: AgentHeartbeatConfig, *, correlation_id: str = ""
) -> HeartbeatEmitResult:
    """Emit one self heartbeat over every configured transport."""
    config.validate()
    corr = correlation_id or str(uuid.uuid4())
    result = HeartbeatEmitResult(correlation_id=corr, agent_id=config.agent_id)

    if config.lick_key or config.lick_key_vault_secret_name:
        try:
            result.http_status = post_http_heartbeat(config, corr)
        except Exception as exc:  # transport failure is evidence, not agent death
            result.http_error = str(exc)[:500]
            logger.warning(
                "agent self-heartbeat HTTP path failed agent=%s correlation=%s error=%s",
                config.agent_id,
                corr,
                exc,
            )

    if config.servicebus_connection_string:
        try:
            result.bus_published = publish_bus_heartbeat(config, corr)
        except Exception as exc:
            result.bus_error = str(exc)[:500]
            logger.warning(
                "agent self-heartbeat bus path failed agent=%s correlation=%s error=%s",
                config.agent_id,
                corr,
                exc,
            )

    if not result.succeeded:
        logger.error(
            "agent self-heartbeat failed on all configured paths agent=%s correlation=%s http_error=%s bus_error=%s",
            config.agent_id,
            corr,
            result.http_error,
            result.bus_error,
        )
    return result


async def heartbeat_loop(config: AgentHeartbeatConfig) -> None:
    """Emit heartbeats until cancelled. Cancellation propagates normally."""
    config.validate()
    logger.info(
        "agent self-heartbeat enabled agent=%s interval=%ss api=%s bus=%s",
        config.agent_id,
        config.interval_seconds,
        config.api_base,
        bool(config.servicebus_connection_string),
    )
    while True:
        await asyncio.to_thread(emit_once, config)
        await asyncio.sleep(config.interval_seconds)


def start_heartbeat_task(config: AgentHeartbeatConfig) -> asyncio.Task[None]:
    """Create the heartbeat task inside the caller's running event loop."""
    return asyncio.create_task(
        heartbeat_loop(config), name=f"agent-self-heartbeat:{config.agent_id}"
    )


def schedule_from_environment(*, agent_id: str = "") -> Optional[asyncio.Task[None]]:
    """Start the shared emitter when fleet heartbeat emission is configured.

    Returns None when FLEET_SELF_HEARTBEAT_ENABLED is explicitly false. Missing
    required configuration raises HeartbeatConfigurationError: an agent that
    cannot authenticate its liveness claim must fail closed rather than emit an
    anonymous or synthetic heartbeat.
    """
    enabled = os.environ.get("FLEET_SELF_HEARTBEAT_ENABLED", "true").strip().lower()
    if enabled in {"0", "false", "no", "off"}:
        return None
    config = AgentHeartbeatConfig.from_environment(agent_id=agent_id)
    return start_heartbeat_task(config)


def install_fastapi_agent_self_heartbeat(app: Any, *, event_sink: Any = None) -> None:
    """Install the shared self-heartbeat loop on a FastAPI application.

    The emitter fails closed for liveness (no anonymous/proxied heartbeat is
    emitted) but must not take the host service down when local development
    configuration is absent. Startup therefore records an explicit event and
    continues without a heartbeat task when configuration is missing.
    """
    state: Dict[str, Optional[asyncio.Task[None]]] = {"task": None}

    def _emit(event_type: str, **fields: Any) -> None:
        if callable(event_sink):
            try:
                event_sink({"eventType": event_type, **fields})
                return
            except Exception:
                pass
        log = logging.getLogger("KoreNet.AgentSelfHeartbeat")
        log.info(json.dumps({"eventType": event_type, **fields}, default=str))

    @app.on_event("startup")
    async def _start_agent_self_heartbeat() -> None:
        try:
            task = schedule_from_environment()
        except Exception as exc:
            _emit("fleet.self_heartbeat.disabled", reason=str(exc))
            return
        state["task"] = task
        if task is not None:
            _emit("fleet.self_heartbeat.enabled", task=task.get_name())

    @app.on_event("shutdown")
    async def _stop_agent_self_heartbeat() -> None:
        task = state.get("task")
        if task is None:
            return
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
