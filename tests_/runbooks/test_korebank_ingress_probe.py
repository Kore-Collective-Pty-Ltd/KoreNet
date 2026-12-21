"""Guard the KoreBank ingress ownership probe against unbounded snapshots.

A cluster-wide `kubectl get ingress -A -o json` blocks the executor event loop
long enough for the liveness probe to fail, which kills the runbook mid-flight.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "Scripts" / "rb_korebank_site_rollout_001.py"


def _load():
    spec = importlib.util.spec_from_file_location(
        "rb_korebank_site_rollout_001", SCRIPT
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ingress_probe_is_compact() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert '"get", "ingress", "-A", "-o", "json"' not in source
    assert "custom-columns=NS:.metadata.namespace" in source
    assert '"--no-headers"' in source


def test_exclusive_owner_accepts_single_canonical_owner(monkeypatch) -> None:
    module = _load()
    rows = "\n".join(
        [
            "default   banking-portal   korebank.korenet.cloud",
            "default   crm-portal       crm.korenet.cloud",
            "korenet   other            a.korenet.cloud,b.korenet.cloud",
            "default   no-rules         <none>",
        ]
    )
    monkeypatch.setattr(
        module,
        "kubectl",
        lambda *_args, **_kwargs: type("R", (), {"returncode": 0, "stdout": rows})(),
    )
    assert module.verify_exclusive_owner() == ["default/banking-portal"]


def test_exclusive_owner_rejects_multiple_owners(monkeypatch) -> None:
    module = _load()
    rows = "\n".join(
        [
            "default   banking-portal   korebank.korenet.cloud",
            "korenet   legacy-banking   korebank.korenet.cloud",
        ]
    )
    monkeypatch.setattr(
        module,
        "kubectl",
        lambda *_args, **_kwargs: type("R", (), {"returncode": 0, "stdout": rows})(),
    )
    with pytest.raises(module.RunbookError):
        module.verify_exclusive_owner()


def test_exclusive_owner_fails_closed_on_malformed_output(monkeypatch) -> None:
    module = _load()
    monkeypatch.setattr(
        module,
        "kubectl",
        lambda *_args, **_kwargs: type(
            "R", (), {"returncode": 0, "stdout": "default banking-portal"}
        )(),
    )
    with pytest.raises(module.RunbookError):
        module.verify_exclusive_owner()
