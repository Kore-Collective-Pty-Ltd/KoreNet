#!/usr/bin/env python3
"""
OmniView Universal Visibility - Python Analytics Helper
Version: 7.7.77.7

This module provides analytics and data processing capabilities for the
OmniView Universal Visibility Pipeline.
"""

import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

import pandas as pd
import structlog
from dotenv import load_dotenv
from sqlalchemy import bindparam, create_engine, text

load_dotenv()

structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


# Postgres is retired — Azure SQL / SQL Server only. Connection-string
# resolution mirrors Scripts/_sql_env.py: first non-empty wins.
_SQL_CONN_VARS = (
    "OMNIVIEW_DB_CONNECTION",  # service-specific override stays first
    "KORENET_SQL_CONNECTION_STRING",
    "SQL_CONNECTION_STRING",
    "ConnectionStrings__SqlConnection",
    "ConnectionStrings__FabricSqlDb",
    "ConnectionStrings__KoreNetDb",
)


def _resolve_connection_string() -> Optional[str]:
    """Resolve an Azure SQL connection string, fail-closed.

    ``OMNIVIEW_DB_CONNECTION`` is honoured first (it may carry either an
    ADO/ODBC connstring or a ``mssql+pyodbc://`` SQLAlchemy URL), then the
    shared KoreNet SQL env names, then ``SQL_SERVER`` + ``SQL_DATABASE``.
    ``postgres://`` / ``postgresql://`` values are rejected.
    """
    for var in _SQL_CONN_VARS:
        value = (os.environ.get(var) or "").strip()
        if value:
            return value

    server = (os.environ.get("SQL_SERVER") or "").strip()
    database = (os.environ.get("SQL_DATABASE") or "").strip()
    if server and database:
        parts = [f"Server={server}", f"Database={database}"]
        user = (
            os.environ.get("SQL_USER") or os.environ.get("SQL_USERNAME") or ""
        ).strip()
        password = (os.environ.get("SQL_PASSWORD") or "").strip()
        if user:
            parts.append(f"User Id={user}")
        if password:
            parts.append(f"Password={password}")
        parts.append("Encrypt=yes")
        return ";".join(parts)
    return None


def _mssql_engine_url(conn_str: str) -> str:
    """Normalise a resolved connstring into a ``mssql+pyodbc://`` URL."""
    if conn_str.lower().startswith(("postgres://", "postgresql://")):
        raise RuntimeError(
            "Postgres is retired: refusing postgresql:// connection string. "
            "Set a SQL Server / Azure SQL connstring instead."
        )
    if conn_str.lower().startswith("mssql"):
        return conn_str  # already a SQLAlchemy URL
    return "mssql+pyodbc:///?odbc_connect=" + quote_plus(conn_str)


def _json_or_csv_items(raw: Any) -> List[str]:
    """Parse a List<string> column (EF Core JSON, or legacy CSV) into items."""
    if raw is None:
        return []
    text_val = str(raw).strip()
    if not text_val:
        return []
    if text_val.startswith("["):
        try:
            return [str(item) for item in json.loads(text_val) if item]
        except (ValueError, TypeError):
            pass
    return [item.strip() for item in text_val.split(",") if item.strip()]


@dataclass
class TransactionSummary:
    """Summary statistics for a set of transactions."""

    total_count: int = 0
    total_inbound_amount: Decimal = Decimal("0")
    total_outbound_amount: Decimal = Decimal("0")
    visible_count: int = 0
    dependable_count: int = 0
    available_count: int = 0
    spendable_count: int = 0
    unique_accounts: int = 0
    unique_currencies: List[str] = field(default_factory=list)
    date_range_start: Optional[datetime] = None
    date_range_end: Optional[datetime] = None
    source_systems: List[str] = field(default_factory=list)


@dataclass
class AccountBalance:
    """Balance information for an account."""

    account_id: str
    visible_balance: Decimal = Decimal("0")
    dependable_balance: Decimal = Decimal("0")
    available_balance: Decimal = Decimal("0")
    spendable_balance: Decimal = Decimal("0")
    currency: str = "USD"
    last_updated: Optional[datetime] = None


