#!/usr/bin/env python3
"""Provision a future-only infrastructure-event Teams dispatcher and roll it out."""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-INFRASTRUCTURE-EVENTS-TEAMS-DISPATCHER-ROLLOUT-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "ROLLOUT_INFRASTRUCTURE_EVENTS_TEAMS_DISPATCHER"
RESOURCE_GROUP = "korenetprod"
NAMESPACE = "korenet-servicebus-premium"
TOPIC = "korenet-infrastructure-events"
SUBSCRIPTION = "teams-dispatcher-live-v2"
K8S_NAMESPACE = "default"
DEPLOYMENT = "msteams-notification"
CONTAINER = "msteams-notification"
CHANNEL_CONFIG_NAMESPACE = "korenet-copilot"
CHANNEL_CONFIG_MAP = "teams-eventbus-channels"
ARM_API_VERSION = "2024-01-01"
ARM_SCOPE = "https://management.azure.com/.default"
IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/msteams-notification@sha256:[a-f0-9]{64}$"
)
GUID_PATTERN = re.compile(r"^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$", re.I)
SECRET_KEY_PATTERN = re.compile(r"^[a-z0-9](?:[-a-z0-9.]*[a-z0-9])?$")
BOT_SECRET = "teams-bot-agents"
BOT_SECRET_MOUNT = "/mnt/secrets-store"
EXPECTED_SUBSCRIPTION_PROPERTIES = {
    "status": "Active",
    "lockDuration": "PT1M",
    "requiresSession": False,
    "defaultMessageTimeToLive": "P14D",
    "deadLetteringOnMessageExpiration": True,
    "maxDeliveryCount": 10,
    "enableBatchedOperations": True,
    "forwardTo": None,
    "forwardDeadLetteredMessagesTo": None,
}


class RunbookError(RuntimeError):
    pass


def emit(status: str, reason: str, **extra: object) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    print(
        json.dumps(
            {
                "eventType": "infrastructure.events.teams.dispatcher.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": True,
                **extra,
            },
            indent=2,
        ),
        flush=True,
    )


def run(*args: str, input_text: str | None = None) -> str:
    result = subprocess.run(
        args,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()[-1500:]
        raise RunbookError(f"Command failed ({' '.join(args)}): {detail}")
    return result.stdout


def load_context() -> tuple[dict[str, Any], bool, str]:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("Runbook ID mismatch")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Confirmation phrase mismatch")
    try:
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("Invalid parameters JSON") from error
    if not isinstance(parameters, dict):
        raise RunbookError("Runbook parameters must be an object")
    if set(parameters) - {"executionIntentObject", "execute", "image", "botConfig"}:
        raise RunbookError("Unexpected runbook parameters")
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "movesMoney": False,
        "setsCustomerVisible": True,
    }
    if parameters.get("executionIntentObject") != expected_intent:
        raise RunbookError("executionIntentObject mismatch")
    execute = parameters.get("execute", False)
    if not isinstance(execute, bool):
        raise RunbookError("execute must be a boolean")
    image = parameters.get("image", "")
    if not isinstance(image, str) or not IMAGE_PATTERN.fullmatch(image):
        raise RunbookError(
            "image must be the approved immutable msteams-notification digest"
        )
    if not isinstance(parameters.get("botConfig"), dict):
        raise RunbookError("botConfig must be an object")
    return parameters, execute, image


def subscription_url() -> str:
    subscription_id = os.getenv("AZURE_SUBSCRIPTION_ID", "").strip()
    if not subscription_id:
        raise RunbookError("AZURE_SUBSCRIPTION_ID is required")
    return (
        f"https://management.azure.com/subscriptions/{subscription_id}"
        f"/resourceGroups/{RESOURCE_GROUP}/providers/Microsoft.ServiceBus"
        f"/namespaces/{NAMESPACE}/topics/{TOPIC}/subscriptions/{SUBSCRIPTION}"
        f"?api-version={ARM_API_VERSION}"
    )


