"""KoreNet platform roles must resolve to real KoreBank modules."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SERVICE_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def bn():
    sys.path.insert(0, str(SERVICE_ROOT))
    try:
        import banking_navigation

        yield banking_navigation
    finally:
        sys.path.remove(str(SERVICE_ROOT))


def test_employee_signin_grants_the_banking_header_modules(bn):
    modules = bn.modules_for_platform_roles(["m365_user"])

    assert modules == frozenset(bn.HEADER_MODULES)
    assert {"Payments", "Payroll", "Vault"} <= modules


def test_superadministrator_keeps_banking_and_gains_admin_modules(bn):
    modules = bn.modules_for_platform_roles(
        ["admin", "superadmin", "portal_admin", "m365_user"]
    )

    # Administrator alone has no Dashboard/Accounts, so the base portal must survive.
    assert {"Dashboard", "Accounts", "Payments"} <= modules
    assert bn.ROLE_MODULES["Administrator"] <= modules


def test_platform_role_mapping_is_case_insensitive(bn):
    assert bn.korebank_roles_for(["SuperAdmin"]) == bn.korebank_roles_for(["superadmin"])


def test_native_v2_roles_still_resolve_directly(bn):
    assert bn.modules_for_platform_roles(["Treasury"]) == bn.ROLE_MODULES["Treasury"]
    assert bn.modules_for_platform_roles(["Manager"]) == bn.ROLE_MODULES["Manager"]


@pytest.mark.parametrize(
    "roles", [[], ["banking_user"], ["nonsense"], None, "superadmin", [None, 7]]
)
def test_unknown_and_malformed_roles_grant_nothing(bn, roles):
    assert bn.modules_for_platform_roles(roles) == frozenset()


def test_mapping_cannot_invent_modules_outside_the_registry(bn):
    known = frozenset().union(*bn.ROLE_MODULES.values())
    for platform_role, granted_roles in bn.PLATFORM_ROLE_GRANTS.items():
        assert bn.modules_for_platform_roles([platform_role]) <= known
        for granted in granted_roles:
            assert granted in bn.ROLE_MODULES
