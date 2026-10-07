"""Convergence planner — maps unmet terminal flags to governed actions.

Action types:
  runbook  — submit runbooks_execute to the governed executor (allowlist only)
  cronjob  — create a Job from an existing CronJob (read-only workload triggers,
             e.g. refreshing bank statement evidence)
  proposal — emit a FIN_CONVERGENCE_PROPOSAL event for gaps needing human or
             external-party action; never executed by the orchestrator

Cooldowns are enforced per (flag, action identity) so a failing action does
not spam the executor every cycle."""
import time
from dataclasses import dataclass
from typing import Any

import yaml


@dataclass(frozen=True)
class Action:
    type: str  # runbook | cronjob | proposal
    flag: str
    name: str
    detail: str = ""
    runbook_id: str = ""
    parameters: dict | None = None
    severity: str = "HIGH"
    cronjob_name: str = ""
    cronjob_namespace: str = ""

    @property
    def identity(self) -> str:
        return f"{self.flag}:{self.type}:{self.name or self.runbook_id or self.cronjob_name}"


def load_convergence_map(path: str) -> dict[str, list[Action]]:
    with open(path, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    out: dict[str, list[Action]] = {}
    for flag, spec in (raw.get("flags") or {}).items():
        actions = []
        for item in spec.get("actions") or []:
            kind = item.get("type")
            if kind == "runbook":
                actions.append(Action(
                    type="runbook",
                    flag=flag,
                    name=item.get("name", item.get("runbookId", "")),
                    runbook_id=item["runbookId"],
                    parameters=item.get("parameters") or {},
                    severity=item.get("severity", "HIGH"),
                    detail=item.get("detail", ""),
                ))
            elif kind == "cronjob":
                actions.append(Action(
                    type="cronjob",
                    flag=flag,
                    name=item.get("name", item.get("cronjob", "")),
                    cronjob_name=item["cronjob"],
                    cronjob_namespace=item.get("namespace", "korenet"),
                    detail=item.get("detail", ""),
                ))
            elif kind == "proposal":
                actions.append(Action(
                    type="proposal",
                    flag=flag,
                    name=item.get("name", "proposal"),
                    detail=item.get("detail", ""),
                ))
        out[flag] = actions
    return out


class ConvergencePlanner:
    def __init__(
        self,
        actions_by_flag: dict[str, list[Action]],
        *,
        runbook_allowlist: frozenset,
        cooldown_s: int,
        max_actions: int,
    ):
        self._actions = actions_by_flag
        self._allowlist = runbook_allowlist
        self._cooldown_s = cooldown_s
        self._max_actions = max_actions
        self._last_fired: dict[str, float] = {}

    def plan(self, unmet_flags: list[str]) -> tuple[list[Action], list[dict]]:
        """Return (executable actions, skipped records)."""
        planned: list[Action] = []
        skipped: list[dict] = []
        now = time.monotonic()
        for flag in unmet_flags:
            for action in self._actions.get(flag, []):
                if len(planned) >= self._max_actions:
                    skipped.append({"action": action.identity, "reason": "MAX_ACTIONS_PER_CYCLE"})
                    continue
                if action.type == "runbook" and action.runbook_id not in self._allowlist:
                    skipped.append({
                        "action": action.identity,
                        "reason": "RUNBOOK_NOT_ALLOWLISTED",
                        "runbookId": action.runbook_id,
                    })
                    continue
                last = self._last_fired.get(action.identity)
                if last is not None and (now - last) < self._cooldown_s:
                    skipped.append({
                        "action": action.identity,
                        "reason": "COOLDOWN",
                        "cooldownRemaining_s": int(self._cooldown_s - (now - last)),
                    })
                    continue
                planned.append(action)
        return planned, skipped

    def mark_fired(self, action: Action) -> None:
        self._last_fired[action.identity] = time.monotonic()

    def clear_flag(self, flag: str) -> None:
        for ident in [a.identity for a in self._actions.get(flag, [])]:
            self._last_fired.pop(ident, None)
