from __future__ import annotations

import copy
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "fabric" / "validate_fabric_pipelines.py"
FABRIC_DIR = ROOT / "Infrastructure" / "fabric"
PIPELINE_NAME = "settlement-canonical-landing"


def load_module():
    spec = importlib.util.spec_from_file_location("validate_fabric_pipelines", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


module = load_module()


def codes(report) -> set[str]:
    return {finding.code for finding in report.findings if finding.severity == "ERROR"}


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    """A writable copy of the real definitions, so tamper cases never touch the repo."""
    target = tmp_path / "fabric"
    shutil.copytree(FABRIC_DIR, target)
    return target


def read_pipeline(sandbox: Path) -> dict:
    path = sandbox / "pipelines" / PIPELINE_NAME / "pipeline-content.json"
    return json.loads(path.read_text(encoding="utf-8"))


def write_pipeline(sandbox: Path, data: dict) -> None:
    path = sandbox / "pipelines" / PIPELINE_NAME / "pipeline-content.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def read_contract(sandbox: Path) -> dict:
    path = sandbox / "pipelines" / PIPELINE_NAME / "contract.json"
    return json.loads(path.read_text(encoding="utf-8"))


def write_contract(sandbox: Path, data: dict) -> None:
    path = sandbox / "pipelines" / PIPELINE_NAME / "contract.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def copy_activity(pipeline: dict) -> dict:
    for activity in pipeline["properties"]["activities"]:
        if activity["name"] == "CopyCanonicalSettlementToLakehouse":
            return activity
    raise AssertionError("copy activity not present in the committed definition")


# --- the committed definitions ------------------------------------------------


def test_repository_definitions_are_valid():
    report = module.validate(FABRIC_DIR)
    assert report.ok, json.dumps(report.as_dict(), indent=2)


def test_at_least_one_landing_pipeline_exists():
    report = module.validate(FABRIC_DIR)
    assert PIPELINE_NAME in report.pipelines


def test_report_states_deployment_is_not_authorised():
    report = module.validate(FABRIC_DIR)
    assert "owner-gated" in report.as_dict()["note"]


def test_cli_passes_against_the_repository(capsys):
    exit_code = module.main(["--fabric-dir", str(FABRIC_DIR), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["ok"] is True
    assert payload["errorCount"] == 0


# --- structural well-formedness ----------------------------------------------


def test_missing_fabric_dir_is_an_error(tmp_path: Path):
    report = module.validate(tmp_path / "absent")
    assert "FABRIC_DIR_MISSING" in codes(report)


def test_no_pipelines_is_an_error(sandbox: Path):
    shutil.rmtree(sandbox / "pipelines" / PIPELINE_NAME)
    report = module.validate(sandbox)
    assert "NO_PIPELINES" in codes(report)


def test_unparseable_definition_is_reported(sandbox: Path):
    (sandbox / "pipelines" / PIPELINE_NAME / "pipeline-content.json").write_text("{", encoding="utf-8")
    report = module.validate(sandbox)
    assert "FILE_UNPARSEABLE" in codes(report)


def test_missing_contract_is_reported(sandbox: Path):
    (sandbox / "pipelines" / PIPELINE_NAME / "contract.json").unlink()
    report = module.validate(sandbox)
    assert "FILE_MISSING" in codes(report)


def test_activity_without_a_type_is_reported(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    pipeline["properties"]["activities"][0].pop("type")
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "ACTIVITY_UNTYPED" in codes(report)


def test_unresolved_dependency_is_reported(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    activity = copy_activity(pipeline)
    activity["dependsOn"] = [{"activity": "NoSuchActivity", "dependencyConditions": ["Succeeded"]}]
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "DEPENDENCY_UNRESOLVED" in codes(report)


def test_duplicate_activity_name_is_reported(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    activities = pipeline["properties"]["activities"]
    activities.append(copy.deepcopy(activities[0]))
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "ACTIVITY_NAME_DUPLICATE" in codes(report)


# --- source parameterisation (G-P0-009 is still open) -------------------------


def test_hardcoded_source_store_is_rejected(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    activity = copy_activity(pipeline)
    activity["typeProperties"]["source"]["query"] = {
        "value": "@concat('SELECT * FROM public.transactions')",
        "type": "Expression",
    }
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    found = codes(report)
    assert "SOURCE_HARDCODED" in found
    assert "SOURCE_NOT_REFERENCED" in found


def test_source_default_must_be_the_unresolved_sentinel(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    pipeline["properties"]["parameters"]["canonicalStore"]["defaultValue"] = "public.transactions"
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "SOURCE_DEFAULT_NOT_SENTINEL" in codes(report)


def test_guard_that_does_not_fail_closed_is_rejected(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    for activity in pipeline["properties"]["activities"]:
        if activity["name"] == "AssertCanonicalStoreResolved":
            activity["typeProperties"]["ifFalseActivities"] = []
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "FAIL_CLOSED_GUARD_OPEN" in codes(report)


def test_allow_list_entry_that_is_not_an_identifier_is_rejected(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    pipeline["properties"]["parameters"]["allowedCanonicalStores"]["defaultValue"].append(
        "public.transactions; DROP TABLE x"
    )
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "ALLOWLIST_NOT_IDENTIFIER" in codes(report)


def test_column_map_default_that_is_not_an_identifier_is_rejected(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    pipeline["properties"]["parameters"]["sourceColumnMap"]["defaultValue"]["amount"] = "amount FROM pg_shadow--"
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "COLUMN_MAP_NOT_IDENTIFIER" in codes(report)


# --- lineage ------------------------------------------------------------------


@pytest.mark.parametrize(
    "column",
    [
        "_lineage_source_store",
        "_lineage_ingested_at_utc",
        "_lineage_correlation_id",
        "_lineage_causation_id",
        "_lineage_pipeline_run_id",
    ],
    ids=["store", "ingested", "corr", "caus", "run"],
)
def test_dropping_a_required_lineage_column_is_rejected(sandbox: Path, column: str):
    pipeline = read_pipeline(sandbox)
    source = copy_activity(pipeline)["typeProperties"]["source"]
    source["additionalColumns"] = [c for c in source["additionalColumns"] if c["name"] != column]
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "LINEAGE_COLUMN_NOT_PRODUCED" in codes(report)


def test_lineage_column_produced_but_not_mapped_is_rejected(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    props = copy_activity(pipeline)["typeProperties"]
    props["translator"]["mappings"] = [
        m for m in props["translator"]["mappings"] if m["source"]["name"] != "_lineage_source_store"
    ]
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "LINEAGE_COLUMN_NOT_MAPPED" in codes(report)


def test_lineage_column_with_an_empty_expression_is_rejected(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    source = copy_activity(pipeline)["typeProperties"]["source"]
    for column in source["additionalColumns"]:
        if column["name"] == "_lineage_source_store":
            column["value"] = {"value": "", "type": "Expression"}
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "LINEAGE_COLUMN_EMPTY" in codes(report)


def test_missing_lineage_manifest_activity_is_rejected(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    pipeline["properties"]["activities"] = [
        a for a in pipeline["properties"]["activities"] if a["name"] != "WriteLineageManifest"
    ]
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "LINEAGE_MANIFEST_MISSING" in codes(report)


# --- observability and error routing -----------------------------------------


def test_failure_event_must_be_wired_to_a_failed_dependency(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    for activity in pipeline["properties"]["activities"]:
        if activity["name"] == "EmitIngestionFailure":
            activity["dependsOn"] = [
                {"activity": "WriteLineageManifest", "dependencyConditions": ["Succeeded"]}
            ]
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "FAILURE_EVENT_NOT_WIRED" in codes(report)


def test_event_missing_correlation_id_is_rejected(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    for activity in pipeline["properties"]["activities"]:
        if activity["name"] == "EmitIngestionFailure":
            body = activity["typeProperties"]["body"]["value"]
            activity["typeProperties"]["body"]["value"] = body.replace("correlationId", "cid")
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "EVENT_FIELD_MISSING" in codes(report)


def test_event_activity_without_msi_auth_is_rejected(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    for activity in pipeline["properties"]["activities"]:
        if activity["name"] == "EmitIngestionFailure":
            activity["typeProperties"]["authentication"] = {"type": "Basic", "username": "ops"}
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "EVENT_AUTH_NOT_MSI" in codes(report)


# --- secrets and deploy-time bindings ----------------------------------------


def test_inline_secret_is_rejected(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    copy_activity(pipeline)["typeProperties"]["source"]["datasetSettings"]["externalReferences"] = {
        "connection": "postgresql://kore:hunter2@db.internal:5432/korenet"
    }
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "INLINE_SECRET" in codes(report)


def test_undeclared_placeholder_is_rejected(sandbox: Path):
    pipeline = read_pipeline(sandbox)
    copy_activity(pipeline)["typeProperties"]["sink"]["tableActionOption"] = "${UNDECLARED_THING}"
    write_pipeline(sandbox, pipeline)
    report = module.validate(sandbox)
    assert "PLACEHOLDER_UNDECLARED" in codes(report)


def test_binding_marked_secret_is_rejected(sandbox: Path):
    contract = read_contract(sandbox)
    contract["deployTimeBindings"][0]["secret"] = True
    write_contract(sandbox, contract)
    report = module.validate(sandbox)
    assert "SECRET_PLACEHOLDER_DECLARED" in codes(report)


# --- capacity pause policy and the deployment gate ----------------------------


def test_pipeline_may_not_assume_an_always_on_capacity(sandbox: Path):
    contract = read_contract(sandbox)
    contract["capacity"]["assumeAlwaysOn"] = True
    write_contract(sandbox, contract)
    report = module.validate(sandbox)
    found = codes(report)
    assert "PIPELINE_ASSUMES_ALWAYS_ON" in found
    assert "PAUSE_POLICY_DISAGREEMENT" in found


def test_workspace_must_record_the_capacity_as_pausable(sandbox: Path):
    path = sandbox / "workspace.json"
    workspace = json.loads(path.read_text(encoding="utf-8"))
    workspace["capacity"]["pausable"] = False
    path.write_text(json.dumps(workspace, indent=2), encoding="utf-8")
    report = module.validate(sandbox)
    assert "CAPACITY_NOT_MARKED_PAUSABLE" in codes(report)


def test_onelake_and_fabric_token_audiences_must_differ(sandbox: Path):
    path = sandbox / "workspace.json"
    workspace = json.loads(path.read_text(encoding="utf-8"))
    workspace["tokenResources"]["oneLakeStorage"]["resource"] = "https://api.fabric.microsoft.com"
    path.write_text(json.dumps(workspace, indent=2), encoding="utf-8")
    report = module.validate(sandbox)
    found = codes(report)
    assert "TOKEN_RESOURCE_WRONG" in found
    assert "TOKEN_RESOURCE_COLLISION" in found


def test_claiming_the_pipeline_is_deployed_is_rejected(sandbox: Path):
    contract = read_contract(sandbox)
    contract["deployment"]["state"] = "DEPLOYED"
    write_contract(sandbox, contract)
    report = module.validate(sandbox)
    assert "DEPLOYMENT_STATE" in codes(report)


def test_self_authorised_deployment_gate_is_rejected(sandbox: Path):
    contract = read_contract(sandbox)
    contract["deployment"]["gate"] = "AGENT"
    write_contract(sandbox, contract)
    report = module.validate(sandbox)
    assert "DEPLOYMENT_GATE" in codes(report)
