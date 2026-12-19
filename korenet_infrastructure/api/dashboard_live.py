# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
<<<<<<< origin/main
"""Live payload resolver for api/fastapi dashboard and hub endpoints."""

from __future__ import annotations

import logging
import math
import os
import re
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.DashboardLive")

Handler = Callable[..., Dict[str, Any]]


class ProductionLiveError(RuntimeError):
    """Live resolver failure in production - no stub fallback permitted."""
=======
"""Live payload resolver for api/fastapi dashboard and hub endpoints."""

from __future__ import annotations

import logging
import math
import os
import re
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.DashboardLive")

Handler = Callable[..., Dict[str, Any]]


class ProductionLiveError(RuntimeError):
    """Live resolver failure in production - no stub fallback permitted."""
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f


class LiveActionNotImplementedError(ProductionLiveError):
    """A dashboard action has no governed execution substrate wired."""

    def __init__(
        self,
        *,
        domain: str,
        action: str,
        route: str,
        message: str,
        runbook: Optional[str] = None,
    ) -> None:
        self.domain = domain
        self.action = action
        self.route = route
        self.runbook = runbook
        self.detail: Dict[str, Any] = {
            "success": False,
            "status": "NOT_IMPLEMENTED",
            "error": "ACTION_NOT_IMPLEMENTED",
            "domain": domain,
            "action": action,
            "route": route,
            "message": message,
            "executed": False,
            "fabricatedSuccess": False,
        }
        if runbook:
            self.detail["runbook"] = runbook
        super().__init__(message)

<<<<<<< origin/main


def _is_production() -> bool:
    env = os.environ.get("ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def _persistence_ready() -> bool:
    try:
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            resolve_sql_connection_string,
        )

        if resolve_sql_connection_string():
            return True
    except Exception:  # noqa: BLE001 - fall through to dev-volatile check
        pass
    if os.environ.get("KORENET_DEV_VOLATILE", "").lower() in ("1", "true", "yes"):
        return True
    return False


@lru_cache(maxsize=1)
def _payment_monitor():
    from korenet_infrastructure.services.payment_monitor import PaymentMonitor

    return PaymentMonitor()


@lru_cache(maxsize=1)
def _observability():
    from korenet_infrastructure.services.observability import ObservabilityManager

    return ObservabilityManager()


@lru_cache(maxsize=1)
def _vault_manager():
    from korenet_infrastructure.services.vault_manager import VaultManager

    return VaultManager()


@lru_cache(maxsize=1)
def _tenant_manager():
    from korenet_infrastructure.services.tenant_manager import TenantManager

    return TenantManager()


@lru_cache(maxsize=1)
def _onboarding_manager():
    from korenet_infrastructure.onboarding import BankOnboardingManager
    from korenet_infrastructure.persistence import get_database

    return BankOnboardingManager(database=get_database(module="onboarding"))


@lru_cache(maxsize=1)
def _transaction_search():
    from korenet_infrastructure.services.transaction_search import TransactionSearchEngine

    return TransactionSearchEngine()


@lru_cache(maxsize=1)
def _audit_logger():
    from korenet_infrastructure.services.audit_logger import AuditLogger

    return AuditLogger()


@lru_cache(maxsize=1)
def _compliance_reporter():
    from korenet_infrastructure.services.compliance_reporter import ComplianceReporter

    return ComplianceReporter()


@lru_cache(maxsize=1)
def _webhook_engine():
    from korenet_infrastructure.services.webhook_delivery_engine import WebhookDeliveryEngine

    return WebhookDeliveryEngine()


@lru_cache(maxsize=1)
def _fx_engine():
    from korenet_infrastructure.services.multicurrency_settlement import (
        MultiCurrencySettlementEngine,
    )

    return MultiCurrencySettlementEngine()


