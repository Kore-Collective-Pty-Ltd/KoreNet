"""RB-DBSMBC-BOJ-MARINE-FINMIN-USD291T-HOLD-001 — four tranches to BOJ settlement, HELD.
WIP — checked in per owner instruction, not yet executed/validated.
Owner-directed. Verbatim outcomes. No bank transmission exists; internal crossing only.
"""

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

RUNBOOK = "RB-DBSMBC-BOJ-MARINE-FINMIN-USD291T-HOLD-001"
REPO = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parent.parent))
EVIDENCE_DIR = Path(
    os.environ.get(
        "KORENET_SOVEREIGN_EVIDENCE_DIR", REPO / "deployments" / "sovereign_evidence"
    )
)
MCP_BASE = os.environ.get(
    "MCP_SOVEREIGN_GATEWAY_URL", "https://mcp-sovereign.korenet.cloud"
).rstrip("/")

TRANCHES = [
    {
        "id": "TRANCHE-101T",
        "amount": "101000000000000.00",
        "earmark": "Marine Foundation",
    },
    {
        "id": "TRANCHE-100T",
        "amount": "100000000000000.00",
        "earmark": "Marine Foundation",
    },
    {
        "id": "TRANCHE-45T-A",
        "amount": "45000000000000.00",
        "earmark": "Finance Ministry via BOJ settlement",
        "structure": "VAULT AT BANK OF JAPAN",
    },
    {
        "id": "TRANCHE-45T-B",
        "amount": "45000000000000.00",
        "earmark": "Finance Ministry via BOJ settlement",
        "structure": "VAULT AT BANK OF JAPAN",
    },
]
# NOTE: full implementation paused per owner instruction 2026-12-13 — handler
# skeleton committed; execution sequence to follow the -006 pattern:
# crossing_create -> reservation -> match -> register -> settle -> sync -> evidence
# per tranche, HELD-at-settlement semantics throughout, TRN/RTN per tranche.
