import base64
import hashlib
import hmac
import json
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

os.environ.setdefault("KORENET_ADMIN_PASSWORD", "test-admin-password")
os.environ.setdefault("KORENET_JWT_SECRET", "test-jwt-secret")
os.environ.setdefault("KORENET_SIGNING_KEY", "test-signing-key-0123456789abcdef")
os.environ.setdefault("KORENET_DEV_VOLATILE", "1")

import pytest
import yaml
from fastapi.testclient import TestClient

from korenet_infrastructure.api import release777_router as release777
from korenet_infrastructure.api.app import create_app

ACTOR = "b4847d85-c1dd-47b0-8dd3-926d0b1b2038"


def _write_registry(root):
    fleet = root / "config" / "fleet"
    fleet.mkdir(parents=True)
    (fleet / "service-inventory.option3.yaml").write_text(
        """
services:
  - key: crm
    host: crm.korenet.cloud
    namespace: crm
  - key: ncd
    host: ncd.korenet.cloud
    namespace: ncd
  - key: wise
    host: wise.korenet.cloud
    namespace: wise
  - key: kcm1
    host: kcm1.korenet.cloud
    namespace: kcm1
  - key: benjii
    host: benjii.korenet.cloud
    namespace: benjii
""",
        encoding="utf-8",
    )
    (fleet / "portal-ecosystem-registry.yaml").write_text(
        """
portals:
  - key: crm
    host: crm.korenet.cloud
    service: crm
  - key: ncd
    host: ncd.korenet.cloud
    service: ncd
  - key: wise
    host: wise.korenet.cloud
    service: wise
  - key: kcm1
    host: kcm1.korenet.cloud
    service: kcm1
  - key: benjii
    host: benjii.korenet.cloud
    service: benjii
""",
        encoding="utf-8",
    )
    (fleet / "sovereign-ecosystem-registry.yaml").write_text(
        "domains: {}\n", encoding="utf-8"
    )


def _write_artifacts(root):
    target = root / "config" / "releases"
    target.mkdir(parents=True)
    for name in release777.EXPECTED_ARTIFACTS:
        if name.endswith(".json"):
            content = json.dumps(
                {"releaseClass": "777", "gate": "evidence", "receipt": "required"}
            )
        elif name.endswith(".example"):
            content = "RELEASE777_MODE=production\n"
        else:
            content = (
                "// release 777 orchestrator handler\n"
                "const verb = 'korenet.777.full.auto';\n"
                "function handleRelease777AdaptiveCardAction() {}\n"
                "const sigHeader = 'x-lick-sig';\n"
                "const actor = 'actorAadId';\n"
                "const errorType = 'application/vnd.microsoft.error';\n"
            )
        (target / name).write_text(content, encoding="utf-8")


def _write_module_evidence(root, *modules, environment="production"):
    receipt_dir = root / "receipts"
    receipt_dir.mkdir(parents=True, exist_ok=True)
    references = {}
    for module in modules:
        relative = f"receipts/{module}-release777-receipt.json"
        (root / relative).write_text(
            json.dumps(
                {
                    "receiptType": "release777-module-evidence",
                    "releaseClass": "777",
                    "module": module,
                    "environment": environment,
                    "status": "PASS",
                    "verification": "test receipt",
                    "correlationId": f"test-{module}-receipt",
                }
            ),
            encoding="utf-8",
        )
        references[module] = {"path": relative}
    return references


def _base_payload(**overrides):
    payload = {
        "verb": "korenet.777.full.auto",
        "projectId": "korenet-777",
        "environment": "production",
        "operation": "validate",
        "modules": "crm,ncd",
        "siteTargets": {
            "crm": "https://crm.korenet.cloud/",
            "ncd": "https://ncd.korenet.cloud/",
        },
        "actorAadId": ACTOR,
        "requireEvidence": True,
        "includeLiveProbes": False,
    }
    payload.update(overrides)
    return payload


