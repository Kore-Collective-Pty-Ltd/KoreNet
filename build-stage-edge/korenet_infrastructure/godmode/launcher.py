"""
Godmode supervisor production launcher
=======================================

Wires the real master genesis + real perpetual daemons (broadcast
reconciliation, global ledger / UV / rails sync) into a single
:class:`GodmodeSupervisor` run.

Environment contract
--------------------

In addition to every env var documented on the individual
orchestrators (LICK_HMAC_KEY, SWIFT_*, GENESIS_*, KOREBRIDGE_*,
GLOBAL_SYNC_*, …), the godmode launcher requires the full authority
set documented on :func:`assert_sovereign_authority`:

    KORENET_SOVEREIGN_AUTHORITY=ASSERTED
    KORENET_GODMODE_TOGGLE=ON
    KORENET_MTLS_CLIENT_FINGERPRINT=<sha256 hex of operator cert>
    KORENET_MTLS_ALLOWED_FINGERPRINTS=<csv of allowed sha256 hex>
    KORENET_JWT_SUPERADMIN_SUBJECT=<pre-verified sub claim>
    KORENET_JWT_SUPERADMIN_ALLOWLIST=<csv of allowed subs>
    KORENET_QUANTUM_HANDSHAKE_NONCE=<>=32 chars of deploy-bound entropy>
    KORENET_UV_TIER=VERIFIED           # optional, defaults to VERIFIED

Runtime duration is controlled by
``GODMODE_DAEMON_RUN_DURATION_S`` (seconds — default ``300``).  The
supervisor lifecycle is:

    1. assert sovereign authority (fail-closed on any missing leg)
    2. run master genesis once (13-phase pipeline)
    3. start perpetual daemons in bounded worker threads for the
       configured duration, then request graceful shutdown
    4. emit a LICK-signed supervisor report

This launcher is the single production entry-point — infrastructure
playbooks, CI jobs, and CLI tools should all invoke it through
``python -m korenet_infrastructure.godmode.launcher`` instead of
instantiating :class:`GodmodeSupervisor` directly.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, List

from .godmode_supervisor import (
    GodmodeSupervisor,
    GodmodeSupervisorError,
    PerpetualDaemonSpec,
)

logger = logging.getLogger(__name__)


def _build_broadcast_reconciliation_daemon() -> PerpetualDaemonSpec:
    """Lazy-construct the broadcast-reconciliation perpetual daemon."""
    from korenet_infrastructure.reconciliation.broadcast_reconciliation_orchestrator import (  # noqa: E501
        BroadcastReconciliationOrchestrator,
        CursorStateStore,
    )

    store_path = Path(
        os.environ.get(
            "KOREBRIDGE_CURSOR_STATE_PATH",
            "godmode_supervisor_output/broadcast_cursors.json",
        )
    )
    store_path.parent.mkdir(parents=True, exist_ok=True)
    store = CursorStateStore(store_path)
    orch = BroadcastReconciliationOrchestrator(state_store=store)

    interval_s = float(os.environ.get("KOREBRIDGE_TICK_INTERVAL_S", "30.0"))

    def _start(stop_event: threading.Event) -> Dict[str, Any]:
        ticks = 0
        while not stop_event.is_set():
            orch.run_tick()
            ticks += 1
            if stop_event.wait(interval_s):
                break
        return {"ticks": ticks, "interval_s": interval_s}

    return PerpetualDaemonSpec(
        name="broadcast_reconciliation",
        description=(
            "Perpetual cross-chain cursor advancement + LICK-anchored "
            "reconciliation across every KOREBRIDGE_RPC_* chain."
        ),
        start=_start,
    )


def _build_global_ledger_sync_daemon() -> PerpetualDaemonSpec:
    """Lazy-construct the global-ledger-sync perpetual daemon."""
    from korenet_infrastructure.global_sync.global_ledger_sync_orchestrator import (  # noqa: E501
        GlobalLedgerSyncOrchestrator,
        UetrStateStore,
    )

    store_path = Path(
        os.environ.get(
            "GLOBAL_SYNC_STATE_PATH",
            "godmode_supervisor_output/global_sync_cursors.json",
        )
    )
    store_path.parent.mkdir(parents=True, exist_ok=True)
    state_store = UetrStateStore(store_path)
    evidence_dir = Path(
        os.environ.get(
            "GLOBAL_SYNC_EVIDENCE_DIR",
            "godmode_supervisor_output/global_sync_evidence",
        )
    )
    evidence_dir.mkdir(parents=True, exist_ok=True)
    orch = GlobalLedgerSyncOrchestrator(
        state_store=state_store,
        evidence_dir=evidence_dir,
    )

    interval_s = float(os.environ.get("GLOBAL_SYNC_INTERVAL_SECONDS", "60.0"))

    def _start(stop_event: threading.Event) -> Dict[str, Any]:
        ticks = 0
        while not stop_event.is_set():
            orch.run_tick()
            ticks += 1
            if stop_event.wait(interval_s):
                break
        return {"ticks": ticks, "interval_s": interval_s}

    return PerpetualDaemonSpec(
        name="global_ledger_sync",
        description=(
            "Perpetual rails/UV/ledger reconciliation per UETR with "
            "6-way drift classification and LICK-anchored evidence."
        ),
        start=_start,
    )


def _build_daemons() -> List[PerpetualDaemonSpec]:
    """Return the perpetual daemons enabled for this deploy.

    Each daemon is gated behind an explicit env flag so a cluster
    that has not yet provisioned (for example) a global-sync endpoint
    doesn't spuriously fail at authority-assertion time.
    """
    daemons: List[PerpetualDaemonSpec] = []
    if os.environ.get("GODMODE_ENABLE_BROADCAST_RECON", "true").lower() in (
        "1",
        "true",
        "yes",
        "on",
    ):
        daemons.append(_build_broadcast_reconciliation_daemon())
    if os.environ.get("GODMODE_ENABLE_GLOBAL_SYNC", "true").lower() in (
        "1",
        "true",
        "yes",
        "on",
    ):
        daemons.append(_build_global_ledger_sync_daemon())
    return daemons


def main() -> int:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    from korenet_infrastructure.genesis.master_genesis_orchestrator import (
        GenesisMode,
        MasterGenesisOrchestrator,
    )

    mode_str = os.environ.get("GENESIS_MODE", GenesisMode.RECONCILE.value)
    try:
        mode = GenesisMode(mode_str.upper())
    except ValueError:
        raise SystemExit(f"Invalid GENESIS_MODE: {mode_str}")

    duration_s = float(os.environ.get("GODMODE_DAEMON_RUN_DURATION_S", "300"))

    master = MasterGenesisOrchestrator(mode=mode)
    supervisor = GodmodeSupervisor(
        master_genesis_runner=master.execute,
        perpetual_daemons=_build_daemons(),
        daemon_run_duration_s=duration_s,
    )

    try:
        report = supervisor.run()
    except GodmodeSupervisorError as exc:
        logger.error("Godmode supervisor failed: %s", exc)
        return 2

    print(json.dumps(report.to_canonical_dict(), sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
