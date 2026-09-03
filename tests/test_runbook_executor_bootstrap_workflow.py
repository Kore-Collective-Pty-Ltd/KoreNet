from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
WORKFLOW = REPO / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"


def test_rollout_isolates_azure_cli_state_for_the_entire_job() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))

    assert workflow["env"]["AZURE_CONFIG_DIR"] == "/tmp/azcli-${{ github.run_id }}"


def test_rollout_uses_live_masked_token_and_requires_pnr_before_mutation() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["rollout"]["steps"]
    names = [step.get("name", step.get("uses", "")) for step in steps]
    pnr_index = names.index("Verify PNR armed and kill-switch clear")
    azure_index = names.index("Azure login (OIDC)")
    credentials_index = names.index("Get AKS credentials")
    rbac_index = names.index("Apply and verify detached self-rollout RBAC")
    rollout_index = names.index("Roll out and verify registered Vector Zulu preflight")
    pnr = steps[pnr_index]

    assert azure_index < credentials_index < pnr_index < rbac_index < rollout_index
    assert pnr["env"]["PNR_PREFLIGHT_URL"] == "http://127.0.0.1:28080"
    assert pnr["env"]["PNR_PREFLIGHT_DISABLED"] == "false"
    assert "${{ secrets.JWT_BEARER }}" not in pnr["run"]
    assert "port-forward service/koreops-pnr 28080:8080" in pnr["run"]
    assert "PNR_PORT_FORWARD_PID=$!" in pnr["run"]
    assert "trap cleanup_pnr_port_forward EXIT" in pnr["run"]
    assert "kill -0" in pnr["run"]
    assert "get secret pnr-ops-auth" in pnr["run"]
    assert "{.data.SENTINEL_BEARER}" in pnr["run"]
    assert "{.data.JWT_BEARER}" not in pnr["run"]
    assert 'test -n "${PNR_PREFLIGHT_TOKEN}"' in pnr["run"]
    assert 'echo "::add-mask::${PNR_PREFLIGHT_TOKEN}"' in pnr["run"]
    assert "export PNR_PREFLIGHT_TOKEN" in pnr["run"]
    assert "check_pnr_preflight" in pnr["run"]
    assert 'result.get("allowed") is True' in pnr["run"]
    assert "killSwitchArmed" in pnr["run"]


def test_portforward_rbac_uses_kubectl_subresource_syntax() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "auth can-i create pods --subresource=portforward" in workflow
    assert "auth can-i create pods/portforward" not in workflow
