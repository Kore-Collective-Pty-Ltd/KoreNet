"""Tests for the fail-closed external General Benjii enrollment gate."""

import copy
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "general_benjii_federation_adapter.py"
spec = importlib.util.spec_from_file_location("benjii_adapter", SCRIPT)
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)

REGISTRY = adapter.load(ROOT / "config" / "supernodes" / "supernode-registry.v1.yaml")


@pytest.fixture()
def record():
    return adapter.load(adapter.DEFAULT_ENROLLMENT)


def _fact(value):
    return {"value": value, "authority": "OPERATOR", "evidenceRef": "op-letter-1"}


def _federated(record, endpoint="https://agents.example-operator.com/v1"):
    ext = record["externalSystem"]
    for name in adapter.EXTERNAL_FIELDS:
        ext[name] = _fact(f"{name}-value")
    ext["apiEndpoint"] = _fact(endpoint)
    ext["protocol"] = _fact("A2A")
    ext["permittedActions"] = _fact(["question_answer", "knowledge_search"])
    ext["credentialKeyVaultSecretName"] = _fact("general-benjii-external-client")
    for n in range(1, 7):
        record["verificationLevels"][n] = {"status": "MET", "evidenceRef": f"ev-{n}"}
    record["status"] = "FEDERATED"
    record["activation"] = {"requested": True, "ownerApprovalRef": "owner-approval-1"}
    return record


def _registry_at(level):
    registry = copy.deepcopy(REGISTRY)
    node = next(
        n for n in registry["nodes"] if n["id"] == "SN-AI-GENERAL-BENJII-EXTERNAL"
    )
    node["externalIdentity"]["level"] = level
    return registry


def test_committed_enrollment_is_valid_and_consistent_with_registry(record):
    assert adapter.validate(record, REGISTRY) == []
    assert adapter.achieved_level(record) == 0
    assert record["status"] == "NOT_VERIFIED"


def test_committed_enrollment_refuses_activation(record):
    decision = adapter.activation_decision(record, REGISTRY)
    assert decision["allowed"] is False
    assert decision["memoryAllowed"] is False
    assert any("level 0" in r for r in decision["reasons"])


def test_no_examined_route_is_claimed_external(record):
    classes = {r["classification"] for r in record["candidateRoutes"]}
    assert classes == {"INTERNAL_NOT_EXTERNAL"}
    hosts = {r["host"] for r in record["candidateRoutes"]}
    assert {"benjiimirror.korenet.cloud", "benjii-prime.korenet.cloud"} <= hosts


def test_registry_external_node_points_at_enrollment():
    node = next(
        n for n in REGISTRY["nodes"] if n["id"] == "SN-AI-GENERAL-BENJII-EXTERNAL"
    )
    assert node["externalIdentity"]["verified"] is False
    assert node["externalIdentity"]["enrollment"] == (
        "config/federation/general-benjii-external-enrollment.v1.yaml"
    )


@pytest.mark.parametrize(
    "host",
    [
        "benjiimirror.korenet.cloud",
        "anything.korenet.cloud",
        "koreai-integration.korenet.svc",
        "koreai-integration.korenet.svc.cluster.local",
        "localhost",
        "10.0.0.4",
        "intranet",
    ],
)
def test_internal_hosts_cannot_be_the_external_endpoint(host):
    assert adapter.is_internal_host(host)
    assert adapter.endpoint_errors(f"https://{host}/v1")


def test_external_https_endpoint_accepted():
    assert not adapter.is_internal_host("agents.example-operator.com")
    assert adapter.endpoint_errors("https://agents.example-operator.com/v1") == []
    assert adapter.endpoint_errors("http://agents.example-operator.com/v1")
    assert adapter.endpoint_errors("https://u:p@agents.example-operator.com/v1")


def test_fully_evidenced_enrollment_allows_activation(record):
    rec = _federated(record)
    assert adapter.validate(rec, _registry_at(6)) == []
    decision = adapter.activation_decision(rec, _registry_at(6))
    assert decision["allowed"] is True
    assert decision["level"] == 6
    assert decision["memoryAllowed"] is False


def test_memory_needs_level_seven(record):
    rec = _federated(record)
    rec["verificationLevels"][7] = {"status": "MET", "evidenceRef": "ev-7"}
    assert adapter.activation_decision(rec, _registry_at(7))["memoryAllowed"] is True


def test_internal_relay_endpoint_blocks_activation(record):
    rec = _federated(record, endpoint="https://benjiimirror.korenet.cloud/api")
    decision = adapter.activation_decision(rec)
    assert decision["allowed"] is False
    assert any("inside KoreNet's estate" in e for e in decision["errors"])


def test_internally_asserted_facts_are_rejected(record):
    rec = _federated(record)
    rec["externalSystem"]["agentId"]["authority"] = "INTERNAL"
    assert any("authority OPERATOR" in e for e in adapter.validate(rec))