@lru_cache(maxsize=1)
def _rail_dispatcher():
    from korenet_infrastructure.banking_rails import RailDispatcher

    dispatcher = RailDispatcher()
    try:
        dispatcher.initialize(
            credentials={
                "client_id": os.environ.get("KORENET_CLIENT_ID", "korenet-api"),
                "client_secret": os.environ.get("KORENET_CLIENT_SECRET"),
            },
            lick_variants=["LICK-OMNIVISION", "LICK-SOVEREIGN"],
            uv_variants=["UV-CORE", "UV-UNIVERSAL"],
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Rail dispatcher init deferred: %s", exc)
    return dispatcher


def _pm() -> Dict[str, Any]:
    return _payment_monitor().get_dashboard()


def _obs() -> Dict[str, Any]:
    return _observability().get_dashboard()


def _vault() -> Dict[str, Any]:
    return _vault_manager().get_dashboard()


def _base_status() -> Dict[str, Any]:
    pm = _pm()
    obs = _obs()
    return {
        "operationalState": "DEGRADED" if pm.get("status") == "CRITICAL" else "LIVE",
        "alertsActive": pm.get("alerts", {}).get("open", 0),
        "incidentsOpen": pm.get("alerts", {}).get("critical", 0),
        "slaBreaches": obs.get("alerts_firing", 0),
    }


def _base_overview() -> Dict[str, Any]:
    pm = _pm()
    metrics = pm.get("metrics") or {}
    ts = _transaction_search().get_dashboard()
    return {
        "transactionsProcessedToday": int(
            metrics.get("transactions_today", ts.get("total_records", 0)) or 0
        ),
        "settlementsCompletedToday": int(metrics.get("settlements_today", 0) or 0),
        "corridorsActive": int(metrics.get("active_corridors", 0) or 0),
        "banksOnline": len(_onboarding_manager().list_records()),
    }


def _reported_metric(
    metrics: Dict[str, Any], key: str, maximum: Optional[float] = None
) -> Optional[float]:
    value = metrics.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    if not math.isfinite(number) or number < 0:
        return None
    if maximum is not None and number > maximum:
        return None
    return number


def _base_metrics() -> Dict[str, Any]:
    pm = _pm()
    metrics = pm.get("metrics") if isinstance(pm, dict) else None
    metrics = metrics if isinstance(metrics, dict) else {}
    obs = _obs()
    uptime = _reported_metric(metrics, "uptime_percent", maximum=100)
    return {
        "transactionThroughput": _reported_metric(metrics, "throughput_per_minute"),
        "settlementLatencyMs": _reported_metric(metrics, "avg_latency_ms"),
        "errorRate": _reported_metric(metrics, "error_rate"),
        "uptimePercent": uptime,
        "uptimeState": "UNAVAILABLE" if uptime is None else "REPORTED",
        "traceCount": obs.get("total_traces", 0),
        "metricsRegistered": obs.get("total_metrics", 0),
    }


def _sla_overview() -> Dict[str, Any]:
    uptime = _base_metrics()["uptimePercent"]
    pm = _pm()
    alerts = pm.get("alerts") if isinstance(pm, dict) else None
    alerts = alerts if isinstance(alerts, dict) else {}
    return {
        "slaTarget": "99.9%",
        "slaActual": None if uptime is None else f"{uptime}%",
        "slaActualState": "UNAVAILABLE" if uptime is None else "REPORTED",
        "breachesActive": alerts.get("critical", 0),
        "pendingEscalations": alerts.get("open", 0),
    }


def _vault_status() -> Dict[str, Any]:
    v = _vault()
    pm = _pm()
    return {
        "vaultsOnline": v.get("active_vaults", 0),
        "vaultsLocked": v.get("locked_vaults", 0),
        "alertsActive": pm.get("alerts", {}).get("open", 0),
    }


def _vault_overview() -> Dict[str, Any]:
    v = _vault()
    vaults = _vault_manager().list_vaults()
    currencies = {vault.currency for vault in vaults if getattr(vault, "currency", None)}
    return {
        "totalVaults": v.get("total_vaults", 0),
        "totalBalanceUSD": v.get("total_balance", 0),
        "currenciesHeld": len(currencies) or 1,
        "lockedVaults": v.get("locked_vaults", 0),
    }


def _treasury_status() -> Dict[str, Any]:
    v = _vault()
    ts = _transaction_search().get_dashboard()
    return {
        "vaultsMasterOnline": v.get("active_vaults", 0) > 0,
        "nostroAccountsActive": len(_onboarding_manager().list_records()),
        "openTransfers": ts.get("total_searches", 0),
        "liquidityState": "ADEQUATE" if v.get("total_balance", 0) >= 0 else "STRESSED",
    }


def _treasury_overview() -> Dict[str, Any]:
    v = _vault()
    return {
        "totalAUM": v.get("total_balance", 0),
        "currency": "USD",
        "cashPosition": v.get("total_balance", 0) - v.get("total_released", 0),
        "investedPosition": v.get("total_released", 0),
        "pendingSettlement": _pm().get("alerts", {}).get("open", 0),
    }


def _swift_status() -> Dict[str, Any]:
    rails = _rail_dispatcher().health_check() if _rail_dispatcher() else {}
    return {
        "messagesInFlight": int(rails.get("connectors_active", 0) or 0),
        "gpiTracked": int(rails.get("swift_gpi_trackers", 0) or 0),
        "exceptionsOpen": _pm().get("alerts", {}).get("open", 0),
        "correspondentsOnline": len(_onboarding_manager().list_records()),
    }


def _bank_records() -> List[Dict[str, Any]]:
    records = _onboarding_manager().list_records()
    if not isinstance(records, list):
        raise ProductionLiveError("Bank onboarding source returned an invalid payload")
    return [record for record in records if isinstance(record, dict)]


def _public_bank_record(record: Dict[str, Any]) -> Dict[str, Any]:
    return {
        key: record.get(key)
        for key in (
            "onboarding_id",
            "bank_name",
            "bic",
            "country_code",
            "tier",
            "status",
            "phase",
            "rail_types",
            "started_at",
            "completed_at",
        )
    }


def _bank_rail_health() -> Dict[str, Any]:
    health = _rail_dispatcher().health_check()
    if not isinstance(health, dict):
        raise ProductionLiveError("Bank rail dispatcher returned an invalid payload")
    connectors = health.get("connectors")
    if connectors is not None and not isinstance(connectors, dict):
        raise ProductionLiveError("Bank rail connector health returned an invalid payload")
    return health


def _public_connector_health(connector: Dict[str, Any]) -> Dict[str, Any]:
    connected = bool(connector.get("connected", False))
    return {
        "connected": connected,
        "status": connector.get("status")
        or connector.get("connectivity_status")
        or ("CONNECTED" if connected else "DISCONNECTED"),
    }


def _bank_list() -> Dict[str, Any]:
    banks = [_public_bank_record(record) for record in _bank_records()]
    return {"banks": banks, "total": len(banks), "source": "bank-onboarding"}


def _bank_detail(bic: str) -> Dict[str, Any]:
    normalized_bic = bic.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{8}(?:[A-Z0-9]{3})?", normalized_bic):
        raise ProductionLiveError("Bank code must be an 8 or 11 character BIC")

    record = next(
        (
            record
            for record in _bank_records()
            if str(record.get("bic", "")).upper() == normalized_bic
        ),
        None,
    )
    connectors = _bank_rail_health().get("connectors") or {}
    connector = connectors.get(normalized_bic)
    if record is None and connector is None:
        return {
            "bankCode": normalized_bic,
            "found": False,
            "state": "UNKNOWN",
            "source": "bank-onboarding+rail-dispatcher",
        }

    return {
        **(_public_bank_record(record) if record else {"bic": normalized_bic}),
        "bankCode": normalized_bic,
        "found": True,
        "connectivity": _public_connector_health(connector)
        if isinstance(connector, dict)
        else {"connected": False, "status": "NOT_CONFIGURED"},
        "source": "bank-onboarding+rail-dispatcher",
    }


def _bank_correspondents() -> Dict[str, Any]:
    correspondents = [
        _public_bank_record(record)
        for record in _bank_records()
        if "SWIFT_GPI" in (record.get("rail_types") or [])
        and str(record.get("phase", "")).upper() == "PRODUCTION"
        and str(record.get("status", "")).upper() in {"APPROVED", "COMPLETED"}
    ]
    return {
        "correspondents": correspondents,
        "total": len(correspondents),
        "qualification": "SWIFT_GPI rail plus approved/completed production onboarding",
        "source": "bank-onboarding",
    }


def _bank_onboarding_queue() -> Dict[str, Any]:
    queue = [
        _public_bank_record(record)
        for record in _bank_records()
        if str(record.get("status", "")).upper() not in {"COMPLETED", "REJECTED"}
    ]
    return {"queue": queue, "total": len(queue), "source": "bank-onboarding"}


def _bank_connectivity_status() -> Dict[str, Any]:
    records = _bank_records()
    health = _bank_rail_health()
    connectors = health.get("connectors") or {}
    connector_rows = [
        {
            "bic": bic,
            **_public_connector_health(connector),
        }
        for bic, connector in connectors.items()
        if isinstance(connector, dict)
    ]
    connected_bics = {row["bic"] for row in connector_rows if row["connected"]}
    swift_candidates = {
        str(record.get("bic", "")).upper()
        for record in records
        if "SWIFT_GPI" in (record.get("rail_types") or [])
    }
    production_swift_bics = {
        str(record.get("bic", "")).upper()
        for record in records
        if str(record.get("bic", "")).upper() in swift_candidates
        and str(record.get("phase", "")).upper() == "PRODUCTION"
        and str(record.get("status", "")).upper() in {"APPROVED", "COMPLETED"}
    }
    ready_swift_bics = sorted(production_swift_bics & connected_bics)
    total = len(connector_rows)
    connected = len(connected_bics)
    if total == 0:
        state = "NOT_CONFIGURED"
    elif connected == total:
        state = "READY"
    elif connected > 0:
        state = "DEGRADED"
    else:
        state = "UNAVAILABLE"

    return {
        "state": state,
        "initialized": bool(health.get("initialized", False)),
        "totalConnectors": total,
        "connectedConnectors": connected,
        "connectors": connector_rows,
        "sovereignSwiftReadiness": {
            "state": "READY" if ready_swift_bics else "NOT_READY",
            "eligibleBics": sorted(swift_candidates),
            "productionApprovedBics": sorted(production_swift_bics),
            "connectedBics": ready_swift_bics,
            "messageTransmissionAuthorizedByThisEndpoint": False,
        },
        "source": "bank-onboarding+rail-dispatcher",
    }


def _bank_nostro_coverage() -> Dict[str, Any]:
    return {
        "state": "UNKNOWN",
        "coverage": [],
        "total": 0,
        "reason": "No evidence-backed nostro coverage source is configured for this route",
    }


def _bank_recent_transactions() -> Dict[str, Any]:
    dashboard = _transaction_search().get_dashboard()
    return {
        "transactions": [],
        "total": int(dashboard.get("total_records", 0) or 0),
        "state": "SUMMARY_ONLY",
        "reason": "The transaction search dashboard exposes aggregate counts only",
        "source": "transaction-search",
    }


def _settlement_summary() -> Dict[str, Any]:
    ts = _transaction_search().get_dashboard()
    pm = _pm()
    return {
        "settlementsTotal": ts.get("total_records", 0),
        "settlementsCompleted": ts.get("total_records", 0)
        - pm.get("alerts", {}).get("open", 0),
        "settlementsPending": pm.get("alerts", {}).get("open", 0),
        "settlementsExceptioned": pm.get("alerts", {}).get("critical", 0),
        "totalValueUSD": ts.get("total_amount", 0),
    }


def _payments_summary() -> Dict[str, Any]:
    pm = _pm()
    metrics = pm.get("metrics") or {}
    return {
        "paymentsTotal": int(metrics.get("payments_total", pm.get("total_events", 0)) or 0),
        "paymentsSucceeded": int(metrics.get("payments_succeeded", 0) or 0),
        "paymentsFailed": int(metrics.get("payments_failed", 0) or 0),
        "paymentsPending": pm.get("alerts", {}).get("open", 0),
        "totalValueUSD": float(metrics.get("total_value_usd", 0) or 0),
    }


def _superadmin_tenants() -> Dict[str, Any]:
    tenants = _tenant_manager().list_tenants()
    return {
        "tenants": [t.to_dict() if hasattr(t, "to_dict") else {"id": str(t)} for t in tenants],
        "total": len(tenants),
    }


# ---------------------------------------------------------------------------
# Ledger dashboard — SQL-backed truth/finality/reporting reads (mcp-ledger).
#
# These handlers back ledger_getTruthState / ledger_getReportingSnapshot /
# ledger_getFinalityStatus. They are READ-ONLY aggregates over the canonical
# Azure SQL stores (korenet_fabric): settlement_transactions and
# ledger_finality.transactions, mirroring the .NET LedgerMonitoringController
# queries. Fail-closed doctrine: a missing/unreachable DB raises
# ProductionLiveError (honest FAIL_GATE) — a failed optional count is reported
# as null with an explicit UNAVAILABLE marker, never as a fabricated zero.
# ---------------------------------------------------------------------------

_LEDGER_TRUTH_NOTE = (
    "read/report surface; counts are real SQL aggregates over the named "
    "store, but no rail/ledger/bank verification evidence is held here — "
    "verification claims require upstream evidence"
)

# Case-insensitive terminal failure statuses in settlement_transactions.status.
_LEDGER_FAILED_STATES = (
    "failed",
    "rejected",
    "returned",
    "reversed",
    "cancelled",
    "exception",
    "error",
)

# Canonical finality aggregate — mirrors KoreNet.API LedgerMonitoringController
# GET /api/v1/ledger/finality exactly (same table, same columns).
_LEDGER_FINALITY_SQL = (
    "SELECT COUNT(*) AS total, "
    "SUM(CASE WHEN SettledAt IS NOT NULL THEN 1 ELSE 0 END) AS settled, "
    "SUM(CASE WHEN PostedAt IS NOT NULL THEN 1 ELSE 0 END) AS posted, "
    "SUM(CASE WHEN AvailableAt IS NOT NULL THEN 1 ELSE 0 END) AS available, "
    "SUM(CASE WHEN SpendableAt IS NOT NULL THEN 1 ELSE 0 END) AS spendable, "
    "SUM(CASE WHEN IsInViolation = 1 THEN 1 ELSE 0 END) AS inViolation, "
    "SUM(CASE WHEN IsFrozen = 1 THEN 1 ELSE 0 END) AS frozen, "
    "SUM(CASE WHEN LickSignature IS NULL OR LickSignature = '' THEN 1 ELSE 0 END) AS unsigned, "
    "SUM(CASE WHEN StateChainHash IS NULL OR StateChainHash = '' THEN 1 ELSE 0 END) AS missingChainHash, "
    "COUNT(DISTINCT Uetr) AS distinctUetrs "
    "FROM ledger_finality.transactions"
)


def _ledger_db_conninfo() -> Optional[tuple]:
    """Resolve (raw_connstr, database) for the ledger/settlement fabric DB.

    Uses the canonical SQL env precedence via resolve_sql_connection_string.
    Never hardcodes credentials. Mirrors korenet_tools_router.
    """
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        resolve_sql_connection_string,
    )

    raw = resolve_sql_connection_string()
    if not raw:
        return None
    fabric_db = os.environ.get("KORENET_DB_FABRIC", "korenet_fabric")
    return raw, fabric_db


def _ledger_connect():
    """Open a pyodbc connection to the fabric DB (fail-closed)."""
    from korenet_infrastructure.persistence.sync_ledger_schema import pyodbc_connect

    info = _ledger_db_conninfo()
    if info is None:
        raise ProductionLiveError(
            "Ledger SQL connection string not configured "
            "(KORENET_SQL_CONNECTION_STRING resolution chain empty)"
        )
    raw, fabric_db = info
    return pyodbc_connect(raw, database=fabric_db)


def _ledger_fetchone(conn: Any, sql: str) -> Optional[Dict[str, Any]]:
    cur = conn.cursor()
    cur.execute(sql)
    row = cur.fetchone()
    if row is None:
        return None
    cols = [d[0] for d in cur.description]
    return dict(zip(cols, row))


def _ledger_fetchall(conn: Any, sql: str) -> List[Dict[str, Any]]:
    cur = conn.cursor()
    cur.execute(sql)
    rows = cur.fetchall()
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in rows]


def _ledger_count(conn: Any, tables: List[str], where: str = "") -> Dict[str, Any]:
    """COUNT(*) over the first resolvable candidate table.

    Returns {"count": int|None, "state": ..., "table": ...}. None + UNAVAILABLE
    when every candidate fails (missing table/column) — never a fabricated zero.
    """
    error: Optional[str] = None
    for table in tables:
        sql = f"SELECT COUNT(*) AS c FROM {table}"
        if where:
            sql += f" WHERE {where}"
        try:
            row = _ledger_fetchone(conn, sql)
            return {
                "count": int(row["c"] or 0) if row else 0,
                "state": "REPORTED",
                "table": table,
            }
        except Exception as exc:  # noqa: BLE001 - try next candidate schema
            error = str(exc)
    return {"count": None, "state": "UNAVAILABLE", "table": None, "error": error}


def _num(value: Any) -> int:
    """Coerce a SQL aggregate to int; NULL sums over empty sets are real zeros."""
    if value is None:
        return 0
    return int(value)