def test_release777_health_route_is_registered(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_ADMIN_PASSWORD", "test-admin-password")
    monkeypatch.setenv("KORENET_JWT_SECRET", "test-jwt-secret")

    app = create_app(
        paypack_output_dir=str(tmp_path / "paypacks"),
        docs_output_dir=str(tmp_path / "docs"),
        enable_rail_dispatcher=False,
    )

    with TestClient(app) as client:
        response = client.get("/api/korenet/orchestrator/release777/health")

    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "release777-orchestrator"
    assert body["mode"] == "EVIDENCE_GATED_NO_DIRECT_EXECUTION"
    assert "korenet.777.full.auto" in body["verbs"]
    assert "korenet.sas.transaction.execute" in body["sasVerbs"]


def test_sas_card_contract_exposes_all_four_evidence_gated_actions(
    tmp_path, monkeypatch
):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "config" / "releases"
    target.mkdir(parents=True)
    (target / "777-sovereign-sas-evidencepac-card.v1.json").write_text(
        (root / "config/releases/777-sovereign-sas-evidencepac-card.v1.json").read_text(
            encoding="utf-8"
        ),
        encoding="utf-8",
    )
    evidence = tmp_path / "config" / "evidence"
    evidence.mkdir(parents=True)
    (evidence / "korenet-sas-evidencepac-receipt-dependencies.json").write_text(
        (
            root / "config/evidence/korenet-sas-evidencepac-receipt-dependencies.json"
        ).read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)

    card = release777._load_sas_card()
    assert {
        action["verb"] for action in card["actions"]
    } == release777.SUPPORTED_SAS_VERBS
    assert all(action["type"] == "Action.Execute" for action in card["actions"])


def test_sas_transaction_execute_action_holds_without_signed_receipts_and_never_executes(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)
    evidence_dir = tmp_path / "config" / "evidence"
    evidence_dir.mkdir(parents=True)
    matrix_path = (
        Path(__file__).resolve().parents[1]
        / "config"
        / "evidence"
        / "korenet-sas-evidencepac-receipt-dependencies.json"
    )
    shutil.copyfile(
        matrix_path, evidence_dir / "korenet-sas-evidencepac-receipt-dependencies.json"
    )
    monkeypatch.setattr(
        release777,
        "pnr_preflight",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("PNR must not run when receipt dependencies are missing")
        ),
    )
    monkeypatch.setenv("KORENET_ADMIN_PASSWORD", "test-admin-password")
    monkeypatch.setenv("KORENET_JWT_SECRET", "test-jwt-secret")
    key = base64.b64encode(b"test-release777-lick-key").decode()
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", key)
    payload = {
        "type": "invoke",
        "name": "adaptiveCard/action",
        "value": {
            "actorAadId": ACTOR,
            "action": {
                "type": "Action.Execute",
                "verb": "korenet.sas.transaction.execute",
                "data": {
                    "matrixId": "korenet.sas.evidencepac.receipt-dependencies",
                    "matrixVersion": "1.0.0",
                    "releaseClass": "777",
                    "requireReceiptDependencies": True,
                    "rejectDuplicateTransactions": True,
                    "ambiguousTransferAutoReplay": False,
                    "failClosed": True,
                    "correlationId": str(uuid.uuid4()),
                },
            },
        },
    }
    body = json.dumps(payload, separators=(",", ":")).encode()
    timestamp = str(int(time.time()))
    canonical = json.dumps(json.loads(body), separators=(",", ":"), ensure_ascii=False)
    signature = hmac.new(
        base64.b64decode(key), (canonical + "\n" + timestamp).encode(), hashlib.sha256
    ).hexdigest()
    app = create_app(
        paypack_output_dir=str(tmp_path / "paypacks"),
        docs_output_dir=str(tmp_path / "docs"),
        enable_rail_dispatcher=False,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/korenet/orchestrator/release777/invoke",
            content=body,
            headers={
                "content-type": "application/json",
                "x-lick-sig": signature,
                "x-lick-ts": timestamp,
                "x-lick-variant": "test",
            },
        )

    assert response.status_code == 200
    response_body = response.json()
    assert response_body["statusCode"] == 200
    result = response_body["orchestration"]
    assert result["decision"] == "HOLD"
    assert result["identityGate"]["status"] == "PASS"
    assert result["pnrGate"]["status"] == "NOT_EVALUATED"
    assert result["executionBoundary"]["executed"] is False
    assert result["executionBoundary"]["transactionSubmitted"] is False
    assert result["executionBoundary"]["executionAuthorized"] is False
    assert result["idempotencyKey"]
    assert {
        "FUNCTION_HOLD:korenet.sas.sftp.reconcile",
        "FUNCTION_HOLD:korenet.sas.transaction.verify",
        "FUNCTION_HOLD:korenet.sas.sftp.upload",
        "FUNCTION_HOLD:korenet.sas.remote.verify",
        "FUNCTION_HOLD:korenet.sas.transaction.receipt",
    }.issubset(set(result["blockingReasons"]))


def test_release777_missing_evidence_is_hold_not_pass(tmp_path, monkeypatch):
    _write_registry(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)

    result = release777._evaluate_release777(
        _base_payload(), {"auth_method": "jwt", "user_id": ACTOR}
    )

    assert result["decision"] == "HOLD"
    assert result["executionBoundary"]["executed"] is False
    assert result["executionBoundary"]["noSyntheticPass"] is True
    assert any(
        "777_AUTO_CORRECTION_APPROVAL_GATES.json" in reason
        for reason in result["blockingReasons"]
    )
    assert any(
        "crm: no module-specific" in reason for reason in result["blockingReasons"]
    )


