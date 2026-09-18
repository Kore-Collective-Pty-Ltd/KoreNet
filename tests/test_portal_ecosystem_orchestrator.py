"""Tests for portal ecosystem orchestrator and integration mesh."""

from __future__ import annotations

import importlib
import subprocess
import sys
import types
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

_PACKAGE_NAME = "_korenet_portal_ecosystem_test_shared"
_package = types.ModuleType(_PACKAGE_NAME)
_package.__path__ = [str(ROOT / "services" / "shared")]
with pytest.MonkeyPatch.context() as _imports:
    _imports.setitem(sys.modules, _PACKAGE_NAME, _package)
    orchestrator = importlib.import_module(
        f"{_PACKAGE_NAME}.portal_ecosystem_orchestrator"
    )
    integration_mesh = importlib.import_module(
        f"{_PACKAGE_NAME}.portal_integration_mesh"
    )
    profile = importlib.import_module(f"{_PACKAGE_NAME}.portal_sovereign_profile")

cross_integrate = orchestrator.cross_integrate
deploy = orchestrator.deploy
enhance = orchestrator.enhance
monitor = orchestrator.monitor
orchestrate_triple_validate_monitor_deploy = (
    orchestrator.orchestrate_triple_validate_monitor_deploy
)
validate = orchestrator.validate
build_integration_status = integration_mesh.build_integration_status
probe_portal = integration_mesh.probe_portal
CANONICAL_PASSPORT_TIER = profile.CANONICAL_PASSPORT_TIER
get_omega777_frameworks = profile.get_omega777_frameworks


@pytest.fixture(autouse=True)
def offline_portal_transport(monkeypatch):
    def unavailable(*args, **kwargs):
        raise urllib.error.URLError("offline test transport")

    monkeypatch.setattr(integration_mesh.urllib.request, "urlopen", unavailable)


def test_sovereign_frameworks_include_portal_mesh():
    frameworks = get_omega777_frameworks()
    assert any("Portal Ecosystem" in f for f in frameworks)
    assert any("OneKore" in f for f in frameworks)


@pytest.mark.parametrize("conflict_mode", ["cached", "search-path"])
def test_collection_ignores_conflicting_services_package(tmp_path, conflict_mode):
    package = tmp_path / "services"
    package.mkdir()
    (package / "__init__.py").write_text(
        "raise AssertionError('Unrelated services package was imported')\n",
        encoding="utf-8",
    )
    script = """
import pathlib
import runpy
import sys
import types

test_path, conflict_path, mode = sys.argv[1:]
sys.path.insert(0, conflict_path)
conflict = types.ModuleType('services')
conflict.__path__ = [str(pathlib.Path(conflict_path) / 'services')]
if mode == 'cached':
    sys.modules['services'] = conflict
original_path = list(sys.path)
loaded = runpy.run_path(test_path)
expected = pathlib.Path(test_path).resolve().parents[1] / 'services' / 'shared'
for name in ('orchestrator', 'integration_mesh', 'profile'):
    assert pathlib.Path(loaded[name].__file__).resolve().parent == expected
assert loaded['orchestrator'].get_omega777_frameworks is loaded['profile'].get_omega777_frameworks
assert loaded['integration_mesh'].build_sovereign_ui_config is loaded['profile'].build_sovereign_ui_config
assert any('Portal Ecosystem' in item for item in loaded['get_omega777_frameworks']())
assert sys.path == original_path
assert '_korenet_portal_ecosystem_test_shared' not in sys.modules
if mode == 'cached':
    assert sys.modules['services'] is conflict
else:
    assert 'services' not in sys.modules
"""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(Path(__file__).resolve()),
            str(tmp_path),
            conflict_mode,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("mode", ["package", "standalone"])
