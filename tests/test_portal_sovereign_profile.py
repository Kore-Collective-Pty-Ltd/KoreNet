"""Offline tests for profile provenance and application version metadata."""

import importlib.util
import sys
from copy import deepcopy
from pathlib import Path
from types import ModuleType

import pytest


def _load_profile() -> ModuleType:
    path = (
        Path(__file__).resolve().parents[1]
        / "services/shared/portal_sovereign_profile.py"
    )
    spec = importlib.util.spec_from_file_location("_portal_profile_tests", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_profile = _load_profile()
PORTAL_VERSION_OMEGA = _profile.PORTAL_VERSION_OMEGA
build_instrument_sovereign_envelope = _profile.build_instrument_sovereign_envelope
build_sovereign_ui_config = _profile.build_sovereign_ui_config
merge_health_payload = _profile.merge_health_payload
render_ncd_tier_badges_html = _profile.render_ncd_tier_badges_html
render_sovereign_banner_html = _profile.render_sovereign_banner_html


def test_profile_import_preserves_foreign_services_modules(monkeypatch):
    names = (
        "services",
        "services.shared",
        "services.shared.portal_sovereign_profile",
    )
    foreign = {name: ModuleType(name) for name in names}
    for name, module in foreign.items():
        monkeypatch.setitem(sys.modules, name, module)
    previous_path = sys.path[:]

    loaded = _load_profile()

    assert all(sys.modules[name] is module for name, module in foreign.items())
    assert sys.path == previous_path
    assert loaded is not foreign[names[-1]]
    assert loaded.build_sovereign_ui_config("crm")["portal"] == "crm"


@pytest.mark.parametrize("version", ["1.2.3", "release-source-sha", "", None])
def test_merge_preserves_supplied_application_version(version):
    base = {"version": version, "status": "ready", "application": {"name": "portal"}}
    result = merge_health_payload(base, "crm", public_url="https://example.invalid/")
    assert result is base
    assert result["version"] == version
    assert result["status"] == "ready"
    assert result["application"] == {"name": "portal"}
    assert result["sovereign_profile"]["profile_version"] == PORTAL_VERSION_OMEGA


def test_merge_does_not_invent_missing_application_version():
    result = merge_health_payload({}, "ncd")
    assert "version" not in result
    assert result["sovereign_profile"]["profile_version"] == PORTAL_VERSION_OMEGA


def test_ui_profile_retains_legacy_version_and_banner_contract():
    profile = build_sovereign_ui_config(
        "CRM Portal", public_url="https://example.invalid/"
    )
    assert profile["version"] == profile["profile_version"] == PORTAL_VERSION_OMEGA
    assert profile["portal"] == "crm-portal"
    assert profile["public_url"] == "https://example.invalid"
    assert f"v{PORTAL_VERSION_OMEGA}" in render_sovereign_banner_html(profile)


def test_merge_retains_existing_profile_fields():
    profile = build_sovereign_ui_config("crm")
    merged = merge_health_payload({}, "crm")["sovereign_profile"]
    for key in ("tier_label", "apex_grade", "omega_ultra", "activation"):
        assert merged[key] == profile[key]


@pytest.mark.parametrize(
    "version", ["1.2.3", "release-source-sha", "", None, PORTAL_VERSION_OMEGA]
)
def test_ui_profile_distinguishes_application_release_from_profile(version):
    profile = build_sovereign_ui_config("crm", application_version=version)
    assert profile["application_version"] == version
    assert profile["version"] == (PORTAL_VERSION_OMEGA if version is None else version)
    assert profile["profile_version"] == PORTAL_VERSION_OMEGA
    banner = render_sovereign_banner_html(profile)
    assert f"Profile v{PORTAL_VERSION_OMEGA}" in banner
    if version not in (None, ""):
        assert f"Application v{version}" in banner
    else:
        assert "Application v" not in banner
    assert "deploy" not in banner.lower()


def test_default_banner_labels_profile_without_claiming_application_release():
    banner = render_sovereign_banner_html(build_sovereign_ui_config("ncd"))
    assert f"Profile v{PORTAL_VERSION_OMEGA}" in banner
    assert "Application v" not in banner


def test_banner_preserves_legacy_caller_application_version():
    profile = {"version": "caller-release", "profile_version": PORTAL_VERSION_OMEGA}
    banner = render_sovereign_banner_html(profile)
    assert "Application vcaller-release" in banner
    assert f"Profile v{PORTAL_VERSION_OMEGA}" in banner
    assert profile["version"] == "caller-release"


def test_banner_escapes_caller_release():
    profile = build_sovereign_ui_config(
        "crm", application_version='<release&"candidate">'
    )
    banner = render_sovereign_banner_html(profile)
    assert '<release&"candidate">' not in banner
    assert "Application v&lt;release&amp;&quot;candidate&quot;&gt;" in banner


@pytest.mark.parametrize("audit_setting", [None, "true", "false"])
def test_profile_configuration_is_not_external_evidence(monkeypatch, audit_setting):
    monkeypatch.delenv("QUANTUM_GLOBAL_AUDIT", raising=False)
    monkeypatch.delenv("QUANTUM_GLOBAL_AUDIT_ENABLED", raising=False)
    if audit_setting is not None:
        monkeypatch.setenv("QUANTUM_GLOBAL_AUDIT", audit_setting)
    profile = build_sovereign_ui_config("crm")
    envelope = build_instrument_sovereign_envelope()
    for result in (profile, envelope):
        assert result["externally_verified"] is False
        assert result["evidence_scope"] == "CONFIGURED_PROFILE_ONLY"
        assert result["frameworks_scope"] == "INTERNAL_CATALOGUE_NOT_CERTIFICATION"
        assert result["onekore_network"] == "UNVERIFIED"
        assert result["omniversal_ledger"] == "UNVERIFIED"
    assert envelope["sovereign_certified"] is False
    assert envelope["quantum_global_audit_status"] == "UNVERIFIED"
    assert envelope["universal_registry"] == "UNVERIFIED"
    assert envelope["unverified_claims"] == {"instrument": {}, "omega": {}}


@pytest.mark.parametrize("certified", [True, "CERTIFIED", "true", False])
def test_instrument_claims_are_preserved_without_attestation(certified):
    instrument = {
        "sovereign_cert_id": "self-issued-id",
        "sovereign_cert_hash": "self-computed-digest",
        "sovereign_certified": certified,
        "omega777_id": "internal-id",
        "omega_infinity_ref": "internal-ref",
        "quantum_global_apex": "CERTIFIED",
        "sovereign_signature": "unverified-signature",
        "certified_at": "2026-09-13T00:00:00Z",
        "verification_url": "https://example.invalid/verification",
    }
    original = deepcopy(instrument)
    envelope = build_instrument_sovereign_envelope(instrument)
    assert instrument == original
    assert envelope["unverified_claims"]["instrument"] == original
    assert envelope["sovereign_certified"] is False
    assert envelope["externally_verified"] is False
    assert envelope["quantum_global_audit_status"] == "UNVERIFIED"
    for key in instrument.keys() - {"sovereign_certified"}:
        assert key not in envelope


def test_omega_claims_cannot_promote_or_override_profile_evidence():
    omega = {
        "externally_verified": True,
        "sovereign_certified": True,
        "quantum_global_audit_status": "CERTIFIED",
        "onekore_network": "ACTIVE",
        "omniversal_ledger": "SYNCHRONIZED",
        "universal_registry": "REGISTERED",
        "status": "CERTIFIED",
        "ready": True,
        "issuing_authority": "self-asserted-authority",
        "verification_url": "https://example.invalid/verification",
        "frameworks": ["self-asserted-certification"],
        "evidence_scope": "EXTERNALLY_VERIFIED",
        "frameworks_scope": "EXTERNAL_CERTIFICATION",
        "unverified_claims": {"externally_verified": True},
        "custom_metadata": {"source": "caller"},
    }
    original = deepcopy(omega)
    baseline = build_instrument_sovereign_envelope()
    envelope = build_instrument_sovereign_envelope(omega=omega)
    assert omega == original
    assert envelope["unverified_claims"]["omega"] == original
    for key in baseline.keys() - {"unverified_claims"}:
        assert envelope[key] == baseline[key]
    assert envelope.keys() == baseline.keys()


def test_health_merge_preserves_human_application_status_without_attesting_profile():
    base = {"status": "ready", "authenticated": True, "actions": ["view", "approve"]}
    original = deepcopy(base)
    result = merge_health_payload(base, "crm")
    assert result is base
    for key, value in original.items():
        assert result[key] == value
    assert result["sovereign_profile"]["externally_verified"] is False
    assert result["sovereign_profile"]["evidence_scope"] == "CONFIGURED_PROFILE_ONLY"
    assert result.keys() == original.keys() | {"sovereign_profile"}


def test_profile_renderers_label_configuration_without_federation_claim():
    profile = build_sovereign_ui_config("ncd")
    banner = render_sovereign_banner_html(profile)
    badges = render_ncd_tier_badges_html(profile)
    assert "Configured profile:" in banner
    assert "Configured profile:" in badges
    assert "CRM-NCD federated" not in banner
    assert "CRM-NCD federation: unverified" in banner


def test_profile_renderers_escape_configured_labels():
    profile = {
        "tier_label": "<b>CERTIFIED</b>",
        "apex_grade": "<b>VERIFIED</b>",
        "orchestration_level": "<b>READY</b>",
    }
    banner = render_sovereign_banner_html(profile)
    badges = render_ncd_tier_badges_html(profile)
    for label in profile.values():
        assert label not in banner
    assert profile["tier_label"] not in badges
    assert "Configured profile: &lt;b&gt;CERTIFIED&lt;/b&gt;" in banner
    assert "Configured profile: &lt;b&gt;CERTIFIED&lt;/b&gt;" in badges
