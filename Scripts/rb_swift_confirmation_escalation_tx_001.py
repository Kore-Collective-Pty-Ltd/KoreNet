#!/usr/bin/env python3
"""Governed activation of non-value SWIFT confirmation/status requests."""

from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-SWIFT-CONFIRMATION-ESCALATION-TX-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "default"
SWIFT_DEPLOYMENTS = ("koreswiftnet", "swift-gateway")
PCR_DEPLOYMENT = "payment-confirmation-reconciler"
PCR_CONFIGMAP = "payment-confirmation-reconciler-config"
SWIFT_GATEWAY_URL = (
    "http://koreswiftnet.default.svc.cluster.local/api/SwiftNet/status-request"
)
IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/"
    r"(?P<repository>koreswiftnet|swift-gateway|payment-confirmation-reconciler)"
    r"@sha256:[0-9a-f]{64}$"
)
BIC_PATTERN = re.compile(r"^[A-Z0-9]{6}[A-Z2-9][A-NP-Z0-9](?:[A-Z0-9]{3})?$")
K8S_NAME_PATTERN = re.compile(r"^[a-z0-9](?:[-a-z0-9.]*[a-z0-9])?$")
K8S_KEY_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "swift.confirmation.escalation.activation",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": False,
                "allowedMessages": ["MT199", "pacs.028.001.03"],
                "valueBearingOutbound": False,
                **extra,
            },
            indent=2,
        )
    )


def fail(correlation_id: str, reason: str, code: int) -> int:
    emit("REJECTED", correlation_id, reason)
    return code


def parse_parameters() -> dict[str, Any]:
    parsed = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    if not isinstance(parsed, dict):
        raise ValueError("Parameters must be a JSON object")
    return parsed


def validate_parameters(parameters: dict[str, Any]) -> str | None:
    if (
        parameters.get("execute") is not True
        or parameters.get("executionFlag") is not True
    ):
        return "execute and executionFlag must both be true"

    sender_bic = str(parameters.get("senderBic", "")).upper()
    if not BIC_PATTERN.fullmatch(sender_bic):
        return "senderBic must be an authorized 8- or 11-character BIC"

    ack_format = parameters.get("ackMessageFormat")
    if ack_format not in {"mt199", "pacs028", "auto"}:
        return "ackMessageFormat must be mt199, pacs028, or auto"
    if ack_format == "auto" and not str(parameters.get("mxReceiverBics", "")).strip():
        return "mxReceiverBics is required when ackMessageFormat is auto"

    expected_images = {
        "koreSwiftNetImage": "koreswiftnet",
        "swiftGatewayImage": "swift-gateway",
        "paymentConfirmationImage": "payment-confirmation-reconciler",
    }
    for key, repository in expected_images.items():
        image = str(parameters.get(key, ""))
        match = IMAGE_PATTERN.fullmatch(image)
        if not match or match.group("repository") != repository:
            return (
                f"{key} must be an immutable {repository}@sha256 image from korenetsacr"
            )

    secret_name = str(parameters.get("swiftEndpointSecretName", ""))
    secret_key = str(parameters.get("swiftEndpointSecretKey", ""))
    if not K8S_NAME_PATTERN.fullmatch(secret_name):
        return "swiftEndpointSecretName must be a valid Kubernetes Secret name"
    if not K8S_KEY_PATTERN.fullmatch(secret_key):
        return "swiftEndpointSecretKey must be a valid Kubernetes Secret key"

    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        return "executionIntentObject is required"
    if intent.get("runbookId") != RUNBOOK_ID:
        return "executionIntentObject.runbookId mismatch"
    if intent.get("requestedAction") != "ENABLE_NON_VALUE_SWIFT_CONFIRMATIONS":
        return "executionIntentObject.requestedAction mismatch"
    if intent.get("valueBearingOutbound") is not False:
        return "executionIntentObject.valueBearingOutbound must be false"
    return None


def run(command: list[str], *, timeout: int = 300) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def checked(command: list[str], description: str, *, timeout: int = 300) -> str:
    result = run(command, timeout=timeout)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout)[-2000:]
        raise RuntimeError(f"{description} failed: {detail}")
    return result.stdout


def rollout(deployment: str) -> None:
    checked(
        [
            "kubectl",
            "rollout",
            "status",
            f"deployment/{deployment}",
            "-n",
            NAMESPACE,
            "--timeout=300s",
        ],
        f"rollout health check for {deployment}",
        timeout=330,
    )


