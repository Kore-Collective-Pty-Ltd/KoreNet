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


GHOST = "33333333-3333-3333-3333-333333333333"


def test_assignment_for_a_deleted_principal_is_not_a_forgery_path() -> None:
    result = audit.classify_key(
        KEY,
        OWNER,
        [
            assignment("Key Vault Crypto User", OWNER, KEY),
            assignment("Key Vault Administrator", GHOST, VAULT),
        ],
        ROLES,
        frozenset({GHOST}),
    )
    assert result["isolated"]
    assert [record["principalId"] for record in result["orphaned"]] == [GHOST]
    assert result["unauthorized"] == []


def test_a_live_forger_still_blocks_when_an_orphan_is_also_present() -> None:
    result = audit.classify_key(
        KEY,
        OWNER,
        [
            assignment("Key Vault Crypto User", OWNER, KEY),
            assignment("Key Vault Administrator", GHOST, VAULT),
            assignment("Key Vault Administrator", DEPLOYER, VAULT),
        ],
        ROLES,
        frozenset({GHOST}),
    )
    assert not result["isolated"]
    assert [record["principalId"] for record in result["unauthorized"]] == [DEPLOYER]


def test_orphan_detection_fails_closed_when_the_directory_cannot_be_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A broken lookup resolves nothing, which must not be read as "all deleted":
    # that would silently downgrade a live forgery path to cleanup.
    def unavailable(_args: object) -> object:
        raise audit.AuditError("directory unavailable")

    monkeypatch.setattr(audit, "_az", unavailable)
    with pytest.raises(
        audit.AuditError, match="Refusing to report principals as orphaned"
    ):
        audit.find_orphaned_principals([DEPLOYER, GHOST])


def test_only_unresolvable_principals_are_reported_orphaned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def selective(args: list[str]) -> object:
        if args[-1] == GHOST:
            raise audit.AuditError("not found")
        return {"id": args[-1]}

    monkeypatch.setattr(audit, "_az", selective)
    assert audit.find_orphaned_principals([DEPLOYER, GHOST]) == frozenset({GHOST})


def test_no_principals_needs_no_directory_lookup() -> None:
    assert audit.find_orphaned_principals([]) == frozenset()


# ── Enumeration must reach key scope ─────────────────────────────────────────
#
# Listing at the vault returns the vault and its ancestors, never its keys. A
# key-scoped grant is the whole mechanism of isolation, so an enumeration that
# cannot see one makes the audit unpassable.


def test_key_scoped_grant_is_enumerated() -> None:
    key_grant = assignment("Key Vault Crypto User", OWNER, KEY)
    calls: list[list[str]] = []

    def fetch(args):
        calls.append(list(args))
        return [key_grant] if args[-1] == KEY else []

    collected = audit.collect_assignments(VAULT, ["rb-approval-bryan-maiden"], fetch)
    assert key_grant in collected
    assert [c for c in calls if c[-1] == KEY], "key scope was never queried"


def test_vault_scope_is_queried_with_inherited_and_keys_without() -> None:
    calls: list[list[str]] = []

    def fetch(args):
        calls.append(list(args))
        return []

    audit.collect_assignments(VAULT, ["k1", "k2"], fetch)
    vault_call = next(c for c in calls if c[-2] != "--scope" or c[-1] == VAULT)
    assert "--include-inherited" in vault_call
    key_calls = [c for c in calls if c[-1].endswith(("/keys/k1", "/keys/k2"))]
    assert len(key_calls) == 2
    # Inherited at key scope would re-report vault grants as key-scoped.
    assert all("--include-inherited" not in c for c in key_calls)


def test_assignments_are_deduplicated_by_id() -> None:
    shared = {**assignment("Key Vault Crypto User", OWNER, KEY), "id": "ra-1"}

    def fetch(_args):
        return [shared]

    collected = audit.collect_assignments(VAULT, ["a", "b"], fetch)
    assert len(collected) == 1


def test_entries_without_an_id_are_kept() -> None:
    def fetch(_args):
        return [assignment("Key Vault Crypto User", OWNER, KEY)]

    collected = audit.collect_assignments(VAULT, ["a", "b"], fetch)
    assert len(collected) == 3


def test_an_isolated_key_now_classifies_as_isolated() -> None:
    """The end state the audit exists to confirm, which it could not reach."""
    assignments = audit.collect_assignments(
        VAULT,
        ["rb-approval-bryan-maiden"],
        lambda args: (
            [assignment("Key Vault Crypto User", OWNER, KEY)] if args[-1] == KEY else []
        ),
    )
    result = audit.classify_key(KEY, OWNER, assignments, ROLES, frozenset())
    assert result["isolated"] is True
    assert result["unauthorized"] == []
