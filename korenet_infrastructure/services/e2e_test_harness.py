# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet End-to-End Payment Test Harness

Automated integration test that runs the full 13-step pipeline with assertions.

Features:
- Full 13-step pipeline execution with per-step validation
- Configurable test scenarios (happy path, failure injection, edge cases)
- Assertion framework for payment state, ledger entries, and artifacts
- Test report generation with pass/fail summary
- Regression test suite for pipeline changes
- Performance benchmarking with latency measurement
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.E2ETestHarness")


class TestStatus(Enum):
    """Test execution status."""
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    PASSED = "PASSED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    ERROR = "ERROR"


@dataclass
class TestAssertion:
    """A single test assertion."""
    name: str = ""
    description: str = ""
    expected: Any = None
    actual: Any = None
    passed: bool = False
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "expected": str(self.expected),
            "actual": str(self.actual),
            "passed": self.passed,
            "error": self.error,
        }


@dataclass
class StepValidation:
    """Validation result for a pipeline step."""
    step_name: str = ""
    status: str = "PENDING"
    assertions: List[TestAssertion] = field(default_factory=list)
    duration_ms: float = 0.0
    error: str = ""

    @property
    def passed(self) -> bool:
        return all(a.passed for a in self.assertions) and self.status != "FAILED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_name": self.step_name,
            "status": self.status,
            "passed": self.passed,
            "assertions": [a.to_dict() for a in self.assertions],
            "assertions_passed": sum(1 for a in self.assertions if a.passed),
            "assertions_total": len(self.assertions),
            "duration_ms": self.duration_ms,
            "error": self.error,
        }


@dataclass
class TestScenario:
    """A test scenario with payment data and expected outcomes."""
    scenario_id: str = field(default_factory=lambda: f"TS-{uuid.uuid4().hex[:8]}")
    name: str = ""
    description: str = ""
    payment_data: Dict[str, Any] = field(default_factory=dict)
    expected_status: str = "NOT_EVIDENCED"
    expected_steps_completed: int = 13
    inject_failure_at: str = ""
    skip_steps: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "name": self.name,
            "description": self.description,
            "payment_data": self.payment_data,
            "expected_status": self.expected_status,
            "expected_steps_completed": self.expected_steps_completed,
            "inject_failure_at": self.inject_failure_at,
            "tags": self.tags,
        }


@dataclass
class TestRun:
    """A complete test run with multiple scenarios."""
    run_id: str = field(default_factory=lambda: f"TR-{uuid.uuid4().hex[:8]}")
    status: TestStatus = TestStatus.PENDING
    scenarios_results: List[Dict[str, Any]] = field(default_factory=list)
    started_at: str = ""
    completed_at: str = ""
    total_duration_ms: float = 0.0
    total_scenarios: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "status": self.status.value,
            "total_scenarios": self.total_scenarios,
            "passed": self.passed,
            "failed": self.failed,
            "skipped": self.skipped,
            "pass_rate": round(self.passed / self.total_scenarios, 4) if self.total_scenarios > 0 else 0.0,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "total_duration_ms": self.total_duration_ms,
            "error": self.error,
        }


