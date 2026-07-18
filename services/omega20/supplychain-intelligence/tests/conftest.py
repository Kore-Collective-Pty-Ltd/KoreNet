"""Shared fixtures for Supply-Chain Intelligence tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("SCI_LICK_ALLOW_DEV_KEY", "true")

from sci.config import Settings  # noqa: E402
from sci.models import (  # noqa: E402
    BaselineEntry,
    Component,
    Severity,
    Vulnerability,
)
from sci.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def components():
    return [
        # OK: clean, attested, allowed license.
        Component(name="libsafe", version="1.2.0", license="MIT", attested=True),
        # FAIL: fixable critical CVE.
        Component(
            name="libcrit",
            version="2.0.0",
            license="MIT",
            attested=True,
            vulnerabilities=[
                Vulnerability(
                    id="CVE-2024-0001",
                    severity=Severity.CRITICAL,
                    fixedVersion="2.0.1",
                )
            ],
        ),
        # FAIL: denied license.
        Component(name="libgpl", version="1.0.0", license="AGPL-3.0", attested=True),
        # FAIL: missing attestation.
        Component(name="libunattested", version="1.0.0", license="MIT", attested=False),
        # FAIL: high CVE without a fix + behind baseline.
        Component(
            name="liboutdated",
            version="1.0.0",
            license="MIT",
            attested=True,
            vulnerabilities=[Vulnerability(id="CVE-2024-0009", severity=Severity.HIGH)],
        ),
    ]


@pytest.fixture
def baseline():
    return [
        BaselineEntry(name="libsafe", version="1.2.0"),
        BaselineEntry(name="libcrit", version="2.0.0"),
        BaselineEntry(name="libgpl", version="1.0.0"),
        BaselineEntry(name="libunattested", version="1.0.0"),
        BaselineEntry(name="liboutdated", version="1.5.0"),
    ]
