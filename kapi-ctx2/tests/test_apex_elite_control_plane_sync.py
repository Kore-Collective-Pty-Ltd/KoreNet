from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "Scripts" / "sync_apex_elite_control_plane.py"


def _load():
    spec = importlib.util.spec_from_file_location("apex_sync", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sync = _load()


def test_all_apex_modules_match_canonical_topic_and_payload() -> None:
    schema = json.loads(
        (REPO_ROOT / "config/fleet/eventbus-message-schema.v1.json").read_text(
            encoding="utf-8"
        )
    )
    assert sync.CANONICAL_TOPIC in schema["properties"]["topic"]["enum"]
    assert sync.LEGACY_TOPIC not in schema["properties"]["topic"]["enum"]
    result = sync.synchronize(REPO_ROOT, check=True)
    assert result["generated"] == len(sync.generated_paths(REPO_ROOT))
    assert result["generated"] >= 36
    assert result["drift"] == []


def test_check_fails_when_generated_copy_drifts(tmp_path: Path) -> None:
    canonical = tmp_path / sync.CANONICAL_RELATIVE_PATH
    generated = tmp_path / "services/example/apex_elite_control_plane.py"
    canonical.parent.mkdir(parents=True)
    generated.parent.mkdir(parents=True)
    canonical.write_text(f'TOPIC = "{sync.CANONICAL_TOPIC}"\n', encoding="utf-8")
    generated.write_text('TOPIC = "drift"\n', encoding="utf-8")

    with pytest.raises(ValueError, match="services/example"):
        sync.synchronize(tmp_path, check=True)

    result = sync.synchronize(tmp_path, check=False)
    assert result["drift"] == ["services/example/apex_elite_control_plane.py"]
    assert generated.read_bytes() == canonical.read_bytes()
