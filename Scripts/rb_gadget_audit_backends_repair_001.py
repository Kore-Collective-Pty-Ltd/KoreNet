# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Fixed-target, non-financial audit backend repair; approved executor only."""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml
from rb_gadget_portal_rollout_001 import fingerprint, ready, unmanaged

RUNBOOK_ID = "RB-GADGET-AUDIT-BACKENDS-REPAIR-001"
ACTION = "REPAIR_GADGET_AUDIT_BACKENDS"
NAMESPACE = "default"
SUBSCRIPTION = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
TOPIC_SCOPE = (
    f"/subscriptions/{SUBSCRIPTION}/resourceGroups/korenetprod/providers/"
    "Microsoft.ServiceBus/namespaces/korenet-servicebus-premium/topics/"
)
SENDER_ROLE = f"/subscriptions/{SUBSCRIPTION}/providers/Microsoft.Authorization/roleDefinitions/69a216fc-b8fb-44d8-bc22-1f3c2cd27a39"
OMEGA_PRINCIPAL = "b884de8d-38bf-4beb-b2dd-a5b630fabbac"
OMEGA_CLIENT = "2fd1eb8d-d4a4-4689-984e-e4e296c823bc"
PLATFORM_CLIENT = "f0970959-e173-4e07-b8df-b48e2bf21460"
AUDIT_TOPICS = ("korenet-audit-events", "korenet-infrastructure-errors")
ARTIFACTS = (
    "services/korenet-prime/production-config.proposal.yaml",
    "services/korenet-prime/keyvault.proposal.yaml",
    "services/omegaprime/eventbus.proposal.yaml",
)
_credential = None
_retained_resources = []


class BackendRepairError(RuntimeError):
    pass


def kube(*arguments, document=None):
    context = os.environ.get("KORENET_KUBE_CONTEXT", "")
    if context not in ("", "akskoreneet", "akskoreneet-admin"):
        raise BackendRepairError("Production cluster context mismatch")
    prefix = ["kubectl", "--context", context] if context else ["kubectl"]
    result = subprocess.run(
        [*prefix, *arguments],
        input=json.dumps(document) if document is not None else None,
        capture_output=True,
        text=True,
        timeout=660,
        check=False,
    )
    if result.returncode:
        code = next(
            (
                candidate
                for candidate in ("Forbidden", "Unauthorized", "NotFound")
                if f"({candidate})" in (result.stderr or "")
            ),
            "COMMAND_FAILED",
        )
        operation = " ".join(arguments[:2])
        raise BackendRepairError(
            f"Kubernetes {operation} failed ({code}); sensitive output withheld"
        )
    return result.stdout


def resource(kind, name, optional=False):
    args = ["get", kind, name, "-n", NAMESPACE, "-o", "json", "--request-timeout=20s"]
    if optional:
        args.append("--ignore-not-found")
    raw = kube(*args)
    if not raw.strip() and optional:
        return None
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise BackendRepairError("Malformed Kubernetes resource")
    return value


def commit_allowed():
    from pnr_preflight_check import check_pnr_preflight

    expires = os.environ.get("KORENET_APPROVAL_EXPIRES_AT", "")
    try:
        if datetime.fromisoformat(expires.replace("Z", "+00:00")) <= datetime.now(
            timezone.utc
        ):
            raise BackendRepairError(
                "Approval expired before mutation; fresh authorization required"
            )
    except (ValueError, TypeError):
        raise BackendRepairError(
            "Trusted parent approval expiry is missing or invalid"
        ) from None
    encoded = kube(
        "get",
        "secret",
        "korenet-trusted-authorities",
        "-n",
        "korenet-copilot",
        "-o",
        "jsonpath={.data.registry-json}",
        "--request-timeout=20s",
    )
    authorities = json.loads(base64.b64decode(encoded))
    matches = [
        a
        for a in authorities
        if a.get("authorityId") == os.environ.get("KORENET_APPROVED_AUTHORITY_ID")
    ]
    if len(matches) != 1:
        raise BackendRepairError("Current approval authority is missing or ambiguous")
    authority = matches[0]
    if (
        authority.get("enabled") is not True
        or os.environ.get("KORENET_APPROVED_AUTHORITY_ROLE")
        not in authority.get("roles", [])
        or os.environ.get("KORENET_APPROVED_SOURCE_CHANNEL")
        not in authority.get("sourceChannels", [])
        or "RS256" not in authority.get("algorithms", [])
        or hashlib.sha256(authority.get("publicKeyPem", "").encode()).hexdigest()
        != os.environ.get("KORENET_APPROVED_PUBLIC_KEY_SHA256")
    ):
        raise BackendRepairError(
            "Approval authority was revoked or changed before mutation"
        )
    if (
        os.environ.get("PNR_PREFLIGHT_DISABLED") == "true"
        or check_pnr_preflight().get("allowed") is not True
    ):
        raise BackendRepairError("PNR preflight refused this mutation")


