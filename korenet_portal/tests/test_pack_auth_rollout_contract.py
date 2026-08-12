from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_rollout_requires_anonymous_pack_index_to_be_hidden():
    script = (ROOT / "Scripts/rb_portal_pack_auth_rollout_001.py").read_text()
    spec = (ROOT / "config/runbooks/RB-PORTAL-PACK-AUTH-ROLLOUT-001.yaml").read_text()

    assert "anonymous /packs returned HTTP {packs_page}, expected 404" in script
    assert '"anonymousPacksIndexStatus": packs_page' in script
    assert "anonymousPacksIndexReturns404" in spec
    assert "authenticatedTenantSeesOnlyOwnPack" in spec


def test_executor_image_packages_pack_auth_runbook():
    dockerfile = (ROOT / "Tools/runbook-executor/Dockerfile").read_text()

    assert "Scripts/rb_portal_pack_auth_rollout_001.py" in dockerfile
    assert "config/runbooks/RB-PORTAL-PACK-AUTH-ROLLOUT-001.yaml" in dockerfile


def test_portal_overlay_is_pinned_and_replaces_only_pack_auth_files():
    overlay = (ROOT / "korenet_portal/Dockerfile.pack-auth-overlay").read_text()
    instructions = [
        line.strip()
        for line in overlay.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]

    assert instructions == [
        "FROM korenetsacr.azurecr.io/korenet-portal@sha256:f1ce35a20350d15a624fa2d6d9d0f3d0b04dd9df99b0d223416a4e6481ec3201",
        "COPY korenet_portal/app/main.py /app/app/main.py",
        "COPY korenet_portal/app/templates/packs.html /app/app/templates/packs.html",
    ]
