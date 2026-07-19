"""Shared fixtures for Config Drift Intelligence tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("CFG_LICK_ALLOW_DEV_KEY", "true")

from cfg.config import Settings  # noqa: E402
from cfg.models import Resource  # noqa: E402
from cfg.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def resources():
    return [
        # IN_SYNC — desired == actual.
        Resource(
            kind="Deployment",
            name="api",
            namespace="default",
            managedBy="helm",
            desired={"replicas": "2", "image": "v1"},
            actual={"replicas": "2", "image": "v1"},
            immutableKeys=["image"],
        ),
        # DRIFTED — a mutable value changed (level info->debug).
        Resource(
            kind="ConfigMap",
            name="logging",
            namespace="default",
            managedBy="kustomize",
            desired={"level": "info", "ttl": "30"},
            actual={"level": "debug", "ttl": "30"},
        ),
        # DRIFTED — a desired key is missing from actual (cpu).
        Resource(
            kind="Deployment",
            name="worker",
            namespace="default",
            managedBy="helm",
            desired={"replicas": "3", "cpu": "500m"},
            actual={"replicas": "3"},
        ),
        # DRIFTED — an extra unmanaged key exists in actual (debugFlag).
        Resource(
            kind="ConfigMap",
            name="legacy",
            namespace="default",
            managedBy="terraform",
            desired={"a": "1"},
            actual={"a": "1", "debugFlag": "true"},
        ),
        # CRITICAL — an immutable key drifted (storageClass premium->standard).
        Resource(
            kind="StatefulSet",
            name="db",
            namespace="default",
            managedBy="terraform",
            desired={"storageClass": "premium", "replicas": "1"},
            actual={"storageClass": "standard", "replicas": "1"},
            immutableKeys=["storageClass"],
        ),
    ]
