"""Shared pytest fixtures for the sanctions screening service."""

from __future__ import annotations

import os

os.environ.setdefault("SANC_LICK_ALLOW_DEV_KEY", "true")
os.environ.setdefault("SANC_AUTH_ENFORCE", "false")

import pytest  # noqa: E402

from sanc.config import Settings  # noqa: E402
from sanc.models import ScreeningSubject, WatchlistBatch, WatchlistEntry  # noqa: E402
from sanc.security import LickSigner  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def entries() -> list[WatchlistEntry]:
    return [
        # Active exact-match target -> HIT / ESCALATE.
        WatchlistEntry(
            listSource="OFAC-SDN",
            entryId="SDN-1001",
            name="Vladimir Petrov",
            aliases=["Vlad Petrov"],
            program="UKRAINE-EO13662",
            entityType="individual",
            dob="1970-05-01",
            country="RU",
            active=True,
            publishedHoursAgo=2,
        ),
        # Delisted exact-match target -> REVIEW (matched but not on active list).
        WatchlistEntry(
            listSource="OFAC-SDN",
            entryId="SDN-1002",
            name="Ivan Kuznetsov",
            program="SDGT",
            entityType="individual",
            active=False,
            publishedHoursAgo=3,
        ),
        # Active fuzzy-band target -> REVIEW / TUNE-FUZZY.
        WatchlistEntry(
            listSource="UN-CONSOLIDATED",
            entryId="UN-2001",
            name="Mohammed Al Rashid",
            program="AL-QAIDA",
            entityType="individual",
            active=True,
            publishedHoursAgo=5,
        ),
        # Active exact-name target, stale list -> false positive + REFRESH.
        WatchlistEntry(
            listSource="EU-CFSP",
            entryId="EU-3001",
            name="William Turner",
            program="EU-RESTRICTIVE",
            entityType="individual",
            dob="1980-01-01",
            country="GB",
            active=True,
            publishedHoursAgo=40,
        ),
    ]


@pytest.fixture()
def subjects() -> list[ScreeningSubject]:
    return [
        ScreeningSubject(
            subjectId="SUB-HIT",
            name="Vladimir Petrov",
            dob="1970-05-01",
            country="RU",
            entityType="individual",
        ),
        ScreeningSubject(
            subjectId="SUB-REVIEW",
            name="Ivan Kuznetsov",
            entityType="individual",
        ),
        ScreeningSubject(
            subjectId="SUB-FUZZY",
            name="Mahmoud El Rachid",
            entityType="individual",
        ),
        ScreeningSubject(
            subjectId="SUB-FP",
            name="William Turner",
            dob="1990-12-31",
            country="GB",
            entityType="individual",
        ),
        ScreeningSubject(
            subjectId="SUB-CLEAR",
            name="Grace Hopper",
            entityType="individual",
        ),
    ]


@pytest.fixture()
def batch(
    subjects: list[ScreeningSubject], entries: list[WatchlistEntry]
) -> WatchlistBatch:
    return WatchlistBatch(subjects=subjects, entries=entries, capturedAt="2026-01-01T00:00:00Z")