def arm(method, path, body=None):
    global _credential
    from azure.identity import DefaultAzureCredential

    _credential = _credential or DefaultAzureCredential()
    token = _credential.get_token("https://management.azure.com/.default").token
    request = urllib.request.Request(
        "https://management.azure.com" + path,
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise BackendRepairError(
            f"ARM authorization/resource request failed (HTTP {error.code})"
        ) from None
    except urllib.error.URLError:
        raise BackendRepairError(
            "ARM transport failed; reconcile deterministic role-assignment state"
        ) from None


def sender_grants(allow_create, execute, correlation_id):
    results = []
    for topic in AUDIT_TOPICS:
        scope = TOPIC_SCOPE + topic
        path = scope + "/providers/Microsoft.Authorization/roleAssignments"
        rows = arm("GET", path + "?api-version=2022-04-01&$filter=atScope()")
        if not isinstance(rows, dict) or not isinstance(rows.get("value"), list):
            raise BackendRepairError(
                "Permission response is malformed; no mutation from missing evidence"
            )
        if rows.get("nextLink"):
            raise BackendRepairError(
                "Permission response is paginated; no mutation authorized from incomplete evidence"
            )
        matches = [
            row.get("properties", {})
            for row in rows["value"]
            if row.get("properties", {}).get("principalId", "").lower()
            == OMEGA_PRINCIPAL
            and row.get("properties", {}).get("roleDefinitionId", "").lower()
            == SENDER_ROLE.lower()
        ]
        if any(row.get("condition") for row in matches):
            raise BackendRepairError(
                "Existing conditional grant requires review; no widening is permitted"
            )
        found = any(
            row.get("scope")
            and (
                scope.lower() == row["scope"].lower()
                or scope.lower().startswith(row["scope"].lower().rstrip("/") + "/")
            )
            for row in matches
        )
        if found:
            results.append({"topic": topic, "existing": True})
            continue
        if not allow_create:
            raise BackendRepairError(
                "Missing scoped audit sender grant requires explicit signed permission"
            )
        assignment_id = str(
            uuid.uuid5(
                uuid.NAMESPACE_URL,
                scope.lower() + "|" + OMEGA_PRINCIPAL + "|" + SENDER_ROLE.lower(),
            )
        )
        if execute:
            commit_allowed()
            record = {
                "kind": "audit-sender-assignment",
                "assignmentId": assignment_id,
                "scope": scope,
                "verified": False,
            }
            _retained_resources.append(record)
            value = arm(
                "PUT",
                path + "/" + assignment_id + "?api-version=2022-04-01",
                {
                    "properties": {
                        "principalId": OMEGA_PRINCIPAL,
                        "principalType": "ServicePrincipal",
                        "roleDefinitionId": SENDER_ROLE,
                        "description": f"KoreNet audit backend repair {correlation_id}",
                    }
                },
            )
            props = value.get("properties", {})
            if (
                props.get("principalId", "").lower() != OMEGA_PRINCIPAL
                or props.get("roleDefinitionId", "").lower() != SENDER_ROLE.lower()
            ):
                raise BackendRepairError(
                    "Scoped audit role assignment was not verified"
                )
            record["verified"] = True
        results.append(
            {
                "topic": topic,
                "existing": False,
                "assignmentId": assignment_id,
                "applied": execute,
            }
        )
    return results


def merge(base, update):
    if isinstance(update, dict):
        result = copy.deepcopy(base) if isinstance(base, dict) else {}
        for key, value in update.items():
            if key == "$patch":
                continue
            if value is None:
                result.pop(key, None)
            else:
                result[key] = merge(result.get(key), value)
        return result
    if (
        isinstance(update, list)
        and update
        and all(isinstance(row, dict) and "name" in row for row in update)
    ):
        existing = copy.deepcopy(base) if isinstance(base, list) else []
        if len({row["name"] for row in existing}) != len(existing):
            raise BackendRepairError(
                "Duplicate named configuration; no silent normalization"
            )
        for row in update:
            index = next(
                (i for i, old in enumerate(existing) if old["name"] == row["name"]),
                None,
            )
            if row.get("$patch") == "delete":
                if index is not None:
                    existing.pop(index)
                continue
            value = merge(existing[index] if index is not None else {}, row)
            if index is None:
                existing.append(value)
            else:
                existing[index] = value
        return existing
    return copy.deepcopy(update)


def image_index(deployment, name):
    matches = [
        i
        for i, c in enumerate(deployment["spec"]["template"]["spec"]["containers"])
        if c["name"] == name
    ]
    if len(matches) != 1:
        raise BackendRepairError("Expected exactly one fixed-target container")
    return matches[0]


def attest_rollback(deployment, expected):
    labels = deployment["spec"]["selector"].get("matchLabels", {})
    if not labels or deployment["spec"]["selector"].get("matchExpressions"):
        raise BackendRepairError("Unapproved rollback ownership selector")
    selector = ",".join(f"{key}={value}" for key, value in sorted(labels.items()))
    replicas = json.loads(
        kube("get", "replicasets", "-n", NAMESPACE, "-l", selector, "-o", "json")
    )
    owned = {
        item["metadata"]["uid"]
        for item in replicas.get("items", [])
        if any(
            owner.get("uid") == deployment["metadata"]["uid"]
            and owner.get("controller") is True
            for owner in item["metadata"].get("ownerReferences", [])
        )
    }
    pods = json.loads(
        kube("get", "pods", "-n", NAMESPACE, "-l", selector, "-o", "json")
    )
    images = set()
    for pod in pods.get("items", []):
        if pod["metadata"].get("deletionTimestamp") or not any(
            owner.get("uid") in owned and owner.get("controller") is True
            for owner in pod["metadata"].get("ownerReferences", [])
        ):
            continue
        if not any(
            c.get("type") == "Ready" and c.get("status") == "True"
            for c in pod.get("status", {}).get("conditions", [])
        ):
            continue
        for container in pod.get("status", {}).get("containerStatuses", []):
            if (
                container.get("name") == deployment["metadata"]["name"]
                and container.get("ready") is True
            ):
                images.add(
                    container.get("imageID", "").removeprefix("docker-pullable://")
                )
    if images != {expected}:
        raise BackendRepairError(
            "Rollback digest is not attested by the owned Ready pods"
        )


def patch_operations(current, desired):
    operations = [
        {
            "op": "test",
            "path": f"/metadata/{field}",
            "value": current["metadata"][field],
        }
        for field in ("uid", "resourceVersion")
    ]
    operations += [
        {"op": "test", "path": "/spec", "value": current["spec"]},
        {"op": "replace", "path": "/spec", "value": desired["spec"]},
    ]
    return operations


def admission_preview(current, desired):
    operations = patch_operations(current, desired)
    preview = json.loads(
        kube(
            "patch",
            "deployment",
            current["metadata"]["name"],
            "-n",
            NAMESPACE,
            "--type=json",
            "-p",
            json.dumps(operations),
            "--dry-run=server",
            "-o",
            "json",
        )
    )
    if preview.get("metadata", {}).get("uid") != current["metadata"]["uid"]:
        raise BackendRepairError("Admission preview changed deployment identity")
    normalized = copy.deepcopy(preview["spec"])
    wanted_pod = desired["spec"]["template"]["spec"]
    actual_pod = normalized["template"]["spec"]
    if "serviceAccount" not in wanted_pod and actual_pod.get(
        "serviceAccount"
    ) == wanted_pod.get("serviceAccountName"):
        actual_pod.pop("serviceAccount", None)
    for wanted, actual in zip(wanted_pod["containers"], actual_pod["containers"]):
        for name in ("readinessProbe", "livenessProbe", "startupProbe"):
            if name not in wanted or name not in actual:
                continue
            for key, default in {
                "initialDelaySeconds": 0,
                "timeoutSeconds": 1,
                "periodSeconds": 10,
                "successThreshold": 1,
                "failureThreshold": 3,
            }.items():
                if key not in wanted[name] and actual[name].get(key) == default:
                    actual[name].pop(key, None)
            if (
                "scheme" not in wanted[name].get("httpGet", {})
                and actual[name].get("httpGet", {}).get("scheme") == "HTTP"
            ):
                actual[name]["httpGet"].pop("scheme")
    wanted_spec = copy.deepcopy(desired["spec"])
    for wanted_container in wanted_spec["template"]["spec"]["containers"]:
        for wanted_env in wanted_container.get("env", []):
            if wanted_env.get("value") == "" and "valueFrom" not in wanted_env:
                wanted_env.pop("value", None)
    if normalized != wanted_spec:
        raise BackendRepairError(
            "Admission changed more than approved Kubernetes defaults"
        )
    result = copy.deepcopy(desired)
    result["spec"] = preview["spec"]
    return result


def patch_spec(current, desired):
    operations = patch_operations(current, desired)
    commit_allowed()
    kube(
        "patch",
        "deployment",
        current["metadata"]["name"],
        "-n",
        NAMESPACE,
        "--type=json",
        "-p",
        json.dumps(operations),
    )


def verify_deployment(expected):
    name = expected["metadata"]["name"]
    kube("rollout", "status", "deployment/" + name, "-n", NAMESPACE, "--timeout=600s")
    current = resource("deployment", name)
    if (
        current["metadata"]["uid"] != expected["metadata"]["uid"]
        or current["spec"] != expected["spec"]
    ):
        raise BackendRepairError(
            "Target changed concurrently during backend verification"
        )
    ready(current)
    value = None
    last_error = None
    for _ in range(12):
        try:
            with urllib.request.urlopen(
                f"http://{name}.default.svc.cluster.local/readyz", timeout=20
            ) as response:
                value = json.load(response)
            break
        except Exception as probe_error:
            last_error = probe_error
            time.sleep(10)
    if value is None:
        raise BackendRepairError(
            f"Backend readiness endpoint unreachable after retries: {type(last_error).__name__}"
        )
    if value.get("service") != name or value.get("ready") is not True:
        raise BackendRepairError("Backend did not establish real production readiness")


def validate(parameters, root):
    required = {
        "primeImage",
        "omegaImage",
        "primeRollbackImage",
        "omegaRollbackImage",
        "expectedPrimeUid",
        "expectedOmegaUid",
        "expectedPrimeSpecSha256",
        "expectedOmegaSpecSha256",
        "artifactsSha256",
        "allowAuditSenderGrant",
        "executionIntentObject",
    }
    if (
        not isinstance(parameters, dict)
        or not required <= parameters.keys()
        or parameters.keys() - (required | {"execute"})
    ):
        raise BackendRepairError("Exact backend repair contract required")
    for name, repo in (
        ("primeImage", "korenet-prime"),
        ("omegaImage", "omegaprime"),
        ("primeRollbackImage", "korenet-prime"),
        ("omegaRollbackImage", "omegaprime"),
    ):
        if not isinstance(parameters[name], str) or not re.fullmatch(
            r"korenetsacr\.azurecr\.io/" + repo + r"@sha256:[a-f0-9]{64}",
            parameters[name],
        ):
            raise BackendRepairError("Approved immutable backend image required")
    for name in ("expectedPrimeUid", "expectedOmegaUid"):
        uuid.UUID(parameters[name])
    for name in (
        "expectedPrimeSpecSha256",
        "expectedOmegaSpecSha256",
        "artifactsSha256",
    ):
        if not isinstance(parameters[name], str) or not re.fullmatch(
            r"[a-f0-9]{64}", parameters[name]
        ):
            raise BackendRepairError("Exact baseline/artifact fingerprints required")
    if (
        type(parameters["allowAuditSenderGrant"]) is not bool
        or type(parameters.get("execute", False)) is not bool
    ):
        raise BackendRepairError("Repair execution flags must be booleans")
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": ACTION,
        "movesMoney": False,
        "setsCustomerVisible": False,
        "allowAuditSenderGrant": parameters["allowAuditSenderGrant"],
    }
    intent = parameters["executionIntentObject"]
    if (
        not isinstance(intent, dict)
        or set(intent) != set(expected_intent)
        or any(
            type(intent[k]) is not type(v) or intent[k] != v
            for k, v in expected_intent.items()
        )
    ):
        raise BackendRepairError("Explicit non-financial audit grant intent mismatch")
    raw = {path: (root / path).read_bytes() for path in ARTIFACTS}
    if (
        fingerprint(
            {path: hashlib.sha256(value).hexdigest() for path, value in raw.items()}
        )
        != parameters["artifactsSha256"]
    ):
        raise BackendRepairError(
            "Reviewed production repair artifact revision mismatch"
        )
    documents = [yaml.safe_load(value) for value in raw.values()]
    for value, name, kind in zip(
        documents,
        ("korenet-prime", "korenet-prime-runtime-keyvault", "omegaprime"),
        ("Deployment", "SecretProviderClass", "Deployment"),
    ):
        if (
            value.get("kind") != kind
            or value["metadata"]["name"] != name
            or value["metadata"]["namespace"] != NAMESPACE
        ):
            raise BackendRepairError("Fixed-target artifact identity mismatch")
    if (
        documents[0]["spec"]["template"]["spec"]["serviceAccountName"]
        != "korenet-deploy"
    ):
        raise BackendRepairError(
            "Prime must reuse the verified canonical service account"
        )
    for patch in (documents[0], documents[2]):
        if set(patch["spec"]) != {"template"}:
            raise BackendRepairError(
                "Repair cannot change replicas or controller ownership"
            )
        pod = patch["spec"]["template"]["spec"]
        if set(pod) - {"serviceAccountName", "containers", "volumes"}:
            raise BackendRepairError("Repair pod changes exceed the reviewed surface")
        if (
            len(pod["containers"]) != 1
            or pod["containers"][0]["name"] != patch["metadata"]["name"]
        ):
            raise BackendRepairError("Repair cannot add or change other containers")
        if set(pod["containers"][0]) - {
            "name",
            "env",
            "readinessProbe",
            "startupProbe",
            "livenessProbe",
            "volumeMounts",
        }:
            raise BackendRepairError(
                "Repair cannot alter commands, privileges or unrelated container settings"
            )
        container = pod["containers"][0]
        literals = {
            "SERVICE_BUS_NAMESPACE_FQDN": "korenet-servicebus-premium.servicebus.windows.net",
            "OMEGAPRIME_EVENT_TOPIC": "korenet-audit-events",
        }
        refs = {}
        if patch["metadata"]["name"] == "korenet-prime":
            if (
                set(pod) != {"serviceAccountName", "containers", "volumes"}
                or pod["volumes"]
                != [
                    {
                        "name": "prime-runtime-keyvault",
                        "csi": {
                            "driver": "secrets-store.csi.k8s.io",
                            "readOnly": True,
                            "volumeAttributes": {
                                "secretProviderClass": "korenet-prime-runtime-keyvault"
                            },
                        },
                    }
                ]
                or container.get("volumeMounts")
                != [
                    {
                        "name": "prime-runtime-keyvault",
                        "mountPath": "/mnt/prime-runtime-keyvault",
                        "readOnly": True,
                    }
                ]
            ):
                raise BackendRepairError(
                    "Repair cannot introduce other mounts or pod capabilities"
                )
            literals = {
                "SERVICE_BUS_NAMESPACE_FQDN": "korenet-servicebus-premium.servicebus.windows.net",
                "KORENET_PRIME_EVENT_TOPIC": "korenet-audit-events",
                "KORENET_MEMORY_BACKEND_MODE": "sqlserver",
                "KORENET_MEMORY_REQUIRE_DURABLE": "true",
                "KORENET_PRIME_REQUIRE_PRODUCTION_READINESS": "true",
                "FLEET_SEED_ON_STARTUP": "false",
                "REDIS_URL": "",
                "KORENET_TRUST_REQUIRE_CONFIGURED": "true",
                "KORENET_SIGNING_KEY_DERIVATION": "lick-domain-v1",
            }
            refs = {
                "KORENET_SQL_CONNECTION_STRING": (
                    "korenet-sql-connection",
                    "KORENET_SQL_CONNECTION_STRING_ODBC",
                ),
                "KORENET_SQL_EXPECTED_DATABASE": (
                    "korenet-sql-connection",
                    "SQL_DATABASE",
                ),
                "KORENET_LICK_KEY": ("korenet-prime-runtime", "lick-key"),
            }
        elif set(pod) != {"containers"} or "volumeMounts" in container:
            raise BackendRepairError(
                "OmegaPrime identity and volumes must be preserved"
            )
        expected_names = set(literals) | set(refs)
        if patch["metadata"]["name"] == "korenet-prime":
            expected_names.add("KORENET_SIGNING_KEY")
        actual_names = [entry["name"] for entry in container["env"]]
        if set(actual_names) != expected_names or len(actual_names) != len(
            expected_names
        ):
            raise BackendRepairError(
                "Complete, non-duplicate backend configuration is required"
            )
        for entry in container["env"]:
            name = entry["name"]
            if (
                name == "KORENET_SIGNING_KEY"
                and patch["metadata"]["name"] == "korenet-prime"
            ):
                if entry != {"name": name, "$patch": "delete"}:
                    raise BackendRepairError(
                        "Signing key may only use the reviewed per-agent derivation"
                    )
            elif name in literals:
                if entry.get("value") != literals[name] or entry.get("valueFrom"):
                    raise BackendRepairError(
                        "Repair configuration differs from the canonical literal contract"
                    )
            elif name in refs:
                secret, key = refs[name]
                if entry.get("valueFrom") != {
                    "secretKeyRef": {"name": secret, "key": key, "optional": False}
                } or entry.get("value"):
                    raise BackendRepairError(
                        "Repair cannot substitute credential references"
                    )
            else:
                raise BackendRepairError("Unapproved backend environment change")
    provider = documents[1]
    params = provider["spec"]["parameters"]
    objects = yaml.safe_load(params["objects"])["array"]
    if (
        params.get("clientID") != PLATFORM_CLIENT
        or params.get("keyvaultName") != "koreconfigsa"
        or params.get("usePodIdentity") != "false"
    ):
        raise BackendRepairError("Repair cannot change the approved Key Vault identity")
    if len(objects) != 1:
        raise BackendRepairError("Repair must project only the existing per-agent key")
    object_spec = yaml.safe_load(objects[0])
    if (
        object_spec.get("objectName") != "fleet-copilot-prime-lick-hmac-key"
        or object_spec.get("objectType") != "secret"
    ):
        raise BackendRepairError("Repair cannot substitute another identity's key")
    if (
        provider["spec"].get("secretObjects")
        != [
            {
                "secretName": "korenet-prime-runtime",
                "type": "Opaque",
                "data": [{"objectName": "prime-lick-key", "key": "lick-key"}],
            }
        ]
        or object_spec.get("objectAlias") != "prime-lick-key"
    ):
        raise BackendRepairError("Repair cannot replace another credential Secret")
    return documents


