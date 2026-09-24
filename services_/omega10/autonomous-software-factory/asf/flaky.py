"""Flaky-test detection.

A test that both passes and fails across runs (with no code change assumed) is
flaky. Flakiness = min(pass_rate, fail_rate) * 2, so a 50/50 split scores 1.0
and an all-pass or all-fail scores 0.0. Classification:
  * all/nearly-all failures  -> FAILING
  * mixed above threshold     -> FLAKY
  * otherwise                 -> STABLE
Deterministic and explainable.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from .config import Settings
from .models import FlakyClassification, FlakyTest, TestOutcome, TestResult


def detect_flaky(results: List[TestResult], settings: Settings) -> List[FlakyTest]:
    by_name: Dict[str, List[TestResult]] = defaultdict(list)
    for r in results:
        if r.outcome == TestOutcome.SKIP:
            continue
        by_name[r.name].append(r)

    findings: List[FlakyTest] = []
    for name, group in by_name.items():
        runs = len(group)
        if runs == 0:
            continue
        failures = sum(1 for r in group if r.outcome == TestOutcome.FAIL)
        passes = runs - failures
        fail_rate = failures / runs
        pass_rate = passes / runs
        flakiness = round(min(pass_rate, fail_rate) * 2.0, 6)

        if failures > 0 and passes == 0:
            classification = FlakyClassification.FAILING
        elif flakiness >= settings.flaky_threshold:
            classification = FlakyClassification.FLAKY
        else:
            classification = FlakyClassification.STABLE

        findings.append(
            FlakyTest(
                name=name,
                runs=runs,
                passes=passes,
                failures=failures,
                flakiness=flakiness,
                classification=classification,
            )
        )

    findings.sort(key=lambda f: (f.flakiness, f.failures), reverse=True)
    return findings