def rollback(deployments: list[str], configmap_backup: str) -> list[str]:
    failures: list[str] = []
    try:
        data = json.loads(configmap_backup).get("data", {})
        checked(
            [
                "kubectl",
                "patch",
                "configmap",
                PCR_CONFIGMAP,
                "-n",
                NAMESPACE,
                "--type=merge",
                "-p",
                json.dumps({"data": data}),
            ],
            "ConfigMap rollback",
        )
    except Exception as exc:  # pragma: no cover - operational failure path
        failures.append(str(exc))
    for deployment in reversed(deployments):
        result = run(
            ["kubectl", "rollout", "undo", f"deployment/{deployment}", "-n", NAMESPACE],
            timeout=60,
        )
        if result.returncode != 0:
            failures.append(f"{deployment}: {(result.stderr or result.stdout)[-1000:]}")
    return failures


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        return fail(correlation_id, "Runbook ID mismatch", 2)
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        return fail(correlation_id, "Confirmation phrase mismatch", 3)

    try:
        parameters = parse_parameters()
    except (json.JSONDecodeError, ValueError) as exc:
        return fail(correlation_id, f"Invalid parameters: {exc}", 4)
    parameter_error = validate_parameters(parameters)
    if parameter_error:
        return fail(correlation_id, parameter_error, 5)

    sender_bic = str(parameters["senderBic"]).upper()
    ack_format = str(parameters["ackMessageFormat"])
    mx_bics = str(parameters.get("mxReceiverBics", ""))
    endpoint_secret_name = str(parameters["swiftEndpointSecretName"])
    endpoint_secret_key = str(parameters["swiftEndpointSecretKey"])
    touched: list[str] = []

    try:
        for resource in (*SWIFT_DEPLOYMENTS, PCR_DEPLOYMENT):
            checked(
                [
                    "kubectl",
                    "get",
                    "deployment",
                    resource,
                    "-n",
                    NAMESPACE,
                    "-o",
                    "name",
                ],
                f"deployment preflight for {resource}",
            )
        checked(
            [
                "kubectl",
                "get",
                "secret",
                "korenet-secrets",
                "-n",
                NAMESPACE,
                "-o",
                "name",
            ],
            "Key Vault-backed secret preflight",
        )
        endpoint_secret_presence = checked(
            [
                "kubectl",
                "get",
                "secret",
                endpoint_secret_name,
                "-n",
                NAMESPACE,
                "-o",
                f"go-template={{{{if index .data {json.dumps(endpoint_secret_key)}}}}}present{{{{end}}}}",
            ],
            "SWIFT endpoint secret-key preflight",
        )
        if endpoint_secret_presence != "present":
            raise RuntimeError(
                "SWIFT endpoint secret-key preflight failed: key is missing"
            )
        configmap_backup = checked(
            [
                "kubectl",
                "get",
                "configmap",
                PCR_CONFIGMAP,
                "-n",
                NAMESPACE,
                "-o",
                "json",
            ],
            "ConfigMap backup",
        )

        endpoint_value_from = {
            "secretKeyRef": {
                "name": endpoint_secret_name,
                "key": endpoint_secret_key,
            }
        }
        swift_images = {
            "koreswiftnet": str(parameters["koreSwiftNetImage"]),
            "swift-gateway": str(parameters["swiftGatewayImage"]),
        }
        for deployment, image in swift_images.items():
            checked(
                [
                    "kubectl",
                    "patch",
                    "deployment",
                    deployment,
                    "-n",
                    NAMESPACE,
                    "--type=strategic",
                    "-p",
                    json.dumps(
                        {
                            "spec": {
                                "template": {
                                    "spec": {
                                        "containers": [
                                            {
                                                "name": deployment,
                                                "image": image,
                                                "env": [
                                                    {
                                                        "name": "SWIFT_STATUS_REQUEST_OUTBOUND",
                                                        "value": "true",
                                                    },
                                                    {
                                                        "name": "SWIFT_LIVE_OUTBOUND",
                                                        "value": "false",
                                                    },
                                                    {
                                                        "name": "SWIFT_STATUS_REQUEST_ENDPOINT",
                                                        "valueFrom": endpoint_value_from,
                                                    },
                                                ],
                                            }
                                        ]
                                    }
                                }
                            }
                        }
                    ),
                ],
                f"non-value outbound activation for {deployment}",
            )
            touched.append(deployment)

        checked(
            [
                "kubectl",
                "patch",
                "deployment",
                PCR_DEPLOYMENT,
                "-n",
                NAMESPACE,
                "--type=strategic",
                "-p",
                json.dumps(
                    {
                        "spec": {
                            "template": {
                                "spec": {
                                    "containers": [
                                        {
                                            "name": "pcr",
                                            "image": parameters[
                                                "paymentConfirmationImage"
                                            ],
                                            "env": [
                                                {
                                                    "name": "SWIFT_GATEWAY_URL",
                                                    "value": SWIFT_GATEWAY_URL,
                                                },
                                                {
                                                    "name": "KORE_SENDER_BIC",
                                                    "value": sender_bic,
                                                },
                                                {
                                                    "name": "PCR_LICK_KEY",
                                                    "valueFrom": {
                                                        "secretKeyRef": {
                                                            "name": "korenet-secrets",
                                                            "key": "UNIVERSAL_LICK_HMAC_KEY",
                                                        }
                                                    },
                                                },
                                            ],
                                        }
                                    ]
                                }
                            }
                        }
                    }
                ),
            ],
            "payment-confirmation activation",
        )
        touched.append(PCR_DEPLOYMENT)
        checked(
            [
                "kubectl",
                "patch",
                "configmap",
                PCR_CONFIGMAP,
                "-n",
                NAMESPACE,
                "--type=merge",
                "-p",
                json.dumps(
                    {
                        "data": {
                            "PCR_ACK_MESSAGE_FORMAT": ack_format,
                            "PCR_MX_RECEIVER_BICS": mx_bics,
                        }
                    }
                ),
            ],
            "payment-confirmation message format",
        )

        for deployment in touched:
            rollout(deployment)
    except Exception as exc:
        rollback_failures = rollback(touched, locals().get("configmap_backup", "{}"))
        emit(
            "FAILED",
            correlation_id,
            str(exc),
            rollbackAttempted=True,
            rollbackFailures=rollback_failures,
        )
        return 10

    emit(
        "COMPLETED",
        correlation_id,
        "Non-value SWIFT confirmation/status-request path enabled",
        senderBic=sender_bic,
        ackMessageFormat=ack_format,
        mxReceiverBics=mx_bics,
        swiftGatewayUrl=SWIFT_GATEWAY_URL,
        swiftEndpointSecretName=endpoint_secret_name,
        swiftEndpointSecretKey=endpoint_secret_key,
        deployments=touched,
        images={
            "koreswiftnet": parameters["koreSwiftNetImage"],
            "swift-gateway": parameters["swiftGatewayImage"],
            PCR_DEPLOYMENT: parameters["paymentConfirmationImage"],
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