def repair(parameters, root, correlation_id):
    _retained_resources.clear()
    prime_patch, provider, omega_patch = validate(parameters, root)
    originals = [
        resource("deployment", name) for name in ("korenet-prime", "omegaprime")
    ]
    for current, prefix, rollback_name in zip(
        originals, ("Prime", "Omega"), ("primeRollbackImage", "omegaRollbackImage")
    ):
        unmanaged(current)
        ready(current)
        if (
            current["metadata"]["uid"] != parameters["expected" + prefix + "Uid"]
            or fingerprint(current["spec"])
            != parameters["expected" + prefix + "SpecSha256"]
        ):
            raise BackendRepairError("Signed backend baseline changed")
        attest_rollback(current, parameters[rollback_name])
    for account, client in (
        ("korenet-deploy", PLATFORM_CLIENT),
        ("azuresql-host-sa", OMEGA_CLIENT),
    ):
        actual = resource("serviceaccount", account)
        if (
            actual["metadata"]
            .get("annotations", {})
            .get("azure.workload.identity/client-id")
            != client
        ):
            raise BackendRepairError("Existing backend identity binding changed")
    if (
        originals[1]["spec"]["template"]["spec"].get("serviceAccountName")
        != "azuresql-host-sa"
    ):
        raise BackendRepairError("OmegaPrime SQL identity must remain unchanged")
    existing_provider = resource(
        "secretproviderclass", provider["metadata"]["name"], optional=True
    )
    if existing_provider is not None and existing_provider["spec"] != provider["spec"]:
        raise BackendRepairError(
            "Existing Key Vault projection differs; overwrite refused"
        )
    execute = parameters.get("execute", False)
    grants = sender_grants(parameters["allowAuditSenderGrant"], False, correlation_id)
    proposed = []
    for original, patch, image_name in zip(
        originals, (prime_patch, omega_patch), ("primeImage", "omegaImage")
    ):
        desired = copy.deepcopy(original)
        desired["spec"] = merge(original["spec"], patch["spec"])
        desired["spec"]["template"]["spec"]["containers"][
            image_index(desired, original["metadata"]["name"])
        ]["image"] = parameters[image_name]
        pod = desired["spec"]["template"]["spec"]
        if "serviceAccount" in pod:
            pod["serviceAccount"] = pod.get("serviceAccountName", pod["serviceAccount"])
        proposed.append(admission_preview(original, desired))
    if not execute:
        return {
            "status": "DRY_RUN_VALIDATED",
            "executed": False,
            "auditSenderPlan": grants,
        }
    grants = sender_grants(parameters["allowAuditSenderGrant"], True, correlation_id)
    if existing_provider is None:
        commit_allowed()
        provider_record = {
            "kind": "SecretProviderClass",
            "name": provider["metadata"]["name"],
            "verified": False,
        }
        _retained_resources.append(provider_record)
        kube("create", "-f", "-", document=provider)
        if (
            resource("secretproviderclass", provider["metadata"]["name"])["spec"]
            != provider["spec"]
        ):
            raise BackendRepairError("Created Key Vault projection was not verified")
        provider_record["verified"] = True
    try:
        for original, desired in zip(originals, proposed):
            if original["spec"] != desired["spec"]:
                patch_spec(original, desired)
            verify_deployment(desired)
    except Exception as failure:
        recovery = []
        for original, desired, rollback_name in reversed(
            list(zip(originals, proposed, ("primeRollbackImage", "omegaRollbackImage")))
        ):
            try:
                current = resource("deployment", original["metadata"]["name"])
                rollback = copy.deepcopy(original)
                rollback["spec"]["template"]["spec"]["containers"][
                    image_index(rollback, original["metadata"]["name"])
                ]["image"] = parameters[rollback_name]
                if current["metadata"]["uid"] != original["metadata"]["uid"]:
                    raise BackendRepairError("Replacement deployment; rollback refused")
                if current["spec"] == desired["spec"]:
                    patch_spec(current, rollback)
                    kube(
                        "rollout",
                        "status",
                        "deployment/" + original["metadata"]["name"],
                        "-n",
                        NAMESPACE,
                        "--timeout=600s",
                    )
                elif current["spec"] not in (original["spec"], rollback["spec"]):
                    raise BackendRepairError(
                        "Concurrent backend spec; rollback refused"
                    )
                restored = resource("deployment", original["metadata"]["name"])
                if restored["spec"] not in (original["spec"], rollback["spec"]):
                    raise BackendRepairError(
                        "Backend changed during rollback verification"
                    )
                ready(restored)
                attest_rollback(restored, parameters[rollback_name])
            except Exception as error:
                recovery.append(type(error).__name__)
        raise BackendRepairError(
            "Backend repair failed; "
            + (
                "rollback requires operator review"
                if recovery
                else "captured specs restored"
            )
            + "; audit grants and any created provider retained for reconciliation"
        ) from failure
    return {
        "status": "NOT_EVIDENCED",
        "executed": True,
        "auditSenderGrants": grants,
        "backendReadinessVerified": True,
        "financialExecution": False,
        "gadgetIngressChanged": False,
    }


def main():
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        uuid.UUID(correlation_id)
        if os.environ.get("RUNBOOK_ENABLE_GADGET_AUDIT_BACKEND_REPAIR") != "true":
            raise BackendRepairError("Backend repair adapter is not enabled")
        if (
            os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID
            or os.environ.get("KORENET_CONFIRMATION_PHRASE")
            != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        ):
            raise BackendRepairError(
                "Exact approved runbook identity and confirmation required"
            )
        result = repair(
            json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")),
            Path(os.environ.get("REPO_ROOT", "/app")),
            correlation_id,
        )
    except Exception as error:
        result = {
            "status": "FAILED",
            "reasonType": type(error).__name__,
            "reason": (
                str(error)
                if isinstance(error, BackendRepairError)
                else "Backend repair rejected"
            ),
            "retainedOrRequestedRemediationResources": _retained_resources,
        }
    print(
        json.dumps(
            {
                "eventType": "gadget.audit.backends.repair",
                "source": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "topic": "korenet-infrastructure-errors",
                "severity": "HIGH",
                **result,
            }
        ),
        flush=True,
    )
    return 0 if result["status"] in ("COMPLETED", "DRY_RUN_VALIDATED") else 1


if __name__ == "__main__":
    raise SystemExit(main())
