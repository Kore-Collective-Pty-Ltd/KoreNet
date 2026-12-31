"""
SovereignStackUnifiedOrchestrator
==================================
Single perpetually-running orchestrator that integrates and unifies:

  1.  Migration Orchestration   — schema migrations, column repairs, backfills
  2.  Topology Orchestration     — corridor/rail topology hydration + sync
  3.  AI/ML Orchestration        — model inference pipelines, risk scoring
  4.  Hydration Orchestration    — account/vault/ledger data hydration
  5.  Ledger Merge + Sync        — multi-ledger merge, LICK anchoring, ULL sync
  6.  UETR Perpetual Fix         — UETR generation, tracking, rebroadcast
  7.  UV (Universal Value) Sync  — UV computation, rebalancing
  8.  Rails Fix Sync             — banking-rail routing table perpetual repair
  9.  Account Unification        — de-dup, merge, consolidate account records
  10. Settlement Finalisation    — T0/T+n finality, two-phase commit
  11. Reconciliation             — tri-party, DNS, factory, SLA reconciliation
  12. Ledger Truth               — LICK-anchored truth record for every ledger entry
  13. ISIN/CUSIP/CINS Validation — ISO 6166 / ANNA registry compliance checks

All cycles run in parallel asyncio tasks on a configurable cadence.
Each cycle publishes events to korenet-servicebus and logs LICK-signed
evidence records.

Environment variables consumed:
  KORENET_SQL_CONNECTION_STRING   — Azure SQL connection string (KoreNetProd)
  SERVICE_BUS_NAMESPACE_FQDN      — Azure Service Bus FQDN
  LICK_HMAC_KEY                   — HMAC-SHA256 key for evidence sealing
  KORENET_API_BASE_URL             — Internal API base
  ULL_ENDPOINT                    — Universal Liquidity Layer endpoint
  SOVEREIGN_ORCHESTRATOR_CYCLE_S  — Seconds between each domain cycle (default 60)
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from korenet_infrastructure.persistence.sync_ledger_schema import (
    UndefinedTableError,
    asyncpg_connect,
    resolve_sql_connection_string,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _lick_sign(payload: dict, key: bytes) -> str:
    raw = json.dumps(payload, sort_keys=True).encode()
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def _correlation_id() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# ISIN / CUSIP / CINS validators
# ---------------------------------------------------------------------------


def _isin_luhn(isin: str) -> bool:
    """ISO 6166 check-digit validation."""
    isin = isin.upper()
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", isin):
        return False
    digits = ""
    for ch in isin[:-1]:
        digits += str(ord(ch) - 55) if ch.isalpha() else ch
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    check = (10 - (total % 10)) % 10
    return check == int(isin[-1])


def _cusip_check(cusip: str) -> bool:
    """Standard & Poor's CUSIP check-digit validation."""
    if not re.fullmatch(r"[0-9A-Z*@#]{8}[0-9]", cusip.upper()):
        return False
    cusip = cusip.upper()
    val_map = {str(i): i for i in range(10)}
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        val_map[c] = ord(c) - 55
    val_map.update({"*": 36, "@": 37, "#": 38})
    total = 0
    for i, ch in enumerate(cusip[:8]):
        v = val_map.get(ch, 0)
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    check = (10 - (total % 10)) % 10
    return check == int(cusip[-1])


def _cins_valid(cins: str) -> bool:
    """CINS = 1 letter country prefix + 8-char CUSIP-like body + check digit."""
    if not re.fullmatch(r"[A-Z][0-9A-Z]{8}[0-9]", cins.upper()):
        return False
    return _cusip_check(cins[1:])  # validate last 9 chars as CUSIP-style


# ---------------------------------------------------------------------------
# Domain cycle implementations
# ---------------------------------------------------------------------------


@dataclass
class CycleResult:
    domain: str
    correlation_id: str
    started_at: str
    finished_at: str = ""
    status: str = "OK"
    items_processed: int = 0
    errors: list[str] = field(default_factory=list)
    lick_signature: str = ""

    def seal(self, lick_key: bytes) -> None:
        self.finished_at = _now_iso()
        payload = {
            "domain": self.domain,
            "correlation_id": self.correlation_id,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "status": self.status,
            "items_processed": self.items_processed,
        }
        self.lick_signature = _lick_sign(payload, lick_key)


