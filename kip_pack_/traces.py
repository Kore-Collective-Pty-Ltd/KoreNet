import os
import time
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

try:
    import requests
except Exception:
    requests = None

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
        "generated_at": datetime.now(timezone.utc).isoformat() + "Z",
    }


def _env() -> Dict[str, Optional[str]]:
    return {
        "url": os.getenv("SENTINEL_GRPC_URL", "https://sentinel.korenet.cloud:443"),
        "bearer": os.getenv("SENTINEL_BEARER"),
        "mode": os.getenv("SENTINEL_MODE", "rest"),
    }


def fetch_traces(uetr: str, levels: List[str], tags: List[str]) -> Dict[str, Any]:
    env = _env()
    bearer = env["bearer"]
    mode = env["mode"]
    base_url = env["url"]

    if not bearer:
        return _disabled_response(uetr, levels, tags)
    if mode == "mock":
        now = datetime.now(timezone.utc).isoformat() + "Z"
        return {
            "status": "ok",
            "mode": "mock",
            "uetr": uetr,
            "levels": levels,
            "tags": tags,
            "generated_at": now,
            "sections": [
                {
                    "type": "hummingbird",
                    "level": 3,
                    "summary": "local behavioral analysis (SENTINEL_MODE=mock)",
                },
                {
                    "type": "sniffsniff",
                    "level": 3,
                    "summary": "local downstream ledger monitor (SENTINEL_MODE=mock)",
                },
                {
                    "type": "ledger",
                    "level": 4,
                    "summary": "local deep ledger trace (SENTINEL_MODE=mock)",
                },
            ],
        }
    url = base_url.rstrip("/") + "/traces/v1/trace"
    payload = {"uetr": uetr, "levels": levels, "tags": tags}
    last_err = None
    for attempt in range(3):
        try:
            if requests is None:
                raise RuntimeError("requests not available")
            r = requests.post(
                url,
                headers={"Authorization": f"Bearer {bearer}"},
                json=payload,
                timeout=8,
            )
            r.raise_for_status()
            data = r.json()
            data["status"] = data.get("status", "ok")
            return data
        except Exception as e:
            last_err = str(e)
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
    return {
        "status": "error",
        "error": last_err or "unknown",
        "uetr": uetr,
        "levels": levels,
        "tags": tags,
    }
