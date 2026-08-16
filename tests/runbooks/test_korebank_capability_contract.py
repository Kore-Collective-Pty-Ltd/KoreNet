"""Pin the KoreBank capability contract to what the approved image serves.

The runbook asserted `{"domain": "CRM", "capability": "Banking"}`, but the image
returns an owner/integrations shape reflecting the eight-domain map, so the
exact-dict comparison could never pass.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "Scripts" / "rb_korebank_site_rollout_001.py"

SERVED = {
    "service": "banking-portal",
    "status": "ok",
    "canonicalHost": "korebank.korenet.cloud",
    "pipelineProject": {
        "owner": "CRM",
        "integrations": ["KCM1", "KCM2"],
        "capability": "Banking",
    },
    "presentation": ["Cards & Vault", "Vaults & Wallets", "Payment Rails"],
    "criticalRoutes": ["/", "/cards"],
    "financialExecution": False,
}


def _load():
    spec = importlib.util.spec_from_file_location(
        "rb_korebank_site_rollout_001", SCRIPT
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _patch(module, monkeypatch, capabilities):
    def http_json(path: str):
        if path == "/health":
            return 200, {"status": "ok"}
        return 200, capabilities

    monkeypatch.setattr(module, "http_json", http_json)
    monkeypatch.setattr(module, "HOST", "korebank.korenet.cloud", raising=False)


def test_stale_exact_dict_assertion_is_gone() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert '{"domain": "CRM", "capability": "Banking"}' not in source


def test_accepts_served_capability_shape(monkeypatch) -> None:
    module = _load()
    _patch(module, monkeypatch, SERVED)
    monkeypatch.setattr(module, "verify_critical_routes", lambda *_: {}, raising=False)

    class _Opener:
        def open(self, *_args, **_kwargs):
            class _R:
                status = 200

                def __enter__(self):
                    return self

                def __exit__(self, *_):
                    return False

            return _R()

    monkeypatch.setattr(module.urllib.request, "build_opener", lambda *_: _Opener())
    result = module.verify_public()
    assert result["capabilities"]["pipelineProject"]["owner"] == "CRM"


@pytest.mark.parametrize(
    "mutation",
    [
        {"owner": "KCM1", "integrations": ["KCM1", "KCM2"], "capability": "Banking"},
        {"owner": "CRM", "integrations": ["KCM1"], "capability": "Banking"},
        {"owner": "CRM", "integrations": ["KCM1", "KCM2"], "capability": "Cards"},
    ],
)
def test_rejects_wrong_pipeline_project(monkeypatch, mutation) -> None:
    module = _load()
    _patch(module, monkeypatch, {**SERVED, "pipelineProject": mutation})
    with pytest.raises(module.RunbookError):
        module.verify_public()


def test_rejects_financial_execution_true(monkeypatch) -> None:
    module = _load()
    _patch(module, monkeypatch, {**SERVED, "financialExecution": True})
    with pytest.raises(module.RunbookError):
        module.verify_public()


def test_public_validation_retries_transient_failure(monkeypatch) -> None:
    module = _load()
    attempts = []

    def verify():
        attempts.append(len(attempts) + 1)
        if len(attempts) < 3:
            raise module.RunbookError("endpoint still serves the prior revision")
        return {"health": {"status": "ok"}}

    monkeypatch.setattr(module, "verify_public", verify)
    monkeypatch.setattr(module.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(module, "emit", lambda *_args, **_kwargs: None)

    result = module.verify_public_with_retry(attempts=3, delay_seconds=0)

    assert result["health"]["status"] == "ok"
    assert attempts == [1, 2, 3]


def test_rollback_failure_message_preserves_root_cause() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert 'f"cause={type(error).__name__}: {error}; "' in source