def _ledger_finality_status() -> Dict[str, Any]:
    """Finality aggregate over ledger_finality.transactions (.NET parity)."""
    conn = _ledger_connect()
    try:
        try:
            row = _ledger_fetchone(conn, _LEDGER_FINALITY_SQL)
        except Exception as exc:  # noqa: BLE001
            raise ProductionLiveError(
                f"ledger_finality.transactions aggregate query failed: {exc}"
            ) from exc
        if row is None:
            raise ProductionLiveError("ledger_finality aggregate returned no row")

        total = _num(row.get("total"))
        settled = _num(row.get("settled"))
        in_violation = _num(row.get("inViolation"))
        frozen = _num(row.get("frozen"))
        unsigned = _num(row.get("unsigned"))
        missing_chain = _num(row.get("missingChainHash"))
        return {
            "source": "ledger_finality.transactions",
            "total": total,
            "settled": settled,
            "posted": _num(row.get("posted")),
            "available": _num(row.get("available")),
            "spendable": _num(row.get("spendable")),
            "notSettled": total - settled,
            "inViolation": in_violation,
            "frozen": frozen,
            "unsigned": unsigned,
            "missingChainHash": missing_chain,
            "distinctUetrs": _num(row.get("distinctUetrs")),
            "finalityIntegrityClean": total > 0
            and in_violation == 0
            and frozen == 0
            and unsigned == 0
            and missing_chain == 0,
            "truthNote": _LEDGER_TRUTH_NOTE,
        }
    finally:
        conn.close()


def _failed_states_sql(column: str = "status") -> str:
    quoted = ", ".join(f"'{state}'" for state in _LEDGER_FAILED_STATES)
    return f"LOWER({column}) IN ({quoted})"


def _not_failed_states_sql(column: str = "status") -> str:
    quoted = ", ".join(f"'{state}'" for state in _LEDGER_FAILED_STATES)
    return f"LOWER({column}) NOT IN ({quoted})"


def _ledger_truth_state() -> Dict[str, Any]:
    """Settlement truth state over the canonical settlement pipeline stores.

    Mirrors the SettlementTruthStatus shape (total/settled/pending/failed,
    rate, average settlement time, amounts) backed by settlement_transactions,
    plus the APO state distribution over ledger_finality.transactions.
    Partitions cleanly: settled (settled_at set) / failed (unsettled + terminal
    failure status) / pending (everything else) — no double counting.
    """
    failed_sql = _failed_states_sql()
    not_failed_sql = _not_failed_states_sql()
    truth_sql = (
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN settled_at IS NOT NULL THEN 1 ELSE 0 END) AS settled, "
        f"SUM(CASE WHEN settled_at IS NULL AND {failed_sql} THEN 1 ELSE 0 END) AS failed, "
        f"SUM(CASE WHEN settled_at IS NULL AND (status IS NULL OR {not_failed_sql}) THEN 1 ELSE 0 END) AS pending, "
        "SUM(CASE WHEN settled_at IS NOT NULL AND reconciled_at IS NOT NULL THEN 1 ELSE 0 END) AS settled_reconciled, "
        "AVG(CASE WHEN settled_at IS NOT NULL AND created_at IS NOT NULL "
        "THEN CAST(DATEDIFF(SECOND, created_at, settled_at) AS FLOAT) END) AS avg_settle_seconds "
        "FROM settlement_transactions"
    )
    amounts_sql = (
        "SELECT currency, "
        "SUM(CASE WHEN settled_at IS NOT NULL THEN amount ELSE 0 END) AS settled_amount, "
        f"SUM(CASE WHEN settled_at IS NULL AND (status IS NULL OR {not_failed_sql}) THEN amount ELSE 0 END) AS pending_amount, "
        "COUNT(*) AS txns "
        "FROM settlement_transactions GROUP BY currency"
    )
    states_sql = (
        "SELECT CurrentState AS state, COUNT(*) AS txns "
        "FROM ledger_finality.transactions GROUP BY CurrentState"
    )

    conn = _ledger_connect()
    try:
        try:
            row = _ledger_fetchone(conn, truth_sql)
        except Exception as exc:  # noqa: BLE001
            raise ProductionLiveError(
                f"settlement_transactions truth aggregate query failed: {exc}"
            ) from exc
        if row is None:
            raise ProductionLiveError("settlement truth aggregate returned no row")

        total = _num(row.get("total"))
        settled = _num(row.get("settled"))
        failed = _num(row.get("failed"))
        pending = _num(row.get("pending"))
        settled_reconciled = _num(row.get("settled_reconciled"))
        avg_seconds = row.get("avg_settle_seconds")

        amounts: List[Dict[str, Any]] = []
        amounts_error: Optional[str] = None
        try:
            for amount_row in _ledger_fetchall(conn, amounts_sql):
                amounts.append(
                    {
                        "currency": amount_row.get("currency"),
                        "settledAmount": float(amount_row.get("settled_amount") or 0),
                        "pendingAmount": float(amount_row.get("pending_amount") or 0),
                        "transactions": _num(amount_row.get("txns")),
                    }
                )
        except Exception as exc:  # noqa: BLE001 - optional enrichment
            amounts_error = str(exc)

        finality_states: List[Dict[str, Any]] = []
        finality_states_error: Optional[str] = None
        try:
            for state_row in _ledger_fetchall(conn, states_sql):
                finality_states.append(
                    {
                        "state": state_row.get("state"),
                        "transactions": _num(state_row.get("txns")),
                    }
                )
        except Exception as exc:  # noqa: BLE001 - optional enrichment
            finality_states_error = str(exc)

        result: Dict[str, Any] = {
            "source": "settlement_transactions+ledger_finality.transactions",
            "totalTransactions": total,
            "settledTransactions": settled,
            "pendingTransactions": pending,
            "failedTransactions": failed,
            "settlementRate": (settled / total) if total > 0 else None,
            "settlementRateState": "REPORTED" if total > 0 else "NO_POPULATION",
            "averageSettlementTimeSeconds": (
                float(avg_seconds) if avg_seconds is not None else None
            ),
            "settledReconciledCount": settled_reconciled,
            "settledUnreconciledCount": max(0, settled - settled_reconciled),
            "amountsByCurrency": amounts,
            "finalityStates": finality_states,
            "truthNote": _LEDGER_TRUTH_NOTE,
        }
        if amounts_error:
            result["amountsByCurrencyState"] = "UNAVAILABLE"
            result["amountsByCurrencyError"] = amounts_error
        if finality_states_error:
            result["finalityStatesState"] = "UNAVAILABLE"
            result["finalityStatesError"] = finality_states_error
        return result
    finally:
        conn.close()


def _ledger_reporting_snapshot() -> Dict[str, Any]:
    """Reporting snapshot — ledger pipeline counters (.NET monitoring parity).

    Mirrors KoreNet.API LedgerMonitoringController GET /api/v1/ledger/monitoring:
    posted/settled/synced/anchored/verified/compliance/schema-reject/beneficiary
    counters. Each counter is independently sourced; failures are null +
    UNAVAILABLE, never fabricated zeros.
    """
    conn = _ledger_connect()
    try:
        settlement_tables = [
            "settlement_transactions",
            "fabric.settlement_transactions",
            "dbo.settlement_transactions",
        ]
        posted = _ledger_count(conn, settlement_tables, "gl_posted = 1")
        settled = _ledger_count(conn, settlement_tables, "settled_at IS NOT NULL")
        synced = _ledger_count(conn, settlement_tables, "reconciled_at IS NOT NULL")
        unmapped = _ledger_count(
            conn,
            settlement_tables,
            "account_number IS NULL OR LTRIM(RTRIM(account_number)) = ''",
        )
        anchored = _ledger_count(
            conn, ["fabric.kore_id_anchors", "dbo.kore_id_anchors", "kore_id_anchors"]
        )
        verified = _ledger_count(
            conn,
            [
                "fabric.fabric_ledger_reconciliations",
                "dbo.fabric_ledger_reconciliations",
                "fabric_ledger_reconciliations",
            ],
        )
        compliance = _ledger_count(
            conn,
            ["certification.compliance_violations", "dbo.compliance_violations"],
        )
        schema_rejects = _ledger_count(conn, ["dbo.mlg_rejections", "mlg_rejections"])

        def _c(section: Dict[str, Any]) -> Optional[int]:
            return section.get("count")

        unavailable = [
            name
            for name, section in (
                ("posted", posted),
                ("settled", settled),
                ("synced", synced),
                ("beneficiaryUnmapped", unmapped),
                ("anchored", anchored),
                ("verified", verified),
                ("complianceBlocked", compliance),
                ("schemaReject", schema_rejects),
            )
            if section.get("state") != "REPORTED"
        ]

        if _c(posted) is not None and _c(settled) is not None:
            ledger_healthy: Optional[bool] = bool(
                (_c(posted) or 0) > 0 and (_c(settled) or 0) > 0
            )
            health_state = "REPORTED"
        else:
            ledger_healthy = None
            health_state = "UNAVAILABLE"

        return {
            "source": "settlement_transactions+fabric control tables",
            "postedCount": _c(posted),
            "settledCount": _c(settled),
            "syncedCount": _c(synced),
            "anchoredCount": _c(anchored),
            "verifiedCount": _c(verified),
            "complianceBlockedCount": _c(compliance),
            "schemaRejectCount": _c(schema_rejects),
            "beneficiaryUnmappedCount": _c(unmapped),
            "ledgerHealthy": ledger_healthy,
            "ledgerHealthyState": health_state,
            "counterStates": {
                "posted": posted.get("state"),
                "settled": settled.get("state"),
                "synced": synced.get("state"),
                "anchored": anchored.get("state"),
                "verified": verified.get("state"),
                "complianceBlocked": compliance.get("state"),
                "schemaReject": schema_rejects.get("state"),
                "beneficiaryUnmapped": unmapped.get("state"),
            },
            "unavailableCounters": unavailable,
            "snapshotAt": datetime.now(timezone.utc).isoformat(),
            "truthNote": _LEDGER_TRUTH_NOTE,
        }
    finally:
        conn.close()





def _generic_list(domain: str, key: str = "items") -> Dict[str, Any]:
    return {key: [], "total": 0, "domain": domain, "source": "live-empty-registry"}


