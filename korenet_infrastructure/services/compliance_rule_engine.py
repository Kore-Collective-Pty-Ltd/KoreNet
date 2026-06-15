"""
Compliance Rule Engine - Round 17 Feature 8.
Configurable compliance rules with auto-evaluation.
"""
from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class RuleCategory(Enum):
    AML = "AML"
    KYC = "KYC"
    SANCTIONS = "SANCTIONS"
    THRESHOLD = "THRESHOLD"
    VELOCITY = "VELOCITY"
    GEOGRAPHIC = "GEOGRAPHIC"

class RuleAction(Enum):
    ALLOW = "ALLOW"
    BLOCK = "BLOCK"
    FLAG = "FLAG"
    REVIEW = "REVIEW"
    ESCALATE = "ESCALATE"

_ACTION_SEVERITY = {RuleAction.ALLOW: 0, RuleAction.FLAG: 1, RuleAction.REVIEW: 2, RuleAction.ESCALATE: 3, RuleAction.BLOCK: 4}

class RuleResult(Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    WARNING = "WARNING"

@dataclass
class ComplianceRule:
    rule_id: str = field(default_factory=lambda: f"CRL-{uuid.uuid4().hex[:10]}")
    name: str = ""
    category: RuleCategory = RuleCategory.AML
    description: str = ""
    condition_field: str = ""
    condition_operator: str = ">"
    condition_value: str = "0"
    action_on_fail: RuleAction = RuleAction.FLAG
    enabled: bool = True
    evaluation_count: int = 0
    fail_count: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"rule_id": self.rule_id, "name": self.name, "category": self.category.value, "condition": f"{self.condition_field} {self.condition_operator} {self.condition_value}", "action_on_fail": self.action_on_fail.value, "enabled": self.enabled, "evaluation_count": self.evaluation_count, "fail_count": self.fail_count, "created_at": self.created_at}

@dataclass
class EvaluationResult:
    eval_id: str = field(default_factory=lambda: f"EVL-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    rules_evaluated: int = 0
    rules_passed: int = 0
    rules_failed: int = 0
    failed_rules: List[str] = field(default_factory=list)
    overall_result: RuleResult = RuleResult.PASS
    action: RuleAction = RuleAction.ALLOW
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"eval_id": self.eval_id, "kore_id": self.kore_id, "rules_evaluated": self.rules_evaluated, "rules_passed": self.rules_passed, "rules_failed": self.rules_failed, "failed_rules": self.failed_rules, "overall_result": self.overall_result.value, "action": self.action.value, "created_at": self.created_at}

class ComplianceRuleEngine:
    """Configurable compliance rules with auto-evaluation."""
    def __init__(self) -> None:
        self._rules: Dict[str, ComplianceRule] = {}
        self._evaluations: List[EvaluationResult] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_rule(self, name: str, category: str = "AML", condition_field: str = "", condition_operator: str = ">", condition_value: str = "0", action_on_fail: str = "FLAG") -> ComplianceRule:
        rule = ComplianceRule(name=name, category=RuleCategory(category), condition_field=condition_field, condition_operator=condition_operator, condition_value=condition_value, action_on_fail=RuleAction(action_on_fail))
        self._rules[rule.rule_id] = rule
        return rule

    def _evaluate_condition(self, rule: ComplianceRule, data: Dict[str, Any]) -> bool:
        actual = str(data.get(rule.condition_field, ""))
        expected = rule.condition_value
        op = rule.condition_operator
        try:
            actual_f, expected_f = float(actual), float(expected)
            if op == ">": return actual_f <= expected_f
            elif op == "<": return actual_f >= expected_f
            elif op == ">=": return actual_f < expected_f
            elif op == "<=": return actual_f > expected_f
            elif op == "==": return actual_f == expected_f
            elif op == "!=": return actual_f != expected_f
        except (ValueError, TypeError):
            if op == "==": return actual == expected
            elif op == "!=": return actual != expected
            elif op == "in": return actual in expected.split(",")
        return True

    def evaluate_payment(self, kore_id: str, payment_data: Dict[str, Any], categories: Optional[List[str]] = None) -> EvaluationResult:
        active_rules = [r for r in self._rules.values() if r.enabled]
        if categories:
            cats = [RuleCategory(c) for c in categories]
            active_rules = [r for r in active_rules if r.category in cats]
        result = EvaluationResult(kore_id=kore_id, rules_evaluated=len(active_rules))
        worst_action = RuleAction.ALLOW
        for rule in active_rules:
            rule.evaluation_count += 1
            if self._evaluate_condition(rule, payment_data):
                result.rules_passed += 1
            else:
                result.rules_failed += 1
                result.failed_rules.append(rule.name)
                rule.fail_count += 1
                if _ACTION_SEVERITY.get(rule.action_on_fail, 0) > _ACTION_SEVERITY.get(worst_action, 0):
                    worst_action = rule.action_on_fail
        if result.rules_failed > 0:
            result.overall_result = RuleResult.FAIL
            result.action = worst_action
        self._evaluations.append(result)
        return result

    def get_rule(self, rule_id: str) -> Optional[ComplianceRule]:
        return self._rules.get(rule_id)

    def list_rules(self, category: Optional[str] = None, enabled_only: bool = False) -> List[ComplianceRule]:
        rules = list(self._rules.values())
        if category:
            try:
                c = RuleCategory(category)
                rules = [r for r in rules if r.category == c]
            except ValueError: pass
        if enabled_only: rules = [r for r in rules if r.enabled]
        return rules

    def list_evaluations(self, kore_id: Optional[str] = None, result: Optional[str] = None, limit: int = 100) -> List[EvaluationResult]:
        evals = self._evaluations
        if kore_id: evals = [e for e in evals if e.kore_id == kore_id]
        if result:
            try:
                r = RuleResult(result)
                evals = [e for e in evals if e.overall_result == r]
            except ValueError: pass
        return evals[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        all_r = list(self._rules.values())
        return {"total_rules": len(all_r), "enabled_rules": sum(1 for r in all_r if r.enabled), "total_evaluations": len(self._evaluations), "total_failures": sum(e.rules_failed for e in self._evaluations), "pass_rate": round(sum(1 for e in self._evaluations if e.overall_result == RuleResult.PASS) / max(len(self._evaluations), 1) * 100, 2), "initialized_at": self._initialized_at}