def test_release777_unregistered_targets_are_held(tmp_path, monkeypatch):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)

    result = release777._evaluate_release777(
        _base_payload(
            siteTargets={"rogue": "https://rogue.korenet.cloud/"},
            evidenceReferences=_write_module_evidence(tmp_path, "crm", "ncd"),
        ),
        {"auth_method": "jwt", "user_id": ACTOR},
    )

    assert result["decision"] == "HOLD"
    rogue = next(gate for gate in result["siteGates"] if gate["site"] == "rogue")
    assert rogue["status"] == "HOLD"
    assert rogue["updateEligibility"] == "BLOCKED_UNREGISTERED_TARGET"


def test_release777_rejects_invalid_card_default_operation(tmp_path, monkeypatch):
    _write_registry(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)

    result = release777._evaluate_release777(
        _base_payload(operation="auto_go_live"),
        {"auth_method": "jwt", "user_id": ACTOR},
    )

    assert result["decision"] == "HOLD"
    assert any(
        "auto_go_live" in reason and "not a valid input choice" in reason
        for reason in result["blockingReasons"]
    )


def test_release777_go_live_handoff_never_executes_even_when_evidence_passes(
    tmp_path, monkeypatch
):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)
    monkeypatch.setattr(
        release777,
        "pnr_preflight",
        lambda correlation_id, source=None: {
            "armed": True,
            "killSwitch": "clear",
            "correlationId": correlation_id,
        },
    )
    monkeypatch.setattr(
        release777,
        "_live_probe_evidence",
        lambda site_gates, enabled: [
            {"site": gate["site"], "status": "PASS"} for gate in site_gates
        ],
    )

    result = release777._evaluate_release777(
        _base_payload(
            operation="go_live_handoff",
            evidenceReferences=_write_module_evidence(tmp_path, "crm", "ncd"),
        ),
        {"auth_method": "jwt", "user_id": ACTOR},
    )

    assert result["decision"] == "READY_FOR_RUNBOOK_PROPOSAL_NOT_EXECUTED"
    assert result["executionBoundary"]["executed"] is False
    assert (
        result["executionBoundary"]["executionSurface"]
        == "registered runbook-executor only"
    )
    assert result["pnrGate"]["status"] == "PASS"


def test_release777_unverifiable_evidence_assertion_is_not_pass(tmp_path, monkeypatch):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)

    result = release777._evaluate_release777(
        _base_payload(
            evidenceReferences={
                "crm": {"receipt": "crm-receipt"},
                "ncd": {"receipt": "ncd-receipt"},
            }
        ),
        {"auth_method": "jwt", "user_id": ACTOR},
    )

    assert result["decision"] == "HOLD"
    crm = next(gate for gate in result["moduleGates"] if gate["module"] == "crm")
    assert crm["status"] == "HOLD"
    assert "verifiable repo-local receipt path" in crm["reason"]
    assert any(
        "crm: evidence reference is not a verifiable" in reason
        for reason in result["blockingReasons"]
    )


def test_release777_verifiable_module_evidence_passes_with_hash(tmp_path, monkeypatch):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)

    result = release777._evaluate_release777(
        _base_payload(
            evidenceReferences=_write_module_evidence(tmp_path, "crm", "ncd")
        ),
        {"auth_method": "jwt", "user_id": ACTOR},
    )

    crm = next(gate for gate in result["moduleGates"] if gate["module"] == "crm")
    assert crm["status"] == "PASS"
    assert crm["path"] == "receipts/crm-release777-receipt.json"
    assert len(crm["sha256"]) == 64


def test_release777_teams_invoke_shape_is_flattened(tmp_path, monkeypatch):
    _write_registry(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)

    invoke = {
        "type": "invoke",
        "name": "adaptiveCard/action",
        "value": {
            "projectId": "korenet-777",
            "environment": "production",
            "operation": "validate",
            "modules": "crm,ncd",
            "action": {
                "type": "Action.Execute",
                "verb": "korenet.777.status",
                "data": {
                    "releaseClass": "777",
                    "actorAadId": ACTOR,
                    "correlationId": "11111111-1111-1111-1111-111111111111",
                },
            },
        },
    }

    result = release777._evaluate_release777(
        invoke, {"auth_method": "jwt", "user_id": ACTOR}
    )

    assert result["verb"] == "korenet.777.status"
    assert result["operation"] == "validate"
    assert result["project"]["projectId"] == "korenet-777"
    assert result["correlationId"] == "11111111-1111-1111-1111-111111111111"


