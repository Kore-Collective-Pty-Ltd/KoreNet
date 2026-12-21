"""Fail-closed result contract for portal-to-KoreNet synchronization."""

from __future__ import annotations

from typing import Any, Iterable


def build_sync_summary(
    *,
    attempted: int,
    succeeded: int,
    failures: Iterable[Any] = (),
    targets: Iterable[dict[str, Any]] = (),
) -> dict[str, Any]:
    failure_list = list(failures)
    target_list = list(targets)
    targets_ok = bool(target_list) and all(
        target.get("ok") is True for target in target_list
    )
    complete = (
        attempted > 0
        and succeeded == attempted
        and not failure_list
        and targets_ok
    )
    return {
        "success": complete,
        "synchronized": complete,
        "attempted": attempted,
        "succeeded": succeeded,
        "failed": attempted - succeeded,
        "failures": failure_list,
        "targets": target_list,
    }


def sync_http_status(summary: dict[str, Any]) -> int:
    if summary.get("success") is True:
        return 200
    return 503 if int(summary.get("attempted") or 0) == 0 else 502