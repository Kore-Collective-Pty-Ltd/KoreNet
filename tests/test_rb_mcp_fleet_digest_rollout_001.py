from __future__ import annotations

import json

from Scripts import rb_mcp_fleet_digest_rollout_001 as runbook


def configure(monkeypatch, images: dict[str, str], execute: bool = False) -> None:
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "corr-test")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps({"images": images, "execute": execute}))


def digest_map() -> dict[str, str]:
    return {
        server: f"korenetsacr.azurecr.io/mcp/{server}@sha256:{index:064x}"
        for index, server in enumerate(runbook.SERVERS, start=1)
    }


def test_dry_run_accepts_exact_immutable_fleet(monkeypatch):
    configure(monkeypatch, digest_map())
    assert runbook.main() == 0


def test_rejects_missing_server(monkeypatch):
    images = digest_map()
    images.pop("ull")
    configure(monkeypatch, images)
    assert runbook.main() == 5


def test_rejects_mutable_tag(monkeypatch):
    images = digest_map()
    images["eventbus"] = "korenetsacr.azurecr.io/mcp/eventbus:latest"
    configure(monkeypatch, images)
    assert runbook.main() == 6


def test_confirmation_phrase_is_mandatory(monkeypatch):
    configure(monkeypatch, digest_map())
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "wrong")
    assert runbook.main() == 3