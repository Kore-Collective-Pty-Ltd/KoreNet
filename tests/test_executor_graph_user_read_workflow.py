from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "executor-graph-user-read-bootstrap.yml"
SCRIPT = ROOT / "Scripts" / "rb_executor_graph_user_read_bootstrap_001.py"
SPEC = ROOT / "config" / "runbooks" / "RB-EXECUTOR-GRAPH-USER-READ-BOOTSTRAP-001.yaml"


def test_workflow_is_dispatch_only_and_source_bound():
    text = WORKFLOW.read_text(encoding="utf-8")
    parsed = yaml.safe_load(text)

    assert "workflow_dispatch" in parsed[True]
    assert "sourceSha" in parsed[True]["workflow_dispatch"]["inputs"]
    assert "scriptSha256" in parsed[True]["workflow_dispatch"]["inputs"]
    assert 'test "${GITHUB_SHA}" = "${SOURCE_SHA}"' in text
    assert 'test "$(git rev-parse HEAD)" = "${SOURCE_SHA}"' in text
    assert "git fetch origin main" not in text
    assert "SOURCE_OR_CONFIRMATION_VALIDATION_FAILED" in text
    assert "sha256sum" in text
    assert "PNR_PREFLIGHT_DISABLED: 'false'" in text
    assert "EXPECTED_RUNNER_PATTERN: '^(Bryan(-[0-9]+)?|FX-[0-9]+)$'" in text
    assert "startsWith(runner.name, 'Bryan')" in text
    assert "startsWith(runner.name, 'FX-')" in text


def test_workflow_actions_are_commit_pinned_and_credentials_are_not_persisted():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "actions/checkout@11d5960a326750d5838078e36cf38b85af677262" in text
    assert "azure/login@7184910d9eb2b1c5e48f7073824a90609bb9b6d6" in text
    assert "azure/use-kubelogin@76597ae0fcbaace21b05e13a2cbf8daee2c6e820" in text
    assert "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02" in text
    assert "persist-credentials: false" in text


def test_spec_and_script_fix_one_principal_and_one_read_role():
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    script = SCRIPT.read_text(encoding="utf-8")

    assert (
        spec["target"]["executorServicePrincipalObjectId"]
        == "ae94bf14-03c8-40d9-ad82-8c3cbb2b310f"
    )
    assert spec["target"]["graphRole"] == "User.Read.All"
    assert spec["target"]["graphRoleId"] == "df021288-bdef-4463-88db-98f22de89214"
    assert 'GRAPH_ROLE_VALUE = "User.Read.All"' in script
    assert 'GRAPH_ROLE_ID = "df021288-bdef-4463-88db-98f22de89214"' in script


def test_contract_contains_no_broad_write_or_ownership_grant():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    script = SCRIPT.read_text(encoding="utf-8")
    combined = workflow + script

    assert "Application.ReadWrite.All" not in combined
    assert "Application.ReadWrite.OwnedBy" not in combined
    assert "Directory.ReadWrite.All" not in combined
    assert "User.ReadWrite.All" not in combined
    assert "/owners" not in combined


def test_receipts_and_failure_routing_are_mandatory():
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "if: always()" in text
    assert "retention-days: 90" in text
    assert "korenet-infrastructure-errors" in text
    assert "TEAMS_WEBHOOK_URL" in text
    assert "EXECUTOR_GRAPH_USER_READ_BOOTSTRAP_FAILED" in text
