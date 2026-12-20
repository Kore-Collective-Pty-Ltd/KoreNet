"""Configuration for the KoreNet ML feedback loop.

All secrets are sourced from the environment (populated from Azure Key Vault via
Workload Identity in-cluster) — never hardcoded.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

# Every KoreNet system-data topic the ML loop ingests for full-system agent
# training. Each is drained on its own dedicated subscription so consumption is
# non-destructive to the live operational consumers of these topics.
DEFAULT_SYSTEM_SOURCE_TOPICS: tuple[str, ...] = (
    "korenet-payment-errors",
    "korenet-settlement-errors",
    "korenet-compliance-errors",
    "korenet-infrastructure-errors",
    "korenet-vault-errors",
    "korenet-graph-events",
    "korenet-github-events",
    "sentinel-events",
)

DEFAULT_INGEST_SUBSCRIPTION = "ml-ingest"


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass(frozen=True, slots=True)
class FeedbackSource:
    """One Service Bus source the ML loop ingests for agent training.

    ``mode`` controls how payloads are parsed:
      - ``"strict"``  — agent-interaction traces; missing required fields are
        dead-lettered (the dedicated agent-feedback topic).
      - ``"system"``  — heterogeneous system telemetry (error topics, graph /
        github / sentinel events); payloads are mapped tolerantly so genuine
        events are never dead-lettered for shape, only truly unparseable bytes.
    """

    topic: str
    subscription: str
    mode: str = "system"


def _parse_sources(
    raw: str,
    *,
    primary_topic: str,
    primary_subscription: str,
    include_system: bool,
) -> tuple[FeedbackSource, ...]:
    """Resolve the full ingestion source set.

    ``FEEDBACK_SOURCES`` (optional) overrides the defaults entirely. It accepts
    either a JSON array of ``{"topic","subscription","mode"}`` objects or a
    comma-separated ``topic:subscription[:mode]`` list. When unset, the primary
    agent-feedback topic (strict) is always included, plus — when
    ``include_system`` is true — every default system-data topic (tolerant) on
    the shared ``ml-ingest`` subscription.
    """
    raw = (raw or "").strip()
    if raw:
        parsed: list[FeedbackSource] = []
        if raw.startswith("["):
            for item in json.loads(raw):
                topic = str(item["topic"]).strip()
                sub = str(item.get("subscription", DEFAULT_INGEST_SUBSCRIPTION)).strip()
                mode = str(item.get("mode", "system")).strip().lower()
                if topic:
                    parsed.append(
                        FeedbackSource(
                            topic,
                            sub,
                            mode if mode in {"strict", "system"} else "system",
                        )
                    )
        else:
            for chunk in raw.split(","):
                parts = [p.strip() for p in chunk.split(":") if p.strip()]
                if not parts:
                    continue
                topic = parts[0]
                sub = parts[1] if len(parts) > 1 else DEFAULT_INGEST_SUBSCRIPTION
                mode = (
                    parts[2].lower()
                    if len(parts) > 2 and parts[2].lower() in {"strict", "system"}
                    else "system"
                )
                parsed.append(FeedbackSource(topic, sub, mode))
        if parsed:
            return tuple(parsed)

    sources: list[FeedbackSource] = [
        FeedbackSource(primary_topic, primary_subscription, "strict")
    ]
    if include_system:
        for topic in DEFAULT_SYSTEM_SOURCE_TOPICS:
            sources.append(FeedbackSource(topic, DEFAULT_INGEST_SUBSCRIPTION, "system"))
    return tuple(sources)


@dataclass(frozen=True, slots=True)
class FeedbackLoopSettings:
    """Resolved settings for one feedback-loop cycle."""

    # -- Service Bus (ingestion + verdict publication) --
    servicebus_namespace: str
    feedback_topic: str
    feedback_subscription: str
    verdict_topic: str
    max_messages: int
    receive_timeout_s: int

    # -- Foundry project (evaluation) --
    foundry_account_resource_id: str
    foundry_project_endpoint: str
    evaluation_deployment: str
    evaluation_model: str

    # -- OneLake / Fabric (dataset staging) --
    onelake_account_url: str
    onelake_filesystem: str
    onelake_dataset_path: str

    # -- Local staging --
    staging_dir: str

    # Full-system ingestion source set (agent traces + all system-data topics).
    # Defaults to empty for direct construction; ``from_env`` always populates it.
    feedback_sources: tuple[FeedbackSource, ...] = ()

    @classmethod
    def from_env(cls) -> "FeedbackLoopSettings":
        feedback_topic = _env("FEEDBACK_TOPIC", "korenet-ai-feedback")
        feedback_subscription = _env("FEEDBACK_SUBSCRIPTION", "ml-feedback-loop")
        include_system = _env_bool("FEEDBACK_INGEST_ALL_SYSTEM_DATA", True)
        return cls(
            servicebus_namespace=_env(
                "FEEDBACK_SERVICEBUS_NAMESPACE",
                "korenet-sbus-alias.servicebus.windows.net",
            ),
            feedback_topic=feedback_topic,
            feedback_subscription=feedback_subscription,
            verdict_topic=_env(
                "FEEDBACK_VERDICT_TOPIC", "korenet-ai-feedback-verdicts"
            ),
            max_messages=_env_int("FEEDBACK_MAX_MESSAGES", 500),
            receive_timeout_s=_env_int("FEEDBACK_RECEIVE_TIMEOUT_S", 30),
            feedback_sources=_parse_sources(
                _env("FEEDBACK_SOURCES"),
                primary_topic=feedback_topic,
                primary_subscription=feedback_subscription,
                include_system=include_system,
            ),
            foundry_account_resource_id=_env("FOUNDRY_ACCOUNT_RESOURCE_ID"),
            foundry_project_endpoint=_env("FOUNDRY_PROJECT_ENDPOINT"),
            evaluation_deployment=_env("FEEDBACK_EVAL_DEPLOYMENT", "gpt-5.4-pro"),
            evaluation_model=_env("FEEDBACK_EVAL_MODEL", "gpt-5.4-pro"),
            onelake_account_url=_env(
                "ONELAKE_ACCOUNT_URL", "https://onelake.dfs.fabric.microsoft.com"
            ),
            onelake_filesystem=_env("ONELAKE_FILESYSTEM", ""),
            onelake_dataset_path=_env("ONELAKE_DATASET_PATH", "Files/ml_feedback"),
            staging_dir=_env(
                "FEEDBACK_STAGING_DIR", os.path.join(os.getcwd(), ".feedback_staging")
            ),
        )
