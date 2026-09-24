import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "Scripts" / "rb_portal_aad_callbacks_001.py"
SPEC = importlib.util.spec_from_file_location("rb_portal_aad_callbacks_001", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def application(redirects):
    return {
        "id": "object-id",
        "appId": runbook.APP_ID,
        "web": {
            "homePageUrl": "https://auth.korenet.cloud",
            "logoutUrl": None,
            "redirectUris": list(redirects),
            "implicitGrantSettings": {
                "enableAccessTokenIssuance": False,
                "enableIdTokenIssuance": True,
            },
        },
    }


def test_validate_parameters_accepts_only_fixed_app_and_uris():
    valid = {
        "appId": runbook.APP_ID,
        "redirectUris": list(runbook.REQUIRED_URIS),
        "executionIntentObject": {"action": "append-callbacks"},
    }
    runbook.validate_parameters(valid)

    with pytest.raises(runbook.RunbookError, match="appId"):
        runbook.validate_parameters({**valid, "appId": "other"})
    with pytest.raises(runbook.RunbookError, match="redirectUris"):
        runbook.validate_parameters(
            {**valid, "redirectUris": [runbook.REQUIRED_URIS[0]]}
        )


def test_updated_web_is_additive_and_preserves_other_settings():
    before = application(["https://crm.korenet.cloud/auth/callback"])
    result = runbook.updated_web(before)

    assert result["redirectUris"] == [
        "https://crm.korenet.cloud/auth/callback",
        *runbook.REQUIRED_URIS,
    ]
    assert result["homePageUrl"] == before["web"]["homePageUrl"]
    assert result["implicitGrantSettings"] == before["web"]["implicitGrantSettings"]
    assert before["web"]["redirectUris"] == ["https://crm.korenet.cloud/auth/callback"]


def test_updated_web_is_idempotent():
    before = application(list(runbook.REQUIRED_URIS))
    assert runbook.updated_web(before)["redirectUris"] == list(runbook.REQUIRED_URIS)


def test_crypto_selection_is_exact_and_adds_no_other_portal_callbacks():
    expected = [
        "https://cryptohost.korenet.cloud/auth/callback",
        "https://cryptohostservice.korenet.cloud/auth/callback",
    ]
    valid = {
        "appId": runbook.APP_ID,
        "redirectUris": expected,
        "executionIntentObject": {"action": "append-crypto-callbacks"},
    }
    runbook.validate_parameters(valid)
    before = application(["https://crypto.korenet.cloud/auth/callback"])
    updated = runbook.updated_web(before, tuple(expected))
    assert updated["redirectUris"] == before["web"]["redirectUris"] + expected
    assert updated["implicitGrantSettings"] == before["web"]["implicitGrantSettings"]
    assert (
        runbook.updated_web(application(updated["redirectUris"]), tuple(expected))
        == updated
    )
    for rejected in (
        expected[:1],
        expected[::-1],
        expected + [expected[0]],
        expected + [runbook.REQUIRED_URIS[0]],
        ["http://cryptohost.korenet.cloud/auth/callback", expected[1]],
    ):
        with pytest.raises(runbook.RunbookError, match="redirectUris"):
            runbook.validate_parameters({**valid, "redirectUris": rejected})


def test_required_callbacks_cover_operational_portal_hosts():
    assert "https://approvals.korenet.cloud/auth/callback" in runbook.REQUIRED_URIS
    assert "https://control.korenet.cloud/auth/callback" in runbook.REQUIRED_URIS
    assert "https://controlcenter.korenet.cloud/auth/callback" in runbook.REQUIRED_URIS
    assert "https://trading.korenet.cloud/auth/callback" in runbook.REQUIRED_URIS


@pytest.mark.parametrize("mode", ("dry-run", "execute", "rollback"))
def test_main_crypto_selection_stays_scoped(monkeypatch, mode):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.CONFIRMATION)
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "appId": runbook.APP_ID,
                "redirectUris": list(runbook.CRYPTO_URIS),
                "executionIntentObject": {"action": "append-crypto-callbacks"},
                "execute": mode != "dry-run",
            }
        ),
    )
    before = application(["https://crypto.korenet.cloud/auth/callback"])
    after = application(before["web"]["redirectUris"] + list(runbook.CRYPTO_URIS))
    reads = iter([before, before if mode == "rollback" else after])
    writes = []
    monkeypatch.setattr(runbook, "graph_token", lambda: "test-token")
    monkeypatch.setattr(runbook, "get_application", lambda token: next(reads))
    monkeypatch.setattr(
        runbook, "patch_web", lambda object_id, web, token: writes.append(web)
    )
    if mode == "rollback":
        with pytest.raises(
            runbook.RunbookError, match="original web configuration restored"
        ):
            runbook.main()
        assert writes == [after["web"], before["web"]]
    else:
        assert runbook.main() == 0
        assert writes == ([] if mode == "dry-run" else [after["web"]])


def test_application_lookup_encodes_filter_spaces(monkeypatch):
    captured = {}

    def fake_graph_json(method, path, token, body=None):
        captured.update(method=method, path=path, token=token, body=body)
        return {"value": [application([])]}

    monkeypatch.setattr(runbook, "graph_json", fake_graph_json)
    runbook.get_application("token")

    assert " " not in captured["path"]
    assert (
        "$filter=appId%20eq%20'806affba-91cf-427b-b5bd-2442e24b4961'"
        in captured["path"]
    )


def test_main_rejects_direct_invocation(monkeypatch):
    monkeypatch.delenv("KORENET_RUNBOOK_ID", raising=False)
    monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)
    with pytest.raises(runbook.RunbookError, match="KORENET_RUNBOOK_ID"):
        runbook.main()
