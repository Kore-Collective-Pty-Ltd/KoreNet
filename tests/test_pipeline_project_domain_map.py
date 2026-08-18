from pathlib import Path
import json

import yaml


ROOT = Path(__file__).resolve().parents[1]
DOMAIN_MAP = ROOT / "config" / "pipeline-project-domain-map.yaml"
M365_PAYLOAD = ROOT / "config" / "pipeline-project-m365.json"


def test_pipeline_project_has_eight_core_domains_and_ncd_support() -> None:
    payload = yaml.safe_load(DOMAIN_MAP.read_text(encoding="utf-8"))

    assert payload["coreDomains"] == [
        "CRM",
        "Treasury",
        "SWIFT",
        "KCM1",
        "KCM2",
        "Trading",
        "Fabric",
        "Compliance",
    ]
    assert payload["supportDomains"] == ["NCD"]
    assert payload["domains"] == payload["coreDomains"] + payload["supportDomains"]


def test_pipeline_project_m365_payload_is_packaged_and_callable() -> None:
    payload = json.loads(M365_PAYLOAD.read_text(encoding="utf-8"))
    assert payload["project"] == "PipelineProject"
    assert payload["authority"] == {
        "humanGovernanceRetained": True,
        "aiApprovalAuthority": False,
        "aiBlockingAuthority": False,
        "aiFinancialAuthority": False,
        "aiLegalAuthority": False,
    }
    assert not any(payload["verification"].values())
    assert payload["equipmentFleetFabric"]["architectureReference"] == "VERIFIED"
    assert payload["equipmentFleetFabric"]["inventoryPayload"] == "NOT_VERIFIED"

    dockerfile = (ROOT / "korenet_infrastructure" / "api" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    app = (ROOT / "korenet_infrastructure" / "api" / "app.py").read_text(
        encoding="utf-8"
    )
    openapi = json.loads(
        (
            ROOT
            / "MSTeamsNotification.Module"
            / "TeamsAgentManifests"
            / "korenet-tools-openapi.json"
        ).read_text(encoding="utf-8")
    )

    assert "COPY config/ /app/config/" in dockerfile
    assert '"/api/v1/pipeline-project",' in app
    assert "dependencies=[Depends(agent_plugin_auth_dependency)]" in app
    assert (
        openapi["paths"]["/api/v1/pipeline-project"]["get"]["operationId"]
        == "getPipelineProject"
    )


def test_payroll_readiness_dashboard_only_lists_kcm1_and_kcm2_sites() -> None:
    dashboard = (
        ROOT / "frontend" / "src" / "components" / "PayrollReadinessDashboard.tsx"
    ).read_text(encoding="utf-8")
    app = (ROOT / "frontend" / "src" / "App.tsx").read_text(encoding="utf-8")
    workflow = (
        ROOT / ".github" / "workflows" / "kcm1-frontend-build.yml"
    ).read_text(encoding="utf-8")

    assert "https://kcm1.korenet.cloud" in dashboard
    assert "https://kcm2.korenet.cloud" in dashboard
    assert "https://trading.korenet.cloud" not in dashboard
    assert "https://trading.korenet.cloud" not in app
    assert "grep -q 'trading.korenet.cloud' build/static/js/main.*.js" in workflow
    assert 'AZURE_CONFIG_DIR="${RUNNER_TEMP}/.azure-kcm1-${GITHUB_RUN_ID}"' in workflow
    assert 'echo "AZURE_CONFIG_DIR=${AZURE_CONFIG_DIR}" >> "${GITHUB_ENV}"' in workflow
    assert "No other site is part of this payroll-readiness dashboard." in dashboard
