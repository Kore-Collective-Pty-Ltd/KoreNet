"""Superadmin requires the configured allowlist; the domain grants portal access only.

Before this, `_grant_superadmin_roles` returned admin + superadmin + portal_admin to
any caller with `m365=True` (no email check at all), and to any `@korenet.cloud`
address. Both identity builders pass `m365=True`, and `AUTH_ALLOW_ALL_M365_USERS`
defaults to "true", so the login-time domain check was skipped — any Entra user who
authenticated received superadmin on every portal.

Owner instruction 2026-09-23: admin/superadmin is the configured allowlist only;
portal_admin stays broad so nobody loses portal access.

Parametrised across every `korenet_auth.py` copy — the logic is duplicated per
service, so a single-file fix would leave the rest exposed.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]

AUTH_MODULES = sorted(
    p
    for p in REPO_ROOT.glob("services/*/korenet_auth.py")
    if "_grant_superadmin_roles" in p.read_text(encoding="utf-8", errors="replace")
)

ALLOWLISTED = "guy@korenet.cloud"
STAFF = "someone.else@korenet.cloud"
OUTSIDER = "attacker@contoso.com"


def _load(path: pathlib.Path):
    name = f"_auth_{path.parent.name.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in (
        "AUTH_SUPERADMIN_EMAILS",
        "AUTH_SUPERADMIN_EXTRA_EMAILS",
        "AUTH_ALLOW_ALL_M365_USERS",
        "AUTH_REQUIRE_M365_DOMAIN",
    ):
        monkeypatch.delenv(name, raising=False)


def test_at_least_one_auth_module_is_covered():
    assert AUTH_MODULES, "no korenet_auth.py modules found"


@pytest.mark.parametrize("path", AUTH_MODULES, ids=lambda p: p.parent.name)
def test_domain_alone_never_grants_superadmin(monkeypatch, path):
    """A @korenet.cloud address that is not allowlisted gets portal access only."""
    monkeypatch.setenv("AUTH_SUPERADMIN_EMAILS", ALLOWLISTED)
    module = _load(path)

    roles = set(module._grant_superadmin_roles(STAFF, []))

    assert "portal_admin" in roles, "portal access must be retained"
    assert "superadmin" not in roles
    assert "admin" not in roles


@pytest.mark.parametrize("path", AUTH_MODULES, ids=lambda p: p.parent.name)
def test_m365_flag_never_grants_superadmin(monkeypatch, path):
    """The m365=True path used by both identity builders must not escalate."""
    monkeypatch.setenv("AUTH_SUPERADMIN_EMAILS", ALLOWLISTED)
    module = _load(path)

    import inspect

    sig = inspect.signature(module._grant_superadmin_roles)
    if "m365" not in sig.parameters:
        pytest.skip("this copy has no m365 parameter")

    roles = set(module._grant_superadmin_roles(OUTSIDER, [], m365=True))

    assert "superadmin" not in roles
    assert "admin" not in roles
    assert "portal_admin" in roles


@pytest.mark.parametrize("path", AUTH_MODULES, ids=lambda p: p.parent.name)
def test_allowlisted_address_still_gets_superadmin(monkeypatch, path):
    monkeypatch.setenv("AUTH_SUPERADMIN_EMAILS", ALLOWLISTED)
    module = _load(path)

    roles = set(module._grant_superadmin_roles(ALLOWLISTED, []))

    assert {"admin", "superadmin", "portal_admin"}.issubset(roles)


@pytest.mark.parametrize("path", AUTH_MODULES, ids=lambda p: p.parent.name)
def test_unconfigured_allowlist_grants_no_superadmin(monkeypatch, path):
    """With nothing configured the gate is closed, not open."""
    module = _load(path)

    roles = set(module._grant_superadmin_roles(STAFF, []))

    assert "superadmin" not in roles
    assert "admin" not in roles


@pytest.mark.parametrize("path", AUTH_MODULES, ids=lambda p: p.parent.name)
def test_outsider_gets_nothing_without_m365(monkeypatch, path):
    monkeypatch.setenv("AUTH_SUPERADMIN_EMAILS", ALLOWLISTED)
    module = _load(path)

    roles = set(module._grant_superadmin_roles(OUTSIDER, []))

    assert not {"admin", "superadmin", "portal_admin"} & roles