def arm_request(
    method: str, body: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    from azure.identity import DefaultAzureCredential

    token = DefaultAzureCredential().get_token(ARM_SCOPE).token
    request = urllib.request.Request(
        subscription_url(),
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "x-ms-client-request-id": os.getenv("KORENET_CORRELATION_ID", ""),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            content = response.read().decode("utf-8")
            return json.loads(content) if content else None
    except urllib.error.HTTPError as error:
        if method == "GET" and error.code == 404:
            return None
        detail = error.read().decode("utf-8", errors="replace")[-1500:]
        raise RunbookError(
            f"Azure ARM operation failed ({error.code}): {detail}"
        ) from error


def validate_existing_subscription(subscription: dict[str, Any]) -> None:
    properties = subscription.get("properties")
    if not isinstance(properties, dict):
        raise RunbookError("Existing future-only subscription has no properties object")
    drift = [
        name
        for name, expected in EXPECTED_SUBSCRIPTION_PROPERTIES.items()
        if properties.get(name) != expected
    ]
    if drift:
        raise RunbookError(
            "Existing future-only subscription safety contract mismatch: "
            + ", ".join(sorted(drift))
        )


def get_deployment() -> dict[str, Any]:
    return json.loads(
        run(
            "kubectl",
            "-n",
            K8S_NAMESPACE,
            "get",
            "deployment",
            DEPLOYMENT,
            "-o",
            "json",
        )
    )


def get_channel_config(bot_config: dict[str, Any]) -> dict[str, str]:
    config = json.loads(
        run(
            "kubectl",
            "-n",
            CHANNEL_CONFIG_NAMESPACE,
            "get",
            "configmap",
            CHANNEL_CONFIG_MAP,
            "-o",
            "json",
        )
    )
    data = config.get("data") or {}
    team_id = data.get("TEAMS_TEAM_ID", "").strip()
    topic_map_text = data.get("topic-channel-map.json", "")
    try:
        topic_map = json.loads(topic_map_text)
    except json.JSONDecodeError as error:
        raise RunbookError("Teams topic-channel map is invalid JSON") from error
    expected_bot_keys = {
        "appId",
        "secretKey",
        "tenantId",
        "serviceUrl",
        "secretProviderClass",
    }
    if set(bot_config) != expected_bot_keys:
        raise RunbookError("botConfig keys do not match the required contract")
    if not all(isinstance(value, str) for value in bot_config.values()):
        raise RunbookError("botConfig values must be strings")
    bot_app_id = bot_config["appId"].strip()
    bot_secret_key = bot_config["secretKey"].strip()
    bot_tenant_id = bot_config["tenantId"].strip()
    bot_service_url = bot_config["serviceUrl"].strip()
    bot_secret_provider = bot_config["secretProviderClass"].strip()
    if (
        not team_id
        or not isinstance(topic_map, dict)
        or not topic_map.get(TOPIC)
        or not GUID_PATTERN.fullmatch(bot_app_id)
        or not GUID_PATTERN.fullmatch(bot_tenant_id)
        or not SECRET_KEY_PATTERN.fullmatch(bot_secret_key)
        or not bot_service_url.startswith("https://smba.trafficmanager.net/")
        or not SECRET_KEY_PATTERN.fullmatch(bot_secret_provider)
    ):
        raise RunbookError(
            "Teams channel configuration is incomplete for infrastructure events"
        )
    return {
        "teamId": team_id,
        "topicMap": json.dumps(topic_map, separators=(",", ":"), sort_keys=True),
        "botAppId": bot_app_id,
        "botSecretKey": bot_secret_key,
        "botTenantId": bot_tenant_id,
        "botServiceUrl": bot_service_url,
        "botSecretProvider": bot_secret_provider,
    }


def validate_bot_secret_provider(channel_config: dict[str, str]) -> None:
    provider = json.loads(
        run(
            "kubectl",
            "-n",
            K8S_NAMESPACE,
            "get",
            "secretproviderclass",
            channel_config["botSecretProvider"],
            "-o",
            "json",
        )
    )
    mappings = [
        item
        for secret_object in provider.get("spec", {}).get("secretObjects", [])
        if secret_object.get("secretName") == BOT_SECRET
        for item in secret_object.get("data", [])
        if item.get("key") == channel_config["botSecretKey"]
    ]
    if len(mappings) != 1 or not mappings[0].get("objectName"):
        raise RunbookError(
            "Bot SecretProviderClass does not map the configured bot secret key"
        )
    provider_objects = provider.get("spec", {}).get("parameters", {}).get("objects", "")
    if mappings[0]["objectName"] not in provider_objects:
        raise RunbookError(
            "Bot SecretProviderClass does not fetch the mapped Key Vault object"
        )


def deployment_is_configured(
    deployment: dict[str, Any], image: str, channel_config: dict[str, str]
) -> bool:
    containers = deployment["spec"]["template"]["spec"]["containers"]
    container = next(
        (item for item in containers if item.get("name") == CONTAINER), None
    )
    if not container or container.get("image") != image:
        return False
    env_items = container.get("env", [])
    env = {item.get("name"): item.get("value") for item in env_items}
    password = next(
        (
            item
            for item in env_items
            if item.get("name") == "TeamsEventBus__BotAppPassword"
        ),
        {},
    )
    password_ref = password.get("valueFrom", {}).get("secretKeyRef", {})
    mounts = {item.get("name"): item for item in container.get("volumeMounts", [])}
    volumes = {
        item.get("name"): item
        for item in deployment["spec"]["template"]["spec"].get("volumes", [])
    }
    csi = volumes.get("bot-agents-secrets", {}).get("csi", {})
    return (
        env.get("TeamsEventBus__Enabled") == "true"
        and env.get("TeamsEventBus__Topic") == TOPIC
        and env.get("TeamsEventBus__Subscription") == SUBSCRIPTION
        and env.get("TeamsEventBus__AllowLegacySubscription") == "false"
        and env.get("TeamsEventBus__BotAppId") == channel_config["botAppId"]
        and env.get("TeamsEventBus__BotTenantId") == channel_config["botTenantId"]
        and env.get("TeamsEventBus__BotServiceUrl") == channel_config["botServiceUrl"]
        and password_ref.get("name") == BOT_SECRET
        and password_ref.get("key") == channel_config["botSecretKey"]
        and mounts.get("bot-agents-secrets", {}).get("mountPath") == BOT_SECRET_MOUNT
        and csi.get("driver") == "secrets-store.csi.k8s.io"
        and csi.get("volumeAttributes", {}).get("secretProviderClass")
        == channel_config["botSecretProvider"]
    )


def patch_deployment(image: str, channel_config: dict[str, str]) -> None:
    patch = {
        "spec": {
            "template": {
                "metadata": {
                    "annotations": {
                        "korenet.cloud/infrastructure-teams-dispatcher-correlation": os.getenv(
                            "KORENET_CORRELATION_ID", ""
                        )
                    }
                },
                "spec": {
                    "containers": [
                        {
                            "name": CONTAINER,
                            "image": image,
                            "env": [
                                {"name": "TeamsEventBus__Enabled", "value": "true"},
                                {"name": "TeamsEventBus__Topic", "value": TOPIC},
                                {
                                    "name": "TeamsEventBus__Subscription",
                                    "value": SUBSCRIPTION,
                                },
                                {
                                    "name": "TeamsEventBus__AllowLegacySubscription",
                                    "value": "false",
                                },
                                {
                                    "name": "TeamsEventBus__TeamId",
                                    "value": channel_config["teamId"],
                                },
                                {
                                    "name": "TeamsEventBus__TopicChannelMap",
                                    "value": channel_config["topicMap"],
                                },
                                {
                                    "name": "TeamsEventBus__BotAppId",
                                    "value": channel_config["botAppId"],
                                },
                                {
                                    "name": "TeamsEventBus__BotAppPassword",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": BOT_SECRET,
                                            "key": channel_config["botSecretKey"],
                                        }
                                    },
                                },
                                {
                                    "name": "TeamsEventBus__BotTenantId",
                                    "value": channel_config["botTenantId"],
                                },
                                {
                                    "name": "TeamsEventBus__BotServiceUrl",
                                    "value": channel_config["botServiceUrl"],
                                },
                            ],
                            "volumeMounts": [
                                {
                                    "name": "bot-agents-secrets",
                                    "mountPath": BOT_SECRET_MOUNT,
                                    "readOnly": True,
                                }
                            ],
                        }
                    ],
                    "volumes": [
                        {
                            "name": "bot-agents-secrets",
                            "csi": {
                                "driver": "secrets-store.csi.k8s.io",
                                "readOnly": True,
                                "volumeAttributes": {
                                    "secretProviderClass": channel_config[
                                        "botSecretProvider"
                                    ]
                                },
                            },
                        }
                    ],
                },
            }
        }
    }
    run(
        "kubectl",
        "-n",
        K8S_NAMESPACE,
        "patch",
        "deployment",
        DEPLOYMENT,
        "--type=strategic",
        "-p",
        json.dumps(patch, separators=(",", ":")),
    )


