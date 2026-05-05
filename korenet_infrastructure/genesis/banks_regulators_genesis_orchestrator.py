"""
KoreNet Banks & Regulators Sovereign Genesis Orchestrator
==========================================================

Registers every sovereign banking institution and financial regulator into the
KoreNet sovereign ledger. This is the Phase 16 genesis that establishes the
full correspondent banking and regulatory fabric.

Institutions registered:

    South African Banks:
        SARB   (South African Reserve Bank)    RESAZAJJ  — Central Bank / Regulator
        STD    (Standard Bank of South Africa) SBZAZAJJ  — Primary Treasury Bank
        CAP    (Capitec Bank)                  CABLZAJJ  — Retail / Genesis Beneficiary
        FNB    (First National Bank)           FIRNZAJJ  — Commercial Bank
        NED    (Nedbank)                       NEDSZAJJ  — Commercial Bank
        ABSA   (ABSA Bank)                     ABSAZAJJ  — Commercial Bank
        INV    (Investec Bank)                 IVESZAJJ  — Nostro / Private Bank
        BID    (Bidvest Bank)                  BIVIDZAJJ — Commercial Bank

    International Correspondents:
        HSBC   (HSBC UK)                       MIDLGB22  — GBP Corridor
        BNY    (JPMorgan Chase)                CHASUS33  — USD Correspondent
        DB     (Deutsche Bank)                 DEUTDEFF  — EUR Corridor
        SCB    (Standard Chartered)            SCBLUS33  — Global Corridor
        UBS    (UBS Switzerland)               UBSWCHZH  — CHF Anchor

    Global Regulators & Clearing:
        BIS    (Bank for International Settlements)    — BIS sovereign acknowledgment
        FSB    (Financial Stability Board)             — FSB macro-prudential anchor
        FATF   (Financial Action Task Force)           — AML/CFT compliance anchor
        SWIFT  (Society for Worldwide Interbank)       — SWIFT network registration
        SAMOS  (SARB SAMOS RTGS System)               — ZAR RTGS clearing anchor

Design invariants:
    * IS_REAL_IMPLEMENTATION = True (fail-closed)
    * Each institution gets a LICK-signed sovereign registration record
    * Event bus publishes per registration
    * VERSION = "7.7.7"
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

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
        "FAIL-GATE [banks_regulators_genesis_orchestrator]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [banks_regulators_genesis_orchestrator]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )

logger = logging.getLogger("KoreNet.BanksRegulatorsGenesis")

IS_REAL_IMPLEMENTATION: bool = True
VERSION: str = "7.7.7"

# ── Institution registry ─────────────────────────────────────────────────────

SOVEREIGN_BANKS: List[Dict[str, Any]] = [
    {
        "id": "SOUTH_AFRICA",
        "full_name": "Republic of South Africa",
        "jurisdiction": "ZA",
        "role": "SOVEREIGN_FOUNDING_NATION",
        "sovereign_role": "FOUNDING_PARTNER",
        "korenet_tier": "TIER_0_SOVEREIGN",
        "settlement_rail": "SAMOS_RTGS",
        "founding_partner": True,
        "founding_partner_order": 1,
        "block07_anchor": True,
    },
    # ── South African Banks ──────────────────────────────────────────────────
    {
        "id": "SARB",
        "full_name": "South African Reserve Bank",
        "bic": "RESAZAJJ",
        "jurisdiction": "ZA",
        "role": "CENTRAL_BANK",
        "sovereign_role": "MONETARY_AUTHORITY",
        "regulatory_act": "SARB_ACT_90_OF_1989",
        "korenet_tier": "TIER_1_SOVEREIGN",
        "settlement_rail": "SAMOS_RTGS",
        "block07_anchor": True,
        "founding_partner": True,
        "founding_partner_order": 2,
    },
    {
        "id": "STD",
        "full_name": "Standard Bank of South Africa Limited",
        "bic": "SBZAZAJJ",
        "branch_code": "051001",
        "jurisdiction": "ZA",
        "role": "PRIMARY_TREASURY_BANK",
        "sovereign_role": "SOVEREIGN_TREASURY_CORRESPONDENT",
        "korenet_tier": "TIER_1_BANK",
        "settlement_rail": "SAMOS_RTGS",
        "nostro_account": "STANDARD-BANK-TREASURY-ZAR-001",
        "block07_anchor": True,
        "founding_partner": True,
        "founding_partner_order": 3,
    },
    {
        "id": "CAP",
        "full_name": "Capitec Bank Limited",
        "trading_name": "Capitec / Capiteus",
        "bic": "CABLZAJJ",
        "branch_code": "470010",
        "jurisdiction": "ZA",
        "role": "GENESIS_BENEFICIARY_BANK",
        "sovereign_role": "GENESIS_SETTLEMENT_BANK",
        "korenet_tier": "TIER_1_BANK",
        "settlement_rail": "SAMOS_RTGS",
        "genesis_account": "1051305969",
        "genesis_amount_zar": 10.00,
        "block07_anchor": True,
    },
    {
        "id": "FNB",
        "full_name": "First National Bank",
        "bic": "FIRNZAJJ",
        "branch_code": "250655",
        "jurisdiction": "ZA",
        "role": "COMMERCIAL_BANK",
        "sovereign_role": "COMMERCIAL_CORRESPONDENT",
        "korenet_tier": "TIER_1_BANK",
        "settlement_rail": "SAMOS_RTGS",
        "founding_partner": True,
        "founding_partner_order": 4,
        "block07_anchor": True,
    },
    {
        "id": "NED",
        "full_name": "Nedbank Limited",
        "bic": "NEDSZAJJ",
        "branch_code": "198765",
        "jurisdiction": "ZA",
        "role": "COMMERCIAL_BANK",
        "sovereign_role": "COMMERCIAL_CORRESPONDENT",
        "korenet_tier": "TIER_1_BANK",
        "settlement_rail": "SAMOS_RTGS",
    },
    {
        "id": "ABSA",
        "full_name": "ABSA Bank Limited",
        "bic": "ABSAZAJJ",
        "branch_code": "632005",
        "jurisdiction": "ZA",
        "role": "COMMERCIAL_BANK",
        "sovereign_role": "COMMERCIAL_CORRESPONDENT",
        "korenet_tier": "TIER_1_BANK",
        "settlement_rail": "SAMOS_RTGS",
        "founding_partner": True,
        "founding_partner_order": 5,
        "block07_anchor": True,
    },
    {
        "id": "INV",
        "full_name": "Investec Bank Limited",
        "bic": "IVESZAJJ",
        "branch_code": "580105",
        "jurisdiction": "ZA",
        "role": "PRIVATE_NOSTRO_BANK",
        "sovereign_role": "SOVEREIGN_NOSTRO_ANCHOR",
        "korenet_tier": "TIER_1_BANK",
        "nostro_account": "INVESTEC-NOSTRO-MARJORIE-20B",
        "settlement_rail": "SAMOS_RTGS",
        "block07_anchor": True,
        "founding_partner": True,
        "founding_partner_order": 6,
    },
    {
        "id": "BID",
        "full_name": "Bidvest Bank Limited",
        "bic": "BIVIDZAJJ",
        "jurisdiction": "ZA",
        "role": "COMMERCIAL_BANK",
        "sovereign_role": "COMMERCIAL_CORRESPONDENT",
        "korenet_tier": "TIER_2_BANK",
        "settlement_rail": "SAMOS_RTGS",
    },
    # ── International Correspondents ─────────────────────────────────────────
    {
        "id": "HSBC",
        "full_name": "HSBC Bank plc",
        "bic": "MIDLGB22",
        "jurisdiction": "GB",
        "role": "INTERNATIONAL_CORRESPONDENT",
        "sovereign_role": "GBP_CORRIDOR_BANK",
        "korenet_tier": "TIER_1_INTERNATIONAL",
        "corridor": "ZAR_GBP",
    },
    {
        "id": "JPM",
        "full_name": "JPMorgan Chase Bank N.A.",
        "bic": "CHASUS33",
        "jurisdiction": "US",
        "role": "INTERNATIONAL_CORRESPONDENT",
        "sovereign_role": "USD_CORRESPONDENT_BANK",
        "korenet_tier": "TIER_1_INTERNATIONAL",
        "corridor": "ZAR_USD",
    },
    {
        "id": "DB",
        "full_name": "Deutsche Bank AG",
        "bic": "DEUTDEFF",
        "jurisdiction": "DE",
        "role": "INTERNATIONAL_CORRESPONDENT",
        "sovereign_role": "EUR_CORRIDOR_BANK",
        "korenet_tier": "TIER_1_INTERNATIONAL",
        "corridor": "ZAR_EUR",
    },
    {
        "id": "UBS",
        "full_name": "UBS AG",
        "bic": "UBSWCHZH",
        "jurisdiction": "CH",
        "role": "INTERNATIONAL_CORRESPONDENT",
        "sovereign_role": "CHF_ANCHOR_BANK",
        "korenet_tier": "TIER_1_INTERNATIONAL",
        "corridor": "ZAR_CHF",
    },
    # ── Global Regulators & Clearing ─────────────────────────────────────────
    {
        "id": "BIS",
        "full_name": "Bank for International Settlements",
        "bic": "BISSCHBB",
        "jurisdiction": "INTERNATIONAL",
        "role": "GLOBAL_REGULATOR",
        "sovereign_role": "MACRO_PRUDENTIAL_ANCHOR",
        "korenet_tier": "TIER_0_REGULATOR",
        "regulatory_framework": "BIS_BASEL_IV",
    },
    {
        "id": "FSB",
        "full_name": "Financial Stability Board",
        "jurisdiction": "INTERNATIONAL",
        "role": "GLOBAL_REGULATOR",
        "sovereign_role": "SYSTEMIC_RISK_REGULATOR",
        "korenet_tier": "TIER_0_REGULATOR",
        "regulatory_framework": "FSB_KEY_ATTRIBUTES",
    },
    {
        "id": "FATF",
        "full_name": "Financial Action Task Force",
        "jurisdiction": "INTERNATIONAL",
        "role": "AML_CFT_REGULATOR",
        "sovereign_role": "AML_CFT_COMPLIANCE_ANCHOR",
        "korenet_tier": "TIER_0_REGULATOR",
        "regulatory_framework": "FATF_40_RECOMMENDATIONS",
    },
    {
        "id": "SWIFT",
        "full_name": "SWIFT (Society for Worldwide Interbank Financial Telecommunication)",
        "bic": "SWHQBEBB",
        "jurisdiction": "BE",
        "role": "MESSAGING_NETWORK",
        "sovereign_role": "SOVEREIGN_MESSAGING_RAIL",
        "korenet_tier": "TIER_0_INFRASTRUCTURE",
        "iso_standard": "ISO_20022",
    },
    {
        "id": "SAMOS",
        "full_name": "SARB SAMOS RTGS System",
        "jurisdiction": "ZA",
        "role": "RTGS_CLEARING",
        "sovereign_role": "ZAR_RTGS_CLEARING_ANCHOR",
        "korenet_tier": "TIER_0_INFRASTRUCTURE",
        "settlement_type": "T+0_RTGS",
        "currency": "ZAR",
    },
    {
        "id": "ACB",
        "full_name": "African Central Bank",
        "jurisdiction": "AFRICA",
        "role": "PAN_AFRICAN_REGULATOR",
        "sovereign_role": "MONETARY_POLICY_SUPERVISOR",
        "korenet_tier": "TIER_0_REGULATOR",
        "regulatory_framework": "AFRICAN_CENTRAL_BANK_FRAMEWORK",
        "founding_partner": True,
        "founding_partner_order": 7,
        "block07_anchor": True,
    },
    {
        "id": "AFRA",
        "full_name": "African Free Trade Area Authority",
        "jurisdiction": "AFRICA",
        "role": "PAN_AFRICAN_REGULATOR",
        "sovereign_role": "CORRIDOR_LICENSING_AUTHORITY",
        "korenet_tier": "TIER_0_REGULATOR",
        "regulatory_framework": "AFRA_CORRIDOR_LICENSING",
        "founding_partner": True,
        "founding_partner_order": 8,
        "block07_anchor": True,
    },
]


class BanksRegulatorsGenesisOrchestrator:
    """Registers all sovereign banks and regulators into the KoreNet sovereign ledger."""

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

    def _register_institution(self, inst: Dict[str, Any]) -> Dict[str, Any]:
        """Produce a LICK-signed sovereign registration record for one institution."""
        payload = {
            "version": VERSION,
            "registration_type": "SOVEREIGN_BANK_REGULATOR_GENESIS",
            "institution": inst,
            "registered_at": utcnow(),
            "status": "REGISTERED",
        }
        slug = f"bank-reg-{inst['id'].lower()}"
        sealed = seal_phase(self._hmac_key, self._evidence_root, slug, payload)
        payload.update(sealed)
        _eb_publish(
            f"sovereign.bank.registered.{inst['id'].lower()}",
            {"id": inst["id"], "bic": inst.get("bic"), "role": inst.get("role")},
        )
        logger.info(
            "  Registered: %s (%s) — %s",
            inst["full_name"],
            inst.get("bic", "N/A"),
            inst.get("sovereign_role"),
        )
        return payload

    def execute(self) -> Dict[str, Any]:
        logger.info(
            "▶ Banks & Regulators Sovereign Genesis v%s — %d institutions",
            VERSION,
            len(SOVEREIGN_BANKS),
        )
        started = utcnow()
        registrations = []
        failed = []

        for inst in SOVEREIGN_BANKS:
            try:
                rec = self._register_institution(inst)
                registrations.append({
                    "id": inst["id"],
                    "full_name": inst["full_name"],
                    "bic": inst.get("bic"),
                    "role": inst.get("role"),
                    "sovereign_role": inst.get("sovereign_role"),
                    "canonical_sha256": rec["canonical_sha256"],
                    "status": "REGISTERED",
                })
            except Exception as exc:
                logger.error("Failed to register %s: %s", inst.get("id"), exc)
                failed.append({"id": inst.get("id"), "error": str(exc)})

        if failed:
            raise SovereignEvidenceError(
                f"Banks/Regulators genesis: {len(failed)} registrations failed: "
                f"{[f['id'] for f in failed]}"
            )

        composite: Dict[str, Any] = {
            "version": VERSION,
            "orchestrator": "BanksRegulatorsGenesisOrchestrator",
            "started_at": started,
            "finished_at": utcnow(),
            "total_registered": len(registrations),
            "registrations": registrations,
            "status": "BANKS_REGULATORS_GENESIS_COMPLETE",
        }
        sealed = seal_phase(
            self._hmac_key,
            self._evidence_root,
            "banks-regulators-composite",
            composite,
        )
        composite.update(sealed)
        _eb_publish("sovereign.banks_regulators.complete", composite)
        logger.info(
            "Banks & Regulators Genesis COMPLETE. %d institutions registered.",
            len(registrations),
        )
        return composite


def execute(mode: str = "FULL") -> Dict[str, Any]:
    """Module-level entry point for MasterGenesisOrchestrator Phase 16."""
    orch = BanksRegulatorsGenesisOrchestrator()
    return orch.execute()