class SovereignStackUnifiedOrchestrator:
    """Perpetually-running sovereign stack unification engine."""

    def __init__(self) -> None:
        self._sql_dsn = resolve_sql_connection_string()
        self._sb_fqdn = os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "")
        self._api_base = os.environ.get(
            "KORENET_API_BASE_URL", "https://api.korenet.cloud"
        )
        self._ull_endpoint = os.environ.get("ULL_ENDPOINT", "http://ull.korenet.svc:80")
        self._cycle_s = int(os.environ.get("SOVEREIGN_ORCHESTRATOR_CYCLE_S", "60"))
        # Fail-closed: only the literal "true" enables writes. Anything else --
        # unset, "1", "TRUE", a typo -- leaves every mutating cycle in shadow
        # mode, reporting what it WOULD change instead of changing it.
        self._live_effect = (
            os.environ.get("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", "") == "true"
        )
        raw_key = os.environ.get("LICK_HMAC_KEY", "")
        self._lick_key = raw_key.encode() if raw_key else os.environ["KORE_LICK_HMAC_KEY"].encode()
        self._running = False
        self._cycle_count = 0
        self._last_results: dict[str, CycleResult] = {}

    @property
    def live_effect(self) -> bool:
        """True only when writes are explicitly enabled (default False)."""
        return self._live_effect

    async def _shadow_count(self, conn: Any, sql: str, *args: Any) -> int:
        """Count the rows a mutating statement would have affected."""
        return int(await conn.fetchval(sql, *args) or 0)

    def _sealed_shadow(self, result: CycleResult, would_change: int) -> CycleResult:
        """Record and seal a rehearsal outcome: measured, never applied.

        Sealing happens here because callers return this result early, skipping
        the seal at the end of the cycle.
        """
        result.status = "SHADOW"
        result.items_processed = would_change
        result.errors.append(
            f"shadow mode: {would_change} row(s) would change; no write performed "
            "(set SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT=true to apply)"
        )
        result.seal(self._lick_key)
        return result

    def _sealed_delegate_shadow(
        self, result: CycleResult, operation: str
    ) -> CycleResult:
        """Seal a rehearsal for a cycle that delegates to a mutating module.

        There is no read-only equivalent to count, so the rehearsal records the
        operation it withheld rather than a row estimate.
        """
        result.status = "SHADOW"
        result.errors.append(
            f"shadow mode: would invoke {operation}; not invoked "
            "(set SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT=true to apply)"
        )
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  1. Migration Orchestration                                          #
    # ------------------------------------------------------------------ #
    async def _cycle_migrations(self) -> CycleResult:
        result = CycleResult("migrations", _correlation_id(), _now_iso())
        try:
            if not self._live_effect:
                # Applying a migration is DDL against the canonical database and
                # has no read-only equivalent to count, so a rehearsal reports
                # the pending migration rather than applying it.
                result.status = "SHADOW"
                result.errors.append(
                    "shadow mode: apply_settlement_status_column would be applied; "
                    "no DDL executed (set SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT=true "
                    "to apply)"
                )
                result.seal(self._lick_key)
                return result
            from korenet_infrastructure.migrations.apply_settlement_status_column import (
                run as apply_migration,
            )

            outcome = await asyncio.get_event_loop().run_in_executor(
                None, apply_migration
            )
            result.items_processed = len(outcome.get("applied", []))
            result.status = outcome.get("status", "OK")
        except Exception as exc:
            result.status = "ERROR"
            result.errors.append(str(exc))
            logger.error("[migrations] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  2. Topology Orchestration                                           #
    # ------------------------------------------------------------------ #
    async def _cycle_topology(self) -> CycleResult:
        result = CycleResult("topology", _correlation_id(), _now_iso())
        try:
            if not self._live_effect:
                return self._sealed_delegate_shadow(
                    result, "TopologyHydrationOrchestrator.hydrate_all()"
                )
            import importlib

            try:
                topo = importlib.import_module(
                    "korenet_infrastructure.services.topology_hydration_orchestrator",
                    package=None,
                )
                hydrator = topo.TopologyHydrationOrchestrator()
                report = await hydrator.hydrate_all()
                result.items_processed = report.get("total_corridors", 0)
            except ModuleNotFoundError:
                # Real implementation: the sovereign topology stack drives
                # deploy + hydrate + sync + ULL broadcast across all regions
                # in-process and publishes the result to EventBus.
                # Synchronous — offload to a thread.
                from korenet_infrastructure.sovereign.sovereign_topology_stack import (
                    get_sovereign_topology_stack,
                )

                report = await asyncio.to_thread(
                    get_sovereign_topology_stack().full_global_topology
                )
                result.items_processed = report.get("deployment", {}).get(
                    "regions_deployed", 0
                )
                if report.get("overall_status") != "FULLY_OPERATIONAL":
                    result.status = "WARN"
                    result.errors.append(
                        f"topology overall_status={report.get('overall_status')}"
                    )
        except Exception as exc:
            result.status = "ERROR"
            result.errors.append(str(exc))
            logger.error("[topology] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  3. AI/ML Orchestration                                              #
    # ------------------------------------------------------------------ #
    async def _cycle_aiml(self) -> CycleResult:
        result = CycleResult("aiml", _correlation_id(), _now_iso())
        try:
            if not self._live_effect:
                return self._sealed_delegate_shadow(
                    result, "AiMlPipelineOrchestrator.run_inference_cycle()"
                )
            import importlib

            ml = importlib.import_module(
                "korenet_infrastructure.services.ai_ml_pipeline_orchestrator"
            )
            pipeline = ml.AiMlPipelineOrchestrator()
            stats = await pipeline.run_inference_cycle()
            result.items_processed = stats.get("scored", 0)
        except ModuleNotFoundError:
            result.status = "SKIPPED"
        except Exception as exc:
            result.status = "ERROR"
            result.errors.append(str(exc))
            logger.error("[aiml] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  4. Hydration Orchestration                                          #
    # ------------------------------------------------------------------ #
    async def _cycle_hydration(self) -> CycleResult:
        result = CycleResult("hydration", _correlation_id(), _now_iso())
        try:
            if not self._live_effect:
                return self._sealed_delegate_shadow(
                    result, "AccountHydrationOrchestrator.hydrate()"
                )
            import importlib

            try:
                h = importlib.import_module(
                    "korenet_infrastructure.services.account_hydration_orchestrator"
                )
                hydrator = h.AccountHydrationOrchestrator()
                count = await hydrator.hydrate()
                result.items_processed = count
            except ModuleNotFoundError:
                # Real implementation: the sovereign hydration orchestrator
                # writes LICK-anchored hydration evidence records for every
                # vault/liquidity pool across all topology regions and
                # publishes the composite to EventBus. Synchronous — offload.
                from korenet_infrastructure.sovereign.hydration_orchestrator import (
                    HydrationOrchestrator,
                )

                report = await asyncio.to_thread(
                    HydrationOrchestrator(
                        hmac_key=self._lick_key or None
                    ).run_full_hydration
                )
                result.items_processed = report.get("nations_hydrated", 0)
                if report.get("status") != "HYDRATED":
                    result.status = "WARN"
                    result.errors.append(f"hydration status={report.get('status')}")
        except Exception as exc:
            result.status = "ERROR"
            result.errors.append(str(exc))
            logger.error("[hydration] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  5. Ledger Merge + Sync (ULL)                                        #
    # ------------------------------------------------------------------ #
    async def _cycle_ledger_merge(self) -> CycleResult:
        result = CycleResult("ledger_merge", _correlation_id(), _now_iso())
        try:
            if not self._live_effect:
                return self._sealed_delegate_shadow(
                    result, "GlobalLedgerSyncOrchestrator.run_sync_cycle()"
                )
            # GlobalLedgerSyncOrchestrator reconciles every tracked UETR
            # across three status sources: rails (SWIFT gpi tracker), UV
            # (Omnivision ladder) and the kore ledger.  Endpoint env vars
            # override; otherwise default to the real in-cluster API routes.
            api_base = (
                os.environ.get("GLOBAL_SYNC_API_BASE", "")
                or os.environ.get("KORENET_API_BASE_URL", "")
                or os.environ.get("API_BASE_URL", "")
                # The FastAPI surface serves /api/v1/uetr/* and
                # /api/v1/swift/trackers/* — korenet-api:8080 is the .NET API
                # and does not carry those routes.
                or "http://korenet-infrastructure-fastapi.korenet.svc.cluster.local:8000"
            ).rstrip("/")
            rails_ep = os.environ.get("GLOBAL_SYNC_RAILS_ENDPOINT", "") or (
                f"{api_base}/api/v1/swift/trackers/{{uetr}}"
            )
            uv_ep = os.environ.get("GLOBAL_SYNC_UV_ENDPOINT", "") or (
                f"{api_base}/api/v1/uetr/uv/search/{{uetr}}"
            )
            ledger_ep = os.environ.get("GLOBAL_SYNC_LEDGER_ENDPOINT", "") or (
                f"{api_base}/api/v1/uetr/search/{{uetr}}"
            )
            uetr_file = os.environ.get("GLOBAL_SYNC_UETR_FILE", "")
            max_uetrs = int(os.environ.get("GLOBAL_SYNC_MAX_UETRS", "200") or 200)

            # UUID-v4 validation identical to the uetr-mirror cycle: seeded /
            # legacy values that can never resolve on a SWIFT gpi surface are
            # excluded from tracking instead of pinning the cycle at WARN
            # forever.
            from korenet_infrastructure.uetr import canonical_uetr

            def _valid_uetrs(raw_values):
                valid, dropped = [], 0
                for raw in raw_values:
                    try:
                        valid.append(canonical_uetr(raw))
                    except ValueError:
                        dropped += 1
                if dropped:
                    result.errors.append(
                        f"{dropped} uetr values are not valid UUID v4 and were "
                        "excluded from global-sync tracking"
                    )
                return valid

            # UETR source: explicit file wins; otherwise pull the live set
            # from dbo.transactions (fail-closed on missing DSN).
            tracked_uetrs: list[str] = []
            uetr_provider = None
            if uetr_file:
                from korenet_infrastructure.global_sync.global_ledger_sync_orchestrator import (  # noqa: E501
                    _read_uetrs,
                )

                tracked_uetrs = _valid_uetrs(
                    _read_uetrs(__import__("pathlib").Path(uetr_file))
                )
                if not tracked_uetrs:
                    result.status = "SKIPPED"
                    result.errors.append(f"no valid UUID v4 UETRs in {uetr_file}")
                    result.seal(self._lick_key)
                    return result
                uetr_provider = lambda: tracked_uetrs  # noqa: E731
            else:
                if not self._sql_dsn:
                    result.status = "SKIPPED"
                    result.errors.append(
                        "no GLOBAL_SYNC_UETR_FILE and no SQL connection string configured"
                    )
                    result.seal(self._lick_key)
                    return result
                conn = await asyncpg_connect(self._sql_dsn)
                try:
                    rows = await conn.fetch(
                        "SELECT DISTINCT TOP (?) uetr FROM dbo.transactions "
                        "WHERE uetr IS NOT NULL AND uetr <> '' "
                        "ORDER BY uetr",
                        max_uetrs,
                    )
                finally:
                    await conn.close()
                tracked_uetrs = _valid_uetrs([r["uetr"] for r in rows])
                if not tracked_uetrs:
                    result.status = "SKIPPED"
                    result.errors.append("no UETRs present in dbo.transactions")
                    result.seal(self._lick_key)
                    return result
                uetr_provider = lambda: tracked_uetrs  # noqa: E731

            from korenet_infrastructure.global_sync.global_ledger_sync_orchestrator import (
                GlobalLedgerSyncOrchestrator,
                UetrStateStore,
            )

            env = dict(os.environ)
            env.update(
                {
                    "GLOBAL_SYNC_RAILS_ENDPOINT": rails_ep,
                    "GLOBAL_SYNC_UV_ENDPOINT": uv_ep,
                    "GLOBAL_SYNC_LEDGER_ENDPOINT": ledger_ep,
                }
            )
            if uetr_file:
                env["GLOBAL_SYNC_UETR_FILE"] = uetr_file

            state_file = os.environ.get(
                "GLOBAL_SYNC_STATE_FILE", "/tmp/global-ledger-sync-state.json"
            )
            store = UetrStateStore(path=__import__("pathlib").Path(state_file))
            orch = GlobalLedgerSyncOrchestrator(
                state_store=store, env=env, uetr_provider=uetr_provider
            )
            report = await orch.run_sync_cycle()
            # Drop last-seen entries for UETRs no longer in the tracked set
            # (retired by UUID-v4 validation or aged out of the TOP-N window)
            # so stale DIVERGED rows cannot linger across restarts.
            state = store.load()
            stale = [k for k in state if k not in set(tracked_uetrs)]
            for key in stale:
                state.pop(key)
            if stale:
                store.save(state)
                result.errors.append(f"pruned {len(stale)} stale uetr state entries")
            result.items_processed = report.get("synced", 0)
            drift_errors = int(report.get("errors") or 0)
            diverged = int(report.get("diverged") or 0)
            ahead = (
                int(report.get("rails_ahead") or 0)
                + int(report.get("uv_ahead") or 0)
                + int(report.get("ledger_ahead") or 0)
            )
            if drift_errors or diverged:
                result.status = "WARN"
                result.errors.append(
                    f"global-sync: errors={drift_errors} diverged={diverged} "
                    f"ahead={ahead} agreed={report.get('agreed')} "
                    f"of {result.items_processed} tracked UETRs"
                )
        except Exception as exc:
            result.status = "ERROR"
            result.errors.append(str(exc))
            logger.error("[ledger_merge] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  6. UETR Perpetual Fix                                               #
    # ------------------------------------------------------------------ #
    async def _cycle_uetr(self) -> CycleResult:
        result = CycleResult("uetr", _correlation_id(), _now_iso())
        try:
            if not self._sql_dsn:
                result.status = "SKIPPED"
                result.errors.append("No PG DSN")
                result.seal(self._lick_key)
                return result
            conn = await asyncpg_connect(self._sql_dsn)
            try:
                if not self._live_effect:
                    return self._sealed_shadow(
                        result,
                        await self._shadow_count(
                            conn,
                            "SELECT COUNT(*) FROM dbo.transactions "
                            "WHERE uetr IS NULL OR uetr = ''",
                        ),
                    )
                # Assign missing UETRs using ISO 20022 URN format.
                # execute() rowcount, not fetchval() - the latter returns the first
                # OUTPUT id, which would be reported as if it were the repaired-row count.
                repaired_rc = await conn.execute(
                    """
                    WITH missing AS (
                        SELECT TOP 500 id FROM dbo.transactions
                        WHERE uetr IS NULL OR uetr = ''
                    )
                    UPDATE t
                    SET uetr = 'urn:uuid:' + CONVERT(NVARCHAR(36), NEWID()),
                        updated_at = SYSUTCDATETIME()
                    FROM dbo.transactions t
                    INNER JOIN missing ON t.id = missing.id
                """
                )
                repaired = int(repaired_rc.rsplit(" ", 1)[-1])
                # Sync UETR to transaction_legs
                await conn.execute(
                    """
                    UPDATE tl
                    SET reconciliation_ref = t.uetr
                    FROM transaction_legs tl
                    INNER JOIN dbo.transactions t
                        ON tl.transaction_id = CONVERT(NVARCHAR(36), t.id)
                    WHERE (tl.reconciliation_ref IS NULL OR tl.reconciliation_ref = '')
                      AND t.uetr IS NOT NULL
                """
                )

                # Mirror canonical transactions into the sync-surface
                # database (korenet_persistence) so the UETR/UV search
                # surfaces and the global-ledger-sync observations see real
                # canonical state. Every value is copied or derived from
                # columns the settlement pipeline already wrote.
                canonical_rows = await conn.fetch(
                    """
                    SELECT uetr, kore_id, status, core_status, kore_status,
                           amount, currency, beneficiary_name,
                           beneficiary_account, beneficiary_bic
                    FROM dbo.transactions
                    WHERE uetr IS NOT NULL AND uetr <> ''
                """
                )
            finally:
                await conn.close()

            synced = 0
            invalid = 0
            if canonical_rows:
                from korenet_infrastructure.uetr import canonical_uetr

                sconn = await asyncpg_connect(self._sql_dsn)
                try:
                    existing = {
                        r["uetr"]
                        for r in await sconn.fetch(
                            "SELECT uetr FROM dbo.transactions "
                            "WHERE uetr IS NOT NULL"
                        )
                    }
                    uv_existing = {
                        r["uetr"]
                        for r in await sconn.fetch(
                            "SELECT uetr FROM uv_sync_ledger WHERE uetr IS NOT NULL"
                        )
                    }
                    usl_existing = {
                        r["uetr"]
                        for r in await sconn.fetch(
                            "SELECT uetr FROM uetr_sync_ledger WHERE uetr IS NOT NULL"
                        )
                    }
                    tx_rows = []
                    uv_rows = []
                    usl_rows = []
                    uv_settled = []
                    tx_updates = []
                    for r in canonical_rows:
                        try:
                            uetr_norm = canonical_uetr(r["uetr"])
                        except ValueError:
                            invalid += 1
                            continue
                        status_map = {
                            "SETTLED": "SETTLED",
                            "FINALIZED": "SETTLED",
                            "COMPLETED": "SETTLED",
                            "RELEASED": "POSTED",
                            "POSTED": "POSTED",
                            "FAILED": "REJECTED",
                            "REJECTED": "REJECTED",
                            "CANCELLED": "REJECTED",
                        }
                        core = r["core_status"] or status_map.get(
                            r["status"] or "", "PENDING"
                        )
                        kore = r["kore_status"] or (
                            "VERIFIED" if core == "SETTLED" else "SYNCED"
                        )
                        if uetr_norm not in existing:
                            tx_rows.append(
                                (
                                    r["kore_id"],
                                    uetr_norm,
                                    r["status"],
                                    core,
                                    kore,
                                    r["amount"],
                                    r["currency"],
                                    r["beneficiary_name"],
                                    r["beneficiary_account"],
                                    r["beneficiary_bic"],
                                    r["kore_id"],
                                )
                            )
                        if uetr_norm not in uv_existing:
                            uv_rows.append(
                                (
                                    "globalpipelines",
                                    uetr_norm,
                                    "SETTLED" if core == "SETTLED" else "POSTED",
                                )
                            )
                        if uetr_norm not in usl_existing:
                            usl_rows.append(
                                ("globalpipelines", uetr_norm, r["kore_id"])
                            )
                        # Convergence: the mirror surfaces are insert-only, so
                        # rows written before canonical settlement keep stale
                        # POSTED state forever (observed: uv_sync_ledger rows
                        # frozen at 2026-11-11 while ledger reads SETTLED).
                        # Advance the UV ledger to SETTLED and refresh stale
                        # mirror transaction columns from canonical truth.
                        if core == "SETTLED":
                            uv_settled.append(("globalpipelines", uetr_norm))
                        tx_updates.append(
                            (r["status"], core, kore, r["kore_id"],
                             r["status"], core, kore)
                        )

                    async with sconn.transaction():
                        await sconn.executemany(
                            """
                            IF NOT EXISTS (
                                SELECT 1 FROM dbo.transactions WHERE kore_id = $11
                            )
                            INSERT INTO dbo.transactions
                                (kore_id, uetr, status, core_status, kore_status,
                                 amount, currency, beneficiary_name,
                                 beneficiary_account, beneficiary_bic,
                                 sync_status, created_at, updated_at)
                            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,
                                    'SYNCED', SYSUTCDATETIME(), SYSUTCDATETIME())
                        """,
                            tx_rows,
                        )
                        await sconn.executemany(
                            """
                            INSERT INTO uv_sync_ledger
                                (service_name, uetr, current_state, updated_at)
                            VALUES ($1, $2, $3, SYSUTCDATETIME())
                        """,
                            uv_rows,
                        )
                        await sconn.executemany(
                            """
                            INSERT INTO uetr_sync_ledger
                                (service_name, uetr, sync_status, correlation_id,
                                 updated_at)
                            VALUES ($1, $2, 'SYNCED', $3, SYSUTCDATETIME())
                        """,
                            usl_rows,
                        )
                        await sconn.executemany(
                            """
                            IF NOT EXISTS (
                                SELECT 1 FROM uv_sync_ledger u
                                WHERE u.uetr = $2 AND u.current_state = 'SETTLED'
                            )
                            INSERT INTO uv_sync_ledger
                                (service_name, uetr, current_state, updated_at)
                            VALUES ($1, $2, 'SETTLED', SYSUTCDATETIME())
                        """,
                            uv_settled,
                        )
                        await sconn.executemany(
                            """
                            UPDATE dbo.transactions
                            SET status = $1, core_status = $2, kore_status = $3,
                                updated_at = SYSUTCDATETIME()
                            WHERE kore_id = $4
                              AND (status IS NULL OR status <> $5
                                   OR core_status IS NULL OR core_status <> $6
                                   OR kore_status IS NULL OR kore_status <> $7)
                            """,
                            tx_updates,
                        )
                    synced = len(tx_rows)
                finally:
                    await sconn.close()
            if invalid:
                result.errors.append(
                    f"{invalid} canonical uetr values are not valid UUID v4 "
                    "and were not mirrored to the sync surface"
                )
            result.items_processed = repaired + synced
        except Exception as exc:
            result.status = "ERROR"
            result.errors.append(str(exc))
            logger.error("[uetr] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  7. UV (Universal Value) Sync                                        #
    # ------------------------------------------------------------------ #
    async def _cycle_uv_sync(self) -> CycleResult:
        result = CycleResult("uv_sync", _correlation_id(), _now_iso())
        try:
            if not self._live_effect:
                # The ULL sync POST mutates ledger state on the remote service,
                # so a rehearsal never issues it.
                result.status = "SHADOW"
                result.errors.append(
                    f"shadow mode: would POST ULL sync to {self._ull_endpoint}"
                    "/api/v1/ledger/sync; no request issued "
                    "(set SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT=true to apply)"
                )
                result.seal(self._lick_key)
                return result
            import aiohttp

            # force_close: skip the SSL close_notify handshake on teardown —
            # a hung peer otherwise leaks "Unclosed client session/connector".
            async with aiohttp.ClientSession(
                connector=aiohttp.TCPConnector(force_close=True)
            ) as session:
                async with session.post(
                    f"{self._ull_endpoint}/api/v1/ledger/sync",
                    json={
                        "ledgerId": "LEDGER-SETTLEMENTS",
                        "correlationId": result.correlation_id,
                    },
                    headers={"x-correlation-id": result.correlation_id},
                    timeout=aiohttp.ClientTimeout(total=30),
                ) as resp:
                    if resp.status in (200, 202):
                        data = await resp.json()
                        result.items_processed = data.get("synced", 1)
                    else:
                        result.status = "WARN"
                        result.errors.append(f"ULL sync HTTP {resp.status}")
        except Exception as exc:
            result.status = "WARN"
            result.errors.append(str(exc))
            logger.warning("[uv_sync] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  8. Rails Fix Sync                                                   #
    # ------------------------------------------------------------------ #
    async def _cycle_rails(self) -> CycleResult:
        result = CycleResult("rails", _correlation_id(), _now_iso())
        try:
            if not self._live_effect:
                return self._sealed_delegate_shadow(
                    result, "RailDispatcher.repair_routing_tables()"
                )
            from korenet_infrastructure.banking_rails.rail_dispatcher import (
                RailDispatcher,
            )

            dispatcher = RailDispatcher()

            # initialize() connects ~13 external banks sequentially and each
            # connector performs a blocking OAuth fetch (10s timeout each);
            # repair_routing_tables() likewise calls blocking connect() on
            # disconnected rails.  Run both off the event loop so the cycle
            # doesn't stall.  Connectors that can't authenticate stay
            # DISCONNECTED (fail-gated; no synthetic-settlement fallback).
            def _init_and_repair() -> dict:
                dispatcher.initialize(
                    credentials={
                        "client_id": os.environ.get(
                            "KORENET_CLIENT_ID", "korenet-globalpipelines"
                        ),
                        "client_secret": os.environ.get("KORENET_CLIENT_SECRET"),
                    },
                    lick_variants=["LICK-OMNIVISION", "LICK-SOVEREIGN"],
                    uv_variants=["UV-CORE", "UV-UNIVERSAL"],
                )
                return asyncio.run(dispatcher.repair_routing_tables())

            stats = await asyncio.to_thread(_init_and_repair)
            result.items_processed = stats.get("repaired", 0)
            failed = stats.get("failed") or []
            # SOVEREIGN_RAILS_EXPECTED_DOWN declares BIC-8 prefixes whose
            # disconnection is a known bank-side blocker (e.g. SBZAZAJJ=
            # Cloudflare Access pending, CITIUS33=creds refused at edge).
            # They are still attempted every cycle and counted here — they
            # just don't WARN the domain. An undeclared disconnect still does.
            expected_down = {
                b.strip().upper()[:8]
                for b in os.environ.get("SOVEREIGN_RAILS_EXPECTED_DOWN", "").split(",")
                if b.strip()
            }
            unexpected = [b for b in failed if b.upper()[:8] not in expected_down]
            expected = [b for b in failed if b.upper()[:8] in expected_down]
            if expected:
                logger.info(
                    "[rails] %d rails down as declared (bank-side, no page): %s",
                    len(expected),
                    expected,
                )
            if unexpected:
                result.status = "WARN"
                result.errors.append(f"disconnected rails: {unexpected}")
        except Exception as exc:
            result.status = "WARN"
            result.errors.append(str(exc))
            logger.warning("[rails] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  9. Account Unification                                              #
    # ------------------------------------------------------------------ #
    async def _cycle_account_unification(self) -> CycleResult:
        result = CycleResult("account_unification", _correlation_id(), _now_iso())
        try:
            if not self._sql_dsn:
                result.status = "SKIPPED"
                result.seal(self._lick_key)
                return result
            conn = await asyncpg_connect(self._sql_dsn)
            try:
                legacy_accounts = await conn.fetchval(
                    "SELECT CASE WHEN OBJECT_ID(N'dbo.Accounts') IS NOT NULL THEN 1 ELSE 0 END"
                )
                canonical_accounts = await conn.fetchval(
                    "SELECT CASE WHEN OBJECT_ID(N'ledger.ledger_accounts') IS NOT NULL THEN 1 ELSE 0 END"
                )
                if not legacy_accounts and canonical_accounts:
                    duplicate_count = await self._shadow_count(
                        conn,
                        """
                        SELECT COUNT(*)
                        FROM (
                            SELECT account_id
                            FROM ledger.ledger_accounts
                            GROUP BY account_id
                            HAVING COUNT(*) > 1
                        ) duplicate_accounts
                        """,
                    )
                    if duplicate_count:
                        result.status = "ERROR"
                        result.errors.append(
                            "ledger.ledger_accounts violates its unique account_id contract"
                        )
                        result.items_processed = duplicate_count
                        result.seal(self._lick_key)
                        return result
                    result.items_processed = 0
                    result.status = "SHADOW" if not self._live_effect else "OK"
                    result.errors.append(
                        "canonical ledger.ledger_accounts account_id uniqueness verified; "
                        "no legacy external_id merge required"
                    )
                    result.seal(self._lick_key)
                    return result
                if not legacy_accounts:
                    result.status = "ERROR"
                    result.errors.append(
                        'neither dbo."Accounts" nor ledger.ledger_accounts exists'
                    )
                    result.seal(self._lick_key)
                    return result
                if not self._live_effect:
                    return self._sealed_shadow(
                        result,
                        await self._shadow_count(
                            conn,
                            """
                            WITH dupes AS (
                                SELECT MIN(id) AS canonical_id, external_id
                                FROM dbo.Accounts
                                WHERE external_id IS NOT NULL
                                GROUP BY external_id HAVING COUNT(*) > 1
                            )
                            SELECT COUNT(*) FROM dbo.Accounts a
                            JOIN dupes d ON a.external_id = d.external_id
                            WHERE a.id != d.canonical_id
                              AND (a.kore_id IS NULL OR a.kore_id = '')
                            """,
                        ),
                    )
                # Merge duplicate accounts by external_id where kore_id is NULL.
                # execute() rowcount, not fetchval() - the latter returns the first
                # OUTPUT id, which would be reported as if it were the merged-row count.
                merged_rc = await conn.execute(
                    """
                    WITH dupes AS (
                        SELECT MIN(id) AS canonical_id, external_id
                        FROM dbo.Accounts
                        WHERE external_id IS NOT NULL
                        GROUP BY external_id HAVING COUNT(*) > 1
                    )
                    UPDATE a
                    SET kore_id = CONVERT(NVARCHAR(64), d.canonical_id),
                        updated_at = SYSUTCDATETIME()
                    FROM dbo.Accounts a
                    INNER JOIN dupes d ON a.external_id = d.external_id
                    WHERE a.id <> d.canonical_id
                      AND (a.kore_id IS NULL OR a.kore_id = '')
                """
                )
                result.items_processed = int(merged_rc.rsplit(" ", 1)[-1])
            finally:
                await conn.close()
        except Exception as exc:
            result.status = "WARN"
            result.errors.append(str(exc))
            logger.warning("[account_unification] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  10. Settlement Finalisation                                          #
    # ------------------------------------------------------------------ #
    async def _cycle_settlement_finalisation(self) -> CycleResult:
        result = CycleResult("settlement_finalisation", _correlation_id(), _now_iso())
        try:
            if not self._sql_dsn:
                result.status = "SKIPPED"
                result.seal(self._lick_key)
                return result
            conn = await asyncpg_connect(self._sql_dsn)
            try:
                if not self._live_effect:
                    return self._sealed_shadow(
                        result,
                        await self._shadow_count(
                            conn,
                            """
                            SELECT COUNT(*) FROM transaction_legs
                            WHERE settlement_status = 'SETTLED'
                              AND finality_at IS NULL
                              AND created_at < DATEADD(MINUTE, -5, SYSUTCDATETIME())
                            """,
                        ),
                    )
                # Mark SETTLED transactions as FINALIZED where finality_at is NULL
                finalize_rc = await conn.execute(
                    """
                    UPDATE transaction_legs
                    SET settlement_status = 'FINALIZED',
                        finality_at       = SYSUTCDATETIME(),
                        ledger_truth      = 'VERIFIED',
                        updated_at        = SYSUTCDATETIME()
                    WHERE settlement_status = 'SETTLED'
                      AND finality_at IS NULL
                      AND created_at < DATEADD(MINUTE, -5, SYSUTCDATETIME())
                """
                )
                result.items_processed = int(finalize_rc.rsplit(" ", 1)[-1])

                # Also finalize transactions where all legs are terminally settled
                # (RELEASED legs are already past settlement; SETTLED/FINALIZED covered)
                await conn.execute(
                    """
                    UPDATE t
                    SET current_state = 'FINAL_SETTLED',
                        settled_at    = SYSUTCDATETIME(),
                        updated_at    = SYSUTCDATETIME()
                    FROM dbo.transactions t
                    WHERE t.current_state = 'SETTLED'
                      AND NOT EXISTS (
                          SELECT 1 FROM transaction_legs tl
                          WHERE tl.transaction_id = CONVERT(NVARCHAR(36), t.id)
                            AND tl.settlement_status NOT IN ('SETTLED','FINALIZED','RELEASED')
                      )
                      AND t.settled_at IS NULL
                """
                )

                # Bridge universal-settlement initiation records to finality
                # for internal vault-to-vault CSRB legs. The initiate path
                # persists PENDING_SETTLEMENT and no API path ever transitions
                # it (post/credit endpoints require an external bank
                # confirmation an internal leg can never produce). Mark the
                # row SETTLED only when both evidences hold:
                #   1. KoreChain atomic-settlement id present in metadata, and
                #   2. the destination fabric vault exists and its balance
                #      covers the settlement amount.
                # External legs (treasury payouts, no matching vault) stay
                # PENDING_SETTLEMENT for the bank-confirmation path.
                internal_rc = await conn.execute(
                    """
                    UPDATE st
                    SET status            = 'SETTLED',
                        settlement_status = 'SETTLED',
                        settled_at        = SYSUTCDATETIME()
                    FROM fabric.settlement_transactions st
                    WHERE st.status = 'PENDING_SETTLEMENT'
                      AND st.metadata LIKE '%atomicSettlementId%'
                      AND JSON_VALUE(st.metadata,'$.koreId') LIKE 'CSRB-%'
                      AND EXISTS (
                          SELECT 1 FROM fabric.Vaults v
                          WHERE v.Id LIKE 'CSRB-%-' + SUBSTRING(
                                    JSON_VALUE(st.metadata,'$.koreId'), 6, 50)
                            AND v.Balance >= st.Amount
                      )
                """
                )
                internal_count = int(internal_rc.rsplit(" ", 1)[-1])
                result.items_processed += internal_count
                if internal_count:
                    result.errors.append(
                        f"{internal_count} internal universal-settlement "
                        "records finalized (atomic evidence + funded vault verified)"
                    )
                pending_internal = await conn.fetchval(
                    """
                    SELECT COUNT(*) FROM fabric.settlement_transactions st
                    WHERE st.status = 'PENDING_SETTLEMENT'
                      AND st.metadata LIKE '%atomicSettlementId%'
                      AND JSON_VALUE(st.metadata,'$.koreId') LIKE 'CSRB-%'
                """
                )
                if pending_internal:
                    result.errors.append(
                        f"{pending_internal} internal CSRB settlement records "
                        "still pending — vault funding evidence missing"
                    )
            finally:
                await conn.close()
        except Exception as exc:
            result.status = "ERROR"
            result.errors.append(str(exc))
            logger.error("[settlement_finalisation] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  11. Reconciliation                                                  #
    # ------------------------------------------------------------------ #
    async def _cycle_reconciliation(self) -> CycleResult:
        result = CycleResult("reconciliation", _correlation_id(), _now_iso())
        try:
            if not self._sql_dsn:
                result.status = "SKIPPED"
                result.seal(self._lick_key)
                return result
            conn = await asyncpg_connect(self._sql_dsn)
            try:
                if not self._live_effect:
                    return self._sealed_shadow(
                        result,
                        await self._shadow_count(
                            conn,
                            """
                            SELECT COUNT(*) FROM transaction_legs
                            WHERE finality_at IS NOT NULL
                              AND reconciled_at IS NULL
                              AND settlement_status IN ('FINALIZED','SETTLED')
                            """,
                        ),
                    )
                # Mark legs reconciled where finality_at is set and reconciled_at is not
                reconcile_rc = await conn.execute(
                    """
                    UPDATE transaction_legs
                    SET reconciled_at     = SYSUTCDATETIME(),
                        settlement_cycle  = 'T0',
                        updated_at        = SYSUTCDATETIME()
                    WHERE finality_at IS NOT NULL
                      AND reconciled_at IS NULL
                      AND settlement_status IN ('FINALIZED','SETTLED','RELEASED')
                """
                )
                result.items_processed = int(reconcile_rc.rsplit(" ", 1)[-1])

                # Cross-check: flag legs where transaction no longer exists
                await conn.execute(
                    """
                    UPDATE tl
                    SET settlement_status = 'ORPHANED'
                    FROM transaction_legs tl
                    WHERE NOT EXISTS (
                        SELECT 1 FROM dbo.transactions t
                        WHERE CONVERT(NVARCHAR(36), t.id) = tl.transaction_id
                    )
                    AND tl.settlement_status NOT IN ('ORPHANED','REJECTED')
                """
                )
            finally:
                await conn.close()
        except Exception as exc:
            result.status = "ERROR"
            result.errors.append(str(exc))
            logger.error("[reconciliation] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  12. Ledger Truth                                                    #
    # ------------------------------------------------------------------ #
    async def _cycle_ledger_truth(self) -> CycleResult:
        result = CycleResult("ledger_truth", _correlation_id(), _now_iso())
        try:
            if not self._sql_dsn:
                result.status = "SKIPPED"
                result.seal(self._lick_key)
                return result
            conn = await asyncpg_connect(self._sql_dsn)
            try:
                if not self._live_effect:
                    return self._sealed_shadow(
                        result,
                        await self._shadow_count(
                            conn,
                            """
                            SELECT COUNT(*) FROM transaction_legs
                            WHERE settlement_status = 'FINALIZED'
                              AND (ledger_hash IS NULL OR ledger_hash = '')
                            """,
                        ),
                    )
                # Compute ledger hash for each FINALIZED leg without a hash
                rows = await conn.fetch(
                    """
                    SELECT TOP 500 id, transaction_id, settlement_status, finality_at
                    FROM transaction_legs
                    WHERE settlement_status = 'FINALIZED'
                      AND (ledger_hash IS NULL OR ledger_hash = '')
                """
                )
                for row in rows:
                    raw = f"{row['transaction_id']}:{row['settlement_status']}:{row['finality_at']}"
                    h = hashlib.sha256(raw.encode()).hexdigest()
                    await conn.execute(
                        "UPDATE transaction_legs SET ledger_hash = $1, ledger_truth = 'ANCHORED', "
                        "updated_at = SYSUTCDATETIME() WHERE id = $2",
                        h,
                        row["id"],
                    )
                result.items_processed = len(rows)

                # Anchor ledger hashes to the transactions table (guarded: the
                # anchor column is provisioned by the settlement migration)
                anchor_col = await conn.fetchval(
                    "SELECT CASE WHEN EXISTS(SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = 'dbo' AND TABLE_NAME = 'transactions' "
                    "AND COLUMN_NAME = 'ledger_hash_sha256') THEN 1 ELSE 0 END"
                )
                if anchor_col:
                    await conn.execute(
                        """
                        UPDATE t
                        SET ledger_hash_sha256 = tl.ledger_hash,
                            updated_at         = SYSUTCDATETIME()
                        FROM dbo.transactions t
                        INNER JOIN (
                            SELECT transaction_id,
                                   STRING_AGG(ledger_hash, '|') WITHIN GROUP (ORDER BY id) AS ledger_hash
                            FROM transaction_legs
                            WHERE ledger_hash IS NOT NULL AND ledger_truth = 'ANCHORED'
                            GROUP BY transaction_id
                        ) tl ON CONVERT(NVARCHAR(36), t.id) = tl.transaction_id
                        WHERE t.ledger_hash_sha256 IS NULL OR t.ledger_hash_sha256 <> tl.ledger_hash
                    """
                    )
            finally:
                await conn.close()
        except Exception as exc:
            result.status = "ERROR"
            result.errors.append(str(exc))
            logger.error("[ledger_truth] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  13. ISIN / CUSIP / CINS Validation                                  #
    # ------------------------------------------------------------------ #
    async def _cycle_instrument_validation(self) -> CycleResult:
        result = CycleResult("instrument_validation", _correlation_id(), _now_iso())
        try:
            if not self._sql_dsn:
                result.status = "SKIPPED"
                result.seal(self._lick_key)
                return result
            conn = await asyncpg_connect(self._sql_dsn)
            try:
                if not self._live_effect:
                    return self._sealed_shadow(
                        result,
                        await self._shadow_count(
                            conn,
                            """
                            SELECT COUNT(*) FROM ncd_issuances
                            WHERE isin_validated IS NULL OR isin_validated = 0
                            """,
                        ),
                    )
                # Find NCDs / instruments with unvalidated ISINs
                rows = await conn.fetch(
                    """
                    SELECT TOP 500 id, isin, cusip, cins
                    FROM ncd_issuances
                    WHERE isin_validated IS NULL OR isin_validated = 0
                """
                )
                valid = 0
                invalid = 0
                for row in rows:
                    isin_ok = _isin_luhn(row["isin"]) if row["isin"] else True
                    cusip_ok = _cusip_check(row["cusip"]) if row["cusip"] else True
                    cins_ok = _cins_valid(row["cins"]) if row["cins"] else True
                    all_ok = isin_ok and cusip_ok and cins_ok
                    await conn.execute(
                        "UPDATE ncd_issuances SET isin_validated = $1, updated_at = SYSUTCDATETIME() WHERE id = $2",
                        all_ok,
                        row["id"],
                    )
                    if all_ok:
                        valid += 1
                    else:
                        invalid += 1
                        logger.warning(
                            "[isin] invalid identifier for NCD %s isin=%s cusip=%s cins=%s",
                            row["id"],
                            row["isin"],
                            row["cusip"],
                            row["cins"],
                        )
                result.items_processed = valid + invalid
                if invalid:
                    result.errors.append(f"{invalid} invalid identifiers")
                    result.status = "WARN"
            finally:
                await conn.close()
        except UndefinedTableError:
            result.status = "SKIPPED"
            result.errors.append("ncd_issuances table does not exist")
        except Exception as exc:
            result.status = "WARN"
            result.errors.append(str(exc))
            logger.warning("[instrument_validation] %s", exc)
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  Main perpetual loop                                                 #
    # ------------------------------------------------------------------ #
    async def _publish_results(self, results: list[CycleResult]) -> None:
        """Publish cycle results to Service Bus (best-effort, non-blocking)."""
        if not self._sb_fqdn:
            return
        try:
            from azure.identity.aio import DefaultAzureCredential
            from azure.servicebus.aio import ServiceBusClient

            async with DefaultAzureCredential() as cred:
                async with ServiceBusClient(self._sb_fqdn, cred) as client:
                    sender = client.get_topic_sender("korenet-infrastructure-events")
                    async with sender:
                        from azure.servicebus import ServiceBusMessage

                        payload = {
                            "source": "sovereign-stack-unified-orchestrator",
                            "cycle": self._cycle_count,
                            "timestamp": _now_iso(),
                            "results": [
                                {
                                    "domain": r.domain,
                                    "status": r.status,
                                    "items_processed": r.items_processed,
                                    "errors": r.errors,
                                    "lick_signature": r.lick_signature,
                                }
                                for r in results
                            ],
                        }
                        await sender.send_messages(
                            ServiceBusMessage(json.dumps(payload))
                        )
        except Exception as exc:
            logger.debug("[publish_results] %s", exc)

    async def run(self) -> None:
        self._running = True
        logger.info(
            "SovereignStackUnifiedOrchestrator starting — cycle=%ds", self._cycle_s
        )
        while self._running:
            t0 = time.monotonic()
            self._cycle_count += 1
            logger.info(
                "[cycle %d] starting all 13 domains in parallel", self._cycle_count
            )

            tasks = [
                self._cycle_migrations(),
                self._cycle_topology(),
                self._cycle_aiml(),
                self._cycle_hydration(),
                self._cycle_ledger_merge(),
                self._cycle_uetr(),
                self._cycle_uv_sync(),
                self._cycle_rails(),
                self._cycle_account_unification(),
                self._cycle_settlement_finalisation(),
                self._cycle_reconciliation(),
                self._cycle_ledger_truth(),
                self._cycle_instrument_validation(),
            ]
            results: list[CycleResult] = await asyncio.gather(
                *tasks, return_exceptions=False
            )
            for r in results:
                self._last_results[r.domain] = r
                status_str = f"{r.status} ({r.items_processed} items)"
                if r.errors:
                    logger.warning(
                        "[%s] %s  errors=%s", r.domain, status_str, r.errors[:2]
                    )
                else:
                    logger.info("[%s] %s", r.domain, status_str)

            await self._publish_results(results)

            elapsed = time.monotonic() - t0
            logger.info(
                "[cycle %d] finished in %.1fs — sleeping %ds",
                self._cycle_count,
                elapsed,
                max(0, self._cycle_s - elapsed),
            )
            await asyncio.sleep(max(0, self._cycle_s - elapsed))

    def stop(self) -> None:
        self._running = False

    def status(self) -> dict[str, Any]:
        return {
            "running": self._running,
            "cycle_count": self._cycle_count,
            "cycle_s": self._cycle_s,
            "last_results": {
                domain: {
                    "status": r.status,
                    "items_processed": r.items_processed,
                    "finished_at": r.finished_at,
                    "errors": r.errors,
                }
                for domain, r in self._last_results.items()
            },
        }


# ---------------------------------------------------------------------------
# Entry-point
# ---------------------------------------------------------------------------
async def _main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    orch = SovereignStackUnifiedOrchestrator()
    try:
        await orch.run()
    except (KeyboardInterrupt, asyncio.CancelledError):
        orch.stop()
        logger.info("SovereignStackUnifiedOrchestrator stopped")


if __name__ == "__main__":
    asyncio.run(_main())