def test_release777_conflicting_protected_invoke_fields_fail_closed(
    tmp_path, monkeypatch
):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)

    invoke = {
        "type": "invoke",
        "name": "adaptiveCard/action",
        "value": {
            "projectId": "korenet-777",
            "environment": "production",
            "operation": "validate",
            "modules": "crm,ncd",
            "actorAadId": ACTOR,
            "evidenceReferences": _write_module_evidence(tmp_path, "crm", "ncd"),
            "action": {
                "type": "Action.Execute",
                "verb": "korenet.777.full.auto",
                "data": {"actorAadId": "00000000-0000-0000-0000-000000000000"},
            },
        },
    }

    result = release777._evaluate_release777(
        invoke, {"auth_method": "lick", "user_id": "msteams-release777"}
    )

    assert result["decision"] == "HOLD"
    assert any(
        "conflicting protected field" in reason for reason in result["blockingReasons"]
    )


def test_release777_invoke_accepts_valid_lick_and_returns_adaptive_invoke_card(
    tmp_path, monkeypatch
):
    _write_registry(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)
    monkeypatch.setenv("KORENET_ADMIN_PASSWORD", "test-admin-password")
    monkeypatch.setenv("KORENET_JWT_SECRET", "test-jwt-secret")
    key = base64.b64encode(b"test-release777-lick-key").decode()
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", key)

    app = create_app(
        paypack_output_dir=str(tmp_path / "paypacks"),
        docs_output_dir=str(tmp_path / "docs"),
        enable_rail_dispatcher=False,
    )
    invoke = {
        "type": "invoke",
        "name": "adaptiveCard/action",
        "value": {
            "projectId": "korenet-777",
            "environment": "production",
            "operation": "validate",
            "modules": "crm,ncd",
            "siteTargets": {
                "crm": "https://crm.korenet.cloud/",
                "ncd": "https://ncd.korenet.cloud/",
            },
            "action": {
                "type": "Action.Execute",
                "verb": "korenet.777.full.auto",
                "data": {"releaseClass": "777", "actorAadId": ACTOR},
            },
        },
    }
    body = json.dumps(invoke, separators=(",", ":")).encode()
    timestamp = str(int(time.time()))
    canonical = json.dumps(json.loads(body), separators=(",", ":"), ensure_ascii=False)
    signature = hmac.new(
        base64.b64decode(key), (canonical + "\n" + timestamp).encode(), hashlib.sha256
    ).hexdigest()

    with TestClient(app) as client:
        response = client.post(
            "/api/korenet/orchestrator/release777/invoke",
            content=body,
            headers={
                "content-type": "application/json",
                "x-lick-sig": signature,
                "x-lick-ts": timestamp,
                "x-lick-variant": "test",
            },
        )

    assert response.status_code == 200
    body_json = response.json()
    assert body_json["statusCode"] == 200
    assert body_json["type"] == "application/vnd.microsoft.card.adaptive"
    assert body_json["orchestration"]["decision"] == "HOLD"
    assert body_json["orchestration"]["executionBoundary"]["executed"] is False
    assert any(
        "no module-specific authoritative receipt" in reason
        for reason in body_json["orchestration"]["blockingReasons"]
    )


def test_release777_canonical_card_contract_is_valid_and_placeholder_free(
    tmp_path, monkeypatch
):
    source = Path("config/releases/777-auto-orchestration-card.v1.json")
    target_dir = tmp_path / "config" / "releases"
    target_dir.mkdir(parents=True)
    (target_dir / source.name).write_text(
        source.read_text(encoding="utf-8"), encoding="utf-8"
    )
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)

    card = release777._load_card_contract()

    serialized = json.dumps(card).lower()
    assert "${" not in serialized
    assert "resolve_at_runtime" not in serialized
    operation = next(item for item in card["body"] if item.get("id") == "operation")
    operation_values = {choice["value"] for choice in operation["choices"]}
    assert operation["value"] in operation_values
    assert operation["value"] == "validate"
    assert "auto_go_live" not in operation_values
    assert {action["verb"] for action in card["actions"]} == {
        "korenet.777.full.auto",
        "korenet.777.status",
    }
    assert card["version"] == "1.5"
    assert card["refresh"]["action"]["fallback"]["type"] == "Action.Submit"


