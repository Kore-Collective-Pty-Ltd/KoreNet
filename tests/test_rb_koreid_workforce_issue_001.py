from __future__ import annotations

import json
import subprocess
from pathlib import Path

from Scripts import rb_koreid_workforce_issue_001 as runbook


def _configure(monkeypatch, *, execute: bool) -> None:
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "corr-test")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps({"execute": execute}))


def test_live_issuance_rejects_volatile_mode(monkeypatch):
    _configure(monkeypatch, execute=True)
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")
    assert runbook.main() == 6


def test_live_issuance_requires_durable_sql(monkeypatch):
    _configure(monkeypatch, execute=True)
    monkeypatch.delenv("KORENET_DEV_VOLATILE", raising=False)
    monkeypatch.delenv("KOREID_ALLOW_DEV_KEY", raising=False)
    for name in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__SqlConnection",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__KoreNetDb",
        "SQL_SERVER",
    ):
        monkeypatch.delenv(name, raising=False)
    assert runbook.main() == 7


def test_live_issuance_accepts_resolver_sql_fallback(monkeypatch):
    _configure(monkeypatch, execute=True)
    monkeypatch.delenv("KORENET_DEV_VOLATILE", raising=False)
    monkeypatch.delenv("KOREID_ALLOW_DEV_KEY", raising=False)
    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING", raising=False)
    monkeypatch.setenv("SQL_CONNECTION_STRING", "mssql://metadata-only-test")
    for name in ("KORE_LICK_HMAC_KEY", "KORENET_SIGNING_KEY", "LICK_HMAC_KEY"):
        monkeypatch.delenv(name, raising=False)
    # Durable-store gate passes; the LICK gate is the next to reject.
    assert runbook.main() == 8


def test_live_issuance_requires_production_lick_signing(monkeypatch):
    _configure(monkeypatch, execute=True)
    monkeypatch.delenv("KORENET_DEV_VOLATILE", raising=False)
    monkeypatch.delenv("KOREID_ALLOW_DEV_KEY", raising=False)
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "mssql://metadata-only-test")
    for name in ("KORE_LICK_HMAC_KEY", "KORENET_SIGNING_KEY", "LICK_HMAC_KEY"):
        monkeypatch.delenv(name, raising=False)
    assert runbook.main() == 8


def test_confirmation_phrase_is_mandatory(monkeypatch):
    _configure(monkeypatch, execute=False)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "wrong")
    assert runbook.main() == 4


def _capture_child_env(monkeypatch) -> dict:
    captured: dict = {}

    def fake_run(command, *, env, **_kwargs):
        captured["command"] = command
        captured["env"] = env
        return subprocess.CompletedProcess(
            command, 0, stdout=json.dumps({"planned": 0}), stderr=""
        )

    monkeypatch.setattr(runbook, "ISSUANCE_SCRIPT", Path(runbook.__file__))
    monkeypatch.setattr(runbook.subprocess, "run", fake_run)
    return captured


def test_dry_run_passes_mounted_issuer_key_under_the_name_koreid_reads(monkeypatch):
    _configure(monkeypatch, execute=False)
    monkeypatch.delenv("LICK_HMAC_KEY", raising=False)
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", "issuer-key-under-executor-name")
    captured = _capture_child_env(monkeypatch)

    assert runbook.main() == 0
    assert "--dry-run" in captured["command"]
    assert captured["env"]["LICK_HMAC_KEY"] == "issuer-key-under-executor-name"


def test_explicit_lick_hmac_key_is_not_overridden(monkeypatch):
    _configure(monkeypatch, execute=False)
    monkeypatch.setenv("LICK_HMAC_KEY", "explicit")
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", "other")
    captured = _capture_child_env(monkeypatch)

    assert runbook.main() == 0
    assert captured["env"]["LICK_HMAC_KEY"] == "explicit"


def test_live_issuance_rejects_signing_key_that_koreid_never_reads(monkeypatch):
    _configure(monkeypatch, execute=True)
    monkeypatch.delenv("KORENET_DEV_VOLATILE", raising=False)
    monkeypatch.delenv("KOREID_ALLOW_DEV_KEY", raising=False)
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "mssql://metadata-only-test")
    monkeypatch.delenv("LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("KORE_LICK_HMAC_KEY", raising=False)
    monkeypatch.setenv("KORENET_SIGNING_KEY", "unrelated-signing-key")
    assert runbook.main() == 8
