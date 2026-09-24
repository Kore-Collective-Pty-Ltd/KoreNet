"""Offline tests for RB-SEARCH-DISCOVERY-CATALOG-ROLLOUT-001."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

RUNBOOK_ID = "RB-SEARCH-DISCOVERY-CATALOG-ROLLOUT-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
IMAGE = "korenetsacr.azurecr.io/search-events@sha256:" + "a" * 64
CATALOG = Path(
    "services/search-events/searchevents/pipeline-project-discovery-catalog.json"
)


def invoke(repo_root: Path, params: dict, phrase: str = PHRASE):
    env = {
        **os.environ,
        "REPO_ROOT": str(repo_root),
        "KORENET_RUNBOOK_ID": RUNBOOK_ID,
        "KORENET_CORRELATION_ID": "00000000-0000-0000-0000-000000000001",
        "KORENET_CONFIRMATION_PHRASE": phrase,
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(params),
    }
    return subprocess.run(
        [sys.executable, "Scripts/rb_search_discovery_catalog_rollout_001.py"],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_dry_run_validates_digest_catalog_and_domains_without_kubectl():
    root = Path(__file__).resolve().parents[2]
    result = invoke(
        root,
        {
            "image": IMAGE,
            "catalogSha256": hashlib.sha256((root / CATALOG).read_bytes()).hexdigest(),
            "execute": False,
        },
    )
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["status"] == "COMPLETED"
    assert payload["mode"] == "DRY_RUN"
    assert payload["movesMoney"] is False
    assert payload["plan"]["expectedDomainCount"] == 11


def test_rejects_floating_image():
    root = Path(__file__).resolve().parents[2]
    result = invoke(
        root,
        {"image": "korenetsacr.azurecr.io/search-events:latest", "catalogSha256": "x"},
    )
    assert result.returncode == 5
    assert "immutable ACR digest" in result.stdout


def test_rejects_catalog_drift():
    root = Path(__file__).resolve().parents[2]
    result = invoke(root, {"image": IMAGE, "catalogSha256": "0" * 64})
    assert result.returncode == 7
    assert "Catalog SHA-256 mismatch" in result.stdout


def test_rejects_confirmation_phrase_mismatch():
    root = Path(__file__).resolve().parents[2]
    result = invoke(root, {"image": IMAGE, "catalogSha256": "0" * 64}, phrase="wrong")
    assert result.returncode == 3
    assert "Confirmation phrase mismatch" in result.stdout
