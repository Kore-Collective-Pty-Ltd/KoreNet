#!/usr/bin/env python3
"""Governed Omega 7.7.7 v1.4 failed-payment-response rollout.

The runbook is intentionally fixed-scope: apply the reviewed PCF state-domain
migration, create/validate future-only Teams dispatcher subscriptions, and roll
exactly two immutable images. It does not read historical subscriptions, mutate
payment or ledger state, publish test incidents, or resend any payment.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import subprocess
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-PAYMENT-RESPONSE-V14-ROLLOUT-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "ROLLOUT_PAYMENT_RESPONSE_V14"
RESOURCE_GROUP = "korenetprod"
SERVICE_BUS_NAMESPACE = "korenet-servicebus-premium"
ARM_API_VERSION = "2024-01-01"
ARM_SCOPE = "https://management.azure.com/.default"
SQL_SERVER = "korenet-sql-san-prod.database.windows.net"
SQL_DATABASE = "KoreNetProd"
MIGRATION = Path(
    "services/payment-confirmation-fabric/pcf/migrations/20261223_failed_response_state_domains.sql"
)
K8S_NAMESPACE = "default"
TEAMS_DEPLOYMENT = "msteams-notification"
TEAMS_CONTAINER = "msteams-notification"
PCF_DEPLOYMENT = "payment-confirmation-ledger-bridge"
PCF_CONTAINER = "pcf"
CHANNEL_CONFIG_NAMESPACE = "korenet-copilot"
CHANNEL_CONFIG_MAP = "teams-eventbus-channels"
SECRET_NAME = "korenet-secrets"
TEAMS_IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/msteams-notification@sha256:[a-f0-9]{64}$"
)
PCF_IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/payment-confirmation-fabric@sha256:[a-f0-9]{64}$"
)
SHA256_PATTERN = re.compile(r"^[a-f0-9]{64}$")
REQUIRED_STATE_DOMAINS = (
    "TRANSACTION_TWIN",
    "CASE_STATE",
    "PAYMENT_COVERAGE",
    "FAILED_RESPONSE_INCIDENT",
)

ROUTES = {
    "korenet-infrastructure-events": "teams-dispatcher-live-v2",
    "korenet-payment-errors": "teams-dispatcher-v14-payment-errors",
    "korenet-settlement-errors": "teams-dispatcher-v14-settlement-errors",
    "korenet-infrastructure-errors": "teams-dispatcher-v14-infrastructure-errors",
}
ERROR_CHANNEL_SLUGS = {
    "korenet-payment-errors": "payment-errors",
    "korenet-settlement-errors": "settlement-errors",
    "korenet-infrastructure-errors": "infrastructure-errors",
}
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
                "eventType": "payment.response.v14.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": True,
                "historicalMessagesRead": False,
                "automaticPaymentResend": False,
                **extra,
            },
            indent=2,
        ),
        flush=True,
    )


def run(*args: str, input_text: str | None = None) -> str:
    result = subprocess.run(
        args, input=input_text, text=True, capture_output=True, check=False
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()[-1500:]
        raise RunbookError(f"Command failed ({' '.join(args)}): {detail}")
    return result.stdout


def load_context() -> tuple[dict[str, Any], bool, str, str, str]:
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
    allowed = {
        "paymentConfirmationFabricImage",
        "teamsNotificationImage",
        "migrationSha256",
        "executionIntentObject",
        "execute",
    }
    if set(parameters) - allowed:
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
    pcf_image = parameters.get("paymentConfirmationFabricImage", "")
    teams_image = parameters.get("teamsNotificationImage", "")
    migration_hash = parameters.get("migrationSha256", "")
    if not isinstance(pcf_image, str) or not PCF_IMAGE_PATTERN.fullmatch(pcf_image):
        raise RunbookError(
            "paymentConfirmationFabricImage must be an immutable approved digest"
        )
    if not isinstance(teams_image, str) or not TEAMS_IMAGE_PATTERN.fullmatch(
        teams_image
    ):
        raise RunbookError(
            "teamsNotificationImage must be an immutable approved digest"
        )
    if not isinstance(migration_hash, str) or not SHA256_PATTERN.fullmatch(
        migration_hash
    ):
        raise RunbookError("migrationSha256 must be a lowercase SHA-256 digest")
    return parameters, execute, pcf_image, teams_image, migration_hash


def migration_body(root: Path, expected_hash: str) -> str:
    raw = (root / MIGRATION).read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if actual != expected_hash:
        raise RunbookError("Bundled v1.4 migration hash mismatch")
    text = raw.decode("utf-8").replace("\r\n", "\n").strip()
    prefix = "SET XACT_ABORT ON;\nBEGIN TRANSACTION;\n"
    suffix = "\nCOMMIT TRANSACTION;"
    if not text.startswith(prefix) or not text.endswith(suffix):
        raise RunbookError("Unexpected v1.4 migration transaction wrapper")
    return text[len(prefix) : -len(suffix)]


def connect_sql():
    import pyodbc
    from azure.identity import DefaultAzureCredential

    credentials = DefaultAzureCredential(
        exclude_interactive_browser_credential=True,
        exclude_environment_credential=bool(
            os.environ.get("AZURE_FEDERATED_TOKEN_FILE")
        ),
    )
    try:
        raw = credentials.get_token(
            "https://database.windows.net/.default"
        ).token.encode("utf-16-le")
        driver = next(
            (
                name
                for name in (
                    "ODBC Driver 18 for SQL Server",
                    "ODBC Driver 17 for SQL Server",
                )
                if name in pyodbc.drivers()
            ),
            None,
        )
        if driver is None:
            raise RunbookError("Microsoft SQL Server ODBC driver required")
        connection = pyodbc.connect(
            f"Driver={{{driver}}};Server=tcp:{SQL_SERVER},1433;Database={SQL_DATABASE};"
            "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;",
            attrs_before={1256: struct.pack("<I", len(raw)) + raw},
            autocommit=False,
            timeout=30,
        )
        connection.timeout = 30
        return connection
    finally:
        credentials.close()


def validate_sql_permissions(connection: Any) -> None:
    row = (
        connection.cursor()
        .execute(
            "SELECT DB_NAME(),SCHEMA_ID(N'pcf'),"
            "HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','VIEW DEFINITION'),"
            "HAS_PERMS_BY_NAME(N'pcf','SCHEMA','ALTER')"
        )
        .fetchone()
    )
    if not row or row[0] != SQL_DATABASE or row[1] is None:
        raise RunbookError("PCF state database identity mismatch")
    if row[2] != 1 or row[3] != 1:
        raise RunbookError("PCF v1.4 migration permissions are missing")


def verify_state_domain_contract(connection: Any) -> None:
    rows = (
        connection.cursor()
        .execute(
            "SELECT cc.definition "
            "FROM sys.check_constraints cc "
            "JOIN sys.tables t ON t.object_id = cc.parent_object_id "
            "JOIN sys.schemas s ON s.schema_id = t.schema_id "
            "JOIN sys.columns c ON c.object_id = t.object_id AND c.column_id = cc.parent_column_id "
            "WHERE s.name = 'pcf' AND t.name = 'StateRecords' AND c.name = 'Domain'"
        )
        .fetchall()
    )
    definitions = [str(row[0]).upper() for row in rows]
    if not any(
        all(domain in definition for domain in REQUIRED_STATE_DOMAINS)
        for definition in definitions
    ):
        raise RunbookError(
            "pcf.StateRecords Domain constraint does not admit the v1.4 state domains"
        )


def apply_migration(root: Path, expected_hash: str, execute: bool) -> dict[str, Any]:
    body = migration_body(root, expected_hash)
    connection = connect_sql()
    try:
        validate_sql_permissions(connection)
        if not execute:
            connection.rollback()
            return {
                "mode": "DRY_RUN",
                "database": SQL_DATABASE,
                "migrationSha256": expected_hash,
                "migrationApplied": False,
            }
        cursor = connection.cursor()
        cursor.execute("SET XACT_ABORT ON; SET NOCOUNT ON;")
        cursor.execute(body)
        verify_state_domain_contract(connection)
        connection.commit()
        return {
            "mode": "EXECUTE",
            "database": SQL_DATABASE,
            "migrationSha256": expected_hash,
            "migrationApplied": True,
            "stateDomains": list(REQUIRED_STATE_DOMAINS),
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def azure_subscription_id() -> str:
    subscription_id = os.getenv("AZURE_SUBSCRIPTION_ID", "").strip()
    if not subscription_id:
        raise RunbookError("AZURE_SUBSCRIPTION_ID is required")
    return subscription_id


def subscription_url(topic: str, subscription: str) -> str:
    return (
        f"https://management.azure.com/subscriptions/{azure_subscription_id()}"
        f"/resourceGroups/{RESOURCE_GROUP}/providers/Microsoft.ServiceBus"
        f"/namespaces/{SERVICE_BUS_NAMESPACE}/topics/{topic}/subscriptions/{subscription}"
        f"?api-version={ARM_API_VERSION}"
    )


def arm_request(
    method: str, topic: str, subscription: str, body: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    from azure.identity import DefaultAzureCredential

    token = DefaultAzureCredential().get_token(ARM_SCOPE).token
    request = urllib.request.Request(
        subscription_url(topic, subscription),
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


def validate_existing_subscription(
    subscription: dict[str, Any], topic: str, name: str
) -> None:
    properties = subscription.get("properties")
    if not isinstance(properties, dict):
        raise RunbookError(
            f"Existing subscription {topic}/{name} has no properties object"
        )
    drift = [
        key
        for key, expected in EXPECTED_SUBSCRIPTION_PROPERTIES.items()
        if properties.get(key) != expected
    ]
    if drift:
        raise RunbookError(
            f"Existing subscription {topic}/{name} safety contract mismatch: "
            + ", ".join(sorted(drift))
        )


def ensure_subscriptions(execute: bool) -> tuple[list[str], dict[str, str]]:
    created: list[str] = []
    states: dict[str, str] = {}
    for topic, subscription in ROUTES.items():
        existing = arm_request("GET", topic, subscription)
        key = f"{topic}/{subscription}"
        if existing is not None:
            validate_existing_subscription(existing, topic, subscription)
            states[key] = "existing-validated"
            continue
        if not execute:
            states[key] = "missing-would-create"
            continue
        put_properties = {
            key: value
            for key, value in EXPECTED_SUBSCRIPTION_PROPERTIES.items()
            if value is not None
        }
        arm_request("PUT", topic, subscription, {"properties": put_properties})
        created.append(key)
        states[key] = "created"
    if execute:
        for topic, subscription in ROUTES.items():
            verified = arm_request("GET", topic, subscription)
            if (verified or {}).get("properties", {}).get("status") != "Active":
                raise RunbookError(
                    f"Future-only subscription {topic}/{subscription} is not Active"
                )
    return created, states


def get_deployment(name: str) -> dict[str, Any]:
    return json.loads(
        run("kubectl", "-n", K8S_NAMESPACE, "get", "deployment", name, "-o", "json")
    )


def compact_json(value: Any) -> str:
    return json.dumps(value, separators=(",", ":"), sort_keys=True)


def get_channel_config() -> dict[str, str]:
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
    try:
        topic_map = json.loads(data.get("topic-channel-map.json", ""))
        channel_map = json.loads(data.get("channel-map.json", ""))
    except json.JSONDecodeError as error:
        raise RunbookError("Teams channel configuration is invalid JSON") from error
    channels = (
        channel_map.get("channelsBySlug") if isinstance(channel_map, dict) else None
    )
    if not team_id or not isinstance(topic_map, dict) or not isinstance(channels, dict):
        raise RunbookError("Teams channel configuration is incomplete")
    corrected = dict(topic_map)
    for topic, slug in ERROR_CHANNEL_SLUGS.items():
        channel_id = channels.get(slug)
        if not isinstance(channel_id, str) or not channel_id.startswith("19:"):
            raise RunbookError(f"Canonical Teams channel is missing for {slug}")
        corrected[topic] = channel_id
    if not str(corrected.get("korenet-infrastructure-events", "")).startswith("19:"):
        raise RunbookError(
            "Teams channel mapping is missing for korenet-infrastructure-events"
        )
    subscription_map = {topic: subscription for topic, subscription in ROUTES.items()}
    return {
        "teamId": team_id,
        "topics": ",".join(ROUTES),
        "topicMap": compact_json(corrected),
        "subscriptionMap": compact_json(subscription_map),
    }


def env_items(container: dict[str, Any]) -> list[dict[str, Any]]:
    return list(container.get("env", []))


def env_value(container: dict[str, Any], name: str) -> str | None:
    for item in env_items(container):
        if item.get("name") == name:
            return item.get("value")
    return None


def env_secret_ref(
    container: dict[str, Any], name: str
) -> tuple[str | None, str | None]:
    for item in env_items(container):
        if item.get("name") == name:
            ref = item.get("valueFrom", {}).get("secretKeyRef", {})
            return ref.get("name"), ref.get("key")
    return None, None


def container_by_name(deployment: dict[str, Any], name: str) -> dict[str, Any]:
    containers = deployment["spec"]["template"]["spec"]["containers"]
    container = next((item for item in containers if item.get("name") == name), None)
    if container is None:
        raise RunbookError(f"Deployment container {name} is missing")
    return container


def teams_deployment_is_configured(
    deployment: dict[str, Any], image: str, config: dict[str, str]
) -> bool:
    container = container_by_name(deployment, TEAMS_CONTAINER)
    graph_secret_keys = {
        "TeamsEventBus__GraphTenantId": "MicrosoftGraph__TenantId",
        "TeamsEventBus__GraphClientId": "MicrosoftGraph__ClientId",
        "TeamsEventBus__GraphClientSecret": "MicrosoftGraph__ClientSecret",
    }
    if container.get("image") != image:
        return False
    scalar_expectations = {
        "TeamsEventBus__Enabled": "true",
        "TeamsEventBus__UseMicrosoftGraph": "true",
        "TeamsEventBus__Topics": config["topics"],
        "TeamsEventBus__Topic": "korenet-infrastructure-events",
        "TeamsEventBus__Subscription": ROUTES["korenet-infrastructure-events"],
        "TeamsEventBus__TopicSubscriptionMap": config["subscriptionMap"],
        "TeamsEventBus__AllowLegacySubscription": "false",
        "TeamsEventBus__TeamId": config["teamId"],
        "TeamsEventBus__TopicChannelMap": config["topicMap"],
        "TeamsEventBus__NotifyFailureEscalationDeliveryCount": "3",
    }
    if any(
        env_value(container, key) != expected
        for key, expected in scalar_expectations.items()
    ):
        return False
    for env_name, secret_key in graph_secret_keys.items():
        if env_secret_ref(container, env_name) != (SECRET_NAME, secret_key):
            return False
    return env_secret_ref(container, "ConnectionStrings__Redis") == (
        SECRET_NAME,
        "Redis__ConnectionString",
    )


def pcf_deployment_is_configured(deployment: dict[str, Any], image: str) -> bool:
    container = container_by_name(deployment, PCF_CONTAINER)
    return (
        container.get("image") == image
        and env_value(container, "PCF_WATCH_ENABLED") == "true"
        and env_value(container, "PCF_FAILED_RESPONSE_ENABLED") == "true"
        and env_value(container, "PCF_INCIDENT_ESCALATE_AFTER_ATTEMPTS") == "3"
        and env_value(container, "PCF_RESPONSE_SLA_SECONDS")
        == '{"DEFAULT":1800,"USETTL":1800}'
    )


def patch_teams_deployment(image: str, config: dict[str, str]) -> None:
    graph_secret = lambda env_name, secret_key: {
        "name": env_name,
        "valueFrom": {"secretKeyRef": {"name": SECRET_NAME, "key": secret_key}},
    }
    patch = {
        "spec": {
            "template": {
                "metadata": {
                    "annotations": {
                        "korenet.cloud/payment-response-v14-correlation": os.getenv(
                            "KORENET_CORRELATION_ID", ""
                        )
                    }
                },
                "spec": {
                    "containers": [
                        {
                            "name": TEAMS_CONTAINER,
                            "image": image,
                            "env": [
                                {"name": "TeamsEventBus__Enabled", "value": "true"},
                                {
                                    "name": "TeamsEventBus__UseMicrosoftGraph",
                                    "value": "true",
                                },
                                {
                                    "name": "TeamsEventBus__Topics",
                                    "value": config["topics"],
                                },
                                {
                                    "name": "TeamsEventBus__Topic",
                                    "value": "korenet-infrastructure-events",
                                },
                                {
                                    "name": "TeamsEventBus__Subscription",
                                    "value": ROUTES["korenet-infrastructure-events"],
                                },
                                {
                                    "name": "TeamsEventBus__TopicSubscriptionMap",
                                    "value": config["subscriptionMap"],
                                },
                                {
                                    "name": "TeamsEventBus__AllowLegacySubscription",
                                    "value": "false",
                                },
                                {
                                    "name": "TeamsEventBus__TeamId",
                                    "value": config["teamId"],
                                },
                                {
                                    "name": "TeamsEventBus__TopicChannelMap",
                                    "value": config["topicMap"],
                                },
                                {
                                    "name": "TeamsEventBus__NotifyFailureEscalationDeliveryCount",
                                    "value": "3",
                                },
                                graph_secret(
                                    "TeamsEventBus__GraphTenantId",
                                    "MicrosoftGraph__TenantId",
                                ),
                                graph_secret(
                                    "TeamsEventBus__GraphClientId",
                                    "MicrosoftGraph__ClientId",
                                ),
                                graph_secret(
                                    "TeamsEventBus__GraphClientSecret",
                                    "MicrosoftGraph__ClientSecret",
                                ),
                                graph_secret(
                                    "ConnectionStrings__Redis",
                                    "Redis__ConnectionString",
                                ),
                            ],
                        }
                    ]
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
        TEAMS_DEPLOYMENT,
        "--type=strategic",
        "-p",
        json.dumps(patch, separators=(",", ":")),
    )


def patch_pcf_deployment(image: str) -> None:
    patch = {
        "spec": {
            "template": {
                "metadata": {
                    "annotations": {
                        "korenet.cloud/payment-response-v14-correlation": os.getenv(
                            "KORENET_CORRELATION_ID", ""
                        )
                    }
                },
                "spec": {
                    "containers": [
                        {
                            "name": PCF_CONTAINER,
                            "image": image,
                            "env": [
                                {
                                    "name": "PCF_FAILED_RESPONSE_ENABLED",
                                    "value": "true",
                                },
                                {
                                    "name": "PCF_INCIDENT_ESCALATE_AFTER_ATTEMPTS",
                                    "value": "3",
                                },
                                {
                                    "name": "PCF_RESPONSE_SLA_SECONDS",
                                    "value": '{"DEFAULT":1800,"USETTL":1800}',
                                },
                            ],
                        }
                    ]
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
        PCF_DEPLOYMENT,
        "--type=strategic",
        "-p",
        json.dumps(patch, separators=(",", ":")),
    )


def rollout_status(name: str) -> None:
    run(
        "kubectl",
        "-n",
        K8S_NAMESPACE,
        "rollout",
        "status",
        f"deployment/{name}",
        "--timeout=10m",
    )


def restore_template(name: str, template: dict[str, Any]) -> None:
    patch = {"spec": {"template": template}}
    run(
        "kubectl",
        "-n",
        K8S_NAMESPACE,
        "patch",
        "deployment",
        name,
        "--type=merge",
        "-p",
        json.dumps(patch, separators=(",", ":")),
    )
    rollout_status(name)


def main() -> int:
    created_subscriptions: list[str] = []
    original_templates: dict[str, dict[str, Any]] = {}
    mutated_deployments = False
    try:
        _, execute, pcf_image, teams_image, migration_hash = load_context()
        root = Path(__file__).resolve().parents[1]
        teams_deployment = get_deployment(TEAMS_DEPLOYMENT)
        pcf_deployment = get_deployment(PCF_DEPLOYMENT)
        channel_config = get_channel_config()
        migration = apply_migration(root, migration_hash, execute)
        created_subscriptions, subscription_states = ensure_subscriptions(execute)
        already_configured = teams_deployment_is_configured(
            teams_deployment, teams_image, channel_config
        ) and pcf_deployment_is_configured(pcf_deployment, pcf_image)
        plan = {
            "sqlDatabase": SQL_DATABASE,
            "migration": str(MIGRATION),
            "subscriptions": subscription_states,
            "teamsDeployment": f"{K8S_NAMESPACE}/{TEAMS_DEPLOYMENT}",
            "paymentConfirmationDeployment": f"{K8S_NAMESPACE}/{PCF_DEPLOYMENT}",
            "teamsNotificationImage": teams_image,
            "paymentConfirmationFabricImage": pcf_image,
            "canonicalErrorChannels": ERROR_CHANNEL_SLUGS,
            "historicalSubscriptionsChanged": False,
            "historicalMessagesRead": False,
            "paymentStateMutated": False,
        }
        if not execute:
            emit(
                "PLANNED",
                "Payment-response v1.4 rollout validated",
                migration=migration,
                plan=plan,
            )
            return 0

        original_templates = {
            TEAMS_DEPLOYMENT: teams_deployment["spec"]["template"],
            PCF_DEPLOYMENT: pcf_deployment["spec"]["template"],
        }
        patch_teams_deployment(teams_image, channel_config)
        mutated_deployments = True
        rollout_status(TEAMS_DEPLOYMENT)
        patch_pcf_deployment(pcf_image)
        rollout_status(PCF_DEPLOYMENT)

        verified_teams = get_deployment(TEAMS_DEPLOYMENT)
        verified_pcf = get_deployment(PCF_DEPLOYMENT)
        if not teams_deployment_is_configured(
            verified_teams, teams_image, channel_config
        ):
            raise RunbookError("Teams dispatcher deployment verification failed")
        if not pcf_deployment_is_configured(verified_pcf, pcf_image):
            raise RunbookError(
                "Payment Confirmation Fabric deployment verification failed"
            )
        connection = connect_sql()
        try:
            verify_state_domain_contract(connection)
            connection.rollback()
        finally:
            connection.close()

        emit(
            "COMPLETED",
            "Payment-response v1.4 migration, subscriptions and immutable rollout completed",
            changed=not already_configured,
            migration=migration,
            subscriptionsCreated=created_subscriptions,
            plan=plan,
        )
        return 0
    except Exception as error:
        rollback_errors: list[str] = []
        if mutated_deployments:
            for name, template in original_templates.items():
                try:
                    restore_template(name, template)
                except Exception as rollback_exception:
                    rollback_errors.append(f"{name}: {rollback_exception}")
        for key in reversed(created_subscriptions):
            try:
                topic, subscription = key.split("/", 1)
                arm_request("DELETE", topic, subscription)
            except Exception as rollback_exception:
                rollback_errors.append(f"{key}: {rollback_exception}")
        emit(
            "FAILED",
            str(error),
            rolledBack=mutated_deployments and not rollback_errors,
            rollbackErrors=rollback_errors or None,
            migrationLeftInPlace=True,
            migrationRollbackSafe=False,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
