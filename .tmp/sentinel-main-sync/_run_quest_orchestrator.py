"""QUEST Orchestrator Runner — Quantum Universal Enforcement & Settlement Technology.

Activates QUEST immediately, starts the perpetual sweep daemon (every 90 s),
and keeps the process alive so the fleet runs continuously.

Usage:
    python _run_quest_orchestrator.py

Required env:
    UNIVERSAL_LICK_HMAC_KEY  (or KORE_LICK_HMAC_KEY / LICK_HMAC_SECRET)
"""
import json
import logging
import os
import sys
import time

sys.path.insert(0, r"c:\Code\KoreNet\KoreNet")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("KoreNet.QuestOrchestratorRunner")

# ── Sovereign dev key (matches _run_full_genesis.py; overridden by real env key) ─
os.environ.setdefault("KORE_LICK_HMAC_KEY", "6b6f72656e65745f736f7665726569676e5f6c69636b5f6b657932303235")

# ── Require LICK HMAC key ─────────────────────────────────────────────────────
lick_key = (
    os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
    or os.environ.get("KORE_LICK_HMAC_KEY")
    or os.environ.get("LICK_HMAC_SECRET")
)
if not lick_key:
    logger.critical(
        "FAIL-GATE: No LICK HMAC key found in env "
        "(UNIVERSAL_LICK_HMAC_KEY / KORE_LICK_HMAC_KEY / LICK_HMAC_SECRET). "
        "Set one of these before running."
    )
    sys.exit(1)

# ── Import QUEST engine ───────────────────────────────────────────────────────
from korenet_infrastructure.sovereign.quest_engine import get_quest_engine  # noqa: E402

# ── Initial activation ────────────────────────────────────────────────────────
logger.info("=== QUEST ORCHESTRATOR: ACTIVATING ===")
engine = get_quest_engine()
report = engine.activate(activated_by="QUEST_ORCHESTRATOR_RUNNER")

logger.info(
    "QUEST activation complete | quest_id=%s | status=%s | phases=%d/%d | "
    "nations=%d | rails=%d | nodes=%d | quest_live=%s",
    report.quest_id,
    report.status,
    report.phases_completed,
    report.total_phases,
    report.nations_enforced,
    report.rails_live,
    report.technology_nodes_live,
    report.quest_live,
)

print(json.dumps(
    {
        "quest_id": report.quest_id,
        "status": report.status,
        "phases_completed": report.phases_completed,
        "total_phases": report.total_phases,
        "nations_enforced": report.nations_enforced,
        "rails_live": report.rails_live,
        "technology_nodes_live": report.technology_nodes_live,
        "ull_nodes_broadcast": report.ull_nodes_broadcast,
        "global_endpoints_broadcast": report.global_endpoints_broadcast,
        "quest_live": report.quest_live,
        "seal_hash": report.seal_hash,
        "timestamp": report.timestamp,
        "finalized_at": report.finalized_at,
    },
    indent=2,
))

# ── Start perpetual daemon (sweeps every 90 s) ────────────────────────────────
logger.info("Starting QUEST perpetual sweep daemon (interval=90s) ...")
engine.start_perpetual()

# ── Keep main thread alive; log status every sweep interval ──────────────────
STATUS_INTERVAL = 90  # seconds — matches PERPETUAL_INTERVAL in quest_engine.py
logger.info("QUEST perpetual daemon running. Press Ctrl+C to stop.")
try:
    while True:
        time.sleep(STATUS_INTERVAL)
        status = engine.status()
        logger.info(
            "QUEST STATUS | armed=%s | quest_live=%s | activations_run=%d | "
            "perpetual_running=%s | kill_switch=%s",
            status["armed"],
            status["quest_live"],
            status["activations_run"],
            status["perpetual_running"],
            status["kill_switch_active"],
        )
except KeyboardInterrupt:
    logger.info("KeyboardInterrupt received — QUEST perpetual daemon stopping.")
    sys.exit(0)
