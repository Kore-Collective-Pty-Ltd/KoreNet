"""
Payment Routing Rules Engine — Round 11 Feature 2.

Configurable routing rules for payments based on amount, currency,
rail type, sender/receiver BIC with priority ordering.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class RuleOperator(Enum):
    EQUALS = "EQUALS"
    NOT_EQUALS = "NOT_EQUALS"
    GREATER_THAN = "GREATER_THAN"
    LESS_THAN = "LESS_THAN"
    IN_LIST = "IN_LIST"
    CONTAINS = "CONTAINS"
    REGEX = "REGEX"


class RuleAction(Enum):
    ROUTE_TO_RAIL = "ROUTE_TO_RAIL"
    ROUTE_TO_CORRIDOR = "ROUTE_TO_CORRIDOR"
    BLOCK = "BLOCK"
    HOLD_FOR_REVIEW = "HOLD_FOR_REVIEW"
    APPLY_FEE = "APPLY_FEE"
    ESCALATE = "ESCALATE"


@dataclass
class RoutingCondition:
    field_name: str = ""
    operator: RuleOperator = RuleOperator.EQUALS
    value: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "field_name": self.field_name,
            "operator": self.operator.value,
            "value": self.value,
        }

    def evaluate(self, payment: Dict[str, Any]) -> bool:
        actual = str(payment.get(self.field_name, ""))
        if self.operator == RuleOperator.EQUALS:
            return actual == self.value
        elif self.operator == RuleOperator.NOT_EQUALS:
            return actual != self.value
        elif self.operator == RuleOperator.GREATER_THAN:
            try:
                return float(actual) > float(self.value)
            except (ValueError, TypeError):
                return False
        elif self.operator == RuleOperator.LESS_THAN:
            try:
                return float(actual) < float(self.value)
            except (ValueError, TypeError):
                return False
        elif self.operator == RuleOperator.IN_LIST:
            return actual in self.value.split(",")
        elif self.operator == RuleOperator.CONTAINS:
            return self.value in actual
        return False


@dataclass
class RoutingRule:
    rule_id: str = field(default_factory=lambda: f"RUL-{uuid.uuid4().hex[:10]}")
    name: str = ""
    description: str = ""
    priority: int = 100
    conditions: List[RoutingCondition] = field(default_factory=list)
    action: RuleAction = RuleAction.ROUTE_TO_RAIL
    action_target: str = ""
    enabled: bool = True
    match_count: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "name": self.name,
            "description": self.description,
            "priority": self.priority,
            "conditions": [c.to_dict() for c in self.conditions],
            "action": self.action.value,
            "action_target": self.action_target,
            "enabled": self.enabled,
            "match_count": self.match_count,
            "created_at": self.created_at,
        }

    def evaluate(self, payment: Dict[str, Any]) -> bool:
        if not self.conditions:
            return False
        return all(c.evaluate(payment) for c in self.conditions)


@dataclass
class RoutingDecision:
    decision_id: str = field(default_factory=lambda: f"DEC-{uuid.uuid4().hex[:10]}")
    payment_ref: str = ""
    matched_rule_id: str = ""
    matched_rule_name: str = ""
    action: RuleAction = RuleAction.ROUTE_TO_RAIL
    action_target: str = ""
    rules_evaluated: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "decision_id": self.decision_id,
            "payment_ref": self.payment_ref,
            "matched_rule_id": self.matched_rule_id,
            "matched_rule_name": self.matched_rule_name,
            "action": self.action.value,
            "action_target": self.action_target,
            "rules_evaluated": self.rules_evaluated,
            "created_at": self.created_at,
        }


class PaymentRoutingRulesEngine:
    """Configurable routing rules engine for payments."""

    def __init__(self) -> None:
        self._rules: Dict[str, RoutingRule] = {}
        self._decisions: List[RoutingDecision] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_rule(
        self,
        name: str,
        conditions: List[Dict[str, str]],
        action: str = "ROUTE_TO_RAIL",
        action_target: str = "EFT",
        priority: int = 100,
        description: str = "",
    ) -> RoutingRule:
        parsed_conditions = []
        for c in conditions:
            parsed_conditions.append(RoutingCondition(
                field_name=c.get("field", ""),
                operator=RuleOperator(c.get("operator", "EQUALS")),
                value=c.get("value", ""),
            ))
        rule = RoutingRule(
            name=name,
            description=description,
            priority=priority,
            conditions=parsed_conditions,
            action=RuleAction(action),
            action_target=action_target,
        )
        self._rules[rule.rule_id] = rule
        return rule

    def update_rule(
        self,
        rule_id: str,
        enabled: Optional[bool] = None,
        priority: Optional[int] = None,
        action_target: Optional[str] = None,
    ) -> RoutingRule:
        if rule_id not in self._rules:
            raise ValueError(f"Rule {rule_id} not found")
        rule = self._rules[rule_id]
        if enabled is not None:
            rule.enabled = enabled
        if priority is not None:
            rule.priority = priority
        if action_target is not None:
            rule.action_target = action_target
        return rule

    def delete_rule(self, rule_id: str) -> RoutingRule:
        if rule_id not in self._rules:
            raise ValueError(f"Rule {rule_id} not found")
        return self._rules.pop(rule_id)

    def evaluate_payment(self, payment: Dict[str, Any]) -> RoutingDecision:
        """Evaluate a payment against all rules (priority-ordered). Returns first match."""
        sorted_rules = sorted(
            (r for r in self._rules.values() if r.enabled),
            key=lambda r: r.priority,
        )
        decision = RoutingDecision(
            payment_ref=payment.get("kore_id", payment.get("reference", "")),
            rules_evaluated=len(sorted_rules),
        )
        for rule in sorted_rules:
            if rule.evaluate(payment):
                rule.match_count += 1
                decision.matched_rule_id = rule.rule_id
                decision.matched_rule_name = rule.name
                decision.action = rule.action
                decision.action_target = rule.action_target
                break
        self._decisions.append(decision)
        return decision

    def get_rule(self, rule_id: str) -> RoutingRule:
        if rule_id not in self._rules:
            raise ValueError(f"Rule {rule_id} not found")
        return self._rules[rule_id]

    def list_rules(self, enabled_only: bool = False) -> List[RoutingRule]:
        rules = list(self._rules.values())
        if enabled_only:
            rules = [r for r in rules if r.enabled]
        return sorted(rules, key=lambda r: r.priority)

    def list_decisions(self, limit: int = 100) -> List[RoutingDecision]:
        return self._decisions[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        return {
            "total_rules": len(self._rules),
            "enabled_rules": sum(1 for r in self._rules.values() if r.enabled),
            "total_decisions": len(self._decisions),
            "matched_decisions": sum(1 for d in self._decisions if d.matched_rule_id),
            "unmatched_decisions": sum(1 for d in self._decisions if not d.matched_rule_id),
            "top_rules": [
                {"rule_id": r.rule_id, "name": r.name, "matches": r.match_count}
                for r in sorted(self._rules.values(), key=lambda r: r.match_count, reverse=True)[:5]
            ],
            "initialized_at": self._initialized_at,
        }
