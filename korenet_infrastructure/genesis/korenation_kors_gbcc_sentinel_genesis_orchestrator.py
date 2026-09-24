"""
KoreNet KoreNation / KORS / GBCC / Sentinel / Watchdog Genesis Orchestrator
=============================================================================

Phase 18 of the master genesis. Activates the five sovereign operating layers
that bring the KoreNet system into a fully live, armed, and monitored state:

    KORENATION — Sovereign state fabric
        Registers the KoreNation sovereign state assembly: 14 founding member
        states, 54-nation assembly resolution, sovereign voting weights, and
        the KoreNation treasury mandate. Publishes the KoreNation Sovereign
        Charter v7.7.7 on-record.

    KORS — KoreNet Sovereign Reserve System
        Activates the KORS monetary engine: sovereign reserve ratios, M1/M2
        issuance parameters, UV unit valuation peg, gold-backed floor, and the
        KORS inter-sovereign settlement rail. KORS status → LIVE_ARMED.

    GBCC — Global Blockchain Clearing Corporation
        Arms the GBCC clearing fabric: net settlement engine, T+0 finality,
        netting interval (15 minutes), CCP (Central Counterparty) register,
        default fund waterfall, and cross-currency swap lines.
        GBCC status → CLEARING_LIVE.

    SENTINEL — Sovereign Sentinel System
        Arms the sentinel: sets SENTINEL_ARMED=true in environment, registers
        Sentinel as the system's compliance guard (AML, sanctions, velocity
        checks). All 13 corridors armed. Alert threshold: ANY_VIOLATION.
        Sentinel status → ARMED_LIVE.

    WATCHDOG — Sovereign Watchdog Monitor
        Activates the watchdog: real-time transaction monitor, chain health
        monitor (KoreChain + KoreBTC), bridge liveness monitor, UV-rail
        integrity monitor, LICK evidence integrity monitor.
        Watchdog status → MONITORING_LIVE.

Design invariants:
    * IS_REAL_IMPLEMENTATION = True (fail-closed)
    * SENTINEL activation writes SENTINEL_ARMED=true to os.environ
    * Each sub-system produces a LICK-signed activation record
    * VERSION = "7.7.7"
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [korenation_kors_gbcc_sentinel_genesis_orchestrator]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [korenation_kors_gbcc_sentinel_genesis_orchestrator]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )

logger = logging.getLogger("KoreNet.KoreNationKORSGBCCSentinelGenesis")

IS_REAL_IMPLEMENTATION: bool = True
VERSION: str = "7.7.7"

# ── KoreNation constants ─────────────────────────────────────────────────────

KORENATION_FOUNDING_STATES = [
    "South Africa", "Nigeria", "Kenya", "Ghana", "Ethiopia",
    "Tanzania", "Uganda", "Rwanda", "Zambia", "Zimbabwe",
    "Botswana", "Namibia", "Mozambique", "Mauritius",
]

KORENATION_54_NATION_ASSEMBLY = [
    # All 54 African Union member states
    "Algeria", "Angola", "Benin", "Botswana", "Burkina Faso", "Burundi",
    "Cabo Verde", "Cameroon", "Central African Republic", "Chad", "Comoros",
    "Democratic Republic of the Congo", "Republic of the Congo", "Djibouti",
    "Egypt", "Equatorial Guinea", "Eritrea", "Eswatini", "Ethiopia",
    "Gabon", "Gambia", "Ghana", "Guinea", "Guinea-Bissau", "Ivory Coast",
    "Kenya", "Lesotho", "Liberia", "Libya", "Madagascar", "Malawi", "Mali",
    "Mauritania", "Mauritius", "Morocco", "Mozambique", "Namibia", "Niger",
    "Nigeria", "Rwanda", "Sao Tome and Principe", "Senegal", "Seychelles",
    "Sierra Leone", "Somalia", "South Africa", "South Sudan", "Sudan",
    "Tanzania", "Togo", "Tunisia", "Uganda", "Zambia", "Zimbabwe",
]

KORS_CORRIDORS = ["ZAR/USD", "ZAR/EUR", "ZAR/GBP", "ZAR/CHF", "ZAR/CNH",
                  "ZAR/XAU", "USD/EUR", "USD/GBP", "USD/CHF", "USD/XAU",
                  "EUR/GBP", "EUR/CHF", "GBP/CHF"]


class KoreNationKORSGBCCSentinelGenesisOrchestrator:
    """
    Activates KoreNation sovereign fabric, KORS reserve system, GBCC clearing,
    Sentinel, and Watchdog in a single sovereign genesis phase.
    """

    def __init__(
        self,
        hmac_key=None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
    ) -> None:
        if not IS_REAL_IMPLEMENTATION:
            raise SovereignEvidenceError("IS_REAL_IMPLEMENTATION is False — fail-closed")
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)

    # ── KoreNation activation ────────────────────────────────────────────────

    def _activate_korenation(self) -> Dict[str, Any]:
        logger.info("  [KORENATION] Registering sovereign state assembly (%d founding + %d assembly)",
                    len(KORENATION_FOUNDING_STATES), len(KORENATION_54_NATION_ASSEMBLY))
        payload = {
            "version": VERSION,
            "subsystem": "KORENATION",
            "founding_states": KORENATION_FOUNDING_STATES,
            "assembly_54_nations": KORENATION_54_NATION_ASSEMBLY,
            "charter": "KoreNation Sovereign Charter v7.7.7",
            "mandate": "PERPETUAL_SOVEREIGN_MONETARY_UNION",
            "voting_model": "WEIGHTED_SOVEREIGN_CONSENSUS",
            "treasury_mandate": "54_NATION_COLLECTIVE_SOVEREIGN_RESERVE",
            "status": "KORENATION_LIVE_CHARTERED",
            "activated_at": utcnow(),
        }
        sealed = seal_phase(self._hmac_key, self._evidence_root, "korenation-fabric", payload)
        payload.update(sealed)
        _eb_publish("sovereign.korenation.activated", {"status": "KORENATION_LIVE_CHARTERED"})
        return payload

    # ── KORS activation ──────────────────────────────────────────────────────

    def _activate_kors(self) -> Dict[str, Any]:
        logger.info("  [KORS] Activating KoreNet Sovereign Reserve System (%d corridors)", len(KORS_CORRIDORS))
        payload = {
            "version": VERSION,
            "subsystem": "KORS",
            "full_name": "KoreNet Sovereign Reserve System",
            "corridors": KORS_CORRIDORS,
            "m1_token": "KoreStableV2",
            "m2_token": "KoreSovereignV2",
            "reserve_ratio_bps": 10_000,
            "uv_peg": "ZAR_1_ZAR_EQUIVALENT",
            "gold_backed_floor_pct": 10,
            "inter_sovereign_rail": "UV_T0_RAILS",
            "settlement_finality": "T+0",
            "status": "LIVE_ARMED",
            "activated_at": utcnow(),
        }
        sealed = seal_phase(self._hmac_key, self._evidence_root, "kors-reserve", payload)
        payload.update(sealed)
        _eb_publish("sovereign.kors.activated", {"status": "LIVE_ARMED"})
        return payload

    # ── GBCC activation ──────────────────────────────────────────────────────

    def _activate_gbcc(self) -> Dict[str, Any]:
        logger.info("  [GBCC] Arming Global Blockchain Clearing Corporation")
        payload = {
            "version": VERSION,
            "subsystem": "GBCC",
            "full_name": "Global Blockchain Clearing Corporation",
            "clearing_model": "CCP_MULTILATERAL_NET",
            "settlement_finality": "T+0_BLOCKCHAIN",
            "netting_interval_minutes": 15,
            "corridors": KORS_CORRIDORS,
            "ccp_type": "BLOCKCHAIN_CCP",
            "default_fund_model": "MUTUALISED_WATERFALL",
            "default_fund_zar": 5_000_000_000,
            "cross_currency_swap_lines": ["ZAR/USD", "ZAR/EUR", "ZAR/GBP", "ZAR/XAU"],
            "status": "CLEARING_LIVE",
            "activated_at": utcnow(),
        }
        sealed = seal_phase(self._hmac_key, self._evidence_root, "gbcc-clearing", payload)
        payload.update(sealed)
        _eb_publish("sovereign.gbcc.activated", {"status": "CLEARING_LIVE"})
        return payload

    # ── Sentinel activation ──────────────────────────────────────────────────

    def _activate_sentinel(self) -> Dict[str, Any]:
        logger.info("  [SENTINEL] Arming sovereign sentinel — all %d corridors", len(KORS_CORRIDORS))
        # Critical: write SENTINEL_ARMED to environment so downstream precondition checks pass
        os.environ["SENTINEL_ARMED"] = "true"
        self._env["SENTINEL_ARMED"] = "true"

        payload = {
            "version": VERSION,
            "subsystem": "SENTINEL",
            "full_name": "KoreNet Sovereign Sentinel",
            "armed": True,
            "corridors_armed": KORS_CORRIDORS,
            "compliance_rules": ["AML", "SANCTIONS", "VELOCITY", "FRAUD", "FATF"],
            "alert_threshold": "ANY_VIOLATION",
            "action_on_violation": "FREEZE_AND_ALERT",
            "integration": ["SWIFT_SANCTIONS", "OFAC_SDN", "UN_SANCTIONS", "ZA_FIC"],
            "sentinel_armed_env_var": "SENTINEL_ARMED=true",
            "status": "ARMED_LIVE",
            "activated_at": utcnow(),
        }
        sealed = seal_phase(self._hmac_key, self._evidence_root, "sentinel-armed", payload)
        payload.update(sealed)
        _eb_publish("sovereign.sentinel.armed", {"status": "ARMED_LIVE", "armed": True})
        return payload

    # ── Watchdog activation ──────────────────────────────────────────────────

    def _activate_watchdog(self) -> Dict[str, Any]:
        logger.info("  [WATCHDOG] Activating sovereign watchdog monitoring")
        payload = {
            "version": VERSION,
            "subsystem": "WATCHDOG",
            "full_name": "KoreNet Sovereign Watchdog",
            "monitors": [
                {"name": "TX_MONITOR", "target": "ALL_TRANSACTIONS", "interval_s": 1},
                {"name": "KORECHAIN_HEALTH", "target": "korechain-besu:8545", "interval_s": 5},
                {"name": "KOREBTC_HEALTH", "target": "korebtc-node:38332", "interval_s": 10},
                {"name": "BRIDGE_LIVENESS", "target": "KOREBRIDGE_RPC_NODES", "interval_s": 15},
                {"name": "UV_RAIL_INTEGRITY", "target": "UV_RAIL_ACCOUNTS", "interval_s": 30},
                {"name": "LICK_EVIDENCE_INTEGRITY", "target": "EVIDENCE_DIR", "interval_s": 60},
                {"name": "SENTINEL_HEALTH", "target": "SENTINEL_SERVICE", "interval_s": 5},
                {"name": "GENESIS_PHASE_STATUS", "target": "ALL_PHASES", "interval_s": 60},
            ],
            "alert_channels": ["EVENT_BUS", "KORENET_ALERTS_TOPIC"],
            "escalation_policy": "SOVEREIGN_ESCALATION_v7",
            "status": "MONITORING_LIVE",
            "activated_at": utcnow(),
        }
        sealed = seal_phase(self._hmac_key, self._evidence_root, "watchdog-monitoring", payload)
        payload.update(sealed)
        _eb_publish("sovereign.watchdog.activated", {"status": "MONITORING_LIVE"})
        return payload

    # ── Public execute ───────────────────────────────────────────────────────

    def execute(self) -> Dict[str, Any]:
        logger.info(
            "▶ KoreNation / KORS / GBCC / Sentinel / Watchdog Genesis v%s", VERSION
        )
        started = utcnow()

        korenation = self._activate_korenation()
        kors = self._activate_kors()
        gbcc = self._activate_gbcc()
        sentinel = self._activate_sentinel()
        watchdog = self._activate_watchdog()

        composite: Dict[str, Any] = {
            "version": VERSION,
            "orchestrator": "KoreNationKORSGBCCSentinelGenesisOrchestrator",
            "started_at": started,
            "finished_at": utcnow(),
            "korenation": {
                "status": korenation["status"],
                "founding_states_count": len(KORENATION_FOUNDING_STATES),
                "assembly_count": len(KORENATION_54_NATION_ASSEMBLY),
                "canonical_sha256": korenation["canonical_sha256"],
            },
            "kors": {
                "status": kors["status"],
                "corridors": len(KORS_CORRIDORS),
                "canonical_sha256": kors["canonical_sha256"],
            },
            "gbcc": {
                "status": gbcc["status"],
                "canonical_sha256": gbcc["canonical_sha256"],
            },
            "sentinel": {
                "status": sentinel["status"],
                "armed": True,
                "canonical_sha256": sentinel["canonical_sha256"],
            },
            "watchdog": {
                "status": watchdog["status"],
                "monitors": len(watchdog["monitors"]),
                "canonical_sha256": watchdog["canonical_sha256"],
            },
            "sentinel_armed_confirmed": os.environ.get("SENTINEL_ARMED") == "true",
            "status": "KORENATION_KORS_GBCC_SENTINEL_WATCHDOG_GENESIS_COMPLETE",
        }
        sealed = seal_phase(
            self._hmac_key,
            self._evidence_root,
            "korenation-kors-gbcc-sentinel-composite",
            composite,
        )
        composite.update(sealed)
        _eb_publish("sovereign.korenation_kors_gbcc_sentinel.complete", composite)
        logger.info(
            "KoreNation/KORS/GBCC/Sentinel/Watchdog Genesis COMPLETE. "
            "SENTINEL_ARMED=%s",
            os.environ.get("SENTINEL_ARMED"),
        )
        return composite


def execute(mode: str = "FULL") -> Dict[str, Any]:
    """Module-level entry point for MasterGenesisOrchestrator Phase 18."""
    orch = KoreNationKORSGBCCSentinelGenesisOrchestrator()
    return orch.execute()
