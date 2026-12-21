"""Shared fixtures for Access & Entitlement Intelligence tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("AEI_LICK_ALLOW_DEV_KEY", "true")

from aei.config import Settings  # noqa: E402
from aei.models import Identity, IdentityType  # noqa: E402
from aei.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def identities():
    return [
        # OK: service account, all grants used, in-baseline roles, active.
        Identity(
            name="svc-clean",
            type=IdentityType.SERVICE,
            roles=["reader"],
            baselineRoles=["reader"],
            grantedPermissions=["read:a", "read:b"],
            usedPermissions=["read:a", "read:b"],
            lastActiveDaysAgo=1,
        ),
        # FAIL: dormant user.
        Identity(
            name="user-dormant",
            roles=["reader"],
            baselineRoles=["reader"],
            grantedPermissions=["read:a"],
            usedPermissions=["read:a"],
            lastActiveDaysAgo=200,
            mfaEnabled=True,
        ),
        # FAIL: privileged + over-privileged (8/10 unused = 0.8).
        Identity(
            name="user-overpriv",
            privileged=True,
            roles=["admin"],
            baselineRoles=["admin"],
            grantedPermissions=[f"p{i}" for i in range(10)],
            usedPermissions=["p0", "p1"],
            lastActiveDaysAgo=5,
            mfaEnabled=True,
        ),
        # FAIL: privileged service without MFA.
        Identity(
            name="svc-nomfa",
            type=IdentityType.SERVICE,
            privileged=True,
            roles=["writer"],
            baselineRoles=["writer"],
            grantedPermissions=["write:a"],
            usedPermissions=["write:a"],
            lastActiveDaysAgo=2,
            mfaEnabled=False,
        ),
        # WARN: RBAC drift (extra role beyond baseline).
        Identity(
            name="user-drift",
            roles=["reader", "admin"],
            baselineRoles=["reader"],
            grantedPermissions=["read:a"],
            usedPermissions=["read:a"],
            lastActiveDaysAgo=3,
            mfaEnabled=True,
        ),
    ]
