"""The approval-signature control is only real if one identity can produce it.

These run offline: the classification logic is pure, so CI needs no Azure
credentials. The live enumeration lives in the script's __main__ path.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "audit_approval_signer_isolation",
    Path(__file__).resolve().parents[1]
    / "Scripts"
    / "audit_approval_signer_isolation.py",
)
assert _SPEC and _SPEC.loader
audit = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(audit)

VAULT = "/subscriptions/s/resourceGroups/rg/providers/Microsoft.KeyVault/vaults/koreconfigsa"
KEY = f"{VAULT}/keys/rb-approval-bryan-maiden"
OWNER = "11111111-1111-1111-1111-111111111111"
DEPLOYER = "22222222-2222-2222-2222-222222222222"
ROLES = frozenset(
    {"Key Vault Administrator", "Key Vault Crypto Officer", "Key Vault Crypto User"}
)


def assignment(role: str, principal: str, scope: str) -> dict[str, str]:
    return {
        "roleDefinitionName": role,
        "principalId": principal,
        "principalName": principal,
        "principalType": "User",
        "scope": scope,
    }


@pytest.mark.parametrize(
    "patterns",
    [
        ["Microsoft.KeyVault/vaults/*"],
        ["Microsoft.KeyVault/vaults/keys/*"],
        ["Microsoft.KeyVault/vaults/keys/sign/action"],
    ],
)
def test_wildcards_spanning_slashes_grant_sign(patterns: list[str]) -> None:
    assert audit.action_permits(patterns, [])


def test_owner_has_no_data_actions_so_cannot_sign() -> None:
    assert not audit.action_permits([], [])


def test_not_data_actions_subtract_the_grant() -> None:
    assert not audit.action_permits(
        ["Microsoft.KeyVault/vaults/*"], ["Microsoft.KeyVault/vaults/keys/sign/action"]
    )


def test_vault_wide_grant_covers_every_key() -> None:
    assert audit.scope_covers(VAULT, KEY)


def test_unrelated_key_scope_does_not_cover() -> None:
    assert not audit.scope_covers(f"{VAULT}/keys/other", KEY)


def test_key_scoped_grant_to_the_designated_authority_is_isolated() -> None:
    result = audit.classify_key(
        KEY, OWNER, [assignment("Key Vault Crypto User", OWNER, KEY)], ROLES
    )
    assert result["isolated"]
    assert result["unauthorized"] == []


def test_deployment_principal_with_vault_wide_admin_can_forge() -> None:
    result = audit.classify_key(
        KEY,
        OWNER,
        [
            assignment("Key Vault Crypto User", OWNER, KEY),
            assignment("Key Vault Administrator", DEPLOYER, VAULT),
        ],
        ROLES,
    )
    assert not result["isolated"]
    assert [record["principalId"] for record in result["unauthorized"]] == [DEPLOYER]


def test_the_authoritys_own_vault_wide_grant_is_still_not_isolation() -> None:
    # It also confers signing over every OTHER authority's key, so a quorum of
    # three registry entries collapses to one effective signer.
    result = audit.classify_key(
        KEY, OWNER, [assignment("Key Vault Crypto Officer", OWNER, VAULT)], ROLES
    )
    assert not result["isolated"]


def test_no_grant_at_all_is_not_isolated() -> None:
    assert not audit.classify_key(KEY, OWNER, [], ROLES)["isolated"]


def test_roles_without_sign_are_ignored() -> None:
    result = audit.classify_key(
        KEY,
        OWNER,
        [
            assignment("Key Vault Crypto User", OWNER, KEY),
            assignment("Owner", DEPLOYER, VAULT),
            assignment("Reader", DEPLOYER, VAULT),
        ],
        ROLES,
    )
    assert result["isolated"]
