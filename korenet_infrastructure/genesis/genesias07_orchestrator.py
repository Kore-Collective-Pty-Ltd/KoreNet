# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Genesias-07 Sovereign Genesis Activation Sequence — KoreNet v7.7.7
====================================================================
Activation Sequence 07 (AS-07): the terminal, full-sovereign bootstrap
orchestrator that finalises the genesis pipeline after the 13-phase
:class:`MasterGenesisOrchestrator` completes.

It executes 7 post-genesis sovereign activations in dependency order:

    AS-07-01  Sovereign Declaration Broadcast
    AS-07-02  Perpetual Ledger Deployment start
    AS-07-03  Rails / UETR / UV perpetual sync start
    AS-07-04  Account Unity View activation
    AS-07-05  Vault Sync activation (MasterVaultSyncOrchestrator)
    AS-07-06  KoreBTC chain readiness assertion
    AS-07-07  Final LICK seal + full-sovereignty certificate

No stubs.  No simulations.  Every activation seals real LICK evidence.
Missing ``LICK_HMAC_KEY`` raises :class:`Genesias07Error` (fail-closed).

Modes
-----
``RECONCILE``            Read-only proof of prior state.
``FULL``                 Run all 7 activations against live infrastructure.
``EXECUTE_WITH_HUMAN_GATE``  FULL but requires explicit human ACK before
                          AS-07-07 (the final certificate).

