from __future__ import annotations

from pathlib import Path

import yaml

EXPECTED_KOREBANK_DOMAINS = {"CRM", "KCM1", "KCM2", "Trading", "NCD"}


class KoreBankPipelineContractError(ValueError):
    pass


def _load_mapping(path: Path, expected_schema: str) -> dict[str, object]:
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise KoreBankPipelineContractError(str(error)) from error
    if not isinstance(payload, dict) or payload.get("schema") != expected_schema:
        raise KoreBankPipelineContractError(f"Invalid contract schema: {path}")
    return payload


def load_korebank_pipeline_status(
    pipeline_project_map: Path, korebank_release: Path
) -> dict[str, object]:
    domain_map = _load_mapping(
        pipeline_project_map, "korenet.pipeline-project-domain-map/v1"
    )
    release = _load_mapping(korebank_release, "korenet.predeployment-release/v1")
    ownership = domain_map.get("ownership")
    packages = domain_map.get("packages")
    if not isinstance(ownership, dict) or not isinstance(packages, dict):
        raise KoreBankPipelineContractError(
            "Pipeline Project ownership contract is missing"
        )
    korebank_domains = ownership.get("KoreBank")
    payroll_package = packages.get("payroll_website_korebank_cloud")
    if not isinstance(korebank_domains, list) or not isinstance(payroll_package, dict):
        raise KoreBankPipelineContractError(
            "KoreBank Pipeline Project binding is missing"
        )
    package_domains = payroll_package.get("owningDomains")
    if not isinstance(package_domains, list):
        raise KoreBankPipelineContractError(
            "KoreBank payroll package ownership is missing"
        )
    if (
        set(korebank_domains) != EXPECTED_KOREBANK_DOMAINS
        or set(package_domains) != EXPECTED_KOREBANK_DOMAINS
    ):
        raise KoreBankPipelineContractError(
            "KoreBank Pipeline Project ownership is incomplete"
        )
    if release.get("system") != "korebank.korenet.cloud":
        raise KoreBankPipelineContractError("KoreBank release system is invalid")
    return {
        "pipelineProjectMapId": domain_map.get("mapId"),
        "system": release.get("system"),
        "releaseName": release.get("releaseName"),
        "deploymentStatus": release.get("deploymentStatus"),
        "owningDomains": korebank_domains,
        "runbookBindings": release.get("runbookBindings"),
        "controls": release.get("controls"),
    }
