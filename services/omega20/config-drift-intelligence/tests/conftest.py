"""Shared pytest fixtures for the config-drift-intelligence service."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("CFG_LICK_ALLOW_DEV_KEY", "true")

from cfg.config import Settings  # noqa: E402
from cfg.models import ConfigResource, DriftSnapshot, ResourceKind  # noqa: E402
from cfg.security import LickSigner  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings(
        lick_allow_dev_key=True,
        drift_warn_fraction=0.10,
        drift_critical_fraction=0.30,
        default_reconcile_sla_days=7,
    )


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def snapshot() -> DriftSnapshot:
    return DriftSnapshot(
        generated_at=datetime.now(timezone.utc),
        resources=[
            # Sensitive image drift => DRIFTED / CRITICAL.
            ConfigResource(
                name="api",
                kind=ResourceKind.DEPLOYMENT,
                namespace="default",
                managed_by="helm",
                desired={
                    "spec.replicas": "3",
                    "spec.template.spec.containers.0.image": "acr/api:1.2.0",
                    "metadata.labels.app": "api",
                },
                actual={
                    "spec.replicas": "3",
                    "spec.template.spec.containers.0.image": "acr/api:1.1.0",
                    "metadata.labels.app": "api",
                },
                last_reconciled_days_ago=1,
                reconcile_sla_days=7,
            ),
            # One non-sensitive drift out of 6 fields (~0.167) => DRIFTED / WARNING.
            ConfigResource(
                name="portal",
                kind=ResourceKind.DEPLOYMENT,
                namespace="default",
                managed_by="kustomize",
                desired={
                    "metadata.labels.tier": "frontend",
                    "metadata.annotations.note": "a",
                    "spec.replicas": "2",
                    "spec.strategy.type": "RollingUpdate",
                    "metadata.labels.app": "portal",
                    "spec.minReadySeconds": "5",
                },
                actual={
                    "metadata.labels.tier": "frontend",
                    "metadata.annotations.note": "b",
                    "spec.replicas": "2",
                    "spec.strategy.type": "RollingUpdate",
                    "metadata.labels.app": "portal",
                    "spec.minReadySeconds": "5",
                },
                last_reconciled_days_ago=1,
                reconcile_sla_days=7,
            ),
            # In sync + reconciled recently => OK.
            ConfigResource(
                name="worker",
                kind=ResourceKind.DEPLOYMENT,
                namespace="default",
                managed_by="kustomize",
                desired={"spec.replicas": "2", "metadata.labels.app": "worker"},
                actual={"spec.replicas": "2", "metadata.labels.app": "worker"},
                last_reconciled_days_ago=2,
                reconcile_sla_days=7,
            ),
            # In sync but reconcile stale => RECONCILE_STALE / WARNING.
            ConfigResource(
                name="cache",
                kind=ResourceKind.STATEFULSET,
                namespace="default",
                managed_by="helm",
                desired={"spec.replicas": "3"},
                actual={"spec.replicas": "3"},
                last_reconciled_days_ago=30,
                reconcile_sla_days=7,
            ),
            # Not under IaC => UNMANAGED / WARNING.
            ConfigResource(
                name="legacy-cm",
                kind=ResourceKind.CONFIGMAP,
                namespace="default",
                managed_by="manual",
                desired={},
                actual={"data.LEGACY_FLAG": "true"},
                last_reconciled_days_ago=None,
            ),
        ],
    )