def test_level_skipping_is_rejected(record):
    rec = copy.deepcopy(record)
    rec["verificationLevels"][5] = {"status": "MET", "evidenceRef": "x"}
    errors = adapter.validate(rec)
    assert any("lower levels" in e for e in errors)
    assert adapter.achieved_level(rec) == 0


def test_status_cannot_outrun_evidence(record):
    rec = copy.deepcopy(record)
    rec["status"] = "FEDERATED"
    assert any("requires level 6" in e for e in adapter.validate(rec))


def test_activation_without_owner_approval_refused(record):
    rec = _federated(record)
    rec["activation"] = {"requested": True, "ownerApprovalRef": None}
    decision = adapter.activation_decision(rec)
    assert decision["allowed"] is False
    assert "no owner approval reference" in decision["reasons"]


@pytest.mark.parametrize(
    "action", ["payment_initiation", "settle", "ledger_write", "vault_transfer"]
)
def test_financial_actions_never_permitted(record, action):
    rec = _federated(record)
    rec["externalSystem"]["permittedActions"] = _fact(["question_answer", action])
    assert any("rule XX.12" in e for e in adapter.validate(rec))


def test_verified_external_route_needs_level_six(record):
    rec = copy.deepcopy(record)
    rec["candidateRoutes"][0]["classification"] = "VERIFIED_EXTERNAL_ROUTE"
    assert any("VERIFIED_EXTERNAL_ROUTE requires" in e for e in adapter.validate(rec))


def test_secret_value_is_not_a_key_vault_name(record):
    rec = _federated(record)
    rec["externalSystem"]["credentialKeyVaultSecretName"] = _fact("abc/def+ghi==")
    assert any("Key Vault secret name" in e for e in adapter.validate(rec))


def test_registry_level_drift_detected(record):
    registry = copy.deepcopy(REGISTRY)
    node = next(
        n for n in registry["nodes"] if n["id"] == "SN-AI-GENERAL-BENJII-EXTERNAL"
    )
    node["externalIdentity"]["level"] = 4
    assert any(
        "externalIdentity.level=4" in e for e in adapter.validate(record, registry)
    )


def test_cli_check_and_require_active(capsys):
    assert adapter.main(["--check"]) == 0
    assert adapter.main(["--require-active"]) == 3
    assert '"allowed": false' in capsys.readouterr().out


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r.__setitem__("externalSystem", "oops"),
        lambda r: r.__setitem__("verificationLevels", "oops"),
        lambda r: r["verificationLevels"].__setitem__("x", {"status": "MET"}),
        lambda r: r["verificationLevels"].__setitem__(3, "MET"),
        lambda r: r.__setitem__("candidateRoutes", ["oops"]),
        lambda r: r.__setitem__("blockers", "oops"),
    ],
)
def test_malformed_records_report_errors_instead_of_crashing(record, mutate):
    rec = copy.deepcopy(record)
    mutate(rec)
    assert adapter.validate(rec)
    data = adapter.report(rec, REGISTRY)
    assert data["errors"]
    assert data["activation"]["allowed"] is False


@pytest.mark.parametrize("requested", ["false", "true", 1, "yes"])
def test_activation_requested_must_be_boolean_true(record, requested):
    rec = _federated(record)
    rec["activation"]["requested"] = requested
    decision = adapter.activation_decision(rec, _registry_at(6))
    assert decision["allowed"] is False
    assert any("must be a boolean" in e for e in decision["errors"])


def test_activation_refused_without_registry_cross_check(record):
    rec = _federated(record)
    decision = adapter.activation_decision(rec)
    assert decision["allowed"] is False
    assert any("registry" in r for r in decision["reasons"])


def test_cli_missing_registry_fails_closed(tmp_path, record):
    import yaml

    path = tmp_path / "enrollment.yaml"
    path.write_text(yaml.safe_dump(_federated(record)))
    missing = tmp_path / "missing.yaml"
    assert (
        adapter.main(["--enrollment", str(path), "--registry", str(missing), "--check"])
        == 1
    )
    assert (
        adapter.main(
            ["--enrollment", str(path), "--registry", str(missing), "--require-active"]
        )
        == 3
    )


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://[broken/v1",
        "https://agents.example-operator.com:bad/v1",
        "https://agents.example-operator.com:99999/v1",
        "https://agents.example-operator.com/v1#fragment",
        "https://agents.example-operator.com/\tpath",
        "https://@agents.example-operator.com/v1",
    ],
)
def test_malformed_endpoint_fails_closed(record, endpoint):
    rec = _federated(record, endpoint=endpoint)
    decision = adapter.activation_decision(rec, _registry_at(6))
    assert decision["allowed"] is False
    assert decision["errors"]


def test_malformed_protocol_fails_closed(record):
    rec = _federated(record)
    rec["externalSystem"]["protocol"] = _fact(["A2A"])
    decision = adapter.activation_decision(rec, _registry_at(6))
    assert decision["allowed"] is False
    assert decision["errors"]
