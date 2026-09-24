#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable

import yaml

DEFAULT_VALUES_FILE = Path("charts/korenet-umbrella/values.hydrated.yaml")
WORKLOAD_KINDS = {"CronJob", "DaemonSet", "Deployment", "Job", "Pod", "StatefulSet"}


def validate_values(values: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    global_values = values.get("global", {})
    services = global_values.get("services", {}).get("chartedImages", {})
    secrets_catalog = global_values.get("secretsCatalog", {})

    for name, service in services.items():
        image = str(service.get("image", ""))
        if "<acr>" in image or image.endswith(":latest"):
            errors.append(f"Invalid image for {name}")

        for secret in service.get("secrets", []):
            if secret not in secrets_catalog:
                errors.append(f"Missing secret {secret} for {name}")

    return errors


def _pod_spec(document: dict[str, Any]) -> dict[str, Any] | None:
    kind = document.get("kind")
    spec = document.get("spec", {})
    if kind == "Pod":
        return spec
    if kind in {"CronJob"}:
        return spec.get("jobTemplate", {}).get("spec", {}).get("template", {}).get("spec")
    if kind in {"DaemonSet", "Deployment", "Job", "StatefulSet"}:
        return spec.get("template", {}).get("spec")
    return None


def validate_workload_document(document: dict[str, Any], source: str) -> list[str]:
    if document.get("kind") not in WORKLOAD_KINDS:
        return []

    pod_spec = _pod_spec(document)
    if not pod_spec:
        return [f"{source}: malformed {document.get('kind')} workload has no pod spec"]

    errors: list[str] = []
    for field in ("hostIPC", "hostNetwork", "hostPID"):
        if pod_spec.get(field) is True:
            errors.append(f"{source}: {field}=true is forbidden in production")

    containers: Iterable[dict[str, Any]] = [
        *pod_spec.get("initContainers", []),
        *pod_spec.get("containers", []),
    ]
    for container in containers:
        container_name = container.get("name", "<unnamed>")
        security_context = container.get("securityContext", {})
        if security_context.get("privileged") is True:
            errors.append(f"{source}: {container_name} sets forbidden privileged=true")
        if security_context.get("allowPrivilegeEscalation") is True:
            errors.append(
                f"{source}: {container_name} sets forbidden allowPrivilegeEscalation=true"
            )

        for env_var in container.get("env", []):
            if env_var.get("name") != "PNR_PREFLIGHT_DISABLED":
                continue
            if env_var.get("valueFrom") is not None:
                errors.append(
                    f"{source}: {container_name} must not source PNR_PREFLIGHT_DISABLED in production"
                )
                continue
            if str(env_var.get("value", "")).strip().lower() == "true":
                errors.append(
                    f"{source}: {container_name} sets forbidden PNR_PREFLIGHT_DISABLED=true"
                )

    return errors


def validate_manifest_tree(manifest_root: Path) -> list[str]:
    errors: list[str] = []
    workload_count = 0
    for manifest in sorted((*manifest_root.rglob("*.yaml"), *manifest_root.rglob("*.yml"))):
        try:
            with manifest.open(encoding="utf-8") as stream:
                documents = yaml.safe_load_all(stream)
                for index, document in enumerate(documents, start=1):
                    if isinstance(document, dict):
                        if document.get("kind") in WORKLOAD_KINDS:
                            workload_count += 1
                        errors.extend(validate_workload_document(document, f"{manifest}#{index}"))
        except (OSError, UnicodeError, yaml.YAMLError) as exc:
            errors.append(f"{manifest}: unable to validate manifest: {exc}")
    if workload_count == 0:
        errors.append(f"{manifest_root}: no Kubernetes workloads found in rendered manifests")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate KoreNet production deployment policy")
    parser.add_argument("--values", type=Path, default=DEFAULT_VALUES_FILE)
    parser.add_argument("--manifests", type=Path)
    parser.add_argument("--result-json", type=Path)
    args = parser.parse_args()

    errors: list[str] = []
    try:
        with args.values.open(encoding="utf-8") as stream:
            values = yaml.safe_load(stream) or {}
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        errors.append(f"{args.values}: unable to validate values: {exc}")
    else:
        if not isinstance(values, dict):
            errors.append(f"{args.values}: values root must be a mapping")
        else:
            errors.extend(validate_values(values))

    if args.manifests is not None:
        if not args.manifests.is_dir():
            errors.append(f"{args.manifests}: manifest directory does not exist")
        else:
            errors.extend(validate_manifest_tree(args.manifests))

    result = {"schemaVersion": 1, "eventType": "deployment.policy.evaluated", "passed": not errors, "errors": errors}
    if args.result_json is not None:
        args.result_json.parent.mkdir(parents=True, exist_ok=True)
        args.result_json.write_text(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")

    if errors:
        print("POLICY VIOLATIONS:")
        for error in errors:
            print("-", error)
        return 1

    print("Policy preflight passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
