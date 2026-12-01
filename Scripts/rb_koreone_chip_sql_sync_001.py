"""Executor-only SQL migration, chip/KoreNow rollout and application verification."""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import os
import re
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

import chip_sql_migration as migration

RUNBOOK_ID = "RB-KOREONE-CHIP-SQL-SYNC-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
BUS_FQDN = "korenet-servicebus.servicebus.windows.net"
REQUIRED = {"sqlServer", "database", "migrationSha256", "executionIntentObject"}
DEPLOYMENT_PARAMETERS = {
    "chipImage",
    "chipRollbackImage",
    "koreNowImage",
    "koreNowRollbackImage",
    "koreNowNamespace",
    "evidenceUrl",
    "verificationChipId",
    "chipAuditUrl",
    "ledgerReceiptUrl",
    "meshReceiptUrl",
    "ledgerConsumerId",
    "meshConsumerId",
}
OPTIONAL = {
    "execute",
    "portPostgres",
    "sourceHost",
    "sourceDatabase",
    "sourceSnapshotSha256",
    "sourceFreezeEvidenceRef",
    "maxSourceEvents",
    "stage",
} | DEPLOYMENT_PARAMETERS
log = logging.getLogger("koreone-chip.sql-sync.runbook")


class RolloutError(RuntimeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RolloutError("Evidence redirects are not allowed")


def https_url(value: object) -> str:
    if not isinstance(value, str):
        raise RolloutError("An explicit HTTPS evidence URL is required")
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.fragment
        or not (
            parsed.hostname == "korenet.cloud"
            or parsed.hostname.endswith(".korenet.cloud")
        )
    ):
        raise RolloutError(
            "Evidence URLs must identify approved KoreNet HTTPS services without credentials"
        )
    return value


def validate(params: dict[str, Any], root: Path) -> dict[str, Any]:
    if (
        not isinstance(params, dict)
        or REQUIRED - params.keys()
        or params.keys() - REQUIRED - OPTIONAL
    ):
        raise RolloutError("Missing or unsupported chip SQL rollout parameters")
    if params["executionIntentObject"] != {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "MIGRATE_AND_ROLLOUT_CHIP_SQL_SYNC",
        "movesMoney": False,
        "setsCustomerVisible": False,
    }:
        raise RolloutError("Chip SQL rollout execution intent mismatch")
    for field in ("execute", "portPostgres"):
        if not isinstance(params.get(field, False), bool):
            raise RolloutError(f"{field} must be a boolean")
    stage = params.get("stage", "full")
    if stage not in ("migration", "full"):
        raise RolloutError("stage must be migration or full")
    if stage == "full" and DEPLOYMENT_PARAMETERS - params.keys():
        raise RolloutError(
            "Full rollout requires all exact deployment and verification parameters"
        )
    for field, repository in (
        ("chipImage", "koreone-chip"),
        ("chipRollbackImage", "koreone-chip"),
        ("koreNowImage", "korenow"),
        ("koreNowRollbackImage", "korenow"),
    ):
        if field in params and (
            not isinstance(params[field], str)
            or not re.fullmatch(
                rf"korenetsacr\.azurecr\.io/{repository}(?::[A-Za-z0-9_.-]+)?@sha256:[0-9a-f]{{64}}",
                params[field],
            )
        ):
            raise RolloutError(
                f"{field} must be an immutable image in its exact approved repository"
            )
    if "koreNowNamespace" in params and params["koreNowNamespace"] not in (
        "default",
        "korenow",
    ):
        raise RolloutError("KoreNow namespace must be explicitly selected")
    for field in (
        "sqlServer",
        "database",
        "verificationChipId",
        "ledgerConsumerId",
        "meshConsumerId",
    ):
        if field not in params:
            continue
        if not isinstance(params[field], str) or not params[field]:
            raise RolloutError(f"{field} is required")
    if not re.fullmatch(r"[a-z0-9-]+\.database\.windows\.net", params["sqlServer"]):
        raise RolloutError("Explicit Azure SQL target required")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", params["database"]):
        raise RolloutError("Invalid SQL database identity")
    scripts = migration.validate_artifacts(root, params["migrationSha256"])
    for field in ("evidenceUrl", "chipAuditUrl", "ledgerReceiptUrl", "meshReceiptUrl"):
        if field in params:
            https_url(params[field])
    if "evidenceUrl" in params and urlsplit(params["evidenceUrl"]).query:
        raise RolloutError("The evidence base URL must not contain a query")
    limit = params.get("maxSourceEvents", 10000)
    if type(limit) is not int or not 1 <= limit <= 100000:
        raise RolloutError("maxSourceEvents must be an integer between 1 and 100000")
    source_fields = {
        "sourceHost",
        "sourceDatabase",
        "sourceSnapshotSha256",
        "sourceFreezeEvidenceRef",
    }
    if params.get("portPostgres", False):
        if any(
            not isinstance(params.get(field), str) or not params[field]
            for field in source_fields
        ):
            raise RolloutError(
                "PostgreSQL port requires explicit source identity, snapshot hash and freeze evidence"
            )
        if not re.fullmatch(r"[0-9a-f]{64}", params["sourceSnapshotSha256"]):
            raise RolloutError("Invalid approved source snapshot hash")
    elif source_fields & params.keys():
        raise RolloutError("Source port parameters require portPostgres=true")
    return {**params, "scripts": scripts, "maxSourceEvents": limit, "stage": stage}


