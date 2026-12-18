"""Regression tests for Scripts/validate_golive_registry.py (G-P1-007).

The readiness registry drifted from reality in both directions: entries named
hosts no ingress claimed (false REDs) and a mistyped host could be answered by
the ``*.korenet.cloud`` wildcard with korenet-api's health document (false
GREENs). These tests pin the validator's verdicts on synthetic ingress sets.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from validate_golive_registry import (  # noqa: E402
    check_registry,
    path_matches,
)


def _ingress(host: str, paths: list[tuple[str, str]], wildcard: bool = False) -> dict:
    h = f"*.{host}" if wildcard else host
    return {
        "metadata": {"namespace": "default", "name": f"ing-{h}"},
        "spec": {
            "rules": [
                {
                    "host": h,
                    "http": {
                        "paths": [
                            {
                                "path": p,
                                "pathType": t,
                                "backend": {"service": {"name": "svc", "port": {"number": 80}}},
                            }
                            for p, t in paths
                        ]
                    },
                }
            ]
        },
    }


def _registry(entries: list[dict], verified_at: str | None = "2026-12-03") -> dict:
    reg = {"version": "test", "controlPlanes": entries}
    if verified_at is not None:
        reg["verifiedAt"] = verified_at
    return reg


def _entry(id_: str, url: str, **extra) -> dict:
    return {"id": id_, "plane": "test", "url": url, **extra}


def _issues(result: dict) -> set[str]:
    return {f["issue"] for f in result["findings"]}


class TestPathMatches:
    def test_exact_requires_equality(self):
        assert path_matches("/api/messages", "Exact", "/api/messages")
        assert not path_matches("/api/messages", "Exact", "/api/messages/")
        assert not path_matches("/api/messages", "Exact", "/health")

    def test_prefix_is_element_wise(self):
        assert path_matches("/health", "Prefix", "/health")
        assert path_matches("/health", "Prefix", "/health/live")
        # k8s matches on path elements: /health must NOT cover /healthz
        assert not path_matches("/health", "Prefix", "/healthz")

    def test_root_prefix_covers_all(self):
        assert path_matches("/", "Prefix", "/anything/at/all")

    def test_implementation_specific_treated_as_prefix(self):
        assert path_matches("/api", "ImplementationSpecific", "/api/v1/fleet/health")


class TestHostCoverage:
    def test_dedicated_ingress_host_and_path_is_clean(self):
        items = [_ingress("pnr.korenet.cloud", [("/", "Prefix")])]
        reg = _registry([_entry("kors-pnr", "https://pnr.korenet.cloud/health")])
        result = check_registry(reg, items, max_age_days=45)
        assert result["findings"] == []

    def test_host_with_no_ingress_is_flagged(self):
        items = [_ingress("other.korenet.cloud", [("/", "Prefix")])]
        reg = _registry([_entry("ghost", "https://ghost.korenet.cloud/health")])
        result = check_registry(reg, items, max_age_days=45)
        assert "HOST_NO_INGRESS" in _issues(result)

    def test_wildcard_only_host_is_flagged_not_accepted(self):
        # The false-GREEN trap: *.korenet.cloud answers for undefined hosts.
        items = [_ingress("korenet.cloud", [("/health", "Prefix")], wildcard=True)]
        reg = _registry([_entry("typo", "https://typo-host.korenet.cloud/health")])
        result = check_registry(reg, items, max_age_days=45)
        assert "WILDCARD_ONLY_HOST" in _issues(result)
        assert "HOST_NO_INGRESS" not in _issues(result)

    def test_host_claimed_but_path_not_routed(self):
        # msteams.korenet.cloud exposes only the /api/messages webhook; /health
        # is not routed — the exact drift that made msteams-gateway a false RED.
        items = [_ingress("msteams.korenet.cloud", [("/api/messages", "Exact")])]
        reg = _registry([_entry("msteams-gateway", "https://msteams.korenet.cloud/health")])
        result = check_registry(reg, items, max_age_days=45)
        assert "PATH_NOT_ROUTED" in _issues(result)

    def test_wildcard_does_not_satisfy_path_check_for_real_host(self):
        items = [
            _ingress("real.korenet.cloud", [("/api/messages", "Exact")]),
            _ingress("korenet.cloud", [("/", "Prefix")], wildcard=True),
        ]
        reg = _registry([_entry("x", "https://real.korenet.cloud/health")])
        result = check_registry(reg, items, max_age_days=45)
        # Dedicated host exists but no path covers /health; wildcard cannot help.
        assert "PATH_NOT_ROUTED" in _issues(result)
        assert "WILDCARD_ONLY_HOST" not in _issues(result)


class TestRegistryHygiene:
    def test_stale_verified_at_is_flagged(self):
        old = (datetime.now(timezone.utc) - timedelta(days=90)).date().isoformat()
        items = [_ingress("a.korenet.cloud", [("/", "Prefix")])]
        reg = _registry([_entry("a", "https://a.korenet.cloud/health")], verified_at=old)
        result = check_registry(reg, items, max_age_days=45)
        assert "STALE_REGISTRY" in _issues(result)

    def test_missing_verified_at_is_flagged(self):
        items = [_ingress("a.korenet.cloud", [("/", "Prefix")])]
        reg = _registry([_entry("a", "https://a.korenet.cloud/health")], verified_at=None)
        result = check_registry(reg, items, max_age_days=45)
        assert "MISSING_VERIFIED_AT" in _issues(result)

    def test_duplicate_url_is_flagged(self):
        items = [_ingress("a.korenet.cloud", [("/", "Prefix")])]
        reg = _registry(
            [
                _entry("svc-a", "https://a.korenet.cloud/health"),
                _entry("svc-b", "https://a.korenet.cloud/health"),
            ]
        )
        result = check_registry(reg, items, max_age_days=45)
        assert "DUPLICATE_URL" in _issues(result)

    def test_non_https_url_is_flagged(self):
        items = [_ingress("a.korenet.cloud", [("/", "Prefix")])]
        reg = _registry([_entry("a", "http://a.korenet.cloud/health")])
        result = check_registry(reg, items, max_age_days=45)
        assert "NON_HTTPS_URL" in _issues(result)

    def test_contract_fields_count_as_probeable(self):
        items = [_ingress("a.korenet.cloud", [("/", "Prefix")])]
        reg = _registry(
            [
                _entry("mtls", "https://a.korenet.cloud/health", clientCertRequired=True),
                _entry("auth", "https://a.korenet.cloud/ready", authRequired=True),
                _entry("exp", "https://a.korenet.cloud/status", expectBody="ok"),
            ]
        )
        result = check_registry(reg, items, max_age_days=45)
        assert result["entriesWithoutBodyContract"] == 0
