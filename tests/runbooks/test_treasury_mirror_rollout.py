"""Offline tests for RB-TREASURY-MIRROR-ROLLOUT-001."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

RUNBOOK_ID = "RB-TREASURY-MIRROR-ROLLOUT-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
IMAGES = {
    "koretreasury": "korenetsacr.azurecr.io/koretreasury@sha256:" + "a" * 64,
    "treasuryOs": "korenetsacr.azurecr.io/omega10-treasury-os@sha256:" + "b" * 64,
    "mcpTreasuryOs": "korenetsacr.azurecr.io/mcp-treasury-os-server@sha256:" + "c" * 64,
}


def invoke(repo_root: Path, params: dict, phrase: str = PHRASE):
    env = {
        **os.environ,
        "REPO_ROOT": str(repo_root),
        "KORENET_RUNBOOK_ID": RUNBOOK_ID,
        "KORENET_CORRELATION_ID": "00000000-0000-4000-8000-000000000001",
        "KORENET_CONFIRMATION_PHRASE": phrase,
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(params),
    }
    return subprocess.run(
        [sys.executable, "Scripts/rb_treasury_mirror_rollout_001.py"],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def valid_params(root: Path) -> dict:
    return {
        "images": dict(IMAGES),
        "manifestSha256": {
            "koretreasury": hashlib.sha256(
                (root / "services/koretreasury/k8s.yaml").read_bytes()
            ).hexdigest(),
            "treasuryOs": hashlib.sha256(
                (root / "deploy/omega10/treasury-os/k8s.yaml").read_bytes()
            ).hexdigest(),
        },
        "execute": False,
    }


def test_dry_run_validates_all_digests_manifests_and_config_without_kubectl():
    root = Path(__file__).resolve().parents[2]
    result = invoke(root, valid_params(root))
    assert result.returncode == 0, result.stdout + result.stderr
    payload = json.loads(result.stdout)
    assert payload["status"] == "COMPLETED"
    assert payload["mode"] == "DRY_RUN"
    assert payload["movesMoney"] is False
    assert payload["plan"]["configMap"] == "omega10-tos-config"


def test_rejects_floating_image():
    root = Path(__file__).resolve().parents[2]
    params = valid_params(root)
    params["images"]["koretreasury"] = "korenetsacr.azurecr.io/koretreasury:latest"
    result = invoke(root, params)
    assert result.returncode == 6
    assert "immutable ACR digest" in result.stdout


def test_rejects_manifest_drift():
    root = Path(__file__).resolve().parents[2]
    params = valid_params(root)
    params["manifestSha256"]["treasuryOs"] = "0" * 64
    result = invoke(root, params)
    assert result.returncode == 9
    assert "Manifest SHA-256 mismatch" in result.stdout


def test_rejects_confirmation_phrase_mismatch():
    root = Path(__file__).resolve().parents[2]
    result = invoke(root, valid_params(root), phrase="wrong")
    assert result.returncode == 3
    assert "Confirmation phrase mismatch" in result.stdout


def test_executor_registers_dispatches_and_packages_rollout_assets():
    root = Path(__file__).resolve().parents[2]
    index = (root / "Tools/runbook-executor/src/index.ts").read_text(encoding="utf-8")
    dockerfile = (root / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )

    assert "const TREASURY_MIRROR_ROLLOUT_RUNBOOK_ID" in index
    assert "RUNBOOK_DISABLE_TREASURY_MIRROR_ROLLOUT" in index
    assert "Scripts/rb_treasury_mirror_rollout_001.py" in index
    assert (
        "requiredParams: ['images', 'manifestSha256', 'executionIntentObject']" in index
    )
    # The executor stages its runtime payload through a curated manifest
    # rather than per-file Dockerfile COPY layers.
    manifest = (root / "Tools/runbook-executor/runtime-payload-manifest.txt").read_text(
        encoding="utf-8"
    )
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    for asset in (
        "Scripts/rb_treasury_mirror_rollout_001.py",
        "services/koretreasury/k8s.yaml",
        "deploy/omega10/treasury-os/k8s.yaml",
    ):
        assert f"{asset}|{asset}" in manifest.splitlines()


def test_koretreasury_image_contains_mirror_and_rollout_restarts_config_consumers():
    root = Path(__file__).resolve().parents[2]
    service_dockerfile = (root / "services/koretreasury/Dockerfile").read_text(
        encoding="utf-8"
    )
    script = (root / "Scripts/rb_treasury_mirror_rollout_001.py").read_text(
        encoding="utf-8"
    )

    assert "koretreasury/mirror.py" in service_dockerfile
    assert 'for deployment in ("omega10-treasury-os", "mcp-treasury-os")' in script
    assert '"restart"' in script
    assert 'listener.bind(("127.0.0.1", 0))' in script
