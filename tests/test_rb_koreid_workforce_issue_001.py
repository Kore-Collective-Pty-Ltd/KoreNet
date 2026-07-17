from __future__ import annotations

import json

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


def test_live_issuance_requires_durable_postgres(monkeypatch):
    _configure(monkeypatch, execute=True)
    monkeypatch.delenv("KORENET_DEV_VOLATILE", raising=False)
    monkeypatch.delenv("KOREID_ALLOW_DEV_KEY", raising=False)
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    assert runbook.main() == 7


def test_live_issuance_requires_production_lick_signing(monkeypatch):
    _configure(monkeypatch, execute=True)
    monkeypatch.delenv("KORENET_DEV_VOLATILE", raising=False)
    monkeypatch.delenv("KOREID_ALLOW_DEV_KEY", raising=False)
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "postgresql://metadata-only-test")
    for name in ("KORE_LICK_HMAC_KEY", "KORENET_SIGNING_KEY", "LICK_HMAC_KEY"):
        monkeypatch.delenv(name, raising=False)
    assert runbook.main() == 8


def test_confirmation_phrase_is_mandatory(monkeypatch):
    _configure(monkeypatch, execute=False)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "wrong")
    assert runbook.main() == 4