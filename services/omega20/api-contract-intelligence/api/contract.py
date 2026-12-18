"""Deterministic API contract analysis.

Compares a current API surface against a published baseline to classify each
operation change as BREAKING / DEPRECATION / ADDITIVE / NONE, tracks
deprecations (with sunset-overdue detection), and maps each breaking or
deprecating change onto the downstream consumers that depend on it.
"""

from __future__ import annotations

from datetime import date
from typing import Dict, List, Optional, Tuple

from .config import Settings
from .models import (
    ChangeStatus,
    ChangeType,
    Consumer,
    ContractSnapshot,
    Deprecation,
    Endpoint,
    OperationChange,
)


def _consumer_map(consumers: List[Consumer]) -> Dict[str, List[str]]:
    mapping: Dict[str, List[str]] = {}
    for c in consumers:
        for op in c.uses_operations:
            mapping.setdefault(op, [])
            if c.name not in mapping[op]:
                mapping[op].append(c.name)
    for op in mapping:
        mapping[op].sort()
    return mapping


def compare_operation(base: Endpoint, cur: Endpoint) -> Tuple[ChangeType, List[str]]:
    """Classify the change from a baseline operation to its current form."""
    reasons: List[str] = []
    new_required = sorted(set(cur.required_params) - set(base.required_params))
    for p in new_required:
        reasons.append(f"new required parameter '{p}'")
    removed_fields = sorted(set(base.response_fields) - set(cur.response_fields))
    for f in removed_fields:
        reasons.append(f"response field '{f}' removed")
    if cur.auth_required and not base.auth_required:
        reasons.append("authentication now required")
    if reasons:
        return ChangeType.BREAKING, reasons

    if cur.deprecated and not base.deprecated:
        return ChangeType.DEPRECATION, ["operation newly marked deprecated"]

    added_fields = sorted(set(cur.response_fields) - set(base.response_fields))
    relaxed = set(cur.required_params) != set(base.required_params)
    if added_fields or relaxed:
        detail = [f"response field '{f}' added" for f in added_fields]
        if relaxed and not added_fields:
            detail.append("required parameters relaxed")
        return ChangeType.ADDITIVE, detail
    return ChangeType.NONE, []


def _status(change_type: ChangeType, settings: Settings) -> ChangeStatus:
    if change_type == ChangeType.BREAKING:
        return ChangeStatus.FAIL
    if change_type == ChangeType.DEPRECATION:
        return ChangeStatus.WARN
    if change_type == ChangeType.ADDITIVE and settings.treat_additive_as_warn:
        return ChangeStatus.WARN
    return ChangeStatus.PASS


_STATUS_ORDER = {ChangeStatus.FAIL: 0, ChangeStatus.WARN: 1, ChangeStatus.PASS: 2}


def assess_contract(
    snapshot: ContractSnapshot,
    settings: Settings,
    today: Optional[date] = None,
) -> Tuple[List[OperationChange], List[Deprecation]]:
    today = today or date.today()
    cur_map = {e.operation_id: e for e in snapshot.endpoints}
    base_map = {e.operation_id: e for e in snapshot.baseline}
    consumers = _consumer_map(snapshot.consumers)

    changes: List[OperationChange] = []

    # Removed operations are always breaking.
    for op_id, base_ep in base_map.items():
        if op_id not in cur_map:
            impacted = consumers.get(op_id, [])
            changes.append(
                OperationChange(
                    operationId=op_id,
                    method=base_ep.method,
                    path=base_ep.path,
                    changeType=ChangeType.BREAKING,
                    status=ChangeStatus.FAIL,
                    breakingReasons=["operation removed"],
                    impactedConsumers=impacted,
                    rationale=f"Operation '{op_id}' was removed from the contract.",
                )
            )

    # Present operations: compare, or classify new operations as additive.
    for op_id, cur_ep in cur_map.items():
        if op_id in base_map:
            change_type, reasons = compare_operation(base_map[op_id], cur_ep)
            if change_type == ChangeType.NONE:
                continue
        else:
            change_type, reasons = ChangeType.ADDITIVE, ["new operation added"]

        status = _status(change_type, settings)
        impacted = (
            consumers.get(op_id, [])
            if change_type in (ChangeType.BREAKING, ChangeType.DEPRECATION)
            else []
        )
        rationale = (
            "; ".join(reasons)
            if reasons
            else f"Operation '{op_id}' changed ({change_type.value})."
        )
        changes.append(
            OperationChange(
                operationId=op_id,
                method=cur_ep.method,
                path=cur_ep.path,
                changeType=change_type,
                status=status,
                breakingReasons=reasons if change_type == ChangeType.BREAKING else [],
                impactedConsumers=impacted,
                rationale=rationale,
            )
        )

    changes.sort(key=lambda c: (_STATUS_ORDER[c.status], c.operation_id))

    # Deprecation tracking with sunset-overdue detection.
    deprecations: List[Deprecation] = []
    for op_id in sorted(cur_map):
        cur_ep = cur_map[op_id]
        if not cur_ep.deprecated:
            continue
        overdue = (
            cur_ep.sunset_date is not None
            and (today - cur_ep.sunset_date).days > settings.sunset_grace_days
        )
        deprecations.append(
            Deprecation(
                operationId=op_id,
                sunsetDate=cur_ep.sunset_date,
                overdue=overdue,
                impactedConsumers=consumers.get(op_id, []),
            )
        )

    return changes, deprecations