class OmniViewAnalytics:
    """Analytics engine for OmniView transaction data."""

    def __init__(self, connection_string: Optional[str] = None):
        """Initialize the analytics engine (Azure SQL / SQL Server only)."""
        self.connection_string = connection_string or _resolve_connection_string()
        self.engine = None
        if self.connection_string:
            self.engine = create_engine(_mssql_engine_url(self.connection_string))
        logger.info("OmniView Analytics initialized", version="7.7.77.7")

    def get_transaction_summary(
        self,
        date_from: datetime,
        date_to: datetime,
        account_filter: Optional[List[str]] = None,
    ) -> TransactionSummary:
        """Get summary statistics for transactions in a date range."""
        logger.info(
            "Generating transaction summary",
            date_from=date_from.isoformat(),
            date_to=date_to.isoformat(),
        )

        summary = TransactionSummary()
        summary.date_range_start = date_from
        summary.date_range_end = date_to

        if not self.engine:
            logger.warning("No database connection, returning empty summary")
            return summary

        try:
            query = text(
                """
                SELECT
                    COUNT(*) as total_count,
                    SUM(CASE WHEN direction = 'Inbound' THEN amount ELSE 0 END) as total_inbound,
                    SUM(CASE WHEN direction = 'Outbound' THEN amount ELSE 0 END) as total_outbound,
                    SUM(CASE WHEN visibility_state >= 1 THEN 1 ELSE 0 END) as visible_count,
                    SUM(CASE WHEN visibility_state >= 2 THEN 1 ELSE 0 END) as dependable_count,
                    SUM(CASE WHEN visibility_state >= 3 THEN 1 ELSE 0 END) as available_count,
                    SUM(CASE WHEN visibility_state >= 4 THEN 1 ELSE 0 END) as spendable_count,
                    COUNT(DISTINCT COALESCE(sender_account_id, receiver_account_id)) as unique_accounts
                FROM omniview_transactions
                WHERE created_at >= :date_from AND created_at <= :date_to
            """
            )

            # List<string> columns (EF Core JSON) can't be aggregated inline —
            # unnest via OPENJSON in a second pass over the same window.
            list_query = text(
                """
                SELECT DISTINCT ss.value AS item
                FROM omniview_transactions t
                CROSS APPLY OPENJSON(
                    CASE WHEN ISJSON(t.source_systems) = 1
                         THEN t.source_systems ELSE N'[]' END
                ) ss
                WHERE t.created_at >= :date_from AND t.created_at <= :date_to
            """
            )
            currency_query = text(
                """
                SELECT DISTINCT currency
                FROM omniview_transactions
                WHERE created_at >= :date_from AND created_at <= :date_to
            """
            )

            with self.engine.connect() as conn:
                result = conn.execute(
                    query, {"date_from": date_from, "date_to": date_to}
                )
                row = result.fetchone()

                if row:
                    summary.total_count = row.total_count or 0
                    summary.total_inbound_amount = Decimal(str(row.total_inbound or 0))
                    summary.total_outbound_amount = Decimal(
                        str(row.total_outbound or 0)
                    )
                    summary.visible_count = row.visible_count or 0
                    summary.dependable_count = row.dependable_count or 0
                    summary.available_count = row.available_count or 0
                    summary.spendable_count = row.spendable_count or 0
                    summary.unique_accounts = row.unique_accounts or 0

                summary.unique_currencies = sorted(
                    str(r.currency)
                    for r in conn.execute(
                        currency_query, {"date_from": date_from, "date_to": date_to}
                    )
                    if r.currency
                )
                summary.source_systems = sorted(
                    str(r.item)
                    for r in conn.execute(
                        list_query, {"date_from": date_from, "date_to": date_to}
                    )
                    if r.item
                )

        except Exception as e:
            logger.error("Failed to get transaction summary", error=str(e))

        return summary

    def get_account_balances(
        self, account_ids: List[str], as_of_date: Optional[datetime] = None
    ) -> Dict[str, AccountBalance]:
        """Get balance information for specified accounts."""
        logger.info(
            "Getting account balances",
            account_count=len(account_ids),
            as_of_date=as_of_date.isoformat() if as_of_date else "now",
        )

        balances = {}
        as_of = as_of_date or datetime.now(timezone.utc)

        if not self.engine:
            logger.warning("No database connection, returning empty balances")
            return balances

        try:
            for account_id in account_ids:
                query = text(
                    """
                    SELECT
                        SUM(CASE
                            WHEN direction = 'Inbound' AND visibility_state >= 1 THEN amount
                            WHEN direction = 'Outbound' AND visibility_state >= 1 THEN -amount
                            ELSE 0
                        END) as visible_balance,
                        SUM(CASE
                            WHEN direction = 'Inbound' AND visibility_state >= 2 THEN amount
                            WHEN direction = 'Outbound' AND visibility_state >= 2 THEN -amount
                            ELSE 0
                        END) as dependable_balance,
                        SUM(CASE
                            WHEN direction = 'Inbound' AND visibility_state >= 3 THEN amount
                            WHEN direction = 'Outbound' AND visibility_state >= 3 THEN -amount
                            ELSE 0
                        END) as available_balance,
                        SUM(CASE
                            WHEN direction = 'Inbound' AND visibility_state >= 4 THEN amount
                            WHEN direction = 'Outbound' AND visibility_state >= 4 THEN -amount
                            ELSE 0
                        END) as spendable_balance,
                        MAX(currency) as currency
                    FROM omniview_transactions
                    WHERE (sender_account_id = :account_id OR receiver_account_id = :account_id)
                    AND created_at <= :as_of_date
                """
                )

                with self.engine.connect() as conn:
                    result = conn.execute(
                        query, {"account_id": account_id, "as_of_date": as_of}
                    )
                    row = result.fetchone()

                    if row:
                        balances[account_id] = AccountBalance(
                            account_id=account_id,
                            visible_balance=Decimal(str(row.visible_balance or 0)),
                            dependable_balance=Decimal(
                                str(row.dependable_balance or 0)
                            ),
                            available_balance=Decimal(str(row.available_balance or 0)),
                            spendable_balance=Decimal(str(row.spendable_balance or 0)),
                            currency=row.currency or "USD",
                            last_updated=as_of,
                        )

        except Exception as e:
            logger.error("Failed to get account balances", error=str(e))

        return balances

    def get_visibility_distribution(
        self, date_from: datetime, date_to: datetime
    ) -> Dict[str, int]:
        """Get distribution of transactions by visibility state."""
        logger.info(
            "Getting visibility distribution",
            date_from=date_from.isoformat(),
            date_to=date_to.isoformat(),
        )

        distribution = {
            "not_visible": 0,
            "visible": 0,
            "dependable": 0,
            "available": 0,
            "spendable": 0,
        }

        if not self.engine:
            return distribution

        try:
            query = text(
                """
                SELECT
                    visibility_state,
                    COUNT(*) as count
                FROM omniview_transactions
                WHERE created_at >= :date_from AND created_at <= :date_to
                GROUP BY visibility_state
            """
            )

            with self.engine.connect() as conn:
                result = conn.execute(
                    query, {"date_from": date_from, "date_to": date_to}
                )

                state_map = {
                    0: "not_visible",
                    1: "visible",
                    2: "dependable",
                    3: "available",
                    4: "spendable",
                }

                for row in result:
                    state_name = state_map.get(row.visibility_state, "unknown")
                    distribution[state_name] = row.count

        except Exception as e:
            logger.error("Failed to get visibility distribution", error=str(e))

        return distribution

    def get_source_system_breakdown(
        self, date_from: datetime, date_to: datetime
    ) -> Dict[str, Dict[str, Any]]:
        """Get breakdown of transactions by source system."""
        logger.info(
            "Getting source system breakdown",
            date_from=date_from.isoformat(),
            date_to=date_to.isoformat(),
        )

        breakdown = {}

        if not self.engine:
            return breakdown

        try:
            query = text(
                """
                SELECT
                    ss.value AS source_system,
                    COUNT(*) AS transaction_count,
                    SUM(t.amount) AS total_amount,
                    AVG(CAST(t.amount AS float)) AS avg_amount
                FROM omniview_transactions t
                CROSS APPLY OPENJSON(
                    CASE WHEN ISJSON(t.source_systems) = 1
                         THEN t.source_systems ELSE N'[]' END
                ) ss
                WHERE t.created_at >= :date_from AND t.created_at <= :date_to
                GROUP BY ss.value
                ORDER BY transaction_count DESC
            """
            )

            with self.engine.connect() as conn:
                result = conn.execute(
                    query, {"date_from": date_from, "date_to": date_to}
                )

                for row in result:
                    breakdown[row.source_system] = {
                        "transaction_count": row.transaction_count,
                        "total_amount": float(row.total_amount or 0),
                        "average_amount": float(row.avg_amount or 0),
                    }

        except Exception as e:
            logger.error("Failed to get source system breakdown", error=str(e))

        return breakdown

    def detect_conflicts(
        self, date_from: datetime, date_to: datetime
    ) -> List[Dict[str, Any]]:
        """Detect transactions with source conflicts."""
        logger.info(
            "Detecting source conflicts",
            date_from=date_from.isoformat(),
            date_to=date_to.isoformat(),
        )

        conflicts = []

        if not self.engine:
            return conflicts

        try:
            query = text(
                """
                SELECT
                    transaction_id,
                    uetr,
                    kore_id,
                    amount,
                    currency,
                    source_systems,
                    source_conflicts
                FROM omniview_transactions
                WHERE created_at >= :date_from AND created_at <= :date_to
                AND ISJSON(source_conflicts) = 1
                AND (SELECT COUNT(*) FROM OPENJSON(source_conflicts)) > 0
                ORDER BY created_at DESC
            """
            )

            with self.engine.connect() as conn:
                result = conn.execute(
                    query, {"date_from": date_from, "date_to": date_to}
                )

                for row in result:
                    conflicts.append(
                        {
                            "transaction_id": row.transaction_id,
                            "uetr": row.uetr,
                            "kore_id": row.kore_id,
                            "amount": float(row.amount),
                            "currency": row.currency,
                            "source_systems": _json_or_csv_items(row.source_systems),
                            "conflicts": _json_or_csv_items(row.source_conflicts),
                        }
                    )

        except Exception as e:
            logger.error("Failed to detect conflicts", error=str(e))

        return conflicts

    def export_to_dataframe(
        self,
        date_from: datetime,
        date_to: datetime,
        account_filter: Optional[List[str]] = None,
    ) -> pd.DataFrame:
        """Export transactions to a pandas DataFrame for analysis."""
        logger.info(
            "Exporting transactions to DataFrame",
            date_from=date_from.isoformat(),
            date_to=date_to.isoformat(),
        )

        if not self.engine:
            return pd.DataFrame()

        try:
            stmt = text(
                """
                SELECT *
                FROM omniview_transactions
                WHERE created_at >= :date_from AND created_at <= :date_to
            """
            )

            stmt = text(query)
            params = {"date_from": date_from, "date_to": date_to}

            if account_filter:
                stmt = text(
                    str(stmt)
                    + """
                AND (sender_account_id IN :accounts OR receiver_account_id IN :accounts)
                """
                ).bindparams(bindparam("accounts", expanding=True))
                params["accounts"] = account_filter

            df = pd.read_sql(stmt, self.engine, params=params)
            logger.info("Exported transactions to DataFrame", row_count=len(df))
            return df

        except Exception as e:
            logger.error("Failed to export to DataFrame", error=str(e))
            return pd.DataFrame()