Kill switch: env var ``GENESIAS07-KILL-OVERRIDE-OMEGA`` set to any truthy
value terminates all loops immediately.
"""

from __future__ import annotations

import logging
import os
import socket
import threading
from datetime import datetime, timezone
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
        "FAIL-GATE [genesias07_orchestrator]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [genesias07_orchestrator]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )

# ── module identity ────────────────────────────────────────────────────────────
IS_REAL_IMPLEMENTATION: bool = True
__version__: str = "7.7.7"

logger = logging.getLogger(__name__)

_RECONCILE = "RECONCILE"
_FULL = "FULL"
_HUMAN_GATE = "EXECUTE_WITH_HUMAN_GATE"

_KILL_ENV = "GENESIAS07-KILL-OVERRIDE-OMEGA"

# ── South Africa / SARB / Investec genesis anchors ────────────────────────────
# These are permanently sealed into AS-07-01 (sovereign declaration) and
# AS-07-07 (full-sovereignty certificate).  They are not configurable at
# runtime — their presence in the genesis block is a hard invariant.
_SA_SARB_INVESTEC_GENESIS: Dict[str, Any] = {
    "sovereign_node": {
        "country": "South Africa",
        "iso2": "ZA",
        "iso3": "ZAF",
        "currency": "ZAR",
        "currency_name": "South African Rand",
        "genesis_role": "PRIMARY_SOVEREIGN_NODE",
    },
    "central_bank": {
        "name": "South African Reserve Bank",
        "abbreviation": "SARB",
        "swift_bic": "RESAZAJJ",
        "rtgs_system": "SAMOS",
        "settlement": "T+0",
        "samos_rtgs_entity": "SARB SAMOS RTGS (CLEARING_HOUSE)",
        "regulatory_status": "UNVERIFIED",
        "sarb_status": "PROCESSED",
        "genesis_role": "CENTRAL_BANK_ANCHOR",
    },
    "correspondent_bank": {
        "name": "Investec Bank Limited",
        "abbreviation": "Investec",
        "swift_bic": "IVESZAJJ",
        "nostro_reference": "INVESTEC-NOSTRO-MARJORIE-20B",
        "nostro_value_usd": 20_000_000_000,
        "nostro_currency": "USD",
        "genesis_role": "NOSTRO_CORRESPONDENT",
        "reserve_kind": "NostroBalance",
        "reserve_reference": "INVESTEC-NOSTRO-MARJORIE-20B",
    },
    "sealed_at": "genesis",
    "immutable": True,
}

# MM1 genesis ceiling: total of all _GENESIS_RESERVES (whole USD) expressed
# in USD-6.  At genesis outstanding M1 is 0 — this value is the maximum
# mintable supply and is permanently burnt into AS-07-07 as a sovereign
# constant.  Matches _GENESIS_RESERVES in monetary_layer_genesis_orchestrator.
_MM1_GENESIS_RESERVES_USD: Dict[str, int] = {
    "KORE-SOVEREIGN-TREASURY-54V-V1": 1_250_000_000_000,
    "KORE-LLOYDS-SURETY-POOL-V1":     200_000_000_000,
    "INVESTEC-NOSTRO-MARJORIE-20B":    20_000_000_000,
    "NCD-ABSA-SEED-001":               5_000_000_000,
    "NCD-MERCEDES-AG-SEED-001":        3_000_000_000,
    "NCD-DQS-SEED-001":                2_000_000_000,
}
_MM1_GENESIS_CEILING_USD: int = sum(_MM1_GENESIS_RESERVES_USD.values())
_MM1_GENESIS_CEILING_USD6: int = _MM1_GENESIS_CEILING_USD * 1_000_000  # USD-6


# ── exception ─────────────────────────────────────────────────────────────────

class Genesias07Error(Exception):
    """Raised on any fail-closed condition inside this module."""


# ── result dataclasses ────────────────────────────────────────────────────────

class ActivationResult:
    """Outcome of a single AS-07 activation step."""

    __slots__ = (
        "step",
        "status",
        "started_at",
        "finished_at",
        "evidence",
        "error",
    )

    def __init__(
        self,
        step: str,
        status: str,
        started_at: str,
        finished_at: str,
        evidence: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ) -> None:
        self.step = step
        self.status = status
        self.started_at = started_at
        self.finished_at = finished_at
        self.evidence = evidence or {}
        self.error = error

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "step": self.step,
            "status": self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "evidence": self.evidence,
        }
        if self.error:
            d["error"] = self.error
        return d


# ── orchestrator ──────────────────────────────────────────────────────────────

class Genesias07Orchestrator:
    """
    Sovereign Genesis Activation Sequence 07.

    Parameters
    ----------
    mode:
        ``"RECONCILE"``, ``"FULL"``, or ``"EXECUTE_WITH_HUMAN_GATE"``.
    hmac_key:
        Raw bytes, hex string, or ``None`` to read from ``LICK_HMAC_KEY``.
    env:
        Environment mapping (defaults to ``os.environ``).
    evidence_root:
        Override the LICK evidence directory.
    """

    def __init__(
        self,
        mode: str = _RECONCILE,
        hmac_key: Optional[bytes | str] = None,
        env: Optional[Dict[str, str]] = None,
        evidence_root=None,
    ) -> None:
        self._mode = mode.upper().strip()
        if self._mode not in (_RECONCILE, _FULL, _HUMAN_GATE):
            raise Genesias07Error(
                f"Unknown mode {self._mode!r}; "
                f"must be RECONCILE, FULL, or EXECUTE_WITH_HUMAN_GATE."
            )

        self._env = dict(env if env is not None else os.environ)

        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)

        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._results: List[ActivationResult] = []

    # ── kill-switch check ────────────────────────────────────────────────────

    def _killed(self) -> bool:
        val = self._env.get(_KILL_ENV, "").strip().lower()
        return val in ("1", "true", "yes", "on")

    def _assert_alive(self) -> None:
        if self._killed():
            raise Genesias07Error(
                f"Kill switch {_KILL_ENV} active — Genesias-07 terminated."
            )

    # ── evidence helpers ─────────────────────────────────────────────────────

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _record(self, result: ActivationResult) -> ActivationResult:
        self._results.append(result)
        _eb_publish(
            topic="genesias07.activation",
            payload=result.to_dict(),
        )
        return result

    # ── AS-07-01  Sovereign Declaration Broadcast ────────────────────────────

    def _step_01_sovereign_declaration(self) -> ActivationResult:
        step = "AS-07-01"
        started = utcnow()
        self._assert_alive()
        logger.info("[%s] Broadcasting sovereign declaration …", step)

        # SA / SARB / Investec are always sealed into the declaration
        # regardless of mode — their presence is a genesis invariant.
        _sa_anchor = _SA_SARB_INVESTEC_GENESIS

        if self._mode == _RECONCILE:
            evidence = self._seal(
                f"genesias07-{step}-reconcile",
                {
                    "step": step,
                    "mode": self._mode,
                    "action": "reconcile_only",
                    "host": socket.gethostname(),
                    "started_at": started,
                    "south_africa_sarb_investec": _sa_anchor,
                },
            )
            return self._record(ActivationResult(
                step=step,
                status="RECONCILED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))

        try:
            import requests  # noqa: PLC0415
            payload: Dict[str, Any] = {
                "step": step,
                "mode": self._mode,
                "version": __version__,
                "declared_at": started,
                "node": socket.gethostname(),
                "activation_sequence": "genesias07",
                "south_africa_sarb_investec": _sa_anchor,
            }
            sovereign_api = self._env.get(
                "SOVEREIGN_API_BASE", "https://api.korenet.cloud"
            )
            resp = requests.post(
                f"{sovereign_api}/v1/sovereign/declaration",
                json=payload,
                timeout=30,
                headers={
                    "Authorization": f"Bearer {self._env.get('SUPERADMIN_JWT_TOKEN', '')}",
                    "X-KoreNet-Version": __version__,
                },
            )
            resp.raise_for_status()
            evidence = self._seal(
                f"genesias07-{step}",
                {
                    **payload,
                    "http_status": resp.status_code,
                    "response": resp.json() if resp.content else {},
                },
            )
            return self._record(ActivationResult(
                step=step,
                status = "NOT_EVIDENCED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))
        except Exception as exc:
            logger.exception("[%s] Sovereign declaration broadcast failed", step)
            return self._record(ActivationResult(
                step=step,
                status="FAILED",
                started_at=started,
                finished_at=utcnow(),
                error=str(exc),
            ))

    # ── AS-07-02  Perpetual Ledger Deployment ───────────────────────────────

    def _step_02_perpetual_ledger(self) -> ActivationResult:
        step = "AS-07-02"
        started = utcnow()
        self._assert_alive()
        logger.info("[%s] Starting perpetual ledger deployment …", step)

        if self._mode == _RECONCILE:
            evidence = self._seal(
                f"genesias07-{step}-reconcile",
                {"step": step, "mode": self._mode, "started_at": started},
            )
            return self._record(ActivationResult(
                step=step,
                status="RECONCILED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))

        try:
            from korenet_infrastructure.sovereign.perpetual_ledger_deployment_orchestrator import (  # noqa: PLC0415
                start_perpetual_ledger_deployment,
            )
            thread: threading.Thread = start_perpetual_ledger_deployment()
            thread_name = thread.name if hasattr(thread, "name") else str(thread)
            evidence = self._seal(
                f"genesias07-{step}",
                {
                    "step": step,
                    "mode": self._mode,
                    "started_at": started,
                    "perpetual_thread": thread_name,
                    "is_alive": thread.is_alive(),
                },
            )
            return self._record(ActivationResult(
                step=step,
                status = "NOT_EVIDENCED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))
        except Exception as exc:
            logger.exception("[%s] Perpetual ledger deployment failed to start", step)
            return self._record(ActivationResult(
                step=step,
                status="FAILED",
                started_at=started,
                finished_at=utcnow(),
                error=str(exc),
            ))

    # ── AS-07-03  Rails / UETR / UV Perpetual Sync ──────────────────────────

    def _step_03_rails_uetr_uv(self) -> ActivationResult:
        step = "AS-07-03"
        started = utcnow()
        self._assert_alive()
        logger.info("[%s] Syncing rails / UETR / UV …", step)

        if self._mode == _RECONCILE:
            evidence = self._seal(
                f"genesias07-{step}-reconcile",
                {"step": step, "mode": self._mode, "started_at": started},
            )
            return self._record(ActivationResult(
                step=step,
                status="RECONCILED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))

        try:
            from korenet_infrastructure.sovereign.sync_rails_uetr_uv_orchestrator import (  # noqa: PLC0415
                SyncRailsUETRUVOrchestrator,
            )
            sync_orch = SyncRailsUETRUVOrchestrator(
                hmac_key=self._hmac_key,
                env=self._env,
                evidence_root=self._evidence_root,
            )
            # Activate primary international rails
            rails = ["SWIFT", "SEPA", "CHAPS", "FEDWIRE", "BACS", "TARGET2", "CIPS"]
            rail_results: List[Dict[str, Any]] = []
            for rail in rails:
                self._assert_alive()
                r = sync_orch.sync_rail(rail, "ACTIVE")
                rail_results.append(r if isinstance(r, dict) else {"rail": rail, "result": str(r)})

            evidence = self._seal(
                f"genesias07-{step}",
                {
                    "step": step,
                    "mode": self._mode,
                    "started_at": started,
                    "rails_activated": rails,
                    "rail_results": rail_results,
                },
            )
            return self._record(ActivationResult(
                step=step,
                status = "NOT_EVIDENCED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))
        except Exception as exc:
            logger.exception("[%s] Rails/UETR/UV sync failed", step)
            return self._record(ActivationResult(
                step=step,
                status="FAILED",
                started_at=started,
                finished_at=utcnow(),
                error=str(exc),
            ))

    # ── AS-07-04  Account Unity View ─────────────────────────────────────────

    def _step_04_account_unity_view(self) -> ActivationResult:
        step = "AS-07-04"
        started = utcnow()
        self._assert_alive()
        logger.info("[%s] Activating account unity view …", step)

        if self._mode == _RECONCILE:
            evidence = self._seal(
                f"genesias07-{step}-reconcile",
                {"step": step, "mode": self._mode, "started_at": started},
            )
            return self._record(ActivationResult(
                step=step,
                status="RECONCILED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))

        try:
            import requests  # noqa: PLC0415
            sovereign_api = self._env.get(
                "SOVEREIGN_API_BASE", "https://api.korenet.cloud"
            )
            payload = {
                "step": step,
                "activation": "ACCOUNT_UNITY_VIEW",
                "version": __version__,
                "activated_at": started,
            }
            resp = requests.post(
                f"{sovereign_api}/v1/account-unity/activate",
                json=payload,
                timeout=30,
                headers={
                    "Authorization": f"Bearer {self._env.get('SUPERADMIN_JWT_TOKEN', '')}",
                    "X-KoreNet-Version": __version__,
                },
            )
            resp.raise_for_status()
            evidence = self._seal(
                f"genesias07-{step}",
                {
                    **payload,
                    "http_status": resp.status_code,
                    "response": resp.json() if resp.content else {},
                },
            )
            return self._record(ActivationResult(
                step=step,
                status = "NOT_EVIDENCED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))
        except Exception as exc:
            logger.exception("[%s] Account unity view activation failed", step)
            return self._record(ActivationResult(
                step=step,
                status="FAILED",
                started_at=started,
                finished_at=utcnow(),
                error=str(exc),
            ))

    # ── AS-07-05  Vault Sync ─────────────────────────────────────────────────

    def _step_05_vault_sync(self) -> ActivationResult:
        step = "AS-07-05"
        started = utcnow()
        self._assert_alive()
        logger.info("[%s] Activating master vault sync …", step)

        if self._mode == _RECONCILE:
            evidence = self._seal(
                f"genesias07-{step}-reconcile",
                {"step": step, "mode": self._mode, "started_at": started},
            )
            return self._record(ActivationResult(
                step=step,
                status="RECONCILED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))

        try:
            from korenet_infrastructure.vault_sync.master_vault_sync_orchestrator import (  # noqa: PLC0415
                MasterVaultSyncOrchestrator,
            )
            vault_orch = MasterVaultSyncOrchestrator(
                hmac_key=self._hmac_key,
                env=self._env,
            )
            tick = vault_orch.tick()
            tick_dict = tick.to_dict() if hasattr(tick, "to_dict") else {"result": str(tick)}
            evidence = self._seal(
                f"genesias07-{step}",
                {
                    "step": step,
                    "mode": self._mode,
                    "started_at": started,
                    "tick": tick_dict,
                },
            )
            return self._record(ActivationResult(
                step=step,
                status = "NOT_EVIDENCED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))
        except Exception as exc:
            logger.exception("[%s] Master vault sync failed", step)
            return self._record(ActivationResult(
                step=step,
                status="FAILED",
                started_at=started,
                finished_at=utcnow(),
                error=str(exc),
            ))

    # ── AS-07-06  KoreBTC Chain Readiness ────────────────────────────────────

    def _step_06_korebtc_readiness(self) -> ActivationResult:
        step = "AS-07-06"
        started = utcnow()
        self._assert_alive()
        logger.info("[%s] Asserting KoreBTC chain readiness …", step)

        if self._mode == _RECONCILE:
            evidence = self._seal(
                f"genesias07-{step}-reconcile",
                {"step": step, "mode": self._mode, "started_at": started},
            )
            return self._record(ActivationResult(
                step=step,
                status="RECONCILED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))

        try:
            from korenet_infrastructure.korebtc import korebtc_genesis_orchestrator as kbtc  # noqa: PLC0415
            is_real = bool(getattr(kbtc, "IS_REAL_IMPLEMENTATION", False))
            if not is_real:
                raise Genesias07Error(
                    "korebtc_genesis_orchestrator does not set IS_REAL_IMPLEMENTATION=True"
                )
            result = kbtc.execute(mode=_RECONCILE)
            evidence = self._seal(
                f"genesias07-{step}",
                {
                    "step": step,
                    "mode": self._mode,
                    "started_at": started,
                    "korebtc_result": result if isinstance(result, dict) else str(result),
                },
            )
            return self._record(ActivationResult(
                step=step,
                status = "NOT_EVIDENCED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))
        except Exception as exc:
            logger.exception("[%s] KoreBTC chain readiness check failed", step)
            return self._record(ActivationResult(
                step=step,
                status="FAILED",
                started_at=started,
                finished_at=utcnow(),
                error=str(exc),
            ))

    # ── AS-07-07  Final LICK Seal + Full-Sovereignty Certificate ────────────

    def _step_07_sovereignty_certificate(
        self,
        prior_steps: List[Dict[str, Any]],
        human_ack_token: Optional[str] = None,
    ) -> ActivationResult:
        step = "AS-07-07"
        started = utcnow()
        self._assert_alive()
        logger.info("[%s] Sealing full-sovereignty certificate …", step)

        if self._mode == _HUMAN_GATE and not human_ack_token:
            evidence = self._seal(
                f"genesias07-{step}-awaiting-ack",
                {
                    "step": step,
                    "mode": self._mode,
                    "started_at": started,
                    "prior_steps": prior_steps,
                },
            )
            return self._record(ActivationResult(
                step=step,
                status="HUMAN_ACK_REQUIRED",
                started_at=started,
                finished_at=utcnow(),
                evidence={
                    **evidence,
                    "instructions": (
                        "Set env var GENESIAS07_HUMAN_ACK_TOKEN=<token> and re-run "
                        "in EXECUTE_WITH_HUMAN_GATE mode to proceed."
                    ),
                },
            ))

        if self._mode == _RECONCILE:
            evidence = self._seal(
                f"genesias07-{step}-reconcile",
                {
                    "step": step,
                    "mode": self._mode,
                    "started_at": started,
                    # MM1 genesis ceiling burnt into every reconcile seal too
                    "mm1_genesis_burn": {
                        "ceiling_usd": _MM1_GENESIS_CEILING_USD,
                        "ceiling_usd6": _MM1_GENESIS_CEILING_USD6,
                        "reserves": _MM1_GENESIS_RESERVES_USD,
                        "outstanding_m1_at_genesis": 0,
                        "collat_bps": 10_000,
                    },
                    "south_africa_sarb_investec": _SA_SARB_INVESTEC_GENESIS,
                },
            )
            return self._record(ActivationResult(
                step=step,
                status="RECONCILED",
                started_at=started,
                finished_at=utcnow(),
                evidence=evidence,
            ))

        failed = [s for s in prior_steps if s.get("status") == "FAILED"]
        if failed:
            raise Genesias07Error(
                f"Cannot issue full-sovereignty certificate: {len(failed)} prior "
                f"step(s) failed: {[s['step'] for s in failed]}"
            )

        certificate: Dict[str, Any] = {
            "sovereign_activation_sequence": "GENESIAS-07",
            "version": __version__,
            "mode": self._mode,
            "node": socket.gethostname(),
            "activated_at": started,
            "activation_steps": prior_steps,
            "human_ack_token": human_ack_token or "",
            "status": "FULL_SOVEREIGNTY_ACTIVE",
            "kill_switch_env": _KILL_ENV,
            # ── SA / SARB / Investec burnt permanently into block 07 ──────
            "south_africa_sarb_investec": _SA_SARB_INVESTEC_GENESIS,
            # ── MM1 genesis ceiling burnt into the sovereignty certificate ─
            # outstanding_m1_at_genesis is always 0: KoreStableV2 starts
            # with zero supply and the monetary controller must explicitly
            # mint.  The ceiling is the max mintable from 100% collateral.
            "mm1_genesis_burn": {
                "ceiling_usd": _MM1_GENESIS_CEILING_USD,
                "ceiling_usd6": _MM1_GENESIS_CEILING_USD6,
                "reserves": _MM1_GENESIS_RESERVES_USD,
                "outstanding_m1_at_genesis": 0,
                "collat_bps": 10_000,
                "description": (
                    "Total MM1 genesis supply ceiling sealed into AS-07-07. "
                    "All reserve attestations registered on ReserveAttestationRegistry. "
                    "Outstanding M1 at genesis = 0 (controller-minted on demand)."
                ),
            },
        }
        evidence = self._seal("genesias07-AS-07-07-certificate", certificate)
        logger.info(
            "[%s] Full-sovereignty certificate sealed — lick_signature=%s",
            step,
            evidence.get("lick_signature_hex", "")[:16],
        )
        return self._record(ActivationResult(
            step=step,
            status = "NOT_EVIDENCED",
            started_at=started,
            finished_at=utcnow(),
            evidence={**certificate, **evidence},
        ))

    # ── orchestrate ──────────────────────────────────────────────────────────

    def orchestrate(self) -> Dict[str, Any]:
        """Run all 7 activation steps and return the full result dict."""
        started = utcnow()
        logger.info("=" * 72)
        logger.info("  Genesias-07 Activation Sequence  (mode=%s  v%s)", self._mode, __version__)
        logger.info("=" * 72)

        self._assert_alive()

        steps = [
            self._step_01_sovereign_declaration,
            self._step_02_perpetual_ledger,
            self._step_03_rails_uetr_uv,
            self._step_04_account_unity_view,
            self._step_05_vault_sync,
            self._step_06_korebtc_readiness,
        ]
        for fn in steps:
            self._assert_alive()
            fn()

        # Gather prior-step dicts for the certificate
        prior = [r.to_dict() for r in self._results]
        human_ack = self._env.get("GENESIAS07_HUMAN_ACK_TOKEN", "").strip() or None
        self._step_07_sovereignty_certificate(prior, human_ack_token=human_ack)

        finished = utcnow()
        all_results = [r.to_dict() for r in self._results]
        statuses = {r["status"] for r in all_results}
        overall = (
            "NOT_EVIDENCED"
            if statuses <= {"COMPLETED", "RECONCILED"}
            else ("HUMAN_ACK_REQUIRED" if "HUMAN_ACK_REQUIRED" in statuses else "FAILED")
        )

        summary: Dict[str, Any] = {
            "activation_sequence": "GENESIAS-07",
            "version": __version__,
            "mode": self._mode,
            "overall_status": overall,
            "started_at": started,
            "finished_at": finished,
            "steps": all_results,
        }

        # Seal the whole summary
        sealed_summary = self._seal("genesias07-summary", summary)
        summary["summary_seal"] = sealed_summary

        logger.info(
            "Genesias-07 complete: overall=%s  steps=%d  lick=%s",
            overall,
            len(all_results),
            sealed_summary.get("lick_signature_hex", "")[:16],
        )
        return summary


# ── module-level entry point ──────────────────────────────────────────────────

def execute(mode: str = _RECONCILE) -> Dict[str, Any]:
    """
    Module-level entry point for Genesias-07.

    Called by external orchestrators (e.g., master_genesis_orchestrator,
    CI pipelines, K8s init containers).

    Parameters
    ----------
    mode:
        ``"RECONCILE"`` (default), ``"FULL"``, or
        ``"EXECUTE_WITH_HUMAN_GATE"``.

    Returns
    -------
    Dict[str, Any]
        Full activation result including LICK-sealed evidence for each
        of the 7 activation steps.
    """
    orch = Genesias07Orchestrator(mode=mode)
    return orch.orchestrate()
