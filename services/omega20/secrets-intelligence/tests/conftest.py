"""Shared pytest fixtures for the secrets-intelligence service."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

# Ensure the service package is importable.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Provide a dev LICK key so the engine can sign in tests.
os.environ.setdefault("SEC_LICK_ALLOW_DEV_KEY", "true")

from sec.config import Settings  # noqa: E402
from sec.models import ItemKind, SecretItem, SecretsSnapshot  # noqa: E402
from sec.security import LickSigner  # noqa: E402


def _utc(days_offset: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=days_offset)


@pytest.fixture()
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True, expiry_warn_days=30)


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def snapshot() -> SecretsSnapshot:
    return SecretsSnapshot(
        generated_at=datetime.now(timezone.utc),
        items=[
            # Healthy secret, recently rotated, far from expiry.
            SecretItem(
                name="api-signing-key",
                kind=ItemKind.SECRET,
                source="koreconfigsa",
                created_at=_utc(-40),
                expires_at=_utc(200),
                last_rotated_at=_utc(-10),
                rotation_sla_days=90,
            ),
            # Expiring certificate (within warn window).
            SecretItem(
                name="edge-tls-cert",
                kind=ItemKind.CERTIFICATE,
                source="korenet-kv",
                created_at=_utc(-300),
                expires_at=_utc(10),
                last_rotated_at=_utc(-300),
                rotation_sla_days=365,
            ),
            # Expired key.
            SecretItem(
                name="legacy-signing-key",
                kind=ItemKind.KEY,
                source="korenet-kv",
                created_at=_utc(-800),
                expires_at=_utc(-5),
                last_rotated_at=_utc(-800),
                rotation_sla_days=180,
            ),
            # Rotation stale secret (no expiry, past SLA).
            SecretItem(
                name="db-password",
                kind=ItemKind.SECRET,
                source="koreconfigsa",
                created_at=_utc(-400),
                expires_at=None,
                last_rotated_at=_utc(-200),
                rotation_sla_days=90,
            ),
            # Exposed secret (dominates all other states).
            SecretItem(
                name="leaked-token",
                kind=ItemKind.SECRET,
                source="koreconfigsa",
                created_at=_utc(-5),
                expires_at=_utc(365),
                last_rotated_at=_utc(-1),
                rotation_sla_days=90,
                exposure_hits=3,
            ),
        ],
    )