def test_release777_canonical_card_rejects_placeholder_injection(tmp_path, monkeypatch):
    source = Path("config/releases/777-auto-orchestration-card.v1.json")
    card = json.loads(source.read_text(encoding="utf-8"))
    card["refresh"]["userIds"] = ["${BRYAN_AUTHORIZED_TEAMS_MRI}"]
    target_dir = tmp_path / "config" / "releases"
    target_dir.mkdir(parents=True)
    (target_dir / source.name).write_text(json.dumps(card), encoding="utf-8")
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)

    try:
        release777._load_card_contract()
    except ValueError as exc:
        assert "unresolved runtime placeholders" in str(exc)
    else:
        raise AssertionError("placeholder-bearing card contract must fail closed")


def test_release777_full_auto_defaults_to_validate_not_go_live(tmp_path, monkeypatch):
    _write_registry(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)

    payload = _base_payload()
    payload.pop("operation")
    result = release777._evaluate_release777(
        payload, {"auth_method": "jwt", "user_id": ACTOR}
    )

    assert result["operation"] == "validate"
    assert result["operationGate"]["operation"] == "validate"
    assert result["executionBoundary"]["executed"] is False


def test_release777_caller_cannot_disable_identity_or_evidence_policy(
    tmp_path, monkeypatch
):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)

    result = release777._evaluate_release777(
        _base_payload(
            requireEvidence=False,
            requireIdentityMatch=False,
            actorAadId=None,
        ),
        {"auth_method": "jwt", "user_id": "not-the-authorized-actor"},
    )

    assert result["decision"] == "HOLD"
    assert result["identityGate"]["status"] == "HOLD"
    assert result["identityGate"]["status"] != "NOT_EVALUATED"
    assert all(gate["status"] != "NOT_EVALUATED" for gate in result["moduleGates"])


def test_release777_fastapi_image_carries_card_contract_and_authoritative_registries():
    root = Path(__file__).resolve().parents[1]
    dockerfile = (root / "deploy/korenet-api/Dockerfile").read_text(encoding="utf-8")

    assert "COPY config/releases/ /app/config/releases/" in dockerfile
    assert "COPY config/fleet/ /app/config/fleet/" in dockerfile
    assert (
        root / "korenet_infrastructure/services/pay_pack_v7_7_7_locked_template.py"
    ).is_file()
    assert "COPY Scripts/pay_pack_v7_7_7_locked_template.py" not in dockerfile


