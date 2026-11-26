import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

CONTEXT = "akskoreneet"
NAMESPACE = "korenet-copilot"
DEPLOYMENT = "mcp-runbook-executor"
ROOT = "/var/lib/runbook-executor/evidence"
MAX_BYTES = 64 * 1024 * 1024
MAX_FILES = 10000
REMOTE_SCAN = r'''
import base64, hashlib, json, os, stat
from pathlib import Path
root = Path('/var/lib/runbook-executor/evidence')
if root.is_symlink() or not root.is_dir():
    raise RuntimeError('Evidence root is not a directory')
def walk_error(error):
    raise error
files = []
total = 0
for directory, directories, names in os.walk(root, followlinks=False, onerror=walk_error):
    for name in directories:
        if (Path(directory) / name).is_symlink():
            raise RuntimeError('Symbolic link directory refused')
    for name in sorted(names):
        path = Path(directory) / name
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, 'rb') as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                raise RuntimeError('Only unlinked regular files supported')
            total += before.st_size
            if total > 64 * 1024 * 1024 or len(files) >= 10000:
                raise RuntimeError('Export limit exceeded')
            data = stream.read(before.st_size + 1)
            after = os.fstat(stream.fileno())
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns) or len(data) != before.st_size:
            raise RuntimeError('File changed during export')
        files.append({'path': path.relative_to(root).as_posix(), 'size': len(data),
            'sha256': hashlib.sha256(data).hexdigest(), 'data': base64.b64encode(data).decode('ascii')})
print(json.dumps({'files': sorted(files, key=lambda item: item['path'])}, separators=(',', ':')))
'''


