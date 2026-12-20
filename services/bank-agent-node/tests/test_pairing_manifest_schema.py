"""Schema conformance for deployable USETTL pairing manifests."""
from __future__ import annotations

import json
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[3]


def test_all_usettl_pairing_manifests_validate():
    schema = json.loads((ROOT / "config/ksscp/pairing-manifest.schema.json").read_text(encoding="utf-8"))
    manifests = sorted((ROOT / "config/usettl/pairing-manifests").glob("*.json"))
    assert manifests, "expected deployable USETTL pairing manifests"
    errors = []
    for path in manifests:
        data = json.loads(path.read_text(encoding="utf-8"))
        try:
            jsonschema.validate(data, schema)
        except jsonschema.ValidationError as exc:
            errors.append(f"{path.name}: {exc.message}")
    assert errors == []


def test_active_manifests_have_revocation_state():
    manifests = sorted((ROOT / "config/usettl/pairing-manifests").glob("*.json"))
    assert manifests
    missing = [p.name for p in manifests if "revocationState" not in json.loads(p.read_text(encoding="utf-8"))]
    assert missing == []