def main():
    """Main entry point for CLI usage."""
    import argparse

    parser = argparse.ArgumentParser(description="OmniView Analytics CLI")
    parser.add_argument("--date-from", type=str, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--date-to", type=str, help="End date (YYYY-MM-DD)")
    parser.add_argument(
        "--action",
        type=str,
        choices=["summary", "balances", "distribution", "conflicts"],
        default="summary",
        help="Action to perform",
    )
    parser.add_argument("--accounts", type=str, nargs="+", help="Account IDs to filter")
    parser.add_argument("--output", type=str, help="Output file path")

    args = parser.parse_args()

    date_from = (
        datetime.fromisoformat(args.date_from)
        if args.date_from
        else datetime.now(timezone.utc) - timedelta(days=30)
    )
    date_to = (
        datetime.fromisoformat(args.date_to)
        if args.date_to
        else datetime.now(timezone.utc)
    )

    analytics = OmniViewAnalytics()

    if args.action == "summary":
        summary = analytics.get_transaction_summary(date_from, date_to, args.accounts)
        print(
            json.dumps(
                {
                    "total_count": summary.total_count,
                    "total_inbound_amount": str(summary.total_inbound_amount),
                    "total_outbound_amount": str(summary.total_outbound_amount),
                    "visible_count": summary.visible_count,
                    "dependable_count": summary.dependable_count,
                    "available_count": summary.available_count,
                    "spendable_count": summary.spendable_count,
                    "unique_accounts": summary.unique_accounts,
                },
                indent=2,
            )
        )

    elif args.action == "balances" and args.accounts:
        balances = analytics.get_account_balances(args.accounts)
        result = {}
        for account_id, balance in balances.items():
            result[account_id] = {
                "visible_balance": str(balance.visible_balance),
                "dependable_balance": str(balance.dependable_balance),
                "available_balance": str(balance.available_balance),
                "spendable_balance": str(balance.spendable_balance),
                "currency": balance.currency,
            }
        print(json.dumps(result, indent=2))

    elif args.action == "distribution":
        distribution = analytics.get_visibility_distribution(date_from, date_to)
        print(json.dumps(distribution, indent=2))

    elif args.action == "conflicts":
        conflicts = analytics.detect_conflicts(date_from, date_to)
        print(json.dumps(conflicts, indent=2))


if __name__ == "__main__":
    main()
