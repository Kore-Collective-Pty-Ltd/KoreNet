"""MEGA PAC preflight readiness evaluator (observe-only, fail-closed).

Maps the KoreNet MEGA PAC manifest's ``preflightChecks`` to READ-ONLY readiness
probes and produces a GO / NO-GO readiness verdict that FEEDS the human/PNR-armed
go-live gate (``POST /api/korenet/orchestrator/kcm1-go-live``).

This module NEVER executes payments, settlement, or any value movement, and it
NEVER arms go-live. It only reports whether the platform is ready for a human to
arm go-live. Actual activation still requires the PNR preflight (state == Armed,
kill-switch clear) driven by an authorized operator.

Doctrine (fail-closed): a check counts as READY only when its probe explicitly
returns True. A missing probe, an unknown check, or a probe that raises is NOT
ready. No probe ever defaults to ready. The overall verdict is GO only when every
required preflight check is ready AND PNR is Armed AND the kill-switch is clear.

Pure standard library (+ PyYAML for manifest loading). Deterministic, offline-testable.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import yaml  # PyYAML — available in the repo toolchain
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore[assignment]

__all__ = [
    "MegaPacError",
    "ProbeResult",
    "ReadinessVerdict",
    "MegaPacPreflight",
    "load_manifest",
    "default_manifest_path",
]

# Probe: a zero-arg, side-effect-free callable returning True only when the
# corresponding subsystem is verifiably ready.
Probe = Callable[[], bool]


class MegaPacError(Exception):
    """Raised on manifest/config faults. Fail-closed."""


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def default_manifest_path() -> str:
    """Repo-relative path to the persisted MEGA PAC manifest."""
    here = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.abspath(os.path.join(here, "..", ".."))
    return os.path.join(repo_root, "config", "mega-pac", "manifest.yaml")


def load_manifest(path: Optional[str] = None) -> Dict[str, Any]:
    """Load and minimally validate the MEGA PAC manifest. Fail-closed."""
    if yaml is None:  # pragma: no cover
        raise MegaPacError("PyYAML is required to load the MEGA PAC manifest")
    p = path or default_manifest_path()
    if not os.path.exists(p):
        raise MegaPacError(f"MEGA PAC manifest not found: {p}")
    with open(p, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict) or "install" not in data:
        raise MegaPacError("invalid MEGA PAC manifest: missing 'install' section")
    if not isinstance(data["install"].get("preflightChecks"), list):
        raise MegaPacError("invalid MEGA PAC manifest: missing 'preflightChecks'")
    return data


@dataclass(frozen=True)
class ProbeResult:
    name: str
    ready: bool
    detail: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "ready": self.ready, "detail": self.detail}


@dataclass(frozen=True)
class ReadinessVerdict:
    """Observe-only GO / NO-GO readiness for the PNR-armed go-live gate."""

    decision: str  # "GO" | "NO_GO"
    preflight_ready: bool
    pnr_armed: bool
    kill_switch_armed: bool
    checks: Sequence[ProbeResult]
    blocking: Sequence[str]
    correlation_id: str
    at: str
    on_failure: Sequence[str] = field(default_factory=tuple)

    @property
    def ready(self) -> bool:
        return self.decision == "GO"

    def as_dict(self) -> Dict[str, Any]:
        return {
            "decision": self.decision,
            "preflightReady": self.preflight_ready,
            "pnrArmed": self.pnr_armed,
            "killSwitchArmed": self.kill_switch_armed,
            "checks": [c.as_dict() for c in self.checks],
            "blocking": list(self.blocking),
            "onFailure": list(self.on_failure),
            "correlationId": self.correlation_id,
            "timestamp": self.at,
            # Explicit reminder to any consumer: this is advisory only.
            "note": "observe-only readiness; go-live remains human/PNR-armed",
        }


class MegaPacPreflight:
    """Evaluates MEGA PAC preflight readiness from injected observe-only probes."""

    def __init__(
        self,
        manifest: Mapping[str, Any],
        *,
        probes: Optional[Mapping[str, Probe]] = None,
    ) -> None:
        install = manifest.get("install")
        if not isinstance(install, dict):
            raise MegaPacError("manifest missing 'install' section")
        checks = install.get("preflightChecks")
        if not isinstance(checks, list) or not checks:
            raise MegaPacError("manifest has no preflightChecks")
        self._checks: List[str] = [str(c) for c in checks]
        self._probes: Dict[str, Probe] = dict(probes or {})
        self._on_failure: List[str] = [str(a) for a in (install.get("onFailure") or [])]

    @property
    def required_checks(self) -> Sequence[str]:
        return tuple(self._checks)

    def _run_probe(self, name: str) -> ProbeResult:
        probe = self._probes.get(name)
        if probe is None:
            # Fail-closed: no probe wired == not ready (never assume ready).
            return ProbeResult(name, False, "no probe wired (fail-closed)")
        try:
            ok = bool(probe())
        except Exception as exc:  # noqa: BLE001 - any probe error => not ready
            return ProbeResult(name, False, f"probe error: {exc}")
        return ProbeResult(name, ok, "ready" if ok else "not ready")

    def evaluate(self) -> List[ProbeResult]:
        """Run every required preflight probe (observe-only)."""
        return [self._run_probe(name) for name in self._checks]

    def go_live_readiness(
        self,
        *,
        correlation_id: str,
        pnr_armed: bool,
        kill_switch_armed: bool,
    ) -> ReadinessVerdict:
        """Combine MEGA PAC preflight readiness with the PNR-armed state.

        GO only when EVERY required preflight check is ready AND PNR is Armed AND
        the kill-switch is clear. Anything else is NO_GO (fail-closed), and the
        manifest's ``onFailure`` actions are surfaced as advice (block new
        transactions, emit infra error, notify Teams) — surfaced, never executed
        here.
        """
        results = self.evaluate()
        blocking: List[str] = [r.name for r in results if not r.ready]
        preflight_ready = not blocking
        if not pnr_armed:
            blocking.append("pnr_not_armed")
        if kill_switch_armed:
            blocking.append("kill_switch_armed")

        decision = (
            "GO"
            if (preflight_ready and pnr_armed and not kill_switch_armed)
            else "NO_GO"
        )
        return ReadinessVerdict(
            decision=decision,
            preflight_ready=preflight_ready,
            pnr_armed=pnr_armed,
            kill_switch_armed=kill_switch_armed,
            checks=results,
            blocking=blocking,
            correlation_id=correlation_id,
            at=_utcnow(),
            on_failure=tuple(self._on_failure) if decision == "NO_GO" else (),
        )
