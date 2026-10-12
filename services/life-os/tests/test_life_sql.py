import importlib.util
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from life_sql import checkpoint, restore, canonical


def state(monkeypatch):
    monkeypatch.setenv("LIFE_PERSISTENCE_TEST_MODE", "true")
    spec = importlib.util.spec_from_file_location("life_sql_test_app", ROOT / "app.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_composition_checkpoint_replays_exact_ledger_and_relationships(monkeypatch):
    module = state(monkeypatch)
    document = checkpoint(module.STATE)
    recovered = restore(document, module.LifeState())
    assert recovered.ledger.journal() == module.STATE.ledger.journal()
    assert recovered.ledger.accounts() == module.STATE.ledger.accounts()
    assert recovered.wallets._ledger is recovered.ledger
    assert recovered.escrow._ledger is recovered.ledger
    assert recovered.ledger.validate()
    assert "dev-life-vc-signing-key" not in canonical(document)


def test_unapproved_checkpoint_class_fails_closed(monkeypatch):
    module = state(monkeypatch)
    document = checkpoint(module.STATE)
    document["nodes"][1]["type"] = "os:system"
    with pytest.raises(ValueError, match="Unapproved"):
        restore(document, module.LifeState())