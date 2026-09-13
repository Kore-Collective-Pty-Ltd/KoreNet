"""Offline compatibility tests for profile and application version metadata."""

import pytest

from services.shared.portal_sovereign_profile import (
    PORTAL_VERSION_OMEGA,
    build_sovereign_ui_config,
    merge_health_payload,
    render_sovereign_banner_html,
)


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
    profile = build_sovereign_ui_config("CRM Portal", public_url="https://example.invalid/")
    assert profile["version"] == profile["profile_version"] == PORTAL_VERSION_OMEGA
    assert profile["portal"] == "crm-portal"
    assert profile["public_url"] == "https://example.invalid"
    assert f"v{PORTAL_VERSION_OMEGA}" in render_sovereign_banner_html(profile)


def test_merge_retains_existing_profile_fields():
    profile = build_sovereign_ui_config("crm")
    merged = merge_health_payload({}, "crm")["sovereign_profile"]
    for key in ("tier_label", "apex_grade", "omega_ultra", "activation"):
        assert merged[key] == profile[key]


@pytest.mark.parametrize("version", ["1.2.3", "release-source-sha", "", None, PORTAL_VERSION_OMEGA])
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
    profile = build_sovereign_ui_config("crm", application_version='<release&"candidate">')
    banner = render_sovereign_banner_html(profile)
    assert '<release&"candidate">' not in banner
    assert "Application v&lt;release&amp;&quot;candidate&quot;&gt;" in banner