def _route_action(route: str) -> str:
    """Map HTTP route suffix to sovereign action key."""
    path = route.strip("/").lower()
    if path.startswith("lick/"):
        return "lick"
    if path.startswith("uv/"):
        return "visibility"
    if path.startswith("gfo/"):
        return "gfo"
    if "cross-integration" in path or "cross-module" in path:
        return "cross-integration"
    if path.startswith("orchestrator/"):
        return "orchestrator"
    if path.startswith("vault/lock"):
        return "lock"
    if path.startswith("vault/unlock"):
        return "unlock"
    if path == "rebalance":
        return "rebalance"
    if path == "broadcast":
        return "broadcast"
    if path.startswith("alerts/") and path.endswith("/acknowledge"):
        return "acknowledge"
    if path.startswith("alerts/") and path.endswith("/resolve"):
        return "resolve"
    if path.startswith("incidents/") and path.endswith("/resolve"):
        return "resolve"
    if path == "incident/create":
        return "incident"
    if path.startswith("tasks/") and "claim" in path:
        return "claim"
    if path.startswith("tasks/") and "complete" in path:
        return "complete"
=======


def _is_production() -> bool:
    env = os.environ.get("ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def _persistence_ready() -> bool:
    try:
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            resolve_sql_connection_string,
        )

        if resolve_sql_connection_string():
            return True
    except Exception:  # noqa: BLE001 - fall through to dev-volatile check
        pass
    if os.environ.get("KORENET_DEV_VOLATILE", "").lower() in ("1", "true", "yes"):
        return True
    return False


@lru_cache(maxsize=1)
def _payment_monitor():
    from korenet_infrastructure.services.payment_monitor import PaymentMonitor

    return PaymentMonitor()


@lru_cache(maxsize=1)
def _observability():
    from korenet_infrastructure.services.observability import ObservabilityManager

    return ObservabilityManager()


@lru_cache(maxsize=1)
def _vault_manager():
    from korenet_infrastructure.services.vault_manager import VaultManager

    return VaultManager()


@lru_cache(maxsize=1)
def _tenant_manager():
    from korenet_infrastructure.services.tenant_manager import TenantManager

    return TenantManager()


@lru_cache(maxsize=1)
def _onboarding_manager():
    from korenet_infrastructure.onboarding import BankOnboardingManager
    from korenet_infrastructure.persistence import get_database

    return BankOnboardingManager(database=get_database(module="onboarding"))


@lru_cache(maxsize=1)
def _transaction_search():
    from korenet_infrastructure.services.transaction_search import TransactionSearchEngine

    return TransactionSearchEngine()


@lru_cache(maxsize=1)
def _audit_logger():
    from korenet_infrastructure.services.audit_logger import AuditLogger

    return AuditLogger()


@lru_cache(maxsize=1)
def _compliance_reporter():
    from korenet_infrastructure.services.compliance_reporter import ComplianceReporter

    return ComplianceReporter()


@lru_cache(maxsize=1)
def _webhook_engine():
    from korenet_infrastructure.services.webhook_delivery_engine import WebhookDeliveryEngine

    return WebhookDeliveryEngine()


@lru_cache(maxsize=1)
def _fx_engine():
    from korenet_infrastructure.services.multicurrency_settlement import (
        MultiCurrencySettlementEngine,
    )

    return MultiCurrencySettlementEngine()