def restore_template(template: dict[str, Any]) -> None:
    patch = {"spec": {"template": template}}
    run(
        "kubectl",
        "-n",
        K8S_NAMESPACE,
        "patch",
        "deployment",
        DEPLOYMENT,
        "--type=merge",
        "-p",
        json.dumps(patch, separators=(",", ":")),
    )
    run(
        "kubectl",
        "-n",
        K8S_NAMESPACE,
        "rollout",
        "status",
        f"deployment/{DEPLOYMENT}",
        "--timeout=10m",
    )


def main() -> int:
    created_subscription = False
    original_template: dict[str, Any] | None = None
    try:
        parameters, execute, image = load_context()
        deployment = get_deployment()
        channel_config = get_channel_config(parameters["botConfig"])
        validate_bot_secret_provider(channel_config)
        existing_subscription = arm_request("GET")
        already_configured = deployment_is_configured(deployment, image, channel_config)
        plan = {
            "resourceGroup": RESOURCE_GROUP,
            "namespace": NAMESPACE,
            "topic": TOPIC,
            "subscription": SUBSCRIPTION,
            "deployment": f"{K8S_NAMESPACE}/{DEPLOYMENT}",
            "image": image,
            "botAppId": channel_config["botAppId"],
            "botSecretProvider": channel_config["botSecretProvider"],
            "legacySubscriptionsChanged": False,
            "historicalMessagesRead": False,
        }
        if not execute:
            emit("PLANNED", "Future-only Teams dispatcher rollout validated", plan=plan)
            return 0

        if existing_subscription is not None:
            validate_existing_subscription(existing_subscription)

        original_template = deployment["spec"]["template"]
        if existing_subscription is None:
            arm_request(
                "PUT",
                {"properties": EXPECTED_SUBSCRIPTION_PROPERTIES},
            )
            created_subscription = True

        patch_deployment(image, channel_config)
        run(
            "kubectl",
            "-n",
            K8S_NAMESPACE,
            "rollout",
            "status",
            f"deployment/{DEPLOYMENT}",
            "--timeout=10m",
        )
        verified = get_deployment()
        if not deployment_is_configured(verified, image, channel_config):
            raise RunbookError("Dispatcher deployment verification failed")
        verified_subscription = arm_request("GET")
        if (verified_subscription or {}).get("properties", {}).get(
            "status"
        ) != "Active":
            raise RunbookError("Future-only subscription is not Active")

        emit(
            "COMPLETED",
            "Future-only infrastructure-event Teams dispatcher rolled out",
            changed=not already_configured,
            subscriptionCreated=created_subscription,
            plan=plan,
        )
        return 0
    except Exception as error:
        rollback_error = None
        if original_template is not None:
            try:
                restore_template(original_template)
            except Exception as rollback_exception:
                rollback_error = str(rollback_exception)
        if created_subscription:
            try:
                arm_request("DELETE")
            except Exception as rollback_exception:
                rollback_error = rollback_error or str(rollback_exception)
        emit(
            "FAILED",
            str(error),
            rolledBack=original_template is not None and rollback_error is None,
            rollbackError=rollback_error,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
