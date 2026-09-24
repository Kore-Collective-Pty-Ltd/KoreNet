"""Shared fixtures for ASF tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("ASF_LICK_ALLOW_DEV_KEY", "true")

from asf.config import Settings  # noqa: E402
from asf.models import (  # noqa: E402
    Deployment,
    DeployStatus,
    PullRequest,
    RunConclusion,
    TestOutcome,
    TestResult,
    WorkflowRun,
)
from asf.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def workflow_runs():
    return [
        WorkflowRun(
            id="1", name="ci", conclusion=RunConclusion.SUCCESS, durationSeconds=120
        ),
        WorkflowRun(
            id="2", name="ci", conclusion=RunConclusion.SUCCESS, durationSeconds=130
        ),
        WorkflowRun(
            id="3", name="ci", conclusion=RunConclusion.FAILURE, durationSeconds=90
        ),
        WorkflowRun(
            id="4", name="deploy", conclusion=RunConclusion.FAILURE, durationSeconds=60
        ),
        WorkflowRun(
            id="5", name="deploy", conclusion=RunConclusion.FAILURE, durationSeconds=55
        ),
    ]


@pytest.fixture
def test_results():
    return [
        TestResult(id="t1", name="test_a", outcome=TestOutcome.PASS),
        TestResult(id="t2", name="test_a", outcome=TestOutcome.FAIL),
        TestResult(id="t3", name="test_a", outcome=TestOutcome.PASS),
        TestResult(id="t4", name="test_a", outcome=TestOutcome.FAIL),
        TestResult(id="t5", name="test_b", outcome=TestOutcome.PASS),
        TestResult(id="t6", name="test_b", outcome=TestOutcome.PASS),
        TestResult(id="t7", name="test_c", outcome=TestOutcome.FAIL),
        TestResult(id="t8", name="test_c", outcome=TestOutcome.FAIL),
    ]


@pytest.fixture
def pull_requests():
    return [
        PullRequest(
            number=1,
            title="small safe",
            additions=10,
            deletions=2,
            changedFiles=1,
            reviewCount=2,
            approved=True,
            testsPassed=True,
        ),
        PullRequest(
            number=2,
            title="huge risky",
            additions=900,
            deletions=400,
            changedFiles=30,
            reviewCount=0,
            approved=False,
            testsPassed=False,
        ),
    ]


@pytest.fixture
def deployments():
    return [
        Deployment(
            id="d1",
            environment="production",
            status=DeployStatus.SUCCESS,
            leadTimeSeconds=1800,
        ),
        Deployment(
            id="d2",
            environment="production",
            status=DeployStatus.SUCCESS,
            leadTimeSeconds=2400,
        ),
        Deployment(
            id="d3",
            environment="production",
            status=DeployStatus.FAILURE,
            restoreSeconds=1200,
        ),
    ]