def command(args: list[str], *, body: object | None = None) -> str:
    completed = subprocess.run(
        args,
        input=None if body is None else json.dumps(body),
        capture_output=True,
        text=True,
        timeout=330,
        check=False,
    )
    if completed.returncode:
        raise RolloutError(
            f"Governed Kubernetes operation failed with exit code {completed.returncode}"
        )
    return completed.stdout


def get_resource(
    kind: str, name: str, namespace: str, *, optional: bool = False
) -> dict | None:
    args = ["kubectl", "-n", namespace, "get", kind, name, "-o", "json"]
    if optional:
        args.append("--ignore-not-found")
    raw = command(args)
    if not raw.strip() and optional:
        return None
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise RolloutError("Kubernetes returned an invalid resource")
    return result


def fetch(url: str) -> dict:
    https_url(url)
    headers = {"Accept": "application/json"}
    token = os.getenv("KORECHIP_EVIDENCE_READ_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.build_opener(NoRedirect()).open(
        urllib.request.Request(url, headers=headers, method="GET"),
        timeout=15,
    ) as response:
        document = json.loads(response.read(8 * 1024 * 1024).decode("utf-8"))
    if not isinstance(document, dict):
        raise RolloutError("Evidence service returned a non-object response")
    return document


def verify_application(
    chip_id: str, audit: dict, receipt: dict, target: str, consumer_id: str
) -> dict:
    if audit.get("chipId") != chip_id or receipt.get("chipId") != chip_id:
        raise RolloutError(
            "Downstream application evidence belongs to a different chip"
        )
    events, applied = audit.get("events"), receipt.get("events")
    if not isinstance(events, list) or not events or not isinstance(applied, list):
        raise RolloutError("Source or downstream event application evidence is missing")
    if receipt.get("target") != target or receipt.get("status") != "APPLIED":
        raise RolloutError(
            "Downstream consumer has not attested application to the required target"
        )
    if (
        receipt.get("consumerId") != consumer_id
        or not isinstance(receipt.get("receiptId"), str)
        or not receipt["receiptId"].strip()
    ):
        raise RolloutError(
            "Downstream application receipt has no approved consumer identity or receipt ID"
        )
    indexed = {}
    for item in applied:
        if not isinstance(item, dict) or not isinstance(item.get("eventId"), str):
            raise RolloutError("Malformed downstream application receipt")
        if item["eventId"] in indexed:
            raise RolloutError("Duplicate downstream application receipts")
        indexed[item["eventId"]] = item
    seen = set()
    for event in events:
        if not isinstance(event, dict) or event.get("aggregateId") != chip_id:
            raise RolloutError(
                "Source audit contains a malformed or unrelated chip event"
            )
        event_id = event.get("eventId")
        if not isinstance(event_id, str) or event_id in seen:
            raise RolloutError(
                "Source audit contains missing or duplicate event identities"
            )
        seen.add(event_id)
        expected = hashlib.sha256(
            json.dumps(
                event, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode()
        ).hexdigest()
        evidence = indexed.get(event_id)
        if evidence is None or evidence.get("eventSha256") != expected:
            raise RolloutError(
                "Downstream receipt is missing or differs from the source event"
            )
        if evidence.get("correlationId") != event.get("correlationId"):
            raise RolloutError("Downstream application correlation lineage differs")
        if (
            not isinstance(evidence.get("projectionRef"), str)
            or not evidence["projectionRef"].strip()
        ):
            raise RolloutError(
                "Downstream application has no committed projection reference"
            )
        try:
            applied_at = datetime.fromisoformat(evidence["appliedAtUtc"])
            occurred_at = datetime.fromisoformat(event["occurredAt"])
        except (ValueError, KeyError, TypeError) as error:
            raise RolloutError("Downstream application timestamp is invalid") from error
        if (
            applied_at.utcoffset() is None
            or occurred_at.utcoffset() is None
            or applied_at < occurred_at
            or applied_at > datetime.now(timezone.utc)
        ):
            raise RolloutError(
                "Downstream application timestamp is not valid source-linked evidence"
            )
    if set(indexed) != seen:
        raise RolloutError("Downstream receipt includes unrelated event identities")
    return {
        "status": "PASS",
        "target": target,
        "consumerId": receipt["consumerId"],
        "receiptId": receipt["receiptId"],
        "verifiedEvents": len(seen),
        "chipId": chip_id,
    }


def template_for(
    resource: dict, container_name: str, image: str, settings: dict[str, str]
) -> dict:
    template = copy.deepcopy(resource["spec"]["template"])
    containers = [
        item
        for item in template["spec"]["containers"]
        if item["name"] == container_name
    ]
    if len(containers) != 1:
        raise RolloutError("The approved deployment container is missing or ambiguous")
    container = containers[0]
    container["image"] = image
    env = {item["name"]: item for item in container.get("env", [])}
    env.update(
        {name: {"name": name, "value": value} for name, value in settings.items()}
    )
    container["env"] = list(env.values())
    return template


def replace_template(namespace: str, name: str, before: dict, after: dict) -> None:
    command(
        [
            "kubectl",
            "-n",
            namespace,
            "patch",
            "deployment",
            name,
            "--type=json",
            "--patch",
            json.dumps(
                [
                    {"op": "test", "path": "/spec/template", "value": before},
                    {"op": "replace", "path": "/spec/template", "value": after},
                ]
            ),
        ]
    )
    command(
        [
            "kubectl",
            "-n",
            namespace,
            "rollout",
            "status",
            f"deployment/{name}",
            "--timeout=300s",
        ]
    )


def restore_template(namespace: str, name: str, original: dict, desired: dict) -> None:
    current = get_resource("deployment", name, namespace)["spec"]["template"]
    if current == original:
        return
    if current != desired:
        raise RolloutError(
            "Deployment template changed independently; reconcile before rollback"
        )
    replace_template(namespace, name, desired, original)


def write_config(
    namespace: str,
    name: str,
    data: dict[str, str],
    old: dict | None,
    correlation_id: str,
) -> None:
    if old is None:
        command(
            ["kubectl", "-n", namespace, "create", "-f", "-"],
            body={
                "apiVersion": "v1",
                "kind": "ConfigMap",
                "metadata": {
                    "name": name,
                    "namespace": namespace,
                    "annotations": {
                        "korenet.io/sql-sync-correlation-id": correlation_id
                    },
                },
                "data": data,
            },
        )
    else:
        before = old.get("data", {})
        command(
            [
                "kubectl",
                "-n",
                namespace,
                "patch",
                "configmap",
                name,
                "--type=json",
                "--patch",
                json.dumps(
                    [
                        {
                            "op": "test",
                            "path": "/metadata/resourceVersion",
                            "value": old["metadata"]["resourceVersion"],
                        },
                        {"op": "add", "path": "/data", "value": {**before, **data}},
                    ]
                ),
            ]
        )


def restore_config(
    namespace: str, name: str, original: dict | None, applied: dict
) -> None:
    current = get_resource("configmap", name, namespace, optional=True)
    if current is None and original is None:
        return
    if current is None:
        raise RolloutError("Original ConfigMap disappeared independently")
    if original is not None and (
        current["metadata"]["uid"] == original["metadata"]["uid"]
        and current.get("data", {}) == original.get("data", {})
    ):
        return
    expected_uid = applied["metadata"].get("uid")
    if (
        (expected_uid is not None and current["metadata"]["uid"] != expected_uid)
        or current.get("data", {}) != applied.get("data", {})
        or (
            original is None
            and current["metadata"]
            .get("annotations", {})
            .get("korenet.io/sql-sync-correlation-id")
            != applied["ownerCorrelationId"]
        )
    ):
        raise RolloutError(
            "ConfigMap changed independently; automatic rollback refused"
        )
    if original is None:
        command(
            [
                "kubectl",
                "delete",
                "--raw",
                f"/api/v1/namespaces/{namespace}/configmaps/{name}",
                "-f",
                "-",
            ],
            body={
                "apiVersion": "v1",
                "kind": "DeleteOptions",
                "preconditions": {
                    "uid": current["metadata"]["uid"],
                    "resourceVersion": current["metadata"]["resourceVersion"],
                },
            },
        )
    else:
        command(
            [
                "kubectl",
                "-n",
                namespace,
                "patch",
                "configmap",
                name,
                "--type=json",
                "--patch",
                json.dumps(
                    [
                        {
                            "op": "test",
                            "path": "/metadata/resourceVersion",
                            "value": current["metadata"]["resourceVersion"],
                        },
                        {
                            "op": "add",
                            "path": "/data",
                            "value": original.get("data", {}),
                        },
                    ]
                ),
            ]
        )


def emit(status: str, correlation_id: str, **details: object) -> dict:
    event = {
        "eventType": "korenet.chip.sql-sync.rollout",
        "status": status,
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "source": RUNBOOK_ID,
        "severity": "HIGH" if status == "FAIL" else "LOW",
        "movesMoney": False,
        "setsCustomerVisible": False,
        **details,
    }
    print(json.dumps(event))
    return event


def run(
    params: dict,
    root: Path,
    correlation_id: str,
    *,
    sql_connect: Callable = migration.connect_sql,
    pg_read: Callable = migration.read_postgres,
) -> tuple[int, dict]:
    """Invoked only by the executor after its RS256, PNR and confirmation gates."""
    connection = credential = None
    rolled: list[tuple[str, str, dict, dict]] = []
    configs: list[tuple[str, str, dict | None, dict]] = []
    sql_attempted = False

    def migrate_target(config: dict, source_rows: list[tuple]) -> dict:
        nonlocal connection, credential, sql_attempted
        connection, credential = sql_connect(config["sqlServer"], config["database"])
        migration.assert_identity(connection, config["sqlServer"], config["database"])
        sql_attempted = True
        migration.apply_schema(connection, config["scripts"])
        migration.verify_schema(connection)
        if not config.get("portPostgres"):
            return {
                "sourceEvents": 0,
                "insertedEvents": 0,
                "sourcePortRequested": False,
            }
        result = migration.import_rows(connection, source_rows)
        final_source = pg_read(
            config["sourceHost"], config["sourceDatabase"], config["maxSourceEvents"]
        )
        if migration.snapshot_hash(final_source) != config["sourceSnapshotSha256"]:
            raise RolloutError(
                "PostgreSQL source changed during its scoped port; reconcile before rollout"
            )
        return result

    try:
        config = validate(params, root)
        source_rows = []
        if config.get("portPostgres"):
            source_rows = pg_read(
                config["sourceHost"],
                config["sourceDatabase"],
                config["maxSourceEvents"],
            )
            if migration.snapshot_hash(source_rows) != config["sourceSnapshotSha256"]:
                raise RolloutError(
                    "PostgreSQL source snapshot differs from the signed migration scope"
                )
        if config.get("execute", False) is not True:
            return 0, emit(
                "PASS",
                correlation_id,
                mode="PLAN_ONLY",
                applied=False,
                liveReadiness="NOT_EVALUATED",
                sourceEvents=len(source_rows),
                migrationSha256=config["migrationSha256"],
            )
        if config["stage"] == "migration":
            imported = migrate_target(config, source_rows)
            return 0, emit(
                "PASS",
                correlation_id,
                mode="MIGRATION_ONLY",
                applied=True,
                database=config["database"],
                sqlServer=config["sqlServer"],
                sourceImport=imported,
                downstreamApplication="NOT_EVALUATED",
                deploymentApplied=False,
            )
        ingresses = json.loads(
            command(["kubectl", "get", "ingress", "-A", "-o", "json"])
        )
        owners = [
            item
            for item in ingresses["items"]
            if any(
                rule.get("host") == "korenow.korenet.cloud"
                for rule in item.get("spec", {}).get("rules", [])
            )
        ]
        if (
            len(owners) != 1
            or owners[0]["metadata"]["namespace"] != config["koreNowNamespace"]
        ):
            raise RolloutError(
                "KoreNow public ingress ownership is missing, duplicated or differs from approval"
            )
        if (
            fetch(config["evidenceUrl"].rstrip("/") + "/readyz").get("status")
            != "ready"
        ):
            raise RolloutError("Canonical confirmation fabric is not ready")
        targets = [
            (
                "default",
                "koreone-chip",
                config["chipImage"],
                config["chipRollbackImage"],
                {
                    "SERVICE_BUS_NAMESPACE_FQDN": BUS_FQDN,
                    "KORECHIP_EVENT_TOPIC": "korenet-card-events",
                    "KORECHIP_LEDGER_TOPIC": "ledger-events",
                    "KORECHIP_MESH_TOPIC": "agent-sync",
                    "KORECHIP_REQUIRE_SYNC": "true",
                },
            ),
            (
                config["koreNowNamespace"],
                "korenow",
                config["koreNowImage"],
                config["koreNowRollbackImage"],
                {
                    "KORENOW_EVIDENCE_URL": config["evidenceUrl"],
                    "SERVICE_BUS_NAMESPACE_FQDN": BUS_FQDN,
                },
            ),
        ]
        snapshots = []
        for namespace, name, image, rollback_image, settings in targets:
            resource = get_resource("deployment", name, namespace)
            selected = [
                item
                for item in resource["spec"]["template"]["spec"]["containers"]
                if item["name"] == name
            ]
            if len(selected) != 1 or selected[0]["image"] != rollback_image:
                raise RolloutError(
                    "Current deployment image differs from the approved rollback baseline"
                )
            snapshots.append(
                (
                    namespace,
                    name,
                    resource["spec"]["template"],
                    template_for(resource, name, image, settings),
                )
            )
        imported = migrate_target(config, source_rows)
        for namespace, name, data in (
            ("default", "korenet-eventbus", {"namespaceFqdn": BUS_FQDN}),
            (
                config["koreNowNamespace"],
                "korenet-evidence",
                {"confirmationFabricUrl": config["evidenceUrl"]},
            ),
        ):
            original = get_resource("configmap", name, namespace, optional=True)
            applied = {
                "metadata": {"uid": original["metadata"]["uid"] if original else None},
                "data": {**(original.get("data", {}) if original else {}), **data},
                "ownerCorrelationId": correlation_id,
            }
            configs.append((namespace, name, original, applied))
            write_config(namespace, name, data, original, correlation_id)
            observed = get_resource("configmap", name, namespace)
            applied["metadata"]["uid"] = observed["metadata"]["uid"]
        for namespace, name, original, desired in snapshots:
            rolled.append((namespace, name, original, desired))
            replace_template(namespace, name, original, desired)
        audit = fetch(config["chipAuditUrl"])
        evidence = [
            verify_application(
                config["verificationChipId"],
                audit,
                fetch(config["ledgerReceiptUrl"]),
                "ledger",
                config["ledgerConsumerId"],
            ),
            verify_application(
                config["verificationChipId"],
                audit,
                fetch(config["meshReceiptUrl"]),
                "mesh",
                config["meshConsumerId"],
            ),
        ]
        return 0, emit(
            "PASS",
            correlation_id,
            mode="APPLIED",
            applied=True,
            database=config["database"],
            sqlServer=config["sqlServer"],
            sourceImport=imported,
            downstreamApplication=evidence,
            verificationScope={"chipId": config["verificationChipId"]},
        )
    except Exception as error:
        rollback_errors = []
        for namespace, name, original, desired in reversed(rolled):
            try:
                restore_template(namespace, name, original, desired)
            except Exception as rollback_error:
                rollback_errors.append(
                    {
                        "target": f"{namespace}/{name}",
                        "errorType": type(rollback_error).__name__,
                    }
                )
        for namespace, name, original, applied in reversed(configs):
            try:
                restore_config(namespace, name, original, applied)
            except Exception as rollback_error:
                rollback_errors.append(
                    {
                        "target": f"{namespace}/{name}",
                        "errorType": type(rollback_error).__name__,
                    }
                )
        return 2, emit(
            "FAIL",
            correlation_id,
            errorType=type(error).__name__,
            reason=(
                str(error)
                if isinstance(error, (RolloutError, migration.MigrationError))
                else "Operation failed; consult correlated executor evidence"
            ),
            commitOutcomeUnknown=isinstance(error, migration.CommitOutcomeUnknown),
            rollbackErrors=rollback_errors,
            sqlMutationAttempted=sql_attempted,
            sqlRollbackPolicy="RETAIN_ADDITIVE_OBJECTS_AND_ORIGINAL_EVENTS",
            recommendedAction="Review exact target, source snapshot, TLS routing and downstream receipts before retry",
        )
    finally:
        try:
            if connection is not None:
                connection.close()
        finally:
            if credential is not None:
                credential.close()


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "missing")
    if (
        os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID
        or os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION
    ):
        emit("FAIL", correlation_id, errorCode="EXECUTOR_HANDOFF_REJECTED")
        return 2
    try:
        params = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError:
        emit("FAIL", correlation_id, errorCode="INVALID_PARAMETERS_JSON")
        return 2
    return run(
        params,
        Path(os.getenv("REPO_ROOT", Path(__file__).resolve().parents[1])),
        correlation_id,
    )[0]


if __name__ == "__main__":
    raise SystemExit(main())