def kubectl(arguments: list[str]) -> dict:
    result = subprocess.run(
        ["kubectl", "--context", CONTEXT, "-n", NAMESPACE, *arguments],
        capture_output=True, timeout=120, check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("Kubernetes operation failed; raw output withheld")
    if len(result.stdout) > 2 * MAX_BYTES:
        raise ValueError("Kubernetes response exceeds export limit")
    return json.loads(result.stdout)


def validate_files(files: list[dict]) -> list[dict]:
    if not isinstance(files, list) or len(files) > MAX_FILES:
        raise ValueError("Invalid evidence file list")
    paths: set[str] = set()
    total = 0
    for item in files:
        if not isinstance(item, dict) or set(item) != {"path", "size", "sha256", "data"}:
            raise ValueError("Invalid evidence entry")
        name = item["path"]
        if not isinstance(name, str):
            raise ValueError("Invalid evidence path")
        path = PurePosixPath(name)
        if not name or path.is_absolute() or path.as_posix() != name or any(
            part in {".", ".."} for part in name.split("/")
        ) or "\\" in name or ":" in name or any(ord(char) < 32 for char in name):
            raise ValueError("Unsafe evidence path")
        if name in paths:
            raise ValueError("Duplicate evidence path")
        paths.add(name)
        data = base64.b64decode(item["data"], validate=True)
        total += len(data)
        if type(item["size"]) is not int or item["size"] != len(data) or total > MAX_BYTES:
            raise ValueError("Evidence size mismatch or export limit exceeded")
        if hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("Evidence digest mismatch")
    return sorted(files, key=lambda item: item["path"])


def fingerprint(files: list[dict]) -> list[dict]:
    return [{key: item[key] for key in ("path", "size", "sha256")} for item in files]


def inventory() -> dict:
    deployment = kubectl(["get", "deployment", DEPLOYMENT, "-o", "json"])
    replicas = deployment["spec"]["replicas"]
    if type(replicas) is not int or replicas < 1:
        raise ValueError("Executor must have positive replica count")
    status = deployment["status"]
    if status.get("observedGeneration", 0) < deployment["metadata"]["generation"] or any(
        status.get(key) != replicas
        for key in ("replicas", "updatedReplicas", "readyReplicas", "availableReplicas")
    ):
        raise ValueError("Executor rollout is not stable")
    replica_sets = kubectl(["get", "replicasets", "-o", "json"])["items"]
    owned = {
        item["metadata"]["uid"] for item in replica_sets
        if any(owner.get("controller") is True and owner.get("kind") == "Deployment"
               and owner.get("uid") == deployment["metadata"]["uid"]
               for owner in item["metadata"].get("ownerReferences", []))
    }
    pods = kubectl(["get", "pods", "-o", "json"])["items"]
    selected = [pod for pod in pods if any(
        owner.get("controller") is True and owner.get("kind") == "ReplicaSet"
        and owner.get("uid") in owned for owner in pod["metadata"].get("ownerReferences", [])
    )]
    if len(selected) != replicas:
        raise ValueError("Pod inventory differs from stable replica count")
    records = []
    for pod in selected:
        metadata = pod["metadata"]
        if metadata.get("deletionTimestamp") or pod["status"]["phase"] != "Running":
            raise ValueError("Executor pod is terminating or not running")
        container = next(item for item in pod["spec"]["containers"] if item["name"] == DEPLOYMENT)
        mount = next(item for item in container["volumeMounts"] if item["mountPath"] == ROOT)
        if mount.get("subPath") or mount.get("subPathExpr"):
            raise ValueError("Unexpected evidence subpath")
        volume = next(item for item in pod["spec"]["volumes"] if item["name"] == mount["name"])
        if set(volume) != {"name", "emptyDir"}:
            raise ValueError("Expected pod-local evidence volume")
        current = next(item for item in pod["status"]["containerStatuses"] if item["name"] == DEPLOYMENT)
        if current.get("ready") is not True or not current.get("imageID") or "running" not in current.get("state", {}):
            raise ValueError("Executor container is not ready")
        records.append({"name": metadata["name"], "uid": metadata["uid"],
                        "node": pod["spec"]["nodeName"], "imageID": current["imageID"],
                        "restartCount": current["restartCount"]})
    return {"deploymentUid": deployment["metadata"]["uid"],
            "deploymentResourceVersion": deployment["metadata"]["resourceVersion"],
            "pods": sorted(records, key=lambda item: item["uid"])}


def scan(pod: dict) -> list[dict]:
    document = kubectl(["exec", pod["name"], "-c", DEPLOYMENT, "--", "python3", "-c", REMOTE_SCAN])
    return validate_files(document["files"])


def encode(document: dict) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def migration_plan(document: dict, operator_group: str, pv_name: str, image: str) -> dict:
    uuid.UUID(operator_group)
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?", pv_name):
        raise ValueError("Invalid bound PV name")
    if not re.fullmatch(r"korenetsacr\.azurecr\.io/mcp/runbook-executor@sha256:[a-f0-9]{64}", image):
        raise ValueError("Helper requires a reviewed immutable executor image")
    nodes = sorted({pod["node"] for pod in document["inventory"]["pods"]})
    if len(nodes) < 2:
        raise ValueError("Two distinct source nodes required for shared mount verification")
    helpers = ["executor-evidence-import", "executor-evidence-verify"]
    role_name = "executor-evidence-migration-operator"
    labels = {"korenet.cloud/correlation-id": document["correlationId"]}
    rules = [
        {"apiGroups": ["apps"], "resources": ["deployments"], "resourceNames": [DEPLOYMENT], "verbs": ["get", "patch"]},
        {"apiGroups": [""], "resources": ["persistentvolumeclaims"], "resourceNames": ["runbook-executor-evidence"], "verbs": ["get"]},
        {"apiGroups": [""], "resources": ["pods"], "resourceNames": helpers, "verbs": ["get"]},
        {"apiGroups": [""], "resources": ["pods/exec"], "resourceNames": helpers, "verbs": ["create"]},
    ]
    subject = [{"kind": "Group", "name": operator_group, "apiGroup": "rbac.authorization.k8s.io"},
               {"kind": "ServiceAccount", "name": "mcp-runbook-executor-sa", "namespace": NAMESPACE}]
    resources = [
        {"apiVersion": "rbac.authorization.k8s.io/v1", "kind": "Role",
         "metadata": {"name": role_name, "namespace": NAMESPACE, "labels": labels}, "rules": rules},
        {"apiVersion": "rbac.authorization.k8s.io/v1", "kind": "RoleBinding",
         "metadata": {"name": role_name, "namespace": NAMESPACE, "labels": labels}, "subjects": subject,
         "roleRef": {"kind": "Role", "name": role_name, "apiGroup": "rbac.authorization.k8s.io"}},
        {"apiVersion": "rbac.authorization.k8s.io/v1", "kind": "ClusterRole",
         "metadata": {"name": role_name, "labels": labels}, "rules": [
             {"apiGroups": [""], "resources": ["persistentvolumes"], "resourceNames": [pv_name], "verbs": ["get"]},
             {"apiGroups": ["storage.k8s.io"], "resources": ["storageclasses"], "resourceNames": ["runbook-evidence-retain"], "verbs": ["get"]},
             {"apiGroups": [""], "resources": ["namespaces"], "resourceNames": ["kube-system"], "verbs": ["get"]}]},
        {"apiVersion": "rbac.authorization.k8s.io/v1", "kind": "ClusterRoleBinding",
         "metadata": {"name": role_name, "labels": labels}, "subjects": subject,
         "roleRef": {"kind": "ClusterRole", "name": role_name, "apiGroup": "rbac.authorization.k8s.io"}},
    ]
    for name, node in zip(helpers, nodes):
        resources.append({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": name, "namespace": NAMESPACE, "labels": labels},
            "spec": {"automountServiceAccountToken": False, "restartPolicy": "Never", "activeDeadlineSeconds": 14400,
                "affinity": {"nodeAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": {
                    "nodeSelectorTerms": [{"matchFields": [{"key": "metadata.name", "operator": "In", "values": [node]}]}]}}},
                "securityContext": {"runAsNonRoot": True, "runAsUser": 1000, "runAsGroup": 1000, "fsGroup": 1000,
                                    "seccompProfile": {"type": "RuntimeDefault"}},
                "containers": [{"name": "evidence", "image": image, "imagePullPolicy": "IfNotPresent",
                    "command": ["tail", "-f", "/dev/null"],
                    "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True, "capabilities": {"drop": ["ALL"]}},
                    "resources": {"requests": {"cpu": "50m", "memory": "256Mi"}, "limits": {"cpu": "500m", "memory": "2Gi"}},
                    "volumeMounts": [{"name": "evidence", "mountPath": ROOT}, {"name": "tmp", "mountPath": "/tmp"}]}],
                "volumes": [{"name": "evidence", "persistentVolumeClaim": {"claimName": "runbook-executor-evidence"}},
                            {"name": "tmp", "emptyDir": {}}]}})
    return {"apiVersion": "v1", "kind": "List", "items": resources}


