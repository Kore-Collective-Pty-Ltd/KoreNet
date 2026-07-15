from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml


PINNED_REVISION = re.compile(r"^[0-9a-f]{40}$")
FORBIDDEN_REGISTRIES = {"korenetsaacr.azurecr.io"}
FORBIDDEN_TAGS = {"latest", "prod", "production", "stable"}


@dataclass(frozen=True)
class Finding:
    control: str
    status: str
    detail: str


def _load_yaml(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"{path} must contain a YAML object")
    return loaded


def _get_path(value: object, dotted_path: str) -> object:
    current = value
    for segment in dotted_path.split("."):
        if not isinstance(current, dict) or segment not in current:
            raise KeyError(dotted_path)
        current = current[segment]
    return current


def validate_contract(application_set: Path, chart_root: Path) -> list[Finding]:
    findings: list[Finding] = []
    manifest = _load_yaml(application_set)
    source = _get_path(manifest, "spec.template.spec.source")
    if not isinstance(source, dict):
        raise ValueError("spec.template.spec.source must be an object")

    revision = source.get("targetRevision")
    findings.append(
        Finding(
            "gitops.pinned-revision",
            "PASS" if isinstance(revision, str) and PINNED_REVISION.fullmatch(revision) else "FAIL",
            f"targetRevision={revision!r}",
        )
    )

    source_path = source.get("path")
    expected_chart_path = chart_root.as_posix().lower()
    findings.append(
        Finding(
            "gitops.canonical-chart-path",
            "PASS" if isinstance(source_path, str) and source_path.lower() == expected_chart_path else "FAIL",
            f"source.path={source_path!r}; expected={chart_root.as_posix()!r}",
        )
    )

    parameters = _get_path(source, "helm.parameters")
    if not isinstance(parameters, list):
        raise ValueError("spec.template.spec.source.helm.parameters must be an array")

    repo_root = application_set.parents[3]
    chart_path = repo_root / chart_root
    for parameter in parameters:
        if not isinstance(parameter, dict) or not isinstance(parameter.get("name"), str):
            findings.append(Finding("gitops.helm-override-shape", "FAIL", f"Invalid parameter: {parameter!r}"))
            continue
        name = parameter["name"]
        value = str(parameter.get("value", ""))
        chart_name, separator, values_path = name.partition(".")
        values_file = chart_path / "charts" / chart_name / "values.yaml"
        if not separator or not values_file.is_file():
            findings.append(Finding("gitops.override-resolves", "FAIL", f"{name}: chart values not found"))
            continue
        try:
            _get_path(_load_yaml(values_file), values_path)
            findings.append(Finding("gitops.override-resolves", "PASS", name))
        except KeyError:
            findings.append(Finding("gitops.override-resolves", "FAIL", f"{name}: values key not found"))

        if name.endswith("image.tag"):
            status = "FAIL" if value.lower() in FORBIDDEN_TAGS or not value else "PASS"
            findings.append(Finding("gitops.immutable-image-tag", status, f"{name}={value!r}"))
        if name.endswith("image.repository"):
            registry = value.split("/", 1)[0].lower()
            status = "FAIL" if registry in FORBIDDEN_REGISTRIES else "PASS"
            findings.append(Finding("gitops.registry", status, f"{name}={value!r}"))

    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the fail-closed KoreNet production GitOps contract")
    parser.add_argument("--application-set", type=Path, default=Path("deploy/korenet-prod/gitops/argocd-appset-multicluster.yaml"))
    parser.add_argument("--chart-root", type=Path, default=Path("Infrastructure/helm/korenet-umbrella"))
    args = parser.parse_args()
    correlation_id = str(uuid.uuid4())
    try:
        findings = validate_contract(args.application_set, args.chart_root)
    except (OSError, ValueError, KeyError, yaml.YAMLError) as error:
        findings = [Finding("gitops.contract-readable", "FAIL", str(error))]

    failed = [finding for finding in findings if finding.status == "FAIL"]
    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "eventType": "gitops.contract.validated",
                "severity": "CRITICAL" if failed else "INFO",
                "source": "Scripts/validate_gitops_contract.py",
                "status": "FAIL" if failed else "PASS",
                "findings": [asdict(finding) for finding in findings],
            },
            indent=2,
        )
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())