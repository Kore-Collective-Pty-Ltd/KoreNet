"""Tests for pipeline health scoring and flaky-test detection."""

from __future__ import annotations

from asf.flaky import detect_flaky
from asf.models import (
    FlakyClassification,
    PipelineStatus,
    RunConclusion,
    TestOutcome,
    TestResult,
    WorkflowRun,
)
from asf.pipeline import score_pipelines


def test_pipeline_health_classification(settings, workflow_runs):
    results = score_pipelines(workflow_runs, settings)
    by_name = {p.name: p for p in results}
    # ci: 2/3 success = 0.667 -> below degraded floor 0.7 -> FAILING
    assert by_name["ci"].total_runs == 3
    assert by_name["ci"].status == PipelineStatus.FAILING
    # deploy: 0/2 success -> FAILING
    assert by_name["deploy"].status == PipelineStatus.FAILING


def test_pipeline_healthy(settings):
    runs = [
        WorkflowRun(id=str(i), name="build", conclusion=RunConclusion.SUCCESS)
        for i in range(10)
    ]
    results = score_pipelines(runs, settings)
    assert results[0].status == PipelineStatus.HEALTHY
    assert results[0].success_rate == 1.0


def test_pipeline_degraded(settings):
    runs = [
        WorkflowRun(
            id=str(i),
            name="build",
            conclusion=RunConclusion.SUCCESS if i < 8 else RunConclusion.FAILURE,
        )
        for i in range(10)
    ]
    results = score_pipelines(runs, settings)
    # 8/10 = 0.8 -> between 0.7 and 0.9 -> DEGRADED
    assert results[0].status == PipelineStatus.DEGRADED


def test_pipeline_ignores_non_terminal(settings):
    runs = [
        WorkflowRun(id="1", name="x", conclusion=RunConclusion.SUCCESS),
        WorkflowRun(id="2", name="x", conclusion=RunConclusion.CANCELLED),
        WorkflowRun(id="3", name="x", conclusion=RunConclusion.SKIPPED),
    ]
    results = score_pipelines(runs, settings)
    # Only the terminal success counts.
    assert results[0].total_runs == 1
    assert results[0].success_rate == 1.0


def test_flaky_detection(settings, test_results):
    findings = detect_flaky(test_results, settings)
    by_name = {f.name: f for f in findings}
    # test_a: 2 pass / 2 fail -> flakiness 1.0 -> FLAKY
    assert by_name["test_a"].classification == FlakyClassification.FLAKY
    assert by_name["test_a"].flakiness == 1.0
    # test_b: all pass -> STABLE
    assert by_name["test_b"].classification == FlakyClassification.STABLE
    # test_c: all fail -> FAILING
    assert by_name["test_c"].classification == FlakyClassification.FAILING


def test_flaky_skips_ignored(settings):
    results = [
        TestResult(id="1", name="t", outcome=TestOutcome.SKIP),
        TestResult(id="2", name="t", outcome=TestOutcome.SKIP),
    ]
    findings = detect_flaky(results, settings)
    assert findings == []
