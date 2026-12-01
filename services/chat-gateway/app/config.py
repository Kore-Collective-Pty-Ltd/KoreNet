"""Environment-driven configuration for the KoreNet Chat Gateway.

No secrets are hardcoded. Endpoints and deployment names are non-secret
identifiers with sane sovereign defaults; every value is overridable via env.
Secrets (Anthropic key, Service Bus connection string, fleet JWT, LICK key) are
read from the environment only and are never logged.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "").strip() or default)
    except (TypeError, ValueError):
        return default


def _repo_root() -> Path:
    """Resolve the KoreNet repo root.

    Prefer an explicit override, else walk up from this file until a directory
    containing ``.github/agents`` is found, else fall back to the CWD.
    """
    override = _env("KORENET_REPO_ROOT")
    if override and Path(override).is_dir():
        return Path(override)
    here = Path(__file__).resolve()
    for parent in [here, *here.parents]:
        if (parent / ".github" / "agents").is_dir():
            return parent
    return Path.cwd()


# Cognitive Services / Azure OpenAI token scope (matches the desktop client).
COGNITIVE_SERVICES_SCOPE = "https://cognitiveservices.azure.com/.default"


@dataclass(frozen=True)
class Settings:
    """Immutable resolved settings snapshot."""

    # --- Service identity -------------------------------------------------
    service_name: str = "chat-gateway"
    environment: str = field(default_factory=lambda: _env("KORENET_ENV", "production"))
    repo_root: Path = field(default_factory=_repo_root)

    # --- HTTP -------------------------------------------------------------
    host: str = field(default_factory=lambda: _env("HOST", "0.0.0.0"))
    port: int = field(default_factory=lambda: _env_int("PORT", 8080))
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            o.strip()
            for o in _env(
                "CHAT_GATEWAY_CORS_ORIGINS",
                "https://chat.korenet.cloud",
            ).split(",")
            if o.strip()
        )
    )
    # Directory of the built web SPA to serve (index.html + assets).
    web_dist: str = field(
        default_factory=lambda: _env("CHAT_GATEWAY_WEB_DIST", "web/dist")
    )

    # --- Microsoft 365 / Entra delegated user authentication ------------
    entra_client_id: str = field(
        default_factory=lambda: _env("CHAT_GATEWAY_ENTRA_CLIENT_ID")
    )
    entra_tenant_id: str = field(
        default_factory=lambda: _env("CHAT_GATEWAY_ENTRA_TENANT_ID")
    )
    entra_audience: str = field(
        default_factory=lambda: _env("CHAT_GATEWAY_ENTRA_AUDIENCE")
    )
    entra_scopes: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            scope.strip()
            for scope in _env(
                "CHAT_GATEWAY_ENTRA_SCOPES",
                "api://korenet-production/user_impersonation",
            ).split(",")
            if scope.strip()
        )
    )
    entra_redirect_uri: str = field(
        default_factory=lambda: _env(
            "CHAT_GATEWAY_ENTRA_REDIRECT_URI",
            "https://chat.korenet.cloud/auth/callback",
        )
    )

    # --- Anthropic (primary chain: Claude Fable 5.1 -> Claude Opus 5.5) ---
    # Both live on the KoreHubServices Foundry account (sub 5ebb02ce, RG AI);
    # korenetfoundry-resource's subscription is disabled and must not be default.
    anthropic_api_key: str = field(default_factory=lambda: _env("ANTHROPIC_API_KEY"))
    anthropic_model: str = field(
        default_factory=lambda: _env("ANTHROPIC_MODEL", "claude-fable-5-1")
    )
    anthropic_model_chain: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            m.strip()
            for m in _env(
                "CHAT_GATEWAY_ANTHROPIC_CHAIN", "claude-fable-5-1,claude-opus-5-5"
            ).split(",")
            if m.strip()
        )
    )
    anthropic_base_url: str = field(
        default_factory=lambda: _env(
            "ANTHROPIC_BASE_URL",
            "https://korehubservices.cognitiveservices.azure.com/anthropic",
        ).rstrip("/")
    )
    anthropic_version: str = field(
        default_factory=lambda: _env("ANTHROPIC_VERSION", "2023-06-01")
    )

    # --- Azure OpenAI (fallback + cognitive services) --------------------
    azure_openai_endpoint: str = field(
        default_factory=lambda: _env(
            "AZURE_OPENAI_ENDPOINT",
            "https://korehubservices.cognitiveservices.azure.com",
        ).rstrip("/")
    )
    azure_openai_api_version: str = field(
        default_factory=lambda: _env("AZURE_OPENAI_API_VERSION", "2025-04-01-preview")
    )
    azure_openai_api_key: str = field(
        default_factory=lambda: _env("AZURE_OPENAI_API_KEY")
    )
    azure_openai_ad_token: str = field(
        default_factory=lambda: _env("AZURE_OPENAI_AD_TOKEN")
    )
    # Azure chain: Foundry model-router picks the GPT tier per request, then
    # gpt-6.1-sol, gpt-6-astra, gpt-5.5. All are deployed on KoreHubServices.
    azure_chat_deployment: str = field(
        default_factory=lambda: _env("AZURE_OPENAI_DEPLOYMENT", "model-router")
    )
    azure_fallback_deployments: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            d.strip()
            for d in _env(
                "CHAT_GATEWAY_AZURE_FALLBACKS", "gpt-6.1-sol,gpt-6-astra,gpt-5.5"
            ).split(",")
            if d.strip()
        )
    )
    tts_deployment: str = field(
        default_factory=lambda: _env("BENJII_TTS_DEPLOYMENT", "gpt-4o-mini-tts")
    )
    tts_voice: str = field(default_factory=lambda: _env("BENJII_TTS_VOICE", "alloy"))
    stt_deployment: str = field(
        default_factory=lambda: _env("BENJII_STT_DEPLOYMENT", "whisper")
    )
    # Image generation lives on the vantis-foundry Foundry account — the
    # dall-e-3 deployment is retired on Azure OpenAI. Live image deployments
    # on vantis-foundry: gpt-image-2, gpt-image-1.5, FLUX.2-pro.
    azure_image_endpoint: str = field(
        default_factory=lambda: _env(
            "AZURE_IMAGE_ENDPOINT",
            "https://vantis-foundry.cognitiveservices.azure.com",
        ).rstrip("/")
    )
    # vantis-foundry has its own key; falls back to the shared OpenAI key or
    # the Entra/Workload-Identity token when unset.
    azure_image_api_key: str = field(
        default_factory=lambda: _env("AZURE_IMAGE_API_KEY")
    )
    image_deployment: str = field(
        default_factory=lambda: _env("CHAT_GATEWAY_IMAGE_DEPLOYMENT", "gpt-image-2")
    )
    embedding_deployment: str = field(
        default_factory=lambda: _env(
            "AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-large"
        )
    )

    # --- VectorMesh unified memory ---------------------------------------
    vectormesh_url: str = field(
        default_factory=lambda: _env(
            "BENJII_MEMORY_URL", "https://benjii-prime.korenet.cloud"
        ).rstrip("/")
    )
    vectormesh_namespace: str = field(
        default_factory=lambda: _env("BENJII_MEMORY_NAMESPACE", "korenet-fleet")
    )
    vectormesh_disabled: bool = field(
        default_factory=lambda: _env_bool("BENJII_MEMORY_DISABLED", False)
    )

    # --- Brain Fabric (unified memory + presence, korenet_brain) ---------
    # mcp-memory and mcp-presence share korenet_brain with the knowledge-graph,
    # intent, coordinator and dream servers, so this is the one plane every
    # agent's turns and presence land on regardless of client or replica.
    brain_memory_url: str = field(
        default_factory=lambda: _env(
            "BRAIN_MEMORY_MCP_URL", "https://mcp-memory.korenet.cloud/mcp"
        )
    )
    brain_presence_url: str = field(
        default_factory=lambda: _env(
            "BRAIN_PRESENCE_MCP_URL", "https://mcp-presence.korenet.cloud/mcp"
        )
    )
    brain_kg_url: str = field(
        default_factory=lambda: _env(
            "BRAIN_KG_MCP_URL", "https://mcp-knowledge-graph.korenet.cloud/mcp"
        )
    )
    brain_disabled: bool = field(
        default_factory=lambda: _env_bool("BRAIN_DISABLED", False)
    )
    # Deployed brain servers keep MCP sessions in memory across 2 replicas; each
    # call therefore rides ONE dedicated TCP connection (initialize + call on the
    # same pod). Tests set this false to inject a mock transport.
    brain_pin_connection: bool = field(
        default_factory=lambda: _env_bool("BRAIN_PIN_CONNECTION", True)
    )
    brain_recall_limit: int = field(
        default_factory=lambda: _env_int("BRAIN_RECALL_LIMIT", 8)
    )
    brain_presence_prompt_limit: int = field(
        default_factory=lambda: _env_int("BRAIN_PRESENCE_PROMPT_LIMIT", 25)
    )
    brain_content_max_chars: int = field(
        default_factory=lambda: _env_int("BRAIN_CONTENT_MAX_CHARS", 16000)
    )
    # Control-plane presence sync: heartbeat every reachable hub MCP server into
    # the Presence Mesh so the fleet's situational model reflects real probes.
    brain_presence_sync_seconds: int = field(
        default_factory=lambda: _env_int("BRAIN_PRESENCE_SYNC_SECONDS", 60)
    )

    # --- PRIME instance registry (digital twins / versions) --------------
    prime_url: str = field(
        default_factory=lambda: _env(
            "BENJII_CONTROLPLANE_URL", "https://benjii-prime.korenet.cloud"
        ).rstrip("/")
    )

    # --- Status board (RAG) extra sources --------------------------------
    # Optional master control plane health probe target (/health or /readyz).
    master_controlplane_url: str = field(
        default_factory=lambda: _env("MASTER_CONTROLPLANE_URL", "").rstrip("/")
    )
    # Optional ops endpoint returning JSON {cronJobs:[{name,lastRun,status}],
    # hydration:[{name,status,detail}], metrics:[{name,value,rag,detail}]}.
    ops_metrics_url: str = field(
        default_factory=lambda: _env("CHAT_GATEWAY_OPS_METRICS_URL", "").rstrip("/")
    )
    # Canonical Service Bus namespace FQDN; a mismatch vs the configured one is
    # surfaced as a possible split-brain (see teams-events namespace split-brain).
    canonical_sb_namespace: str = field(
        default_factory=lambda: _env("KORENET_CANONICAL_SB_NAMESPACE", "")
    )
    # Namespace whose CronJobs are read (in-cluster k8s API) for the cron view.
    cron_namespace: str = field(
        default_factory=lambda: _env("CHAT_GATEWAY_CRON_NAMESPACE", "default")
    )

    # --- Azure Service Bus (EventBus monitor + error routing) ------------
    servicebus_connection_string: str = field(
        default_factory=lambda: _env("SERVICEBUS_CONNECTION_STRING")
    )
    servicebus_namespace_fqdn: str = field(
        default_factory=lambda: _env("SERVICE_BUS_NAMESPACE_FQDN")
    )
    eventbus_topics: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            t.strip()
            for t in _env(
                "CHAT_GATEWAY_EVENTBUS_TOPICS",
                "korenet-payment-errors,korenet-settlement-errors,"
                "korenet-compliance-errors,korenet-infrastructure-errors,"
                "korenet-vault-errors,quest-decision-log,quest-campaign-events,"
                "sentinel-events,korenet-graph-events",
            ).split(",")
            if t.strip()
        )
    )
    eventbus_subscription: str = field(
        default_factory=lambda: _env(
            "CHAT_GATEWAY_EVENTBUS_SUBSCRIPTION", "chat-gateway-monitor"
        )
    )

    # --- Fleet auth (attached to outbound mesh/memory calls) -------------
    # A short-lived HS256 fleet JWT is minted per call from ``jwt_secret`` when
    # present (the benjii-prime Q.U.E.S.T. validator verifies HS256 with the
    # shared Key Vault secret); ``fleet_jwt`` is the static fallback.
    fleet_jwt: str = field(default_factory=lambda: _env("KORENET_BEARER_TOKEN"))
    jwt_secret: str = field(default_factory=lambda: _env("KORENET_JWT_SECRET"))
    jwt_issuer: str = field(
        default_factory=lambda: _env("KORENET_JWT_ISSUER", "https://auth.korenet.cloud")
    )
    jwt_audience: str = field(
        default_factory=lambda: _env("KORENET_JWT_AUDIENCE", "korenet-fleet")
    )
    jwt_ttl_seconds: int = field(
        default_factory=lambda: _env_int("KORENET_JWT_TTL_SECONDS", 300)
    )
    lick_hmac_key: str = field(default_factory=lambda: _env("KORE_LICK_HMAC_KEY"))
    lick_agent: str = field(
        default_factory=lambda: _env("CHAT_GATEWAY_LICK_AGENT", "chat-gateway")
    )

    # --- Files ------------------------------------------------------------
    files_root: str = field(
        default_factory=lambda: _env(
            "CHAT_GATEWAY_FILES_ROOT", "/tmp/chat-gateway-files"
        )
    )
    max_upload_bytes: int = field(
        default_factory=lambda: _env_int(
            "CHAT_GATEWAY_MAX_UPLOAD_BYTES", 25 * 1024 * 1024
        )
    )

    # --- Connectors persistence ------------------------------------------
    connectors_path: str = field(
        default_factory=lambda: _env(
            "CHAT_GATEWAY_CONNECTORS_PATH", "/tmp/chat-gateway-connectors.json"
        )
    )

    # --- Chat sessions persistence ---------------------------------------
    # Durable, replica-shared agent chat history. Primary backing is a
    # ConfigMap written via the in-cluster k8s API; the file path is a local
    # cache / dev fallback. Caps keep the ConfigMap under the 1 MiB object limit.
    sessions_namespace: str = field(
        default_factory=lambda: _env(
            "CHAT_GATEWAY_SESSIONS_NAMESPACE", "korenet-copilot"
        )
    )
    sessions_configmap: str = field(
        default_factory=lambda: _env(
            "CHAT_GATEWAY_SESSIONS_CONFIGMAP", "chat-gateway-sessions"
        )
    )
    sessions_path: str = field(
        default_factory=lambda: _env(
            "CHAT_GATEWAY_SESSIONS_PATH", "/data/chat-gateway-sessions.json"
        )
    )
    max_sessions: int = field(
        default_factory=lambda: _env_int("CHAT_GATEWAY_MAX_SESSIONS", 100)
    )
    max_turns: int = field(
        default_factory=lambda: _env_int("CHAT_GATEWAY_MAX_TURNS_PER_SESSION", 400)
    )

    # --- Error-topic routing map -----------------------------------------
    @property
    def error_topic_map(self) -> dict[str, str]:
        return {
            "payment": "korenet-payment-errors",
            "settlement": "korenet-settlement-errors",
            "compliance": "korenet-compliance-errors",
            "infrastructure": "korenet-infrastructure-errors",
            "vault": "korenet-vault-errors",
            "auth": "korenet-vault-errors",
        }

    @property
    def anthropic_configured(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def azure_openai_configured(self) -> bool:
        # Endpoint is always resolved; auth is api-key, static AD token, or an
        # Entra token minted at runtime via DefaultAzureCredential.
        return bool(self.azure_openai_endpoint)

    @property
    def entra_auth_enabled(self) -> bool:
        return bool(
            self.entra_client_id
            and self.entra_tenant_id
            and self.entra_audience
            and self.entra_scopes
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
