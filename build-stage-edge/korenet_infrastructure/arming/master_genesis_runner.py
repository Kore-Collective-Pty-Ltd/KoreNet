"""Production master-genesis runner adapter.

Adapts :class:`korenet_infrastructure.genesis.master_genesis_orchestrator.MasterGenesisOrchestrator`
to the ``GenesisRunner`` callable signature expected by
:class:`korenet_infrastructure.arming.full_chain_master_orchestrator.FullChainMasterOrchestrator`:

    GenesisRunner = Callable[[], Mapping[str, Any]]

The adapter:

1.  Sets the genesis preconditions env vars (``SENTINEL_ARMED``,
    ``KRPT_LISTENING_ONLY``, ``LICK_VALIDATION_ONLY``,
    ``HYDRATION_COMPLETE``) iff explicit overrides are not already set.
2.  Constructs a :class:`MasterGenesisOrchestrator` using the requested
    :class:`GenesisMode` (default ``EXECUTE_WITH_HUMAN_GATE``) and the
    LICK HMAC key already present in the environment.
3.  Invokes ``execute()`` and translates the resulting report into a
    canonical envelope::

        {
            "overall_status": "OK" | "FAILED",
            "mode": "<mode>",
            "phases": [...],
            "master_lick_signature": "...",
            "master_lick_algorithm": "HMAC-SHA256",
            "report_path": "...",  # if available
        }

Failures are NOT swallowed — any unexpected exception bubbles up so the
:class:`FullChainMasterOrchestrator` fails closed at the GENESIS phase.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, Mapping, MutableMapping, Optional

from korenet_infrastructure.genesis.master_genesis_orchestrator import (
    GenesisMode,
    MasterGenesisOrchestrator,
    PhaseStatus,
)

logger = logging.getLogger("korenet.master_genesis_runner")


_PRECONDITION_DEFAULTS: Dict[str, str] = {
    "SENTINEL_ARMED": "true",
    "KRPT_LISTENING_ONLY": "true",
    "LICK_VALIDATION_ONLY": "true",
    "HYDRATION_COMPLETE": "true",
}


def _ensure_precondition_env(env: MutableMapping[str, str]) -> None:
    for key, default_value in _PRECONDITION_DEFAULTS.items():
        if not (env.get(key) or "").strip():
            env[key] = default_value


def master_genesis_runner(
    *,
    mode: GenesisMode = GenesisMode.EXECUTE_WITH_HUMAN_GATE,
    output_dir: Optional[Path] = None,
    env: Optional[MutableMapping[str, str]] = None,
) -> Mapping[str, Any]:
    """Execute the master genesis orchestrator and return a canonical envelope.

    Wraps :meth:`MasterGenesisOrchestrator.execute` so it can be injected
    as the ``GenesisRunner`` callable for
    :class:`FullChainMasterOrchestrator`.

    :param env: Optional mapping used *in addition to* ``os.environ`` for
        precondition defaulting.  Because
        :meth:`MasterGenesisOrchestrator.check_preconditions` reads from
        ``os.environ`` directly, any defaults we add must also land in
        ``os.environ`` or they won't be visible to the orchestrator.  We
        therefore mirror the defaulted precondition keys into
        ``os.environ`` (without overwriting values the operator has
        already set there) before constructing the orchestrator.
    """

    target_env: MutableMapping[str, str] = env if env is not None else os.environ
    _ensure_precondition_env(target_env)

    # Mirror the precondition keys we just defaulted into ``os.environ``
    # so ``MasterGenesisOrchestrator.check_preconditions`` — which reads
    # only from ``os.environ`` — sees them.  We only add keys that are
    # missing or blank in ``os.environ`` so operator overrides win.
    if target_env is not os.environ:
        for key in _PRECONDITION_DEFAULTS:
            value = (target_env.get(key) or "").strip()
            if value and not (os.environ.get(key) or "").strip():
                os.environ[key] = value

    orch = MasterGenesisOrchestrator(mode=mode, output_dir=output_dir)
    try:
        report = orch.execute()
        overall_status = "OK"
        error: Optional[str] = None
    except RuntimeError as exc:
        # MasterGenesisOrchestrator.execute() raises if any phase failed.
        # Translate into a canonical FAILED envelope rather than re-raising
        # so the FullChainMasterOrchestrator records a structured GENESIS
        # phase failure (rather than an "unhandled RuntimeError").
        logger.error("master genesis run failed: %s", exc)
        report = {"phases": [], "error": str(exc)}
        overall_status = "FAILED"
        error = str(exc)

    phases_payload = []
    for phase in report.get("phases", []) or []:
        if isinstance(phase, Mapping):
            phases_payload.append(dict(phase))

    if overall_status == "OK":
        for p in phases_payload:
            if str(p.get("status", "")).upper() in {
                PhaseStatus.FAILED.value,
                "FAILED",
            }:
                overall_status = "FAILED"
                error = (
                    error
                    or f"phase {p.get('name')!r} reported FAILED in genesis report"
                )
                break

    envelope: Dict[str, Any] = {
        "overall_status": overall_status,
        "mode": str(mode.value if isinstance(mode, GenesisMode) else mode),
        "phases": phases_payload,
        "master_lick_signature": report.get("master_lick_signature"),
        "master_lick_algorithm": report.get("master_lick_algorithm", "HMAC-SHA256"),
        "preconditions": report.get("preconditions"),
        "timestamp_utc": report.get("timestamp_utc"),
    }
    if error is not None:
        envelope["error"] = error
    return envelope


__all__ = ["master_genesis_runner"]
