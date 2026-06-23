"""Doc Vault configuration — paths, audiences, and storage roots.

Mirrors the vector_zulu config convention: a single base data dir on the portal
PVC, overridable by env for dev/CI. No secrets live here.
"""
from __future__ import annotations

import os
from pathlib import Path

# Canonical audiences (must match taxonomy.yaml metadata_schema choices).
AUDIENCES: tuple[str, ...] = ("public", "regulator", "bank", "staff")

# Path to the canonical taxonomy. Ships next to this module; overridable so ops
# can mount a Guy-edited copy without rebuilding the image.
TAXONOMY_PATH = Path(
    os.environ.get(
        "KORENET_DOCVAULT_TAXONOMY",
        str(Path(__file__).resolve().parent / "taxonomy.yaml"),
    )
).resolve()

# Base data dir for the document index, blobs, grants and audit log.
_base_env = os.environ.get("KORENET_DOCVAULT_DATA_DIR")
if _base_env:
    DATA_DIR = Path(_base_env).resolve()
else:
    DATA_DIR = Path("/var/lib/korenet-portal/docvault").resolve()

INDEX_FILE = DATA_DIR / "index.json"
BLOBS_DIR = DATA_DIR / "blobs"
GRANTS_FILE = DATA_DIR / "grants.json"
AUDIT_LOG = DATA_DIR / "audit.jsonl"

# HMAC key for the audit hash chain. When absent the chain is still computed
# (sha256 linkage) but not HMAC-sealed — surfaced in the audit record.
AUDIT_KEY_ENV = "KORENET_DOCVAULT_AUDIT_KEY"


def ensure_directories() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BLOBS_DIR.mkdir(parents=True, exist_ok=True)