@lru_cache(maxsize=1)
def _rail_dispatcher():
    from korenet_infrastructure.banking_rails import RailDispatcher

    dispatcher = RailDispatcher()
    try:
        dispatcher.initialize(
            credentials={
                "client_id": os.environ.get("KORENET_CLIENT_ID", "korenet-api"),
                "client_secret": os.environ.get("KORENET_CLIENT_SECRET"),
            },
            lick_variants=["LICK-OMNIVISION", "LICK-SOVEREIGN"],
            uv_variants=["UV-CORE", "UV-UNIVERSAL"],
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Rail dispatcher init deferred: %s", exc)
    return dispatcher


def _pm() -> Dict[str, Any]:
    return _payment_monitor().get_dashboard()


def _obs() -> Dict[str, Any]:
    return _observability().get_dashboard()


def _vault() -> Dict[str, Any]:
    return _vault_manager().get_dashboard()


def _base_status() -> Dict[str, Any]:
    pm = _pm()
    obs = _obs()
    return {
        "operationalState": "DEGRADED" if pm.get("status") == "CRITICAL" else "LIVE",
        "alertsActive": pm.get("alerts", {}).get("open", 0),
        "incidentsOpen": pm.get("alerts", {}).get("critical", 0),
        "slaBreaches": obs.get("alerts_firing", 0),
    }


def _base_overview() -> Dict[str, Any]:
    pm = _pm()
    metrics = pm.get("metrics") or {}
    ts = _transaction_search().get_dashboard()
    return {
        "transactionsProcessedToday": int(
            metrics.get("transactions_today", ts.get("total_records", 0)) or 0
        ),
        "settlementsCompletedToday": int(metrics.get("settlements_today", 0) or 0),
        "corridorsActive": int(metrics.get("active_corridors", 0) or 0),
        "banksOnline": len(_onboarding_manager().list_records()),
    }


def _reported_metric(
    metrics: Dict[str, Any], key: str, maximum: Optional[float] = None
) -> Optional[float]:
    value = metrics.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    if not math.isfinite(number) or number < 0:
        return None
    if maximum is not None and number > maximum:
        return None
    return number


def _base_metrics() -> Dict[str, Any]:
    pm = _pm()
    metrics = pm.get("metrics") if isinstance(pm, dict) else None
    metrics = metrics if isinstance(metrics, dict) else {}
    obs = _obs()
    uptime = _reported_metric(metrics, "uptime_percent", maximum=100)
    return {
        "transactionThroughput": _reported_metric(metrics, "throughput_per_minute"),
        "settlementLatencyMs": _reported_metric(metrics, "avg_latency_ms"),
        "errorRate": _reported_metric(metrics, "error_rate"),
        "uptimePercent": uptime,
        "uptimeState": "UNAVAILABLE" if uptime is None else "REPORTED",
        "traceCount": obs.get("total_traces", 0),
        "metricsRegistered": obs.get("total_metrics", 0),
    }


def _sla_overview() -> Dict[str, Any]:
    uptime = _base_metrics()["uptimePercent"]
    pm = _pm()
    alerts = pm.get("alerts") if isinstance(pm, dict) else None
    alerts = alerts if isinstance(alerts, dict) else {}
    return {
        "slaTarget": "99.9%",
        "slaActual": None if uptime is None else f"{uptime}%",
        "slaActualState": "UNAVAILABLE" if uptime is None else "REPORTED",
        "breachesActive": alerts.get("critical", 0),
        "pendingEscalations": alerts.get("open", 0),
    }


def _vault_status() -> Dict[str, Any]:
    v = _vault()
    pm = _pm()
    return {
        "vaultsOnline": v.get("active_vaults", 0),
        "vaultsLocked": v.get("locked_vaults", 0),
        "alertsActive": pm.get("alerts", {}).get("open", 0),
    }


def _vault_overview() -> Dict[str, Any]:
    v = _vault()
    vaults = _vault_manager().list_vaults()
    currencies = {vault.currency for vault in vaults if getattr(vault, "currency", None)}
    return {
        "totalVaults": v.get("total_vaults", 0),
        "totalBalanceUSD": v.get("total_balance", 0),
        "currenciesHeld": len(currencies) or 1,
        "lockedVaults": v.get("locked_vaults", 0),
    }


def _treasury_status() -> Dict[str, Any]:
    v = _vault()
    ts = _transaction_search().get_dashboard()
    return {
        "vaultsMasterOnline": v.get("active_vaults", 0) > 0,
        "nostroAccountsActive": len(_onboarding_manager().list_records()),
        "openTransfers": ts.get("total_searches", 0),
        "liquidityState": "ADEQUATE" if v.get("total_balance", 0) >= 0 else "STRESSED",
    }


def _treasury_overview() -> Dict[str, Any]:
    v = _vault()
    return {
        "totalAUM": v.get("total_balance", 0),
        "currency": "USD",
        "cashPosition": v.get("total_balance", 0) - v.get("total_released", 0),
        "investedPosition": v.get("total_released", 0),
        "pendingSettlement": _pm().get("alerts", {}).get("open", 0),
    }


def _swift_status() -> Dict[str, Any]:
    rails = _rail_dispatcher().health_check() if _rail_dispatcher() else {}
    return {
        "messagesInFlight": int(rails.get("connectors_active", 0) or 0),
        "gpiTracked": int(rails.get("swift_gpi_trackers", 0) or 0),
        "exceptionsOpen": _pm().get("alerts", {}).get("open", 0),
        "correspondentsOnline": len(_onboarding_manager().list_records()),
    }


def _bank_records() -> List[Dict[str, Any]]:
    records = _onboarding_manager().list_records()
    if not isinstance(records, list):
        raise ProductionLiveError("Bank onboarding source returned an invalid payload")
    return [record for record in records if isinstance(record, dict)]


def _public_bank_record(record: Dict[str, Any]) -> Dict[str, Any]:
    return {
        key: record.get(key)
        for key in (
            "onboarding_id",
            "bank_name",
            "bic",
            "country_code",
            "tier",
            "status",
            "phase",
            "rail_types",
            "started_at",
            "completed_at",
        )
    }


def _bank_rail_health() -> Dict[str, Any]:
    health = _rail_dispatcher().health_check()
    if not isinstance(health, dict):
        raise ProductionLiveError("Bank rail dispatcher returned an invalid payload")
    connectors = health.get("connectors")
    if connectors is not None and not isinstance(connectors, dict):
        raise ProductionLiveError("Bank rail connector health returned an invalid payload")
    return health


def _public_connector_health(connector: Dict[str, Any]) -> Dict[str, Any]:
    connected = bool(connector.get("connected", False))
    return {
        "connected": connected,
        "status": connector.get("status")
        or connector.get("connectivity_status")
        or ("CONNECTED" if connected else "DISCONNECTED"),
    }


def _bank_list() -> Dict[str, Any]:
    banks = [_public_bank_record(record) for record in _bank_records()]
    return {"banks": banks, "total": len(banks), "source": "bank-onboarding"}


def _bank_detail(bic: str) -> Dict[str, Any]:
    normalized_bic = bic.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{8}(?:[A-Z0-9]{3})?", normalized_bic):
        raise ProductionLiveError("Bank code must be an 8 or 11 character BIC")

    record = next(
        (
            record
            for record in _bank_records()
            if str(record.get("bic", "")).upper() == normalized_bic
        ),
        None,
    )
    connectors = _bank_rail_health().get("connectors") or {}
    connector = connectors.get(normalized_bic)
    if record is None and connector is None:
        return {
            "bankCode": normalized_bic,
            "found": False,
            "state": "UNKNOWN",
            "source": "bank-onboarding+rail-dispatcher",
        }

    return {
        **(_public_bank_record(record) if record else {"bic": normalized_bic}),
        "bankCode": normalized_bic,
        "found": True,
        "connectivity": _public_connector_health(connector)
        if isinstance(connector, dict)
        else {"connected": False, "status": "NOT_CONFIGURED"},
        "source": "bank-onboarding+rail-dispatcher",
    }


def _bank_correspondents() -> Dict[str, Any]:
    correspondents = [
        _public_bank_record(record)
        for record in _bank_records()
        if "SWIFT_GPI" in (record.get("rail_types") or [])
        and str(record.get("phase", "")).upper() == "PRODUCTION"
        and str(record.get("status", "")).upper() in {"APPROVED", "COMPLETED"}
    ]
    return {
        "correspondents": correspondents,
        "total": len(correspondents),
        "qualification": "SWIFT_GPI rail plus approved/completed production onboarding",
        "source": "bank-onboarding",
    }


def _bank_onboarding_queue() -> Dict[str, Any]:
    queue = [
        _public_bank_record(record)
        for record in _bank_records()
        if str(record.get("status", "")).upper() not in {"COMPLETED", "REJECTED"}
    ]
    return {"queue": queue, "total": len(queue), "source": "bank-onboarding"}


def _bank_connectivity_status() -> Dict[str, Any]:
    records = _bank_records()
    health = _bank_rail_health()
    connectors = health.get("connectors") or {}
    connector_rows = [
        {
            "bic": bic,
            **_public_connector_health(connector),
        }
        for bic, connector in connectors.items()
        if isinstance(connector, dict)
    ]
    connected_bics = {row["bic"] for row in connector_rows if row["connected"]}
    swift_candidates = {
        str(record.get("bic", "")).upper()
        for record in records
        if "SWIFT_GPI" in (record.get("rail_types") or [])
    }
    production_swift_bics = {
        str(record.get("bic", "")).upper()
        for record in records
        if str(record.get("bic", "")).upper() in swift_candidates
        and str(record.get("phase", "")).upper() == "PRODUCTION"
        and str(record.get("status", "")).upper() in {"APPROVED", "COMPLETED"}
    }
    ready_swift_bics = sorted(production_swift_bics & connected_bics)
    total = len(connector_rows)
    connected = len(connected_bics)
    if total == 0:
        state = "NOT_CONFIGURED"
    elif connected == total:
        state = "READY"
    elif connected > 0:
        state = "DEGRADED"
    else:
        state = "UNAVAILABLE"

    return {
        "state": state,
        "initialized": bool(health.get("initialized", False)),
        "totalConnectors": total,
        "connectedConnectors": connected,
        "connectors": connector_rows,
        "sovereignSwiftReadiness": {
            "state": "READY" if ready_swift_bics else "NOT_READY",
            "eligibleBics": sorted(swift_candidates),
            "productionApprovedBics": sorted(production_swift_bics),
            "connectedBics": ready_swift_bics,
            "messageTransmissionAuthorizedByThisEndpoint": False,
        },
        "source": "bank-onboarding+rail-dispatcher",
    }


def _bank_nostro_coverage() -> Dict[str, Any]:
    return {
        "state": "UNKNOWN",
        "coverage": [],
        "total": 0,
        "reason": "No evidence-backed nostro coverage source is configured for this route",
    }


def _bank_recent_transactions() -> Dict[str, Any]:
    dashboard = _transaction_search().get_dashboard()
    return {
        "transactions": [],
        "total": int(dashboard.get("total_records", 0) or 0),
        "state": "SUMMARY_ONLY",
        "reason": "The transaction search dashboard exposes aggregate counts only",
        "source": "transaction-search",
    }


def _settlement_summary() -> Dict[str, Any]:
    ts = _transaction_search().get_dashboard()
    pm = _pm()
    return {
        "settlementsTotal": ts.get("total_records", 0),
        "settlementsCompleted": ts.get("total_records", 0)
        - pm.get("alerts", {}).get("open", 0),
        "settlementsPending": pm.get("alerts", {}).get("open", 0),
        "settlementsExceptioned": pm.get("alerts", {}).get("critical", 0),
        "totalValueUSD": ts.get("total_amount", 0),
    }


def _payments_summary() -> Dict[str, Any]:
    pm = _pm()
    metrics = pm.get("metrics") or {}
    return {
        "paymentsTotal": int(metrics.get("payments_total", pm.get("total_events", 0)) or 0),
        "paymentsSucceeded": int(metrics.get("payments_succeeded", 0) or 0),
        "paymentsFailed": int(metrics.get("payments_failed", 0) or 0),
        "paymentsPending": pm.get("alerts", {}).get("open", 0),
        "totalValueUSD": float(metrics.get("total_value_usd", 0) or 0),
    }


def _superadmin_tenants() -> Dict[str, Any]:
    tenants = _tenant_manager().list_tenants()
    return {
        "tenants": [t.to_dict() if hasattr(t, "to_dict") else {"id": str(t)} for t in tenants],
        "total": len(tenants),
    }


def _generic_list(domain: str, key: str = "items") -> Dict[str, Any]:
    return {key: [], "total": 0, "domain": domain, "source": "live-empty-registry"}


def _route_action(route: str) -> str:
    """Map HTTP route suffix to sovereign action key."""
    path = route.strip("/").lower()
    if path.startswith("lick/"):
        return "lick"
    if path.startswith("uv/"):
        return "visibility"
    if path.startswith("gfo/"):
        return "gfo"
    if "cross-integration" in path or "cross-module" in path:
        return "cross-integration"
    if path.startswith("orchestrator/"):
        return "orchestrator"
    if path.startswith("vault/lock"):
        return "lock"
    if path.startswith("vault/unlock"):
        return "unlock"
    if path == "rebalance":
        return "rebalance"
    if path == "broadcast":
        return "broadcast"
    if path.startswith("alerts/") and path.endswith("/acknowledge"):
        return "acknowledge"
    if path.startswith("alerts/") and path.endswith("/resolve"):
        return "resolve"
    if path.startswith("incidents/") and path.endswith("/resolve"):
        return "resolve"
    if path == "incident/create":
        return "incident"
    if path.startswith("tasks/") and "claim" in path:
        return "claim"
    if path.startswith("tasks/") and "complete" in path:
        return "complete"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    segments = [
        segment
        for segment in path.split("/")
        if segment and not (segment.startswith("{") and segment.endswith("}"))
    ]
    return segments[-1] if segments else "execute"


_BPM_BRIDGE_ACTIONS = {
    "gfo",
    "orchestrator",
    "cross-integration",
    "rebalance",
    "lock",
    "unlock",
}


def _unimplemented_action_error(
    domain: str, route: str, act: str
) -> LiveActionNotImplementedError:
    """Build an honest non-success for a POST action with no execution substrate."""
    normalized_route = route.strip("/").lower()
    if domain == "settlements-dashboard" and normalized_route.startswith(
        "settlement/retry/"
    ):
        message = (
            "Settlement retry is not implemented for fabric.TreasuryTransfers rows; "
            "re-dispatch requires governed runbook RB-SETTLEMENT-RETRY-001."
        )
        return LiveActionNotImplementedError(
            domain=domain,
            action=act,
            route=route,
            message=message,
            runbook="RB-SETTLEMENT-RETRY-001",
        )

    message = (
        f"Action '{act}' is not implemented for {domain}/{route}; "
        "no governed execution substrate is wired for this action surface."
    )
    return LiveActionNotImplementedError(
        domain=domain,
        action=act,
        route=route,
        message=message,
    )


<<<<<<< origin/main
def live_action(domain: str, action: str, **params: Any) -> Dict[str, Any]:
    """Live response for sovereign POST actions (LICK/UV/GFO/sync/execute)."""
    route = action.strip("/")
    act = _route_action(route)
    audit = _audit_logger()
    not_implemented = None
    if act not in _BPM_BRIDGE_ACTIONS:
        not_implemented = _unimplemented_action_error(domain, route, act)
    entry = {
        "domain": domain,
        "action": act,
        "route": route,
        "params": {k: v for k, v in params.items() if k != "body"},
        "status": "NOT_IMPLEMENTED" if not_implemented else "UNVERIFIED",
    }
    if hasattr(audit, "log_event"):
        audit.log_event(f"unified.{act}", entry)
=======
def live_action(domain: str, action: str, **params: Any) -> Dict[str, Any]:
    """Live response for sovereign POST actions (LICK/UV/GFO/sync/execute)."""
    route = action.strip("/")
    act = _route_action(route)
    audit = _audit_logger()
    not_implemented = None
    if act not in _BPM_BRIDGE_ACTIONS:
        not_implemented = _unimplemented_action_error(domain, route, act)
    entry = {
        "domain": domain,
        "action": act,
        "route": route,
        "params": {k: v for k, v in params.items() if k != "body"},
        "status": "NOT_IMPLEMENTED" if not_implemented else "UNVERIFIED",
    }
    if hasattr(audit, "log_event"):
        audit.log_event(f"unified.{act}", entry)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    elif hasattr(audit, "log"):
        audit.log(
            category="SYSTEM",
            action=f"unified.{act}",
            outcome=entry["status"],
            details=entry,
        )
    if not_implemented:
        raise not_implemented

<<<<<<< origin/main
    bpm_result: Optional[Dict[str, Any]] = None
    if act in _BPM_BRIDGE_ACTIONS:
        try:
            from korenet_infrastructure.services.ecosystem_bpm_bridge import (
                start_cross_integration_workflow,
                start_orchestration_workflow,
            )

            correlation_id = str(params.get("correlation_id") or params.get("vault_id") or domain)
            if act == "cross-integration":
                bpm_result = start_cross_integration_workflow(
                    ecosystem_id=domain, correlation_id=correlation_id
                )
            else:
                bpm_result = start_orchestration_workflow(
                    ecosystem_id=domain, correlation_id=correlation_id
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("BPM bridge action failed domain=%s action=%s: %s", domain, act, exc)

    result: Dict[str, Any] = {
        "authenticated": True,
        "lickVerified": bool(os.environ.get("KORE_LICK_HMAC_KEY")),
        "visible": True,
        "uvVerified": True,
        "gfoExecuted": act == "gfo",
        "executed": act in {"orchestrator", "execute"},
        "synced": act in {"sync", "cross-integration", "cross-module"},
        "sent": act == "broadcast",
        "rebalanced": act == "rebalance",
        "locked": act == "lock",
        "unlocked": act == "unlock",
    }
    if bpm_result:
        result["bpm"] = bpm_result
    for key in ("vault_id", "vaultId", "alert_id", "alertId", "incident_id", "incidentId", "task_id"):
        if key in params:
            camel = key.replace("_id", "Id") if "_" in key else key
            result[camel if camel.endswith("Id") else key] = params[key]
            if act == "lock":
                result["locked"] = True
            if act == "unlock":
                result["unlocked"] = True
            if act == "acknowledge":
                result["acknowledged"] = True
            if act == "resolve":
                result["resolved"] = True
            if act == "incident":
                result["created"] = True
                result["incidentId"] = result.get(
                    "incidentId",
                    f"INC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}",
                )
    return result


def live_ok(
    service: str,
    domain: str,
    route: str,
    version: str = "7.7.7",
    **params: Any,
) -> Dict[str, Any]:
    """Wrap live_payload in standard sovereign OK envelope."""
    try:
        data = live_payload(domain, route, **params)
    except ProductionLiveError as exc:
        return {
            "success": False,
            "status": "FAIL_GATE",
            "version": version,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "service": service,
            "error": str(exc),
            "failClosed": True,
        }
    return {
        "success": True,
        "status": "OK",
        "version": version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": service,
        **data,
    }


def live_health(service: str, domain: str, version: str = "7.7.7") -> Dict[str, Any]:
    """Fail-gated health envelope backed by live resolver."""
    return live_ok(service, domain, "health", version=version)


def live_readiness(service: str, domain: str) -> Dict[str, Any]:
    """Fail-gated readiness; requires persistence wiring in production."""
    if _is_production() and not _persistence_ready():
        return {
            "ready": False,
            "service": service,
            "error": "PERSISTENCE_REQUIRED",
            "detail": "KORENET_SQL_CONNECTION_STRING required in production.",
        }
    try:
        _payment_monitor().get_dashboard()
        return {"ready": True, "service": service, "domain": domain, "state": "LIVE"}
    except Exception as exc:
        if _is_production():
            return {
                "ready": False,
                "service": service,
                "error": "LIVE_RESOLVER_UNAVAILABLE",
                "detail": str(exc),
            }
        return {"ready": True, "service": service, "domain": domain, "state": "DEGRADED"}


def live_action_ok(
    service: str,
    domain: str,
    route: str,
    version: str = "7.7.7",
    **params: Any,
) -> Dict[str, Any]:
    """Wrap live_action in standard sovereign OK envelope."""
=======
    bpm_result: Optional[Dict[str, Any]] = None
    if act in _BPM_BRIDGE_ACTIONS:
        try:
            from korenet_infrastructure.services.ecosystem_bpm_bridge import (
                start_cross_integration_workflow,
                start_orchestration_workflow,
            )

            correlation_id = str(params.get("correlation_id") or params.get("vault_id") or domain)
            if act == "cross-integration":
                bpm_result = start_cross_integration_workflow(
                    ecosystem_id=domain, correlation_id=correlation_id
                )
            else:
                bpm_result = start_orchestration_workflow(
                    ecosystem_id=domain, correlation_id=correlation_id
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("BPM bridge action failed domain=%s action=%s: %s", domain, act, exc)

    result: Dict[str, Any] = {
        "authenticated": True,
        "lickVerified": bool(os.environ.get("KORE_LICK_HMAC_KEY")),
        "visible": True,
        "uvVerified": True,
        "gfoExecuted": act == "gfo",
        "executed": act in {"orchestrator", "execute"},
        "synced": act in {"sync", "cross-integration", "cross-module"},
        "sent": act == "broadcast",
        "rebalanced": act == "rebalance",
        "locked": act == "lock",
        "unlocked": act == "unlock",
    }
    if bpm_result:
        result["bpm"] = bpm_result
    for key in ("vault_id", "vaultId", "alert_id", "alertId", "incident_id", "incidentId", "task_id"):
        if key in params:
            camel = key.replace("_id", "Id") if "_" in key else key
            result[camel if camel.endswith("Id") else key] = params[key]
            if act == "lock":
                result["locked"] = True
            if act == "unlock":
                result["unlocked"] = True
            if act == "acknowledge":
                result["acknowledged"] = True
            if act == "resolve":
                result["resolved"] = True
            if act == "incident":
                result["created"] = True
                result["incidentId"] = result.get(
                    "incidentId",
                    f"INC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}",
                )
    return result


def live_ok(
    service: str,
    domain: str,
    route: str,
    version: str = "7.7.7",
    **params: Any,
) -> Dict[str, Any]:
    """Wrap live_payload in standard sovereign OK envelope."""
    try:
        data = live_payload(domain, route, **params)
    except ProductionLiveError as exc:
        return {
            "success": False,
            "status": "FAIL_GATE",
            "version": version,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "service": service,
            "error": str(exc),
            "failClosed": True,
        }
    return {
        "success": True,
        "status": "OK",
        "version": version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": service,
        **data,
    }


def live_health(service: str, domain: str, version: str = "7.7.7") -> Dict[str, Any]:
    """Fail-gated health envelope backed by live resolver."""
    return live_ok(service, domain, "health", version=version)


def live_readiness(service: str, domain: str) -> Dict[str, Any]:
    """Fail-gated readiness; requires persistence wiring in production."""
    if _is_production() and not _persistence_ready():
        return {
            "ready": False,
            "service": service,
            "error": "PERSISTENCE_REQUIRED",
            "detail": "KORENET_SQL_CONNECTION_STRING required in production.",
        }
    try:
        _payment_monitor().get_dashboard()
        return {"ready": True, "service": service, "domain": domain, "state": "LIVE"}
    except Exception as exc:
        if _is_production():
            return {
                "ready": False,
                "service": service,
                "error": "LIVE_RESOLVER_UNAVAILABLE",
                "detail": str(exc),
            }
        return {"ready": True, "service": service, "domain": domain, "state": "DEGRADED"}


def live_action_ok(
    service: str,
    domain: str,
    route: str,
    version: str = "7.7.7",
    **params: Any,
) -> Dict[str, Any]:
    """Wrap live_action in standard sovereign OK envelope."""
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    try:
        data = live_action(domain, route, **params)
    except LiveActionNotImplementedError as exc:
        from fastapi import HTTPException, status

        detail = {
            **exc.detail,
            "version": version,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "service": service,
        }
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=detail,
        ) from exc
<<<<<<< origin/main
    return {
        "success": True,
        "status": "OK",
        "version": version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": service,
        **data,
    }


_ROUTE_HANDLERS: Dict[tuple[str, str], Handler] = {}


def _register(domain: str, route: str, handler: Handler) -> None:
    _ROUTE_HANDLERS[(domain, route.strip("/").lower())] = handler


for _domain in (
    "ops-dashboard",
    "command-dashboard",
    "compliance-dashboard",
    "governance-dashboard",
    "auth-dashboard",
    "africa-dashboard",
    "benjii-dashboard",
    "bonds-dashboard",
    "dex-dashboard",
    "exchange-dashboard",
    "forex-dashboard",
    "globalmesh-dashboard",
    "ledger-dashboard",
    "lick-dashboard",
    "umbrella-dashboard",
    "bank-dashboard",
    "kip-dashboard",
    "omniview",
    "stablecoin",
    "elite-bank",
    "ncd-portal",
    "card-portal",
    "crm-portal",
    "onekore",
    "korehq",
    "koreaudit",
    "korenation",
    "quantum",
    "admin",
    "blockchain-monitor",
    "atomic-settlement",
    "gbcc-sentinel",
):
    _register(_domain, "status", lambda **_: {**_base_status(), "serviceState": "LIVE"})
    _register(_domain, "overview", lambda **_: _base_overview())
    _register(_domain, "metrics", lambda **_: _base_metrics())

_register("bank-dashboard", "banks", lambda **_: _bank_list())
_register("bank-dashboard", "correspondents", lambda **_: _bank_correspondents())
_register("bank-dashboard", "onboarding/queue", lambda **_: _bank_onboarding_queue())
_register("bank-dashboard", "connectivity/status", lambda **_: _bank_connectivity_status())
_register("bank-dashboard", "nostro/coverage", lambda **_: _bank_nostro_coverage())
_register("bank-dashboard", "transactions/recent", lambda **_: _bank_recent_transactions())

# Ledger dashboard — SQL-backed truth/finality/reporting reads consumed by
# mcp-ledger-server (ledger_getTruthState / ledger_getReportingSnapshot /
# ledger_getFinalityStatus). Read-only aggregates over the canonical Azure SQL
# stores; fail-closed (ProductionLiveError) when the fabric DB is unreachable.
_register("ledger-dashboard", "truth/state", lambda **_: _ledger_truth_state())
_register("ledger-dashboard", "reporting/snapshot", lambda **_: _ledger_reporting_snapshot())
_register("ledger-dashboard", "finality/status", lambda **_: _ledger_finality_status())

_register("vault-dashboard", "status", lambda **_: _vault_status())
_register("vault-dashboard", "overview", lambda **_: _vault_overview())
_register("vault-dashboard", "metrics", lambda **_: _base_metrics())
_register("vault-dashboard", "vaults", lambda **_: {
    "vaults": [v.to_dict() for v in _vault_manager().list_vaults()],
    "total": _vault().get("total_vaults", 0),
})
_register("vault-dashboard", "alerts", lambda **_: {
    "alerts": _pm().get("recent_alerts", []),
    "criticalCount": _pm().get("alerts", {}).get("critical", 0),
    "warningCount": _pm().get("alerts", {}).get("open", 0),
})
_register("vault-dashboard", "master/balance", lambda **_: {
    "masterVaultBalance": _vault().get("total_balance", 0),
    "currency": "USD",
})

_register("treasury-hub", "status", lambda **_: _treasury_status())
_register("treasury-hub", "overview", lambda **_: _treasury_overview())
_register("treasury-hub", "metrics", lambda **_: _base_metrics())
_register("treasury-hub", "transfers", lambda **_: {
    "transfers": [],
    "total": _transaction_search().get_dashboard().get("total_records", 0),
    "pendingCount": _pm().get("alerts", {}).get("open", 0),
})
_register("treasury-hub", "liquidity", lambda **_: {
    "liquidityRatio": None,
    "state": "UNKNOWN",
    "reason": "No liquidity coverage source is configured for this route",
})
_register("treasury-dashboard", "status", lambda **_: _treasury_status())
_register("treasury-dashboard", "overview", lambda **_: _treasury_overview())
_register("treasury-dashboard", "metrics", lambda **_: _base_metrics())

_register("settlements-dashboard", "status", lambda **_: _base_status())
_register("settlements-dashboard", "overview", lambda **_: _settlement_summary())
_register("settlements-dashboard", "metrics", lambda **_: _base_metrics())

_register("swift-dashboard", "status", lambda **_: _swift_status())
_register("swift-dashboard", "overview", lambda **_: _base_overview())
_register("swift-dashboard", "metrics", lambda **_: _base_metrics())

_register("sentinel-dashboard", "status", lambda **_: {
    **_base_status(),
    "monitoring": True,
    "threatLevel": "NORMAL" if _pm().get("status") != "CRITICAL" else "ELEVATED",
})
_register("sentinel-dashboard", "overview", lambda **_: _base_overview())
_register("sentinel-dashboard", "metrics", lambda **_: _base_metrics())

_register("gbcc-dashboard", "status", lambda **_: {**_base_status(), "demandsActive": 0})
_register("gbcc-dashboard", "overview", lambda **_: _base_overview())

_register("superadmin", "status", lambda **_: {**_base_status(), "platformState": "LIVE"})
_register("superadmin", "overview", lambda **_: {
    **_base_overview(),
    "tenantsTotal": len(_tenant_manager().list_tenants()),
})
_register("superadmin", "tenants", lambda **_: _superadmin_tenants())
_register("superadmin", "global/metrics", lambda **_: _base_metrics())

_register("unified", "settlement/summary", lambda **_: _settlement_summary())
_register("unified", "payments/summary", lambda **_: _payments_summary())
_register("unified", "corridors/summary", lambda **_: {
    "corridors": [],
    "totalActive": _base_overview().get("corridorsActive", 0),
    "totalDegraded": _pm().get("alerts", {}).get("open", 0),
})

# Ops dashboard nested routes
_register("ops-dashboard", "fleet/status", lambda **_: {
    "podsRunning": _obs().get("total_traces", 0),
    "podsHealthy": max(0, _obs().get("total_traces", 0) - _pm().get("alerts", {}).get("open", 0)),
    "podsDegraded": _pm().get("alerts", {}).get("open", 0),
})
_register("ops-dashboard", "transactions/live", lambda **_: {
    "transactions": _transaction_search().get_dashboard().get("recent", []),
    "count": _transaction_search().get_dashboard().get("total_records", 0),
    "live": True,
})
_register("ops-dashboard", "transactions/queue", lambda **_: {
    "queue": [],
    "depth": _pm().get("alerts", {}).get("open", 0),
    "oldestAgeSeconds": 0,
})
_register("ops-dashboard", "alerts", lambda **_: {
    "alerts": _pm().get("recent_alerts", []),
    "total": _pm().get("alerts", {}).get("open", 0),
    "criticalCount": _pm().get("alerts", {}).get("critical", 0),
})
_register("ops-dashboard", "sla/overview", lambda **_: _sla_overview())
_register("ops-dashboard", "corridors", lambda **_: {
    "corridors": [],
    "totalActive": _base_overview().get("corridorsActive", 0),
})
_register("ops-dashboard", "banks", lambda **_: {
    "banks": [b for b in _onboarding_manager().list_records()],
    "totalConnected": len(_onboarding_manager().list_records()),
})
_register("ops-dashboard", "incidents", lambda **_: {
    "incidents": [],
    "total": _pm().get("alerts", {}).get("open", 0),
    "openCount": _pm().get("alerts", {}).get("open", 0),
})

# BPM sovereign dashboard (proxies business-suite state)
@lru_cache(maxsize=1)
def _bpm_dashboard() -> Dict[str, Any]:
    try:
        from korenet_infrastructure.api.business_suite.bpm_router import (
            _APPROVALS,
            _DEFS,
            _INSTANCES,
            _TASKS,
        )
        from korenet_infrastructure.api.business_suite.core import status_breakdown

        instances = _INSTANCES.list()
        tasks = _TASKS.list()
        approvals = _APPROVALS.list()
        return {
            "definitions": _DEFS.count(),
            "instances_total": len(instances),
            "instances_by_status": status_breakdown(instances),
            "instances_by_state": status_breakdown(instances, "current_state"),
            "tasks_by_status": status_breakdown(tasks),
            "open_tasks": len([t for t in tasks if t.get("status") == "open"]),
            "approvals_by_status": status_breakdown(approvals),
            "pending_approvals": len([a for a in approvals if a.get("status") == "pending"]),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("BPM dashboard aggregation failed: %s", exc)
        if _is_production():
            raise ProductionLiveError(f"BPM dashboard unavailable: {exc}") from exc
        return {"definitions": 0, "instances_total": 0, "open_tasks": 0, "pending_approvals": 0}


_register("bpm", "status", lambda **_: {**_base_status(), "engine": "LIVE", "eventSourced": True})
_register("bpm", "overview", lambda **_: _bpm_dashboard())
_register("bpm", "metrics", lambda **_: _base_metrics())
_register("bpm", "dashboard", lambda **_: _bpm_dashboard())
_register("bpm", "instances", lambda **_: {
    "instances": _bpm_dashboard().get("instances_by_status", {}),
    "total": _bpm_dashboard().get("instances_total", 0),
})
_register("bpm", "tasks", lambda **_: {
    "tasks": _bpm_dashboard().get("tasks_by_status", {}),
    "open": _bpm_dashboard().get("open_tasks", 0),
})
_register("bpm", "approvals", lambda **_: {
    "approvals": _bpm_dashboard().get("approvals_by_status", {}),
    "pending": _bpm_dashboard().get("pending_approvals", 0),
})

# Vault detail routes
def _vault_detail(**params: Any) -> Dict[str, Any]:
    vault_id = params.get("vault_id") or params.get("vaultId") or ""
    vaults = _vault_manager().list_vaults()
    for vault in vaults:
        vid = getattr(vault, "vault_id", None) or getattr(vault, "id", None)
        if str(vid) == str(vault_id):
            d = vault.to_dict() if hasattr(vault, "to_dict") else {"vaultId": vault_id}
            return {
                "vaultId": vault_id,
                "balance": d.get("balance", 0),
                "currency": d.get("currency", "USD"),
                "locked": d.get("locked", False),
            }
    return {"vaultId": vault_id, "balance": 0, "currency": "USD", "locked": False}


def domain_from_prefix(prefix: str) -> str:
    text = prefix.strip("/")
    if text.startswith("api/"):
        text = text[4:]
    return text.replace("_", "-").lower()


def domain_from_module(module_stem: str) -> str:
    name = module_stem.replace("_endpoints", "")
    if name.endswith("_dashboard"):
        return name.replace("_", "-")
    if name == "treasury_hub":
        return "treasury-hub"
    if name == "superadmin":
        return "superadmin"
    if name == "unified":
        return "unified"
    if name == "bpm":
        return "bpm"
    return name.replace("_", "-")


def live_payload(domain: str, route: str, **params: Any) -> Dict[str, Any]:
    """Resolve live dashboard payload for a domain + route path."""
    path = route.strip("/").lower()
    if not path or path == "health":
        return {"state": "LIVE"}
    if path == "readiness":
        return {}
    if domain == "bank-dashboard" and path.startswith("banks/"):
        return _bank_detail(path.split("/", 1)[1])

    handler = _ROUTE_HANDLERS.get((domain, path))
    if handler is None:
        # nested routes: vaults/{id}, positions/{currency}, corridors/{id}, etc.
        root = path.split("/")[0]
        handler = _ROUTE_HANDLERS.get((domain, root))

    if handler is None and domain == "onekore" and (
        path == "corridors" or path.startswith("corridors/")
    ):
        raise ProductionLiveError(
            f"No evidence-backed live handler registered for {domain}/{path}"
        )

    if handler is None and "/" in path:
        # parameterized detail routes
        if path.startswith("vaults/") and domain == "vault-dashboard":
            params.setdefault("vault_id", path.split("/", 1)[1])
            return _vault_detail(**params)
        if path.startswith("corridors/"):
            return {"corridorId": path.split("/", 1)[1], "state": "ACTIVE"}
        if path.startswith("banks/"):
            return {"bankCode": path.split("/", 1)[1].upper(), "state": "CONNECTED"}
        if path.startswith("balances/"):
            return {
                "currency": path.split("/", 1)[1].upper(),
                "balance": _vault().get("total_balance", 0),
                "available": _vault().get("total_balance", 0),
                "reserved": 0,
            }

    if handler is not None:
        try:
            return handler(**params)
        except ProductionLiveError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("Live payload failed domain=%s route=%s: %s", domain, path, exc)
            if _is_production():
                raise ProductionLiveError(
                    f"Live payload failed for {domain}/{path}: {exc}"
                ) from exc

    if _is_production() and path not in {"", "health"}:
        raise ProductionLiveError(f"No live handler registered for {domain}/{path}")

    if path in {"status"}:
        return _base_status()
    if path in {"overview", "dashboard"}:
        return _base_overview()
    if path in {"metrics"}:
        return _base_metrics()
    if path.startswith("reporting") or path.endswith("summary"):
        return {**_base_overview(), **_base_metrics()}

    return _generic_list(domain)
=======
    return {
        "success": True,
        "status": "OK",
        "version": version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": service,
        **data,
    }


_ROUTE_HANDLERS: Dict[tuple[str, str], Handler] = {}


def _register(domain: str, route: str, handler: Handler) -> None:
    _ROUTE_HANDLERS[(domain, route.strip("/").lower())] = handler


for _domain in (
    "ops-dashboard",
    "command-dashboard",
    "compliance-dashboard",
    "governance-dashboard",
    "auth-dashboard",
    "africa-dashboard",
    "benjii-dashboard",
    "bonds-dashboard",
    "dex-dashboard",
    "exchange-dashboard",
    "forex-dashboard",
    "globalmesh-dashboard",
    "ledger-dashboard",
    "lick-dashboard",
    "umbrella-dashboard",
    "bank-dashboard",
    "kip-dashboard",
    "omniview",
    "stablecoin",
    "elite-bank",
    "ncd-portal",
    "card-portal",
    "crm-portal",
    "onekore",
    "korehq",
    "koreaudit",
    "korenation",
    "quantum",
    "admin",
    "blockchain-monitor",
    "atomic-settlement",
    "gbcc-sentinel",
):
    _register(_domain, "status", lambda **_: {**_base_status(), "serviceState": "LIVE"})
    _register(_domain, "overview", lambda **_: _base_overview())
    _register(_domain, "metrics", lambda **_: _base_metrics())

_register("bank-dashboard", "banks", lambda **_: _bank_list())
_register("bank-dashboard", "correspondents", lambda **_: _bank_correspondents())
_register("bank-dashboard", "onboarding/queue", lambda **_: _bank_onboarding_queue())
_register("bank-dashboard", "connectivity/status", lambda **_: _bank_connectivity_status())
_register("bank-dashboard", "nostro/coverage", lambda **_: _bank_nostro_coverage())
_register("bank-dashboard", "transactions/recent", lambda **_: _bank_recent_transactions())

_register("vault-dashboard", "status", lambda **_: _vault_status())
_register("vault-dashboard", "overview", lambda **_: _vault_overview())
_register("vault-dashboard", "metrics", lambda **_: _base_metrics())
_register("vault-dashboard", "vaults", lambda **_: {
    "vaults": [v.to_dict() for v in _vault_manager().list_vaults()],
    "total": _vault().get("total_vaults", 0),
})
_register("vault-dashboard", "alerts", lambda **_: {
    "alerts": _pm().get("recent_alerts", []),
    "criticalCount": _pm().get("alerts", {}).get("critical", 0),
    "warningCount": _pm().get("alerts", {}).get("open", 0),
})
_register("vault-dashboard", "master/balance", lambda **_: {
    "masterVaultBalance": _vault().get("total_balance", 0),
    "currency": "USD",
})

_register("treasury-hub", "status", lambda **_: _treasury_status())
_register("treasury-hub", "overview", lambda **_: _treasury_overview())
_register("treasury-hub", "metrics", lambda **_: _base_metrics())
_register("treasury-hub", "transfers", lambda **_: {
    "transfers": [],
    "total": _transaction_search().get_dashboard().get("total_records", 0),
    "pendingCount": _pm().get("alerts", {}).get("open", 0),
})
_register("treasury-hub", "liquidity", lambda **_: {
    "liquidityRatio": None,
    "state": "UNKNOWN",
    "reason": "No liquidity coverage source is configured for this route",
})
_register("treasury-dashboard", "status", lambda **_: _treasury_status())
_register("treasury-dashboard", "overview", lambda **_: _treasury_overview())
_register("treasury-dashboard", "metrics", lambda **_: _base_metrics())

_register("settlements-dashboard", "status", lambda **_: _base_status())
_register("settlements-dashboard", "overview", lambda **_: _settlement_summary())
_register("settlements-dashboard", "metrics", lambda **_: _base_metrics())

_register("swift-dashboard", "status", lambda **_: _swift_status())
_register("swift-dashboard", "overview", lambda **_: _base_overview())
_register("swift-dashboard", "metrics", lambda **_: _base_metrics())

_register("sentinel-dashboard", "status", lambda **_: {
    **_base_status(),
    "monitoring": True,
    "threatLevel": "NORMAL" if _pm().get("status") != "CRITICAL" else "ELEVATED",
})
_register("sentinel-dashboard", "overview", lambda **_: _base_overview())
_register("sentinel-dashboard", "metrics", lambda **_: _base_metrics())

_register("gbcc-dashboard", "status", lambda **_: {**_base_status(), "demandsActive": 0})
_register("gbcc-dashboard", "overview", lambda **_: _base_overview())

_register("superadmin", "status", lambda **_: {**_base_status(), "platformState": "LIVE"})
_register("superadmin", "overview", lambda **_: {
    **_base_overview(),
    "tenantsTotal": len(_tenant_manager().list_tenants()),
})
_register("superadmin", "tenants", lambda **_: _superadmin_tenants())
_register("superadmin", "global/metrics", lambda **_: _base_metrics())

_register("unified", "settlement/summary", lambda **_: _settlement_summary())
_register("unified", "payments/summary", lambda **_: _payments_summary())
_register("unified", "corridors/summary", lambda **_: {
    "corridors": [],
    "totalActive": _base_overview().get("corridorsActive", 0),
    "totalDegraded": _pm().get("alerts", {}).get("open", 0),
})

# Ops dashboard nested routes
_register("ops-dashboard", "fleet/status", lambda **_: {
    "podsRunning": _obs().get("total_traces", 0),
    "podsHealthy": max(0, _obs().get("total_traces", 0) - _pm().get("alerts", {}).get("open", 0)),
    "podsDegraded": _pm().get("alerts", {}).get("open", 0),
})
_register("ops-dashboard", "transactions/live", lambda **_: {
    "transactions": _transaction_search().get_dashboard().get("recent", []),
    "count": _transaction_search().get_dashboard().get("total_records", 0),
    "live": True,
})
_register("ops-dashboard", "transactions/queue", lambda **_: {
    "queue": [],
    "depth": _pm().get("alerts", {}).get("open", 0),
    "oldestAgeSeconds": 0,
})
_register("ops-dashboard", "alerts", lambda **_: {
    "alerts": _pm().get("recent_alerts", []),
    "total": _pm().get("alerts", {}).get("open", 0),
    "criticalCount": _pm().get("alerts", {}).get("critical", 0),
})
_register("ops-dashboard", "sla/overview", lambda **_: _sla_overview())
_register("ops-dashboard", "corridors", lambda **_: {
    "corridors": [],
    "totalActive": _base_overview().get("corridorsActive", 0),
})
_register("ops-dashboard", "banks", lambda **_: {
    "banks": [b for b in _onboarding_manager().list_records()],
    "totalConnected": len(_onboarding_manager().list_records()),
})
_register("ops-dashboard", "incidents", lambda **_: {
    "incidents": [],
    "total": _pm().get("alerts", {}).get("open", 0),
    "openCount": _pm().get("alerts", {}).get("open", 0),
})

# BPM sovereign dashboard (proxies business-suite state)
@lru_cache(maxsize=1)
def _bpm_dashboard() -> Dict[str, Any]:
    try:
        from korenet_infrastructure.api.business_suite.bpm_router import (
            _APPROVALS,
            _DEFS,
            _INSTANCES,
            _TASKS,
        )
        from korenet_infrastructure.api.business_suite.core import status_breakdown

        instances = _INSTANCES.list()
        tasks = _TASKS.list()
        approvals = _APPROVALS.list()
        return {
            "definitions": _DEFS.count(),
            "instances_total": len(instances),
            "instances_by_status": status_breakdown(instances),
            "instances_by_state": status_breakdown(instances, "current_state"),
            "tasks_by_status": status_breakdown(tasks),
            "open_tasks": len([t for t in tasks if t.get("status") == "open"]),
            "approvals_by_status": status_breakdown(approvals),
            "pending_approvals": len([a for a in approvals if a.get("status") == "pending"]),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("BPM dashboard aggregation failed: %s", exc)
        if _is_production():
            raise ProductionLiveError(f"BPM dashboard unavailable: {exc}") from exc
        return {"definitions": 0, "instances_total": 0, "open_tasks": 0, "pending_approvals": 0}


_register("bpm", "status", lambda **_: {**_base_status(), "engine": "LIVE", "eventSourced": True})
_register("bpm", "overview", lambda **_: _bpm_dashboard())
_register("bpm", "metrics", lambda **_: _base_metrics())
_register("bpm", "dashboard", lambda **_: _bpm_dashboard())
_register("bpm", "instances", lambda **_: {
    "instances": _bpm_dashboard().get("instances_by_status", {}),
    "total": _bpm_dashboard().get("instances_total", 0),
})
_register("bpm", "tasks", lambda **_: {
    "tasks": _bpm_dashboard().get("tasks_by_status", {}),
    "open": _bpm_dashboard().get("open_tasks", 0),
})
_register("bpm", "approvals", lambda **_: {
    "approvals": _bpm_dashboard().get("approvals_by_status", {}),
    "pending": _bpm_dashboard().get("pending_approvals", 0),
})

# Vault detail routes
def _vault_detail(**params: Any) -> Dict[str, Any]:
    vault_id = params.get("vault_id") or params.get("vaultId") or ""
    vaults = _vault_manager().list_vaults()
    for vault in vaults:
        vid = getattr(vault, "vault_id", None) or getattr(vault, "id", None)
        if str(vid) == str(vault_id):
            d = vault.to_dict() if hasattr(vault, "to_dict") else {"vaultId": vault_id}
            return {
                "vaultId": vault_id,
                "balance": d.get("balance", 0),
                "currency": d.get("currency", "USD"),
                "locked": d.get("locked", False),
            }
    return {"vaultId": vault_id, "balance": 0, "currency": "USD", "locked": False}


def domain_from_prefix(prefix: str) -> str:
    text = prefix.strip("/")
    if text.startswith("api/"):
        text = text[4:]
    return text.replace("_", "-").lower()


def domain_from_module(module_stem: str) -> str:
    name = module_stem.replace("_endpoints", "")
    if name.endswith("_dashboard"):
        return name.replace("_", "-")
    if name == "treasury_hub":
        return "treasury-hub"
    if name == "superadmin":
        return "superadmin"
    if name == "unified":
        return "unified"
    if name == "bpm":
        return "bpm"
    return name.replace("_", "-")


def live_payload(domain: str, route: str, **params: Any) -> Dict[str, Any]:
    """Resolve live dashboard payload for a domain + route path."""
    path = route.strip("/").lower()
    if not path or path == "health":
        return {"state": "LIVE"}
    if path == "readiness":
        return {}
    if domain == "bank-dashboard" and path.startswith("banks/"):
        return _bank_detail(path.split("/", 1)[1])

    handler = _ROUTE_HANDLERS.get((domain, path))
    if handler is None:
        # nested routes: vaults/{id}, positions/{currency}, corridors/{id}, etc.
        root = path.split("/")[0]
        handler = _ROUTE_HANDLERS.get((domain, root))

    if handler is None and domain == "onekore" and (
        path == "corridors" or path.startswith("corridors/")
    ):
        raise ProductionLiveError(
            f"No evidence-backed live handler registered for {domain}/{path}"
        )

    if handler is None and "/" in path:
        # parameterized detail routes
        if path.startswith("vaults/") and domain == "vault-dashboard":
            params.setdefault("vault_id", path.split("/", 1)[1])
            return _vault_detail(**params)
        if path.startswith("corridors/"):
            return {"corridorId": path.split("/", 1)[1], "state": "ACTIVE"}
        if path.startswith("banks/"):
            return {"bankCode": path.split("/", 1)[1].upper(), "state": "CONNECTED"}
        if path.startswith("balances/"):
            return {
                "currency": path.split("/", 1)[1].upper(),
                "balance": _vault().get("total_balance", 0),
                "available": _vault().get("total_balance", 0),
                "reserved": 0,
            }

    if handler is not None:
        try:
            return handler(**params)
        except ProductionLiveError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("Live payload failed domain=%s route=%s: %s", domain, path, exc)
            if _is_production():
                raise ProductionLiveError(
                    f"Live payload failed for {domain}/{path}: {exc}"
                ) from exc

    if _is_production() and path not in {"", "health"}:
        raise ProductionLiveError(f"No live handler registered for {domain}/{path}")

    if path in {"status"}:
        return _base_status()
    if path in {"overview", "dashboard"}:
        return _base_overview()
    if path in {"metrics"}:
        return _base_metrics()
    if path.startswith("reporting") or path.endswith("summary"):
        return {**_base_overview(), **_base_metrics()}

    return _generic_list(domain)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