def test_release777_real_registries_register_evidence_backed_targets():
    root = Path(__file__).resolve().parents[1]
    inventory = yaml.safe_load(
        (root / "config/fleet/service-inventory.option3.yaml").read_text(
            encoding="utf-8"
        )
    )
    services = {service["key"]: service for service in inventory["services"]}
    portal_registry = yaml.safe_load(
        (root / "config/fleet/portal-ecosystem-registry.yaml").read_text(
            encoding="utf-8"
        )
    )
    portals = {portal["key"]: portal for portal in portal_registry["portals"]}

    for key, host in {
        "wise": "wise.korenet.cloud",
        "benjii": "benjii.korenet.cloud",
        "kcm1": "kcm1.korenet.cloud",
    }.items():
        assert services[key]["host"] == host
        assert services[key]["domain"] == "portals"
        assert portals[key]["host"] == host
        for ref in portals[key].get("evidenceRefs") or []:
            assert (root / ref).is_file(), f"{key} evidence reference missing: {ref}"

    assert portals["wise"]["apexElite"] is True
    assert portals["benjii"]["apexElite"] is True
    assert portals["kcm1"]["integrationPath"] == "/health"

    profiles = yaml.safe_load(
        (root / "config/fleet/service-adapter-profiles.option3.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert "wise" in profiles["profiles"]["zero-trust"]["services"]
    assert "benjii" in profiles["profiles"]["auth-entrypoint"]["services"]
    assert "kcm1" in profiles["profiles"]["requires-remediation"]["services"]


def test_release777_card_route_returns_validated_contract(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_ADMIN_PASSWORD", "test-admin-password")
    monkeypatch.setenv("KORENET_JWT_SECRET", "test-jwt-secret")
    # Fleet signatures are single-use; isolate the synthetic key per test.
    key = base64.b64encode(os.urandom(32)).decode()
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", key)

    app = create_app(
        paypack_output_dir=str(tmp_path / "paypacks"),
        docs_output_dir=str(tmp_path / "docs"),
        enable_rail_dispatcher=False,
    )
    timestamp = str(int(time.time()))
    signature = hmac.new(
        base64.b64decode(key), ("\n" + timestamp).encode(), hashlib.sha256
    ).hexdigest()

    with TestClient(app) as client:
        response = client.get(
            "/api/korenet/orchestrator/release777/card",
            headers={
                "x-lick-sig": signature,
                "x-lick-ts": timestamp,
                "x-lick-variant": "test",
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["validation"] == "PASS"
    assert body["executionBoundary"] == "validation_status_and_runbook_proposal_only"
    assert body["card"]["version"] == "1.5"
    assert body["card"]["refresh"]["action"]["fallback"]["type"] == "Action.Submit"


def test_sas_card_route_returns_validated_card_and_matrix_metadata(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("KORENET_ADMIN_PASSWORD", "test-admin-password")
    monkeypatch.setenv("KORENET_JWT_SECRET", "test-jwt-secret")
    # Fleet signatures are single-use; isolate the synthetic key per test.
    key = base64.b64encode(os.urandom(32)).decode()
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", key)

    app = create_app(
        paypack_output_dir=str(tmp_path / "paypacks"),
        docs_output_dir=str(tmp_path / "docs"),
        enable_rail_dispatcher=False,
    )
    timestamp = str(int(time.time()))
    signature = hmac.new(
        base64.b64decode(key), ("\n" + timestamp).encode(), hashlib.sha256
    ).hexdigest()

    headers = {
        "x-lick-sig": signature,
        "x-lick-ts": timestamp,
        "x-lick-variant": "test",
    }
    route = "/api/korenet/orchestrator/release777/sas/card"
    with TestClient(app) as client:
        response = client.get(route, headers=headers)
        replay = client.get(route, headers=headers)

    assert response.status_code == 200
    assert replay.status_code == 401
    body = response.json()
    assert body["eventType"] == "release777.sas.card.loaded"
    assert body["matrixId"] == "korenet.sas.evidencepac.receipt-dependencies"
    assert body["card"]["version"] == "1.5"
    assert {action["verb"] for action in body["card"]["actions"]} == (
        release777.SUPPORTED_SAS_VERBS
    )
    assert all(
        action["data"]["correlationId"] == body["correlationId"]
        for action in body["card"]["actions"]
    )


def test_release777_blocked_evidence_outcome_is_hold(tmp_path, monkeypatch):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)
    receipt_dir = tmp_path / "receipts"
    receipt_dir.mkdir(parents=True, exist_ok=True)
    (receipt_dir / "crm-blocked-receipt.json").write_text(
        json.dumps(
            {
                "runbookId": "RB-CRM-TEST",
                "receiptType": "release777-module-evidence",
                "releaseClass": "777",
                "module": "crm",
                "environment": "production",
                "verdict": "BLOCKED",
            }
        ),
        encoding="utf-8",
    )

    result = release777._evaluate_release777(
        _base_payload(
            evidenceReferences={
                "crm": {"path": "receipts/crm-blocked-receipt.json"},
                "ncd": {"path": _write_module_evidence(tmp_path, "ncd")["ncd"]["path"]},
            }
        ),
        {"auth_method": "jwt", "user_id": ACTOR},
    )

    crm = next(gate for gate in result["moduleGates"] if gate["module"] == "crm")
    assert crm["status"] == "HOLD"
    assert "negative/blocked outcome" in crm["reason"]


def test_release777_runtime_card_injects_only_configured_concrete_teams_mri(
    monkeypatch,
):
    source = Path("config/releases/777-auto-orchestration-card.v1.json")
    card = json.loads(source.read_text(encoding="utf-8"))

    monkeypatch.delenv("RELEASE777_AUTHORIZED_TEAMS_MRI", raising=False)
    runtime_card, audience = release777._card_for_runtime(card)
    assert audience == "NOT_CONFIGURED"
    assert "userIds" not in runtime_card["refresh"]

    monkeypatch.setenv(
        "RELEASE777_AUTHORIZED_TEAMS_MRI",
        "8:orgid:b4847d85-c1dd-47b0-8dd3-926d0b1b2038",
    )
    runtime_card, audience = release777._card_for_runtime(card)
    assert audience == "CONFIGURED"
    assert runtime_card["refresh"]["userIds"] == [
        "8:orgid:b4847d85-c1dd-47b0-8dd3-926d0b1b2038"
    ]

    monkeypatch.setenv(
        "RELEASE777_AUTHORIZED_TEAMS_MRI", "${BRYAN_AUTHORIZED_TEAMS_MRI}"
    )
    runtime_card, audience = release777._card_for_runtime(card)
    assert audience == "NOT_CONFIGURED"
    assert "userIds" not in runtime_card["refresh"]


def test_release777_aggregate_receipt_without_structured_release_scope_is_not_module_evidence(
    tmp_path, monkeypatch
):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)
    receipt_dir = tmp_path / "receipts"
    receipt_dir.mkdir(parents=True, exist_ok=True)
    (receipt_dir / "aggregate-search-validation.json").write_text(
        json.dumps(
            {
                "status": "PASS",
                "verification": "aggregate search indexing validation",
                "records": [
                    {"domain": "crm.korenet.cloud", "status": "PASS"},
                    {"domain": "ncd.korenet.cloud", "status": "PASS"},
                ],
            }
        ),
        encoding="utf-8",
    )

    result = release777._evaluate_release777(
        _base_payload(
            evidenceReferences={
                "crm": {"path": "receipts/aggregate-search-validation.json"},
                "ncd": {"path": _write_module_evidence(tmp_path, "ncd")["ncd"]["path"]},
            }
        ),
        {"auth_method": "jwt", "user_id": ACTOR},
    )

    crm = next(gate for gate in result["moduleGates"] if gate["module"] == "crm")
    assert crm["status"] == "HOLD"
    assert "structured module identity" in crm["reason"]


def test_release777_dry_run_receipt_is_not_production_module_evidence(
    tmp_path, monkeypatch
):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)
    receipt_dir = tmp_path / "receipts"
    receipt_dir.mkdir(parents=True, exist_ok=True)
    (receipt_dir / "ncd-release777-dry-run-receipt.json").write_text(
        json.dumps(
            {
                "receiptType": "release777-module-evidence",
                "releaseClass": "777",
                "module": "ncd",
                "environment": "production",
                "mode": "DRY_RUN",
                "status": "COMPLETED",
            }
        ),
        encoding="utf-8",
    )

    result = release777._evaluate_release777(
        _base_payload(
            evidenceReferences={
                "crm": {"path": _write_module_evidence(tmp_path, "crm")["crm"]["path"]},
                "ncd": {"path": "receipts/ncd-release777-dry-run-receipt.json"},
            }
        ),
        {"auth_method": "jwt", "user_id": ACTOR},
    )

    ncd = next(gate for gate in result["moduleGates"] if gate["module"] == "ncd")
    assert ncd["status"] == "HOLD"
    assert "not production evidence" in ncd["reason"]


def test_release777_module_evidence_must_match_requested_environment(
    tmp_path, monkeypatch
):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)

    staging_result = release777._evaluate_release777(
        _base_payload(
            environment="staging",
            modules="crm",
            siteTargets={"crm": "https://crm.korenet.cloud/"},
            evidenceReferences=_write_module_evidence(
                tmp_path, "crm", environment="staging"
            ),
        ),
        {"auth_method": "jwt", "user_id": ACTOR},
    )
    assert staging_result["decision"] == "VALIDATED"

    mismatched_result = release777._evaluate_release777(
        _base_payload(
            environment="staging",
            modules="ncd",
            siteTargets={"ncd": "https://ncd.korenet.cloud/"},
            evidenceReferences=_write_module_evidence(
                tmp_path, "ncd", environment="production"
            ),
        ),
        {"auth_method": "jwt", "user_id": ACTOR},
    )
    assert mismatched_result["decision"] == "HOLD"
    assert any(
        "does not explicitly target the staging environment" in reason
        for reason in mismatched_result["blockingReasons"]
    )


def _write_discovered_receipt(root: Path, relative: str, receipt: dict):
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(receipt), encoding="utf-8")


def test_release777_evidence_auto_discovery_reports_precise_failure_stage(
    tmp_path, monkeypatch
):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)
    _write_discovered_receipt(
        tmp_path,
        "deliverables/wise-portal/golive-receipt.json",
        {
            "receiptType": "wise-portal-golive-evidence",
            "service": "wise-portal",
            "environment": "production",
            "status": "PASS",
            "verification": "historical rollout receipt without release scope",
        },
    )

    result = release777._evaluate_release777(
        _base_payload(
            modules="wise", siteTargets={"wise": "https://wise.korenet.cloud/"}
        ),
        {"auth_method": "jwt", "user_id": ACTOR},
    )

    wise = next(gate for gate in result["moduleGates"] if gate["module"] == "wise")
    assert wise["status"] == "HOLD"
    assert wise["discoverySource"] == "repository-auto-load"
    assert wise["failureStage"] == "releaseScope"
    assert "not explicitly scoped to Release 777" in wise["reason"]
    assert wise["autoDiscoveredCandidates"] >= 1


