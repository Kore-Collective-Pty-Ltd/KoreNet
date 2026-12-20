from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
RUNTIME_MANIFEST = REPO / "config" / "api" / "runtime-versions.json"
APIM_ROOT = REPO / "Infrastructure" / "apim" / "korenet-api-gateway"
DEPLOY_RUNBOOK = REPO / "config" / "runbooks" / "RB-DEPLOY-001.yaml"
KORENET_API_CHART = (
    REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "korenet-api"
)


def runtime_manifest() -> dict:
    return json.loads(RUNTIME_MANIFEST.read_text(encoding="utf-8"))


def test_runtime_manifest_matches_global_json_and_container_bases() -> None:
    manifest = runtime_manifest()
    global_json = json.loads((REPO / "global.json").read_text(encoding="utf-8"))
    dotnet_dockerfile = (REPO / manifest["dotnet"]["dockerfile"]).read_text(
        encoding="utf-8"
    )
    python_dockerfile = (REPO / manifest["python"]["dockerfile"]).read_text(
        encoding="utf-8"
    )

    assert global_json["sdk"]["version"] == manifest["dotnet"]["sdk"]
    assert f"FROM {manifest['dotnet']['runtimeImage']} AS base" in dotnet_dockerfile
    assert f"FROM {manifest['dotnet']['sdkImage']} AS build" in dotnet_dockerfile
    assert f"FROM {manifest['python']['runtimeImage']} AS base" in python_dockerfile


def test_apim_parameters_publish_the_pinned_runtime_versions() -> None:
    manifest = runtime_manifest()
    parameters = (APIM_ROOT / "main.prod.bicepparam").read_text(encoding="utf-8")

    assert (
        f"param dotnetRuntimeVersion = '{manifest['dotnet']['runtime']}'" in parameters
    )
    assert (
        f"param pythonRuntimeVersion = '{manifest['python']['runtime']}'" in parameters
    )
    assert f"param apiVersion = '{manifest['apiManagement']['apiVersion']}'" in parameters
    assert "param unifiedBackendUrl = 'https://api-origin.korenet.cloud'" in parameters
    assert "param v13BackendUrl = 'https://v13api.korenet.cloud'" in parameters
    assert "param v13ApiPath = 'v13'" in parameters
    assert "param appInsightsName = 'korenetai'" in parameters


def test_apim_origin_is_bound_to_the_unified_gateway_ingress() -> None:
    values = yaml.safe_load((KORENET_API_CHART / "values.yaml").read_text("utf-8"))
    api_origin = (values["ingress"] | {}).get("apiOrigin") or {}
    hosts = {entry["host"]: entry["paths"] for entry in values["ingress"]["hosts"]}
    tls_hosts = {host for entry in values["ingress"]["tls"] for host in entry.get("hosts", [])}
    origin_template = (
        KORENET_API_CHART / "templates" / "ingress-api-origin.yaml"
    ).read_text("utf-8")

    # api-origin.korenet.cloud is claimed exclusively by the dedicated
    # pass-through ingress (sole claimant for APIM backend + optional IP
    # allowlist); it must not also appear on the shared fanout host list.
    assert "api-origin.korenet.cloud" not in hosts
    umbrella = yaml.safe_load(
        (KORENET_API_CHART.parent.parent / "values-adopt.yaml").read_text("utf-8")
    )
    adopt_origin = ((umbrella.get("korenet-api") or {}).get("ingress") or {}).get(
        "apiOrigin"
    ) or {}
    assert api_origin.get("host", "api-origin.korenet.cloud") == (
        "api-origin.korenet.cloud"
    )
    assert adopt_origin.get("enabled") is True
    assert "wildcardcloudcert-fullchain" in origin_template
    assert 'path: /' in origin_template
    assert 'pathType: Prefix' in origin_template
    assert "whitelist-source-range" in origin_template
    assert 'name: {{ include "korenet-api.fullname" . }}-api-origin' in origin_template
    assert (
        "number: {{ $.Values.ingress.backend.service.port.number | default 8080 }}"
        in origin_template
    )


def test_apim_template_is_versioned_identity_enabled_and_validation_only() -> None:
    manifest = runtime_manifest()
    template = (APIM_ROOT / "main.bicep").read_text(encoding="utf-8")

    assert "Microsoft.ApiManagement/service@2024-05-01" in template
    assert "type: 'SystemAssigned'" in template
    assert "versioningScheme: 'Segment'" in template
    assert "subscriptionRequired: false" in template
    assert "value: apiPolicyXml" in template
    assert "Microsoft.ApiManagement/service/loggers@2024-05-01" in template
    assert "Microsoft.ApiManagement/service/apis/diagnostics@2024-05-01" in template
    assert "alwaysLog: 'allErrors'" in template
    assert "logClientIp: false" in template
    assert manifest["apiManagement"]["backend"] in (
        APIM_ROOT / "README.md"
    ).read_text(encoding="utf-8")
    assert manifest["apiManagement"]["liveDeploymentBlocked"] is True
    assert any(
        "error relay" in blocker
        for blocker in manifest["apiManagement"]["blockers"]
    )
    assert "az deployment" not in template