def test_shared_imports_resolve_matching_dependencies(mode):
    script = """
import importlib
import pathlib
import sys
import types

mode = sys.argv[1]
names = ('portal_sovereign_profile', 'portal_integration_mesh', 'portal_ecosystem_orchestrator')
conflicts = {}
if mode == 'package':
    for name in names:
        conflicts[name] = types.ModuleType(name)
        sys.modules[name] = conflicts[name]
    prefix = 'services.shared.'
else:
    sys.path.insert(0, str(pathlib.Path.cwd() / 'services' / 'shared'))
    prefix = ''
orchestrator = importlib.import_module(prefix + 'portal_ecosystem_orchestrator')
mesh = importlib.import_module(prefix + 'portal_integration_mesh')
profile = importlib.import_module(prefix + 'portal_sovereign_profile')
assert orchestrator.get_omega777_frameworks is profile.get_omega777_frameworks
assert orchestrator.build_integration_status is mesh.build_integration_status
assert mesh.build_sovereign_ui_config is profile.build_sovereign_ui_config
assert any('Portal Ecosystem' in name for name in profile.get_omega777_frameworks())
assert all(sys.modules[name] is module for name, module in conflicts.items())
"""
    result = subprocess.run(
        [sys.executable, "-c", script, mode],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_build_integration_status_structure():
    status = build_integration_status("admin", no_recurse=True)
    assert status["portal"] == "admin"
    assert status["passport_tier"] == CANONICAL_PASSPORT_TIER
    assert "peers" in status
    assert "sovereign_profile" in status
    assert status["federation_grade"]


def test_enhance_returns_portal_inventory():
    result = enhance(correlation_id="test-corr-enhance")
    assert result["operation"] == "ENHANCE"
    assert result["correlationId"] == "test-corr-enhance"
    assert result["portalCount"] >= 1
    assert "frameworks" in result


def test_validate_fail_open_offline():
    result = validate(correlation_id="test-corr-val", fail_closed=False)
    assert "valid" in result
    assert result["operation"] == "VALIDATE"
    assert "peerMatrix" in result


def test_cross_integrate_targets():
    result = cross_integrate(
        correlation_id="test-corr-xi", targets=["OneKore", "Passport"]
    )
    assert result["operation"] == "CROSS_INTEGRATE"
    assert result["targetsTotal"] == 2
    assert len(result["results"]) == 2
    passport = next(item for item in result["results"] if item["target"] == "Passport")
    assert passport["synced"] is False
    assert passport["healthStatus"] == "DECLARED_NOT_PROBED"


def test_deploy_manifest_inventory():
    result = deploy(correlation_id="test-corr-dep")
    assert result["operation"] == "DEPLOY"
    assert isinstance(result["manifests"], list)
    assert len(result["manifests"]) >= 1


def test_monitor_returns_status():
    result = monitor(correlation_id="test-corr-mon")
    assert result["operation"] == "MONITOR"
    assert "portalsTotal" in result
    assert result["status"] in ("OPERATIONAL", "DEGRADED")


def test_triple_cycle_three_iterations():
    result = orchestrate_triple_validate_monitor_deploy(
        correlation_id="test-corr-triple",
        repeat=3,
    )
    assert result["operation"] == "TRIPLE_VALIDATE_MONITOR_DEPLOY"
    assert len(result["cycleResults"]) == 3
    for i, cycle in enumerate(result["cycleResults"], start=1):
        assert cycle["cycle"] == i
        assert "validate" in cycle
        assert "monitor" in cycle
        assert "deploy" in cycle


def test_probe_portal_unreachable_host(monkeypatch):
    monkeypatch.setenv("ADMIN_PORTAL_PUBLIC_URL", "http://127.0.0.1:1")
    probe = probe_portal("admin", path="/health", use_https=False, timeout=0.5)
    assert probe["key"] == "admin"
    assert probe["reachable"] is False
    assert probe["healthy"] is False


def test_probe_portal_http_error_is_reachable_but_unhealthy(monkeypatch):
    def raise_http_error(*_args, **_kwargs):
        raise urllib.error.HTTPError(
            "https://admin.korenet.cloud/health",
            503,
            "Service Unavailable",
            {},
            None,
        )

    monkeypatch.setattr(integration_mesh.urllib.request, "urlopen", raise_http_error)
    probe = probe_portal("admin", path="/health", timeout=0.5)
    assert probe["reachable"] is True
    assert probe["healthy"] is False
    assert probe["httpStatus"] == 503


def test_validate_fail_closed_rejects_one_unhealthy_portal(monkeypatch):
    healthy = {"key": "one", "reachable": True, "healthy": True}
    unhealthy = {"key": "crm", "reachable": True, "healthy": False}
    calls = iter([[healthy, unhealthy], [healthy, unhealthy]])
    monkeypatch.setattr(
        orchestrator, "probe_all_portals", lambda **_kwargs: next(calls)
    )
    monkeypatch.setattr(
        orchestrator,
        "build_integration_status",
        lambda *_args, **_kwargs: {
            "mesh_status": "DEGRADED",
            "peer_reachable": 1,
            "peer_total": 2,
            "federation_grade": "TEST",
        },
    )
    result = validate(correlation_id="test-strict", fail_closed=True)
    assert result["valid"] is False
    assert result["success"] is False
    assert result["healthRatio"] == 0.5
    assert result["integrationRatio"] == 0.5
