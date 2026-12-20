import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "config" / "fleet" / "image-digests-77.7.7.json"


def test_korenet_api_digest_matches_live_deployed_manifest():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    entry = manifest["images"]["korenet-api"]

    assert entry["digest"] == "sha256:500a5cd463150922cc661fd39f44c02139c5bd9925153754f8f026562688bc92"
    assert entry["tag"] == "77.7.7"
    assert "20261214-golive-4a6885" in entry["resolvedFrom"]
