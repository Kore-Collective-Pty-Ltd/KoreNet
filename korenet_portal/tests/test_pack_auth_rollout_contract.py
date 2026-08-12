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
