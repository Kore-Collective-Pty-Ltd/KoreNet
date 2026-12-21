import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "config" / "fleet" / "image-digests-77.7.7.json"


def test_korenet_api_digest_matches_live_deployed_manifest():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    entry = manifest["images"]["korenet-api"]

    assert (
        entry["digest"]
        == "sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a"
    )
    assert entry["tag"] == "77.7.7"
    assert "20261216-unified-golive" in entry["resolvedFrom"]
