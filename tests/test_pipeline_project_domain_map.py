import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOMAIN_MAP = ROOT / "config" / "pipeline-project-domain-map.yaml"
M365_PAYLOAD = ROOT / "config" / "pipeline-project-m365.json"
KOREBANK_RELEASE = (
    ROOT / "config" / "releases" / "korebank-uma-kma-korechain-payroll.v1.yaml"
)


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
    topology = payload["operationalTopology"]
    assert [item["domain"] for item in topology] == payload["domains"]
    assert len({item["trunkId"] for item in topology}) == len(payload["domains"])
    assert all(
        item["datasource"]
        == {
            "sourceRef": "config/pipeline-project-m365.json",
            "recordPath": f"domains.{item['domain']}",
        }
        for item in topology
    )


def test_korebank_pipeline_project_ownership_matches_payroll_release() -> None:
    domain_map = yaml.safe_load(DOMAIN_MAP.read_text(encoding="utf-8"))
    release = yaml.safe_load(KOREBANK_RELEASE.read_text(encoding="utf-8"))
    expected_domains = {"CRM", "KCM1", "KCM2", "Trading", "NCD"}

    assert set(domain_map["ownership"]["KoreBank"]) == expected_domains
    assert (
        set(domain_map["packages"]["payroll_website_korebank_cloud"]["owningDomains"])
        == expected_domains
    )
    assert release["system"] == "korebank.korenet.cloud"
    assert release["deploymentStatus"] == "NOT_DEPLOYED"
    assert release["runbookBindings"]["releaseRollout"]["runbookId"] == (
        "RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001"
    )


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
    claimed = {key for key, value in payload["verification"].items() if value}
    assert claimed == {"siteVerification"}
    assert set(payload["verificationEvidence"]) == claimed
    assert payload["verificationEvidence"]["siteVerification"]["domains"] == [
        "CRM",
        "SWIFT",
        "Trading",
    ]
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
    assert '"operationalTopology": operational_topology' in app
    assert "load_pipeline_project_operational_topology" in app
    assert (
        openapi["paths"]["/api/v1/pipeline-project"]["get"]["operationId"]
        == "getPipelineProject"
    )


def test_payroll_readiness_dashboard_only_lists_kcm1_and_kcm2_sites() -> None:
    dashboard = (
        ROOT / "frontend" / "src" / "components" / "PayrollReadinessDashboard.tsx"
    ).read_text(encoding="utf-8")

    assert "https://kcm1.korenet.cloud" in dashboard
    assert "https://kcm2.korenet.cloud" in dashboard
    assert "https://trading.korenet.cloud" not in dashboard
    assert "No other site is part of this payroll-readiness dashboard." in dashboard


def test_kcm1_build_uses_isolated_azure_cache() -> None:
    workflow = (ROOT / ".github" / "workflows" / "kcm1-frontend-build.yml").read_text(
        encoding="utf-8"
    )

    steps = yaml.safe_load(workflow)["jobs"]["build"]["steps"]
    cache_index = next(
        index
        for index, step in enumerate(steps)
        if step.get("name") == "Isolate Azure CLI configuration"
    )
    login_index = next(
        index
        for index, step in enumerate(steps)
        if step.get("uses") == "azure/login@v2"
    )
    assert cache_index < login_index
    assert steps[cache_index]["shell"] == "bash"
    setup = steps[cache_index]["run"]
    assert 'AZURE_CONFIG_DIR="${RUNNER_TEMP}/.azure-kcm1-${GITHUB_RUN_ID}"' in setup
    assert 'mkdir -p "${AZURE_CONFIG_DIR}"' in setup
    assert 'chmod 700 "${AZURE_CONFIG_DIR}"' in setup
    assert 'test -w "${AZURE_CONFIG_DIR}"' in setup
    assert 'echo "AZURE_CONFIG_DIR=${AZURE_CONFIG_DIR}" >> "${GITHUB_ENV}"' in setup
