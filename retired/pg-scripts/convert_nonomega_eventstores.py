"""Mechanical SQL event-store wiring for reviewed KorePay/Tenant Platform owners."""

import ast
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    backend = (root / "services/shared/sql_event_store.py").read_text()
    plans = []
    owners = (
        ("korepay", "PayError", "pay_events"),
        ("tenant-platform", "TenantError", "tenant_events"),
        ("korebilling", "BillingDomainError", "billing_events"),
        ("korechain-settlement", "ChainError", "chain_events"),
        ("korecollateral", "CollateralError", "collateral_events"),
        ("korecollect", "CollectError", "collect_events"),
        ("korecustody", "CustodyError", "custody_events"),
        ("korefees", "FeeDomainError", "fees_events"),
        ("korefx-treasury", "FxError", "fx_events"),
        ("koregl", "GlError", "gl_events"),
        ("koreinsure", "InsureError", "insure_events"),
        ("korelend-platform", "LendError", "banking_events"),
        ("korelimit", "LimitDomainError", "limit_events"),
        ("korepricing", "PricingDomainError", "pricing_events"),
        ("korerecon", "ReconDomainError", "recon_events"),
        ("korereg", "RegError", "reg_events"),
        ("koretax", "TaxDomainError", "tax_events"),
        ("sars-efiling", "EfilingDomainError", "efiling_events"),
        ("korebank-ledger", "LedgerError", "bankledger_events"),
        ("korecard-issuing", "CardError", "card_events"),
        ("koreid-platform", "IdentityError", "identity_events"),
        ("koretradex-platform", "TradeError", "trade_events"),
    )
    for service, error, table in owners:
        directory = root / "services" / service
        store_path = directory / "store.py"
        source = store_path.read_text(encoding="utf-8")
        if "class EventStore(SqlEventStore)" in source:
            plans.append((directory / "sql_event_store.py", backend))
            continue
        tree = ast.parse(source)
        owner = next(
            node
            for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "EventStore"
        )
        methods = {
            node.name for node in owner.body if isinstance(node, ast.FunctionDef)
        }
        supported = {
            "__init__",
            "_init_pg",
            "append",
            "load",
            "all_ids",
            "_persist_pg",
            "index_slug",
            "id_for_slug",
            "slug_taken",
        }
        if service == "korebank-ledger":
            supported.add("assert_ready")
        if service == "korecard-issuing":
            supported.add("_load_pg")
        if service == "koreid-platform":
            supported.add("all_streams")
        if service == "koretradex-platform":
            supported.update({"durable", "backend", "_load_pg", "_all_ids_pg"})
        if not methods <= supported:
            raise ValueError(
                f"Unreviewed event-store methods in {service}: {methods - supported}"
            )
        lines = source.splitlines(keepends=True)
        replacement = (
            "class EventStore(SqlEventStore):\n"
            "    def __init__(self) -> None:\n"
            f"        super().__init__(SERVICE, DomainEvent, {error}, ConcurrencyError, emit_error)\n"
        )
        if service == "koreid-platform":
            replacement = replacement.replace(
                "ConcurrencyError, emit_error)", "ConcurrencyError, _emit_error)"
            )
            replacement += "\n    def all_streams(self):\n        return {identity: self.load(identity) for identity in self.all_ids()}\n"
        if service == "koretradex-platform":
            replacement = """class EventStore(SqlEventStore):
    def __init__(self) -> None:
        required = os.getenv("KORETRADEX_REQUIRE_PERSISTENCE", "false").lower() == "true"
        if required and not os.getenv("KORENET_SQL_CONNECTION_STRING", "").strip():
            emit_error("infrastructure", "SQL_CONFIG_MISSING", "SQL persistence required", correlation_id="startup", severity="CRITICAL")
            raise RuntimeError("KoreTradeX durable persistence is required but not configured")
        super().__init__(SERVICE, DomainEvent, TradeError, ConcurrencyError, emit_error)

    @property
    def durable(self) -> bool:
        return bool(self._dsn)

    @property
    def backend(self) -> str:
        return "sqlserver" if self.durable else "memory"

    def _decode(self, envelope):
        return event_from_envelope(envelope)
"""
        if service == "korebank-ledger":
            replacement = """class EventStore(SqlEventStore):
    def __init__(self, *, memory: bool = False) -> None:
        if not os.getenv("KORENET_SQL_CONNECTION_STRING", "").strip() and not memory:
            raise RuntimeError("SQL Server configuration is required; memory mode is test-only and explicit")
        super().__init__(SERVICE, DomainEvent, LedgerError, ConcurrencyError, emit_error)

    def _decode(self, envelope):
        return decode_event(envelope)

    def assert_ready(self) -> None:
        if self._dsn:
            from contextlib import closing
            with closing(self._connect()) as connection:
                connection.execute("SELECT TOP (0) aggregate_id,version FROM dbo.bankledger_events").fetchall()

    def append(self, aggregate_id, expected_version, events):
        if len({event.event_id for event in events}) != len(events):
            raise LedgerError("Duplicate event IDs in append")
        try:
            return super().append(aggregate_id, expected_version, events)
        except ConcurrencyError:
            raise
        except LedgerError as error:
            if self._dsn and str(error) == "SQL event append failed":
                raise RuntimeError("SQL append outcome unknown; reconcile event IDs before retry") from error
            raise
"""
        source = (
            "".join(lines[: owner.lineno - 1])
            + replacement
            + "".join(lines[owner.end_lineno :])
        )
        source = source.replace(
            "from domain import",
            "from sql_event_store import SqlEventStore\n\nfrom domain import",
            1,
        )
        source = source.replace("PostgreSQL", "SQL Server").replace(
            "KORENET_PG_CONNECTION_STRING", "KORENET_SQL_CONNECTION_STRING"
        )
        ast.parse(source)
        plans.extend(
            [(store_path, source), (directory / "sql_event_store.py", backend)]
        )
        requirements = (
            (directory / "requirements.txt")
            .read_text(encoding="utf-8")
            .replace("psycopg[binary]==3.2.3", "pyodbc==5.2.0")
        )
        if "psycopg" in requirements or "pyodbc==5.2.0" not in requirements:
            raise ValueError(f"Unreviewed dependency in {service}")
        plans.append((directory / "requirements.txt", requirements))
        docker = (
            (directory / "Dockerfile")
            .read_text(encoding="utf-8")
            .replace("FROM python:3.11-slim", "FROM python:3.11-slim-bookworm")
        )
        setup = (
            "ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/packages-microsoft-prod.deb\n"
            "RUN dpkg -i /tmp/packages-microsoft-prod.deb \\\n"
            "    && apt-get update \\\n"
            "    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc \\\n"
            "    && rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb\n"
        )
        docker = docker.replace("WORKDIR /app", setup + "WORKDIR /app", 1)
        docker = docker.replace(
            "ARG CACHEBUST",
            f"COPY {service}/sql_event_store.py /app/sql_event_store.py\nARG CACHEBUST",
            1,
        )
        plans.append((directory / "Dockerfile", docker))
        manifest = (
            (directory / "k8s.yaml")
            .read_text(encoding="utf-8")
            .replace("PostgreSQL", "SQL Server")
        )
        manifest = manifest.replace(
            "KORENET_PG_CONNECTION_STRING", "KORENET_SQL_CONNECTION_STRING"
        )
        manifest = manifest.replace(
            "key: pgConnectionString\n                  optional: true",
            "key: sqlConnectionString\n                  optional: false",
        )
        plans.append((directory / "k8s.yaml", manifest))
        ddl = f"""SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.{table}', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.{table} (
        aggregate_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        version int NOT NULL CHECK (version > 0),
        event_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL UNIQUE,
        event_type nvarchar(256) NOT NULL,
        correlation_id nvarchar(128) NOT NULL,
        occurred_at datetimeoffset(7) NOT NULL,
        envelope nvarchar(max) NOT NULL CHECK (ISJSON(envelope)=1),
        slug nvarchar(64) COLLATE Latin1_General_100_BIN2 NULL,
        PRIMARY KEY (aggregate_id,version)
    );
    CREATE UNIQUE INDEX ix_{table}_slug ON dbo.{table}(slug) WHERE slug IS NOT NULL;
END;
COMMIT TRANSACTION;
"""
        plans.append((directory / "sql" / "001_events.sql", ddl))
    for path, content in plans:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    print(
        f"Converted/refreshed {len(owners)} reviewed event-store owners; no production data changed."
    )


if __name__ == "__main__":
    main()