def test_release777_discovered_valid_receipt_passes_without_caller_reference(
    tmp_path, monkeypatch
):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)
    _write_discovered_receipt(
        tmp_path,
        "receipts/crm-release777-readiness-receipt.json",
        {
            "receiptType": "release777-module-evidence",
            "releaseClass": "777",
            "module": "crm",
            "environment": "production",
            "status": "PASS",
            "verification": "authoritative verification receipt",
        },
    )

    result = release777._evaluate_release777(
        _base_payload(modules="crm", siteTargets={"crm": "https://crm.korenet.cloud/"}),
        {"auth_method": "jwt", "user_id": ACTOR},
    )

    crm = next(gate for gate in result["moduleGates"] if gate["module"] == "crm")
    assert crm["status"] == "PASS"
    assert crm["discoverySource"] == "repository-auto-load"
    assert crm["sha256"]


def test_release777_discovered_blocked_receipt_never_becomes_pass(
    tmp_path, monkeypatch
):
    _write_registry(tmp_path)
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(release777, "_persist_best_effort", lambda response: None)
    _write_discovered_receipt(
        tmp_path,
        "receipts/ncd-release777-readiness-receipt.json",
        {
            "receiptType": "release777-module-evidence",
            "releaseClass": "777",
            "module": "ncd",
            "environment": "production",
            "verdict": "BLOCKED",
        },
    )

    result = release777._evaluate_release777(
        _base_payload(modules="ncd", siteTargets={"ncd": "https://ncd.korenet.cloud/"}),
        {"auth_method": "jwt", "user_id": ACTOR},
    )

    ncd = next(gate for gate in result["moduleGates"] if gate["module"] == "ncd")
    assert ncd["status"] == "HOLD"
    assert "negative/blocked outcome" in ncd["reason"]
    assert result["executionBoundary"]["executed"] is False


