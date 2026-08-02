from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
WORKFLOW = REPO / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"


def test_rollout_requires_pnr_before_azure_or_kubernetes_mutation() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["rollout"]["steps"]
    names = [step.get("name", step.get("uses", "")) for step in steps]
    pnr_index = names.index("Verify PNR armed and kill-switch clear")
    azure_index = names.index("Azure login (OIDC)")
    rollout_index = names.index("Roll out and verify registered Vector Zulu preflight")
    pnr = steps[pnr_index]

    assert pnr_index < azure_index < rollout_index
    assert pnr["env"]["PNR_PREFLIGHT_URL"] == "https://pnr.korenet.cloud"
    assert pnr["env"]["PNR_PREFLIGHT_TOKEN"] == "${{ secrets.JWT_BEARER }}"
    assert pnr["env"]["PNR_PREFLIGHT_DISABLED"] == "false"
    assert 'test -n "${PNR_PREFLIGHT_TOKEN}"' in pnr["run"]
    assert "check_pnr_preflight" in pnr["run"]
    assert 'result.get("allowed") is True' in pnr["run"]
    assert "killSwitchArmed" in pnr["run"]