# Default test scenarios
DEFAULT_SCENARIOS = [
    TestScenario(
        name="Happy Path - ZAR Domestic",
        description="Standard R10 ZAR domestic payment through full pipeline",
        payment_data={
            "amount": 10.0,
            "currency": "ZAR",
            "sender_name": "KoreNet Treasury",
            "sender_bic": "SBZAZAJJ",
            "beneficiary_name": "Capiteus Pty Ltd",
            "receiver_bic": "CABLZAJJ",
        },
        expected_status = "NOT_EVIDENCED",
        expected_steps_completed=13,
        tags=["happy_path", "domestic", "zar"],
    ),
    TestScenario(
        name="High Value Payment",
        description="Payment above AML threshold triggers compliance review",
        payment_data={
            "amount": 50000.0,
            "currency": "ZAR",
            "sender_name": "Large Corp Ltd",
            "sender_bic": "FIRNZAJJ",
            "beneficiary_name": "Supplier Inc",
            "receiver_bic": "ABSAZAJJ",
        },
        expected_status = "NOT_EVIDENCED",
        expected_steps_completed=13,
        tags=["high_value", "compliance"],
    ),
    TestScenario(
        name="Multi-Currency USD",
        description="Cross-border USD payment with FX conversion",
        payment_data={
            "amount": 100.0,
            "currency": "USD",
            "sender_name": "US Trading Co",
            "sender_bic": "SBZAZAJJ",
            "beneficiary_name": "SA Imports Ltd",
            "receiver_bic": "NEDSZAJJ",
        },
        expected_status = "NOT_EVIDENCED",
        expected_steps_completed=13,
        tags=["cross_border", "fx", "usd"],
    ),
    TestScenario(
        name="Validation Failure - Zero Amount",
        description="Payment with zero amount should fail at validation step",
        payment_data={
            "amount": 0.0,
            "currency": "ZAR",
            "sender_name": "Test Sender",
            "sender_bic": "SBZAZAJJ",
            "beneficiary_name": "Test Receiver",
            "receiver_bic": "CABLZAJJ",
        },
        expected_status="FAILED",
        expected_steps_completed=1,
        tags=["validation", "negative"],
    ),
    TestScenario(
        name="Validation Failure - Missing Currency",
        description="Payment without currency should fail at validation",
        payment_data={
            "amount": 10.0,
            "currency": "",
            "sender_name": "Test Sender",
            "sender_bic": "SBZAZAJJ",
            "beneficiary_name": "Test Receiver",
            "receiver_bic": "CABLZAJJ",
        },
        expected_status="FAILED",
        expected_steps_completed=1,
        tags=["validation", "negative"],
    ),
    TestScenario(
        name="Skip Steps - No Webhook",
        description="Payment pipeline skipping webhook dispatch step",
        payment_data={
            "amount": 25.0,
            "currency": "ZAR",
            "sender_name": "Internal Transfer",
            "sender_bic": "SBZAZAJJ",
            "beneficiary_name": "Treasury Account",
            "receiver_bic": "SBZAZAJJ",
        },
        expected_status = "NOT_EVIDENCED",
        expected_steps_completed=12,
        skip_steps=["WEBHOOK_DISPATCH"],
        tags=["skip_steps", "internal"],
    ),
]