def restore_export(bundle: Path, expected_sha256: str, destination: Path, verify_only: bool = False) -> None:
    document = verify_export(bundle, expected_sha256)
    if sys.platform != "linux" or destination != Path(ROOT):
        raise ValueError("Restore requires the reviewed Linux evidence mount")
    if destination.is_symlink() or not destination.is_dir():
        raise ValueError("Evidence mount is missing or symbolic")
    merged: dict[str, dict] = {}
    for export in document["exports"]:
        for item in export["files"]:
            previous = merged.get(item["path"])
            if previous and previous != item:
                raise ValueError("Conflicting evidence across source pods")
            merged[item["path"]] = item
    for name, item in merged.items():
        target = destination / name
        for parent in (target, *target.parents):
            if parent == destination:
                break
            if parent.is_symlink():
                raise ValueError("Symbolic destination refused")
        if target.exists() and (not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != item["sha256"]):
            raise ValueError("Conflicting destination evidence")
        if verify_only and not target.is_file():
            raise ValueError("Imported evidence is missing")
    if verify_only:
        probe = destination / f".migration-probe-{expected_sha256}"
        if probe.is_symlink() or probe.read_bytes() != expected_sha256.encode("ascii"):
            raise ValueError("Shared-volume probe mismatch")
        return
    for name, item in merged.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not target.exists():
            descriptor = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(base64.b64decode(item["data"], validate=True))
                stream.flush()
                os.fsync(stream.fileno())
        if hashlib.sha256(target.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError("Imported evidence digest mismatch")
    probe = destination / f".migration-probe-{expected_sha256}"
    if not probe.exists():
        descriptor = os.open(probe, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(expected_sha256.encode("ascii"))
            stream.flush()
            os.fsync(stream.fileno())
    if probe.is_symlink() or probe.read_bytes() != expected_sha256.encode("ascii"):
        raise ValueError("Shared-volume probe mismatch")


def verify_export(path: Path, expected_sha256: str) -> dict:
    if not re.fullmatch(r"[a-f0-9]{64}", expected_sha256):
        raise ValueError("Expected SHA-256 must be lowercase hexadecimal")
    if path.stat().st_size > 8 * MAX_BYTES:
        raise ValueError("Export exceeds bundle limit")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Export bundle digest mismatch")
    document = json.loads(raw)
    if document["version"] != 1 or document["context"] != CONTEXT or document["namespace"] != NAMESPACE:
        raise ValueError("Unexpected export identity")
    if document["deployment"] != DEPLOYMENT or document["root"] != ROOT:
        raise ValueError("Unexpected export target")
    uuid.UUID(document["correlationId"])
    if document["quiescenceAttested"] is not True:
        raise ValueError("Quiescence not attested")
    expected = document["inventory"]["pods"]
    if not expected or len(expected) != len(document["exports"]):
        raise ValueError("Export coverage mismatch")
    identities = [pod["uid"] for pod in expected]
    if len(identities) != len(set(identities)):
        raise ValueError("Duplicate pod identity")
    if [item["pod"] for item in document["exports"]] != expected:
        raise ValueError("Export pod identity mismatch")
    for item in document["exports"]:
        validate_files(item["files"])
    return document


def export_evidence(destination: Path, correlation_id: str, quiesced: bool) -> str:
    uuid.UUID(correlation_id)
    if not quiesced:
        raise ValueError("Operator must quiesce and drain execution first")
    repository = Path(__file__).resolve().parents[2]
    destination = destination.resolve()
    if destination.is_relative_to(repository) or not destination.parent.is_dir():
        raise ValueError("Choose an existing access-controlled directory outside the repository")
    original = inventory()
    if len(original["pods"]) > 4:
        raise ValueError("Export supports at most four pods per reviewed operation")
    exports = [{"pod": pod, "files": scan(pod)} for pod in original["pods"]]
    for item in exports:
        if fingerprint(scan(item["pod"])) != fingerprint(item["files"]):
            raise ValueError("Evidence changed between scans")
    if inventory() != original:
        raise ValueError("Deployment or pod identity changed during export")
    document = {"version": 1, "context": CONTEXT, "namespace": NAMESPACE,
                "deployment": DEPLOYMENT, "root": ROOT, "correlationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "quiescenceAttested": True, "inventory": original, "exports": exports}
    data = encode(document)
    digest = hashlib.sha256(data).hexdigest()
    descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    verify_export(destination, digest)
    return digest


def failure_diagnostic(error: Exception) -> dict[str, str]:
    known = {
        "Choose an existing access-controlled directory outside the repository": (
            "EXPORT_DESTINATION_INVALID", "Choose an existing secure folder outside the repository; supply a new bundle filename within it."),
        "Operator must quiesce and drain execution first": (
            "EXECUTION_NOT_QUIESCED", "Quiesce and drain executor activity before attesting that condition."),
        "Executor must have positive replica count": (
            "EXECUTOR_REPLICAS_INVALID", "Retain existing pods and inspect the executor replica count."),
        "Executor rollout is not stable": (
            "EXECUTOR_ROLLOUT_UNSTABLE", "Wait for the existing rollout to stabilize; do not replace pods to force export."),
        "Pod inventory differs from stable replica count": (
            "EXECUTOR_POD_INVENTORY_MISMATCH", "Inspect Deployment-owned ReplicaSets and pods; retain all evidence-bearing pods."),
        "Executor pod is terminating or not running": (
            "EXECUTOR_POD_NOT_STABLE", "Retain the source pods and investigate their lifecycle state."),
        "Unexpected evidence subpath": (
            "EVIDENCE_SUBPATH_UNEXPECTED", "Review the evidence mount before choosing a migration path."),
        "Expected pod-local evidence volume": (
            "EVIDENCE_VOLUME_TYPE_CHANGED", "Recheck the evidence volume type; this exporter expects the existing pod-local volume."),
        "Executor container is not ready": (
            "EXECUTOR_CONTAINER_NOT_READY", "Inspect executor readiness without deleting evidence-bearing pods."),
        "Export supports at most four pods per reviewed operation": (
            "EXPORT_POD_LIMIT_EXCEEDED", "Request a reviewed export scope for the actual pod inventory."),
        "Evidence changed between scans": (
            "EVIDENCE_CHANGED_DURING_EXPORT", "Confirm every evidence writer has drained before another export."),
        "Deployment or pod identity changed during export": (
            "SOURCE_IDENTITY_CHANGED", "Stabilize and re-inventory the source without discarding earlier evidence."),
        "Evidence digest mismatch": (
            "EVIDENCE_FILE_HASH_MISMATCH", "Retain the source files and investigate the hash discrepancy."),
        "Evidence size mismatch or export limit exceeded": (
            "EVIDENCE_SIZE_INVALID", "Inspect the evidence size and export limits without truncating files."),
        "Unsafe evidence path": (
            "EVIDENCE_PATH_INVALID", "Review unsafe source paths; do not silently rename or omit evidence."),
        "Duplicate evidence path": (
            "EVIDENCE_PATH_DUPLICATE", "Review duplicate evidence entries before retrying."),
        "Export bundle digest mismatch": (
            "EXPORT_BUNDLE_HASH_MISMATCH", "Preserve the bundle and compare it with the separately recorded export hash."),
        "Kubernetes operation failed; raw output withheld": (
            "KUBERNETES_READ_FAILED", "Inspect Kubernetes authentication and read/export permissions in the operator terminal; do not share credentials."),
    }
    detail = known.get(str(error)) if type(error) in (ValueError, RuntimeError) else None
    if detail:
        return {"reasonCode": detail[0], "nextAction": detail[1]}
    if isinstance(error, FileExistsError):
        return {"reasonCode": "EXPORT_DESTINATION_EXISTS", "nextAction": "Retain the existing bundle and choose a new filename; do not overwrite it."}
    if isinstance(error, PermissionError):
        return {"reasonCode": "EXPORT_PERMISSION_DENIED", "nextAction": "Check operator access to the selected secure folder; do not weaken its permissions."}
    return {"reasonCode": "EXPORT_VALIDATION_FAILED", "nextAction": "Retain source pods and report this reason code and error type; raw exception details remain withheld."}


def main() -> int:
    parser = argparse.ArgumentParser(description="Operator-only executor evidence export; never run by an agent against production")
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export")
    export.add_argument("--destination", type=Path, required=True)
    export.add_argument("--correlation-id", required=True)
    export.add_argument("--execution-quiesced", action="store_true", required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("--bundle", type=Path, required=True)
    verify.add_argument("--sha256", required=True)
    restore = commands.add_parser("restore")
    restore.add_argument("--bundle", type=Path, required=True)
    restore.add_argument("--sha256", required=True)
    mounted = commands.add_parser("verify-mounted")
    mounted.add_argument("--bundle", type=Path, required=True)
    mounted.add_argument("--sha256", required=True)
    plan = commands.add_parser("plan")
    plan.add_argument("--bundle", type=Path, required=True)
    plan.add_argument("--sha256", required=True)
    plan.add_argument("--operator-group", required=True)
    plan.add_argument("--pv-name", required=True)
    plan.add_argument("--image", required=True)
    args = parser.parse_args()
    request_correlation = getattr(args, "correlation_id", str(uuid.uuid4()))
    log_context = {"source": "executor-evidence-operator", "correlationId": request_correlation,
                   "causationId": request_correlation, "timestampUtc": datetime.now(timezone.utc).isoformat(),
                   "severity": "INFO"}
    try:
        if args.command == "export":
            digest = export_evidence(args.destination, args.correlation_id, args.execution_quiesced)
            print(json.dumps({**log_context, "eventType": "executor.evidence.export.verified", "correlationId": args.correlation_id,
                              "sha256": digest, "deploymentPerformed": False}))
        else:
            document = verify_export(args.bundle, args.sha256)
            if args.command == "plan":
                print(json.dumps(migration_plan(document, args.operator_group, args.pv_name, args.image), indent=2))
                return 0
            if args.command in {"restore", "verify-mounted"}:
                restore_export(args.bundle, args.sha256, Path(ROOT), args.command == "verify-mounted")
            print(json.dumps({**log_context, "eventType": "executor.evidence.bundle.verified", "correlationId": document["correlationId"],
                              "sourceDeploymentUid": document["inventory"]["deploymentUid"],
                              "sha256": args.sha256, "evidenceRestored": args.command == "restore", "deploymentPerformed": False}))
        return 0
    except Exception as error:
        print(json.dumps({**log_context, "eventType": "executor.evidence.export.failed", "severity": "HIGH",
                          "errorType": type(error).__name__, "deploymentPerformed": False,
                          **failure_diagnostic(error),
                          "message": "Export verification failed; retain source pods and route this failure to operations"}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())