def test_apim_defines_all_http_wildcard_methods() -> None:
    template = (APIM_ROOT / "main.bicep").read_text(encoding="utf-8")
    method_block = re.search(
        r"var operationMethods = \[(?P<body>.*?)\]", template, flags=re.DOTALL
    )

    assert method_block is not None
    methods = set(re.findall(r"'([A-Z]+)'", method_block.group("body")))
    assert methods == {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"}
    assert "urlTemplate: '/*'" in template


def test_apim_exposes_v13_as_a_separate_fail_closed_api() -> None:
    manifest = runtime_manifest()["apiManagement"]["v13"]
    template = (APIM_ROOT / "main.bicep").read_text(encoding="utf-8")

    assert manifest == {
        "path": "/v13",
        "backend": "https://v13api.korenet.cloud",
        "backendPrefix": "/api/v13",
        "settlementAuthority": False,
    }
    assert "name: 'korenet-v13'" in template
    assert "displayName: 'KoreNet v13 API'" in template
    assert "name: 'korenet-v13-backend-url'" in template
    assert "value: v13ApiPolicyXml" in template
    assert "{{korenet-v13-backend-url}}" in template
    assert 'rewrite-uri template="@(&quot;/api/v13&quot;' in template
    assert "Microsoft.ApiManagement/service/apis/diagnostics@2024-05-01" in template
    assert "settles funds directly" in template


def test_apim_policy_is_well_formed_and_fail_closed() -> None:
    template = (APIM_ROOT / "main.bicep").read_text(encoding="utf-8")
    policy_match = re.search(
        r"var apiPolicyXml = '''(?P<policy>.*?)'''", template, flags=re.DOTALL
    )

    assert policy_match is not None
    policy_text = policy_match.group("policy").strip()
    root = ET.fromstring(policy_text)

    assert root.tag == "policies"
    assert root.find("./inbound/choose/otherwise/validate-jwt") is not None
    assert root.find("./inbound/set-backend-service") is not None
    assert root.find("./backend/forward-request") is not None
    assert "require-signed-tokens=\"true\"" in policy_text
    assert "require-expiration-time=\"true\"" in policy_text
    assert "{{korenet-unified-backend-url}}" in policy_text
    assert "{{korenet-dotnet-runtime-version}}" in policy_text
    assert "{{korenet-python-runtime-version}}" in policy_text
    assert "clientSecret" not in policy_text
    assert "subscription-key" not in policy_text


def test_power_automate_contract_remains_blocked_until_async_backend_exists() -> None:
    contract = json.loads(
        (
            REPO
            / "config"
            / "power-automate"
            / "korenet-approval-tools"
            / "solution-contract.json"
        ).read_text(encoding="utf-8")
    )
    runbook = yaml.safe_load(
        (
            REPO
            / "config"
            / "runbooks"
            / "RB-TEAMS-APPROVALS-PREREQUISITES-001.yaml"
        ).read_text(encoding="utf-8")
    )["spec"]

    assert contract["deploymentPosture"]["liveDeploymentBlocked"] is True
    assert runbook["registered"] is False
    assert runbook["executable"] is False
    assert runbook["implementation"]["dispatcherBound"] is False


def test_deployment_runbook_records_approvals_and_is_source_registered() -> None:
    runbook = yaml.safe_load(DEPLOY_RUNBOOK.read_text(encoding="utf-8"))["spec"]
    decisions = runbook["operatorDecisions"]

    assert runbook["registered"] is True
    assert runbook["executable"] is True
    assert runbook["dispatcherBound"] is True
    assert runbook["confirmationPhraseStatus"] == "REQUIRED_AT_RUNTIME"
    assert decisions["backendOrigin"] == {
        "value": "https://api-origin.korenet.cloud",
        "approved": True,
    }
    assert decisions["apiManagement"]["name"] == "apim-korenet-prod"
    assert decisions["apiManagement"]["sku"] == "StandardV2"
    assert decisions["diagnostics"]["name"] == "korenetai"
    assert decisions["managedIdentityErrorRelay"]["approved"] is True
    assert decisions["deploymentRunbookId"]["value"] == "RB-DEPLOY-001"
