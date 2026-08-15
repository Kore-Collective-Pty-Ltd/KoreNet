import base64
import hashlib
import hmac
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "Scripts" / "rb_prologis_tenant_provision_001.py"
SPEC = importlib.util.spec_from_file_location("prologis_tenant_runbook", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def valid_parameters() -> dict:
    return {
        "applicationId": "TENANT-PROLOGIS",
        "institutionName": "Prologis",
        "bankSlug": "prologis",
        "operatorEmail": "shaun@korenet.cloud",
        "executionIntentObject": {"purpose": "provision Prologis tenant"},
    }


def test_validate_parameters_rejects_operator_drift():
    parameters = valid_parameters()
    parameters["operatorEmail"] = "other@korenet.cloud"

    with pytest.raises(MODULE.RunbookError, match="fixed Prologis allow-list"):
        MODULE.validate_parameters(parameters)


def test_dry_run_does_not_require_token_or_call_api(monkeypatch, capsys):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", MODULE.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", MODULE.CONFIRMATION)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "TEST-PROLOGIS-DRY-RUN")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(valid_parameters()))
    monkeypatch.delenv("KORENET_TENANT_PROVISIONING_SIGNING_KEY_FILE", raising=False)
    monkeypatch.setattr(
        MODULE,
        "api_json",
        lambda *args, **kwargs: pytest.fail("dry-run must not call the tenant API"),
    )

    assert MODULE.main() == 0
    event = json.loads(capsys.readouterr().out)
    assert event["mode"] == "DRY_RUN"
    assert event["operatorEmail"] == "shaun@korenet.cloud"
    assert event["movesMoney"] is False


def test_live_mode_fails_closed_without_signing_key(monkeypatch, tmp_path):
    parameters = valid_parameters()
    parameters["execute"] = True
    monkeypatch.setenv("KORENET_RUNBOOK_ID", MODULE.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", MODULE.CONFIRMATION)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setenv(
        "KORENET_TENANT_PROVISIONING_SIGNING_KEY_FILE",
        str(tmp_path / "missing-signing-key"),
    )

    with pytest.raises(MODULE.RunbookError, match="signing key file is unavailable"):
        MODULE.main()


def decode_part(value: str) -> dict:
    padding = "=" * (-len(value) % 4)
    return json.loads(base64.urlsafe_b64decode(value + padding))


def test_mint_service_token_matches_api_contract():
    signing_key = b"test-signing-key"
    token = MODULE.mint_service_token(signing_key, now=1_800_000_000)
    header_part, claims_part, signature_part = token.split(".")

    assert decode_part(header_part) == {"alg": "HS256", "typ": "JWT"}
    claims = decode_part(claims_part)
    assert claims["iss"] == "korenet.cloud"
    assert claims["aud"] == "api.korenet.cloud"
    assert claims["sub"] == "mcp-runbook-executor"
    assert claims["exp"] - claims["iat"] == 300
    expected = hmac.new(
        signing_key,
        f"{header_part}.{claims_part}".encode("ascii"),
        hashlib.sha256,
    ).digest()
    padding = "=" * (-len(signature_part) % 4)
    assert hmac.compare_digest(
        base64.urlsafe_b64decode(signature_part + padding), expected
    )


def test_signing_key_bytes_rejects_invalid_base64():
    with pytest.raises(MODULE.RunbookError, match="invalid base64 encoding"):
        MODULE.signing_key_bytes("base64:not-valid-base64")


def test_live_mode_does_not_emit_token(monkeypatch, tmp_path, capsys):
    parameters = valid_parameters()
    parameters["execute"] = True
    key_file = tmp_path / "signing-key"
    key_file.write_text("test-signing-key", encoding="utf-8")
    monkeypatch.setenv("KORENET_RUNBOOK_ID", MODULE.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", MODULE.CONFIRMATION)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "TEST-PROLOGIS-LIVE")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setenv("KORENET_TENANT_PROVISIONING_SIGNING_KEY_FILE", str(key_file))
    captured_token = ""

    def fake_api(method, url, token, correlation_id, body=None):
        nonlocal captured_token
        captured_token = token
        if method == "POST":
            return {"success": True, "tenantId": "TNT-TEST", "status": "provisioning"}
        return {
            "applicationId": "TENANT-PROLOGIS",
            "institutionName": "Prologis",
            "bankSlug": "prologis",
            "operatorEmail": "shaun@korenet.cloud",
            "primaryDomain": "prologis.korenet.cloud",
            "adminDomain": "prologisadmin.korenet.cloud",
        }

    monkeypatch.setattr(MODULE, "api_json", fake_api)
    assert MODULE.main() == 0
    output = capsys.readouterr().out
    assert captured_token
    assert captured_token not in output
    assert "test-signing-key" not in output


def test_verify_tenant_rejects_persisted_operator_mismatch():
    tenant = {
        "applicationId": "TENANT-PROLOGIS",
        "institutionName": "Prologis",
        "bankSlug": "prologis",
        "operatorEmail": "wrong@korenet.cloud",
        "primaryDomain": "prologis.korenet.cloud",
        "adminDomain": "prologisadmin.korenet.cloud",
    }

    with pytest.raises(MODULE.RunbookError, match="operatorEmail"):
        MODULE.verify_tenant(tenant)
