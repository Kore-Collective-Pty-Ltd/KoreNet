import os
import time
from datetime import datetime
from typing import Dict, Any, List, Optional

try:
    import requests
except Exception:
    requests = None

SENTINEL_URL = os.getenv("SENTINEL_GRPC_URL", "https://sentinel.korenet.cloud:443")
SENTINEL_BEARER = os.getenv("SENTINEL_BEARER")
SENTINEL_MODE = os.getenv("SENTINEL_MODE", "rest")

LEVEL_PRESETS = {
    "standard": ["hummingbird:3", "sniffsniff:3", "ledger:3"],
    "deep": ["hummingbird:4", "sniffsniff:4", "ledger:5"],
    "downstream": ["ledger:deep", "sniffsniff:5"],
}
def preset_levels(name: str) -> List[str]:
    return LEVEL_PRESETS.get(name, LEVEL_PRESETS["standard"])

def _disabled_response(uetr: str, levels: List[str], tags: List[str]) -> Dict[str, Any]:
    return {
        "status": "disabled",
        "reason": "SENTINEL_BEARER not set",
        "uetr": uetr,
        "levels": levels,
        "tags": tags,
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }

def fetch_traces(uetr: str, levels: List[str], tags: List[str]) -> Dict[str, Any]:
    if not SENTINEL_BEARER:
        return _disabled_response(uetr, levels, tags)
    if SENTINEL_MODE == "mock":
        now = datetime.utcnow().isoformat() + "Z"
        return {
            "status": "ok",
            "mode": "mock",
            "uetr": uetr,
            "levels": levels,
            "tags": tags,
            "generated_at": now,
            "sections": [
                {"type": "hummingbird", "level": 3, "summary": "mock behavioral analysis"},
                {"type": "sniffsniff", "level": 3, "summary": "mock downstream ledger monitor"},
                {"type": "ledger", "level": 4, "summary": "mock deep ledger trace"},
            ],
        }
    url = SENTINEL_URL.rstrip("/") + "/traces/v1/trace"
    payload = {"uetr": uetr, "levels": levels, "tags": tags}
    last_err = None
    for attempt in range(3):
        try:
            if requests is None:
                raise RuntimeError("requests not available")
            r = requests.post(url, headers={"Authorization": f"Bearer {SENTINEL_BEARER}"}, json=payload, timeout=8)
            r.raise_for_status()
            data = r.json()
            data["status"] = data.get("status", "ok")
            return data
        except Exception as e:
            last_err = str(e)
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
    return {"status": "error", "error": last_err or "unknown", "uetr": uetr, "levels": levels, "tags": tags}
