import os
from typing import Dict, Any, List

def fetch_traces(uetr: str, levels: List[str], tags: List[str]) -> Dict[str, Any]:
    token = os.getenv("SENTINEL_BEARER", "")
    url = os.getenv("SENTINEL_GRPC_URL", "sentinel.korenet.cloud:443")
    return {
        "uetr": uetr,
        "levels": levels,
        "tags": tags,
        "service": url,
        "status": "mocked",
        "sections": [
            {"type": "hummingbird", "level": 3, "summary": "behavioral analysis"},
            {"type": "sniffsniff", "level": 3, "summary": "downstream ledger monitor"},
            {"type": "ledger", "level": 4, "summary": "deep ledger trace"},
        ],
    }