class E2ETestHarness:
    """
    End-to-end payment test harness for the 13-step pipeline.

    Runs configurable test scenarios against the persistent pipeline,
    validates each step, and generates test reports.
    """

    def __init__(self, pipeline: Any = None) -> None:
        self._pipeline = pipeline
        self._scenarios: List[TestScenario] = list(DEFAULT_SCENARIOS)
        self._runs: List[TestRun] = []
        self._custom_validators: Dict[str, Callable] = {}
        self._total_runs = 0
        self._total_passed = 0
        self._total_failed = 0

        logger.info("E2ETestHarness initialized with %d default scenarios", len(self._scenarios))

    def add_scenario(self, scenario: TestScenario) -> None:
        """Add a custom test scenario."""
        self._scenarios.append(scenario)

    def add_scenario_from_dict(self, data: Dict[str, Any]) -> TestScenario:
        """Add a test scenario from a dict."""
        scenario = TestScenario(
            name=data.get("name", "Custom Scenario"),
            description=data.get("description", ""),
            payment_data=data.get("payment_data", {}),
            expected_status=data.get("expected_status", "COMPLETED"),
            expected_steps_completed=data.get("expected_steps_completed", 13),
            inject_failure_at=data.get("inject_failure_at", ""),
            skip_steps=data.get("skip_steps", []),
            tags=data.get("tags", ["custom"]),
        )
        self._scenarios.append(scenario)
        return scenario

    def register_step_validator(self, step_name: str, validator: Callable) -> None:
        """Register a custom validator for a pipeline step."""
        self._custom_validators[step_name] = validator

    def run_all(self, tags: Optional[List[str]] = None) -> TestRun:
        """Run all test scenarios (optionally filtered by tags)."""
        scenarios = self._scenarios
        if tags:
            tag_set = set(tags)
            scenarios = [s for s in scenarios if tag_set.intersection(s.tags)]

        return self._execute_run(scenarios)

    def run_scenario(self, scenario_id: str) -> TestRun:
        """Run a specific scenario by ID."""
        scenario = None
        for s in self._scenarios:
            if s.scenario_id == scenario_id:
                scenario = s
                break
        if not scenario:
            run = TestRun(status=TestStatus.ERROR, error=f"Scenario {scenario_id} not found")
            self._runs.append(run)
            return run
        return self._execute_run([scenario])

    def run_regression(self) -> TestRun:
        """Run the full regression test suite."""
        return self.run_all()

    def _execute_run(self, scenarios: List[TestScenario]) -> TestRun:
        """Execute a test run with the given scenarios."""
        run = TestRun(
            status=TestStatus.RUNNING,
            total_scenarios=len(scenarios),
            started_at=datetime.now(timezone.utc).isoformat(),
        )

        run_start = time.time()

        for scenario in scenarios:
            result = self._execute_scenario(scenario)
            run.scenarios_results.append(result)

            if result.get("status") == "PASSED":
                run.passed += 1
            elif result.get("status") == "FAILED":
                run.failed += 1
            else:
                run.skipped += 1

        run.completed_at = datetime.now(timezone.utc).isoformat()
        run.total_duration_ms = (time.time() - run_start) * 1000
        run.status = TestStatus.PASSED if run.failed == 0 else TestStatus.FAILED
        self._runs.append(run)
        self._total_runs += 1
        self._total_passed += run.passed
        self._total_failed += run.failed

        logger.info("Test run %s: %d/%d passed (%.1fms)",
                     run.run_id, run.passed, run.total_scenarios, run.total_duration_ms)
        return run

    def _execute_scenario(self, scenario: TestScenario) -> Dict[str, Any]:
        """Execute a single test scenario."""
        start = time.time()
        step_validations: List[StepValidation] = []

        result = {
            "scenario_id": scenario.scenario_id,
            "name": scenario.name,
            "status": "PENDING",
            "step_validations": [],
            "duration_ms": 0.0,
            "error": "",
        }

        if not self._pipeline:
            result["status"] = "SKIPPED"
            result["error"] = "No pipeline configured"
            return result

        try:
            # Execute the pipeline
            execution = self._pipeline.execute(
                payment_data=dict(scenario.payment_data),
                skip_steps=scenario.skip_steps or None,
            )

            # Validate overall execution status
            status_assertion = TestAssertion(
                name="execution_status",
                description=f"Expected status: {scenario.expected_status}",
                expected=scenario.expected_status,
                actual=execution.status,
                passed=execution.status == scenario.expected_status,
            )
            if not status_assertion.passed:
                status_assertion.error = (
                    f"Expected {scenario.expected_status}, got {execution.status}"
                )

            # Validate step count
            completed_steps = sum(1 for s in execution.steps if s.status == "COMPLETED")
            steps_assertion = TestAssertion(
                name="steps_completed",
                description=f"Expected {scenario.expected_steps_completed} steps completed",
                expected=scenario.expected_steps_completed,
                actual=completed_steps,
                passed=completed_steps == scenario.expected_steps_completed,
            )

            # Validate Kore ID assigned
            kore_id_assertion = TestAssertion(
                name="kore_id_assigned",
                description="Kore ID should be assigned",
                expected="KID-*",
                actual=execution.kore_id,
                passed=bool(execution.kore_id and execution.kore_id.startswith("KID-")),
            )

            # Validate each step
            for step in execution.steps:
                sv = StepValidation(step_name=step.name, status=step.status)

                # Step has valid timestamps
                sv.assertions.append(TestAssertion(
                    name=f"{step.name}_has_started_at",
                    description=f"Step {step.name} should have started_at timestamp",
                    expected="ISO timestamp",
                    actual=step.started_at,
                    passed=bool(step.started_at),
                ))

                # Step completed successfully or failed as expected
                if step.status == "COMPLETED":
                    sv.assertions.append(TestAssertion(
                        name=f"{step.name}_completed",
                        description=f"Step {step.name} completed successfully",
                        expected="COMPLETED",
                        actual=step.status,
                        passed=True,
                    ))
                elif step.status == "FAILED" and scenario.expected_status == "FAILED":
                    sv.assertions.append(TestAssertion(
                        name=f"{step.name}_expected_failure",
                        description=f"Step {step.name} failed as expected",
                        expected="FAILED",
                        actual=step.status,
                        passed=True,
                    ))

                # Custom validator
                validator = self._custom_validators.get(step.name)
                if validator:
                    try:
                        custom_result = validator(step, execution)
                        sv.assertions.append(TestAssertion(
                            name=f"{step.name}_custom",
                            description=f"Custom validator for {step.name}",
                            expected="pass",
                            actual="pass" if custom_result else "fail",
                            passed=bool(custom_result),
                        ))
                    except Exception as exc:
                        sv.assertions.append(TestAssertion(
                            name=f"{step.name}_custom",
                            description=f"Custom validator for {step.name}",
                            expected="pass",
                            actual="error",
                            passed=False,
                            error=str(exc),
                        ))

                step_validations.append(sv)

            # Aggregate results
            all_assertions = [status_assertion, steps_assertion, kore_id_assertion]
            for sv in step_validations:
                all_assertions.extend(sv.assertions)

            all_passed = all(a.passed for a in all_assertions)

            result["status"] = "PASSED" if all_passed else "FAILED"
            result["step_validations"] = [sv.to_dict() for sv in step_validations]
            result["assertions_summary"] = {
                "total": len(all_assertions),
                "passed": sum(1 for a in all_assertions if a.passed),
                "failed": sum(1 for a in all_assertions if not a.passed),
            }
            result["execution_status"] = status_assertion.to_dict()
            result["steps_completed"] = steps_assertion.to_dict()
            result["kore_id"] = kore_id_assertion.to_dict()

        except Exception as exc:
            result["status"] = "ERROR"
            result["error"] = str(exc)

        result["duration_ms"] = (time.time() - start) * 1000
        return result

    def list_scenarios(self, tags: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """List available test scenarios."""
        scenarios = self._scenarios
        if tags:
            tag_set = set(tags)
            scenarios = [s for s in scenarios if tag_set.intersection(s.tags)]
        return [s.to_dict() for s in scenarios]

    def get_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific test run result."""
        for run in self._runs:
            if run.run_id == run_id:
                return {
                    **run.to_dict(),
                    "scenarios_results": run.scenarios_results,
                }
        return None

    def list_runs(self, limit: int = 20) -> List[Dict[str, Any]]:
        """List test runs."""
        return [r.to_dict() for r in self._runs[-limit:]]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get test harness dashboard data."""
        last_run = self._runs[-1] if self._runs else None
        return {
            "total_scenarios": len(self._scenarios),
            "total_runs": self._total_runs,
            "total_passed": self._total_passed,
            "total_failed": self._total_failed,
            "overall_pass_rate": (
                round(self._total_passed / (self._total_passed + self._total_failed), 4)
                if (self._total_passed + self._total_failed) > 0 else 1.0
            ),
            "last_run": last_run.to_dict() if last_run else None,
            "custom_validators": list(self._custom_validators.keys()),
            "scenario_tags": sorted(set(
                tag for s in self._scenarios for tag in s.tags
            )),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
