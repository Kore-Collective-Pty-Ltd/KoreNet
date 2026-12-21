"""Pipeline health scoring.

Groups CI workflow runs by pipeline name and computes success/failure rates and
mean duration, then classifies each pipeline HEALTHY / DEGRADED / FAILING using
configurable success-rate floors. Deterministic and explainable.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from .config import Settings
from .models import PipelineHealth, PipelineStatus, RunConclusion, WorkflowRun

_TERMINAL = {
    RunConclusion.SUCCESS,
    RunConclusion.FAILURE,
    RunConclusion.TIMED_OUT,
}


def score_pipelines(
    runs: List[WorkflowRun], settings: Settings
) -> List[PipelineHealth]:
    by_name: Dict[str, List[WorkflowRun]] = defaultdict(list)
    for run in runs:
        by_name[run.name].append(run)

    results: List[PipelineHealth] = []
    for name, group in by_name.items():
        terminal = [r for r in group if r.conclusion in _TERMINAL]
        total = len(terminal)
        if total == 0:
            # Only non-terminal runs (queued/in-progress/cancelled/skipped).
            results.append(
                PipelineHealth(
                    name=name,
                    totalRuns=len(group),
                    successRate=0.0,
                    failureRate=0.0,
                    meanDurationSeconds=_mean_duration(group),
                    status=PipelineStatus.HEALTHY,
                )
            )
            continue
        successes = sum(1 for r in terminal if r.conclusion == RunConclusion.SUCCESS)
        success_rate = successes / total
        failure_rate = 1.0 - success_rate

        if success_rate >= settings.pipeline_healthy_floor:
            status = PipelineStatus.HEALTHY
        elif success_rate >= settings.pipeline_degraded_floor:
            status = PipelineStatus.DEGRADED
        else:
            status = PipelineStatus.FAILING

        results.append(
            PipelineHealth(
                name=name,
                totalRuns=total,
                successRate=round(success_rate, 6),
                failureRate=round(failure_rate, 6),
                meanDurationSeconds=_mean_duration(terminal),
                status=status,
            )
        )

    results.sort(key=lambda p: (p.success_rate, p.name))
    return results


def _mean_duration(runs: List[WorkflowRun]) -> float:
    durations = [r.duration_seconds for r in runs if r.duration_seconds > 0]
    if not durations:
        return 0.0
    return round(sum(durations) / len(durations), 3)