def test_release777_bot_handler_javascript_contract():
    handler = Path("config/releases/777/777_bot_handler.js")
    assert handler.is_file()
    node = shutil.which("node")
    if not node:
        pytest.skip("node is required to validate the JavaScript compatibility handler")
    subprocess.run(
        [node, "--check", str(handler)], check=True, capture_output=True, text=True
    )
    script = """
const assert = require('assert');
const h = require(process.cwd() + '/config/releases/777/777_bot_handler.js');
assert.strictEqual(
  h.validateEndpoint('https://api.korenet.cloud/api/korenet/orchestrator/release777/invoke').pathname,
  '/api/korenet/orchestrator/release777/invoke'
);
assert.strictEqual(
  h.validateEndpoint('http://api.korenet.cloud/api/korenet/orchestrator/release777/invoke'),
  null
);
assert.strictEqual(
  h.signLick('{"a":1}', 1, Buffer.from('key')),
  require('crypto').createHmac('sha256', 'key').update('{"a":1}\\n1', 'utf8').digest('hex')
);
"""
    subprocess.run([node, "-e", script], check=True, capture_output=True, text=True)


def test_release777_real_artifacts_are_loadable_but_not_approval_evidence():
    statuses = {
        name: release777._validate_artifact(name)
        for name in release777.EXPECTED_ARTIFACTS
    }
    assert all(
        gate["status"] == "PRESENT_REQUIRES_RECEIPT" for gate in statuses.values()
    )
    assert all(
        "not treated as approval evidence" in gate["reason"]
        for gate in statuses.values()
    )

    openapi = json.loads(
        Path("config/releases/777/777_orchestrator.openapi.json").read_text(
            encoding="utf-8"
        )
    )
    assert openapi["openapi"] == "3.0.3"
    assert "/api/korenet/orchestrator/release777/invoke" in openapi["paths"]
    assert "/api/korenet/orchestrator/release777/status" in openapi["paths"]


def test_release777_receipt_schema_example_validates_against_evidence_gate(
    tmp_path, monkeypatch
):
    schema_path = Path("config/releases/777/777_MODULE_READINESS_RECEIPT_SCHEMA.json")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    # Schema-required fields cover the validator's hard requirements.
    for field in ("receiptType", "releaseClass", "module", "environment"):
        assert field in schema["required"]
    # At least one machine-verifiable outcome key must be present.
    outcome_alts = {alt["required"][0] for alt in schema["anyOf"]}
    assert outcome_alts >= {"status", "verdict", "result", "outcome"}
    # Dry-run / shadow / simulation modes are schema-excluded.
    excluded_patterns = json.dumps(schema["not"]).lower()
    for mode in ("dry[_-]?run", "shadow", "simulation", "test"):
        assert mode in excluded_patterns

    # The schema's canonical example must validate PASS through the real gate.
    _write_artifacts(tmp_path)
    monkeypatch.setattr(release777, "_REPO_ROOT", tmp_path)
    example = schema["examples"][0]
    receipt = tmp_path / "receipts" / "crm-release777-receipt.json"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(example), encoding="utf-8")
    verdict = release777._validate_module_evidence(
        "crm",
        {"path": "receipts/crm-release777-receipt.json"},
        environment="production",
    )
    assert verdict["status"] == "PASS"
