import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "config" / "fleet" / "image-digests-77.7.7.json"


def test_korenet_api_digest_matches_live_deployed_manifest():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    entry = manifest["images"]["korenet-api"]

    assert entry["digest"] == "sha256:38d78e74ac0a8df4908741519b41f5001f55166adcd42e83894868fa297cb502"
    assert entry["tag"] == "77.7.7"
    assert "20261206-0c728fa94e" in entry["resolvedFrom"]
