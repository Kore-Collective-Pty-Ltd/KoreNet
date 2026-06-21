"""Configuration for the KoreNet ML feedback loop.

All secrets are sourced from the environment (populated from Azure Key Vault via
Workload Identity in-cluster) — never hardcoded.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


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

    @classmethod
    def from_env(cls) -> "FeedbackLoopSettings":
        return cls(
            servicebus_namespace=_env(
                "FEEDBACK_SERVICEBUS_NAMESPACE",
                "korenet-servicebus.servicebus.windows.net",
            ),
            feedback_topic=_env("FEEDBACK_TOPIC", "korenet-ai-feedback"),
            feedback_subscription=_env("FEEDBACK_SUBSCRIPTION", "ml-feedback-loop"),
            verdict_topic=_env("FEEDBACK_VERDICT_TOPIC", "korenet-ai-feedback-verdicts"),
            max_messages=_env_int("FEEDBACK_MAX_MESSAGES", 500),
            receive_timeout_s=_env_int("FEEDBACK_RECEIVE_TIMEOUT_S", 30),
            foundry_account_resource_id=_env("FOUNDRY_ACCOUNT_RESOURCE_ID"),
            foundry_project_endpoint=_env("FOUNDRY_PROJECT_ENDPOINT"),
            evaluation_deployment=_env("FEEDBACK_EVAL_DEPLOYMENT", "gpt-5.4-pro"),
            evaluation_model=_env("FEEDBACK_EVAL_MODEL", "gpt-5.4-pro"),
            onelake_account_url=_env("ONELAKE_ACCOUNT_URL", "https://onelake.dfs.fabric.microsoft.com"),
            onelake_filesystem=_env("ONELAKE_FILESYSTEM", ""),
            onelake_dataset_path=_env("ONELAKE_DATASET_PATH", "Files/ml_feedback"),
            staging_dir=_env("FEEDBACK_STAGING_DIR", os.path.join(os.getcwd(), ".feedback_staging")),
        )
