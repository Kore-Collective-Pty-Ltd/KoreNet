from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def rollout(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "pack_auth_rollout_contract", ROOT / "Scripts/rb_portal_pack_auth_rollout_001.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def unexpected_io(*args, **kwargs):
        pytest.fail("Verifier must use mocked HTTP and must not spawn processes")

    monkeypatch.setattr(module.urllib.request, "urlopen", unexpected_io)
    monkeypatch.setattr(module.subprocess, "run", unexpected_io)
    monkeypatch.setattr(module.subprocess, "Popen", unexpected_io)
    return module


def test_verifier_checks_home_every_tenant_and_index(rollout, monkeypatch):
    requests = []

    def status(url):
        requests.append(url)
        return 200 if url == "https://korenet.cloud/" else 404

    monkeypatch.setattr(rollout, "_status", status)
    result = rollout.verify_pack_auth()
    assert requests == [
        "https://korenet.cloud/",
        *(f"https://korenet.cloud/packs/{tenant}/download" for tenant in rollout.PROBE_TENANTS),
        "https://korenet.cloud/packs",
    ]
    assert result == {
        "homeStatus": 200,
        "anonymousPacksIndexStatus": 404,
        "anonymousPackDownloadStatuses": dict.fromkeys(rollout.PROBE_TENANTS, 404),
    }


@pytest.mark.parametrize("position", range(6))
@pytest.mark.parametrize("bad_status", [200, 302, 401, 403, 500])
def test_verifier_refuses_unexpected_status(rollout, monkeypatch, position, bad_status):
    responses = [200, 404, 404, 404, 404, 404]
    responses[position] = 503 if position == 0 else bad_status
    observed = []

    def status(url):
        observed.append(url)
        return responses[len(observed) - 1]

    monkeypatch.setattr(rollout, "_status", status)
    with pytest.raises(RuntimeError, match="expected"):
        rollout.verify_pack_auth()
    assert len(observed) == position + 1


def test_verifier_propagates_transport_failure(rollout, monkeypatch):
    def status(url):
        raise TimeoutError("synthetic timeout")

    monkeypatch.setattr(rollout, "_status", status)
    with pytest.raises(TimeoutError, match="synthetic timeout"):
        rollout.verify_pack_auth()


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
