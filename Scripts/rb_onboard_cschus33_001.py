#!/usr/bin/env python3
"""Onboard Charles Schwab & Co., Inc. (CSCHUS6S) bank-rail substrate - shadow mode.

ENTITY NOTE: this runbook (RB-ONBOARD-CSCHUS33-001) onboards Charles Schwab &
Co., Inc., whose BIC is CSCHUS6S. CSCHUS33 is Charles Schwab Bank, a distinct
legal entity not covered here. Live payment instructions arrive with
bankId=SCHWAB_NY / BIC CSCHUS6S on Service Bus subscription
charles-schwab-ny-ledger-sync.

KoreNet-side steps are verify/create-only and idempotent: namespace, Service
Bus subscription, agent deployment, edge-gateway-secrets presence. Re-running
against the already-deployed substrate (deployed 2026-11-10 to drain
charles-schwab-ny-ledger-sync dead letters) is a verify-only no-op.

Bank-side-gated prerequisites (Workload Identity, Entra SQL principals, TLS
material, edge mTLS gateway, DNS publication, rails-provisioning registry
rows) are reported PENDING and never invented - production_enabled stays
false and no money movement, bank instructions or credential values are
created. Dry-run unless parameters.execute is true.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

RUNBOOK_ID = "RB-ONBOARD-CSCHUS33-001"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

CLUSTER = "aks-korenet-banks-southafricanorth"
RESOURCE_GROUP = "rg-korenet-banks-southafricanorth"
NAMESPACE = "bank-cschus6s"
DEPLOYMENT = "charles-schwab-ny-agent-node"
IMAGE = "korenetsacr.azurecr.io/bank-agent-node:1.1.7"
BANK_SLUG = "cschus6s"
BANK_KEY = "SCHWAB_NY"
BANK_BIC = "CSCHUS6S"
SB_NAMESPACE = "korenet-servicebus-premium"
SB_RESOURCE_GROUP = "korenetprod"
SB_TOPIC = "rail-events"
SB_SUBSCRIPTION = "charles-schwab-ny-ledger-sync"
SECRETS_NAME = "edge-gateway-secrets"

BANK_SIDE_PENDING = [
    "CSCHUS6S-scoped Workload Identity (Entra app + federated credential)",
    "Entra SQL principal bank_cschus6s / r_bank_cschus6s (MSSQL bootstrap)",
    "TLS certificate + client-CA secrets for edge-cschus6s mTLS gateway",
    "edge-cschus6s gateway deployment + LoadBalancer publication",
    "korenet.cloud A record for cschus6s.edge.korenet.cloud",
    "railsync.bank_agent_node registry rows via rails-provisioning "
    "(directSqlForbidden; endpoint_host stays NULL until bank-issued)",
]


def emit(status: str, reason: str, correlation_id: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "cschus6s.shadow-onboarding",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                **extra,
            },
            indent=2,
        )
    )


def require_parameters(parameters: dict[str, object]) -> bool:
    expected = {
        "bankSlug": BANK_SLUG,
        "bankKey": BANK_KEY,
        "bankBic": BANK_BIC,
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "image": IMAGE,
        "subscription": SB_SUBSCRIPTION,
    }
    return all(parameters.get(key) == value for key, value in expected.items())


def run(cmd: list[str], check: bool = False) -> subprocess.CompletedProcess:
    # az is a batch shim on Windows (az.cmd); route it through cmd /c.
    if os.name == "nt" and cmd[0] == "az":
        cmd = ["cmd", "/c"] + cmd
    return subprocess.run(cmd, capture_output=True, text=True, check=check)


def kubectl(*args: str, ns: str | None = None) -> subprocess.CompletedProcess:
    cmd = ["kubectl", "--context", CLUSTER]
    if ns:
        cmd += ["-n", ns]
    return run(cmd + list(args))


def namespace_exists() -> bool:
    return kubectl("get", "ns", NAMESPACE).returncode == 0


def subscription_exists() -> bool:
    return (
        run(
            [
                "az",
                "servicebus",
                "topic",
                "subscription",
                "show",
                "--namespace-name",
                SB_NAMESPACE,
                "--resource-group",
                SB_RESOURCE_GROUP,
                "--topic-name",
                SB_TOPIC,
                "-n",
                SB_SUBSCRIPTION,
                "--query",
                "status",
                "-o",
                "tsv",
            ]
        ).stdout.strip()
        == "Active"
    )


def secrets_present() -> bool:
    proc = kubectl(
        "get",
        "secret",
        SECRETS_NAME,
        "-o",
        "jsonpath={.data}",
        ns=NAMESPACE,
    )
    return proc.returncode == 0 and bool(proc.stdout.strip())


def deployment_ready() -> tuple[bool, str]:
    proc = kubectl(
        "get",
        "deploy",
        DEPLOYMENT,
        "-o",
        "jsonpath={.status.readyReplicas}/{.spec.replicas} "
        "{.spec.template.spec.containers[0].image}",
        ns=NAMESPACE,
    )
    if proc.returncode != 0:
        return False, "deployment absent"
    ready, _, image = proc.stdout.partition(" ")
    ok = ready.split("/")[0] == ready.split("/")[-1] and image == IMAGE
    return ok, f"ready={ready} image={image}"


def deployment_env_ok() -> bool:
    proc = kubectl(
        "get",
        "deploy",
        DEPLOYMENT,
        "-o",
        "jsonpath={.spec.template.spec.containers[0].env}",
        ns=NAMESPACE,
    )
    if proc.returncode != 0:
        return False
    env = proc.stdout
    return all(
        token in env for token in (BANK_KEY, BANK_BIC, SB_SUBSCRIPTION, SB_TOPIC)
    )


def apply_agent_deployment() -> subprocess.CompletedProcess:
    manifest = {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": DEPLOYMENT, "namespace": NAMESPACE},
        "spec": {
            "replicas": 1,
            "selector": {"matchLabels": {"app": "bank-agent-node", "bank": BANK_SLUG}},
            "template": {
                "metadata": {"labels": {"app": "bank-agent-node", "bank": BANK_SLUG}},
                "spec": {
                    "containers": [
                        {
                            "name": "bank-agent-node",
                            "image": IMAGE,
                            "env": [
                                {"name": "KORENET_BANK_SLUG", "value": BANK_SLUG},
                                {"name": "KORENET_BANK_KEY", "value": BANK_KEY},
                                {"name": "KORENET_BANK_BIC", "value": BANK_BIC},
                                {
                                    "name": "KORENET_EDGE_REGION",
                                    "value": "southafricanorth",
                                },
                                {"name": "BANK_SERVICE_BUS_TOPIC", "value": SB_TOPIC},
                                {
                                    "name": "BANK_SERVICE_BUS_SUBSCRIPTION",
                                    "value": SB_SUBSCRIPTION,
                                },
                                {
                                    "name": "SERVICE_BUS_CONNECTION",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": SECRETS_NAME,
                                            "key": "serviceBusConnection",
                                        }
                                    },
                                },
                                {
                                    "name": "ICI_WEBHOOK_SECRET",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": SECRETS_NAME,
                                            "key": "iciWebhookSecret",
                                        }
                                    },
                                },
                            ],
                        }
                    ],
                },
            },
        },
    }
    proc = subprocess.Popen(
        ["kubectl", "--context", CLUSTER, "apply", "-f", "-"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    out, err = proc.communicate(json.dumps(manifest))
    return subprocess.CompletedProcess(proc.args, proc.returncode, out, err)


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", "Runbook ID mismatch", correlation_id)
        return 2
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != EXPECTED_CONFIRMATION:
        emit("REJECTED", "Confirmation phrase mismatch", correlation_id)
        return 3
    try:
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        emit("FAILED", f"Invalid parameters JSON: {exc}", correlation_id)
        return 4
    if not isinstance(parameters, dict) or not require_parameters(parameters):
        emit("REJECTED", "Onboarding parameters do not match", correlation_id)
        return 5

    execute = parameters.get("execute") is True
    mode = "EXECUTE" if execute else "DRY_RUN"

    steps = {}

    if not namespace_exists():
        if not execute:
            steps["namespace"] = "WOULD_CREATE"
        else:
            proc = kubectl("create", "ns", NAMESPACE)
            if proc.returncode != 0:
                emit(
                    "FAILED",
                    f"namespace create failed: {proc.stderr[:300]}",
                    correlation_id,
                    stage="namespace",
                )
                return 6
            steps["namespace"] = "CREATED"
    else:
        steps["namespace"] = "EXISTS"

    if not subscription_exists():
        if not execute:
            steps["subscription"] = "WOULD_CREATE"
        else:
            proc = run(
                [
                    "az",
                    "servicebus",
                    "topic",
                    "subscription",
                    "create",
                    "--namespace-name",
                    SB_NAMESPACE,
                    "--resource-group",
                    SB_RESOURCE_GROUP,
                    "--topic-name",
                    SB_TOPIC,
                    "-n",
                    SB_SUBSCRIPTION,
                ]
            )
            if proc.returncode != 0:
                emit(
                    "FAILED",
                    f"subscription create failed: {proc.stderr[:300]}",
                    correlation_id,
                    stage="subscription",
                )
                return 6
            steps["subscription"] = "CREATED"
    else:
        steps["subscription"] = "Active"

    if not secrets_present():
        # Never invent credential values: iciWebhookSecret must be issued
        # through the bank-side credential flow; serviceBusConnection comes
        # from the managed authorization rule. Report pending instead.
        steps["secrets"] = "PENDING_CREDENTIAL_ISSUANCE"
    else:
        steps["secrets"] = "PRESENT"

    ready, detail = deployment_ready()
    if not ready:
        if not execute:
            steps["agentDeployment"] = f"WOULD_CREATE ({detail})"
        elif steps.get("secrets") == "PENDING_CREDENTIAL_ISSUANCE":
            emit(
                "FAILED",
                "cannot deploy agent without edge-gateway-secrets",
                correlation_id,
                stage="agentDeployment",
            )
            return 6
        else:
            proc = apply_agent_deployment()
            if proc.returncode != 0:
                emit(
                    "FAILED",
                    f"deployment apply failed: {proc.stderr[:300]}",
                    correlation_id,
                    stage="agentDeployment",
                )
                return 6
            kubectl(
                "rollout",
                "status",
                f"deploy/{DEPLOYMENT}",
                "--timeout=180s",
                ns=NAMESPACE,
            )
            ready, detail = deployment_ready()
            steps["agentDeployment"] = "APPLIED" if ready else f"FAILED ({detail})"
            if not ready:
                emit(
                    "FAILED",
                    f"deployment not ready: {detail}",
                    correlation_id,
                    stage="agentDeployment",
                )
                return 6
    else:
        steps["agentDeployment"] = f"READY ({detail})"

    if ready:
        steps["envIdentity"] = (
            "VERIFIED" if deployment_env_ok() else "ENV_DRIFT_DETECTED"
        )

    emit(
        "COMPLETED" if execute else "COMPLETED",
        (
            "CSCHUS6S shadow substrate verified/provisioned; "
            "bank-side prerequisites remain pending"
        ),
        correlation_id,
        mode=mode,
        steps=steps,
        bankSidePending=BANK_SIDE_PENDING,
        productionEnabled=False,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
