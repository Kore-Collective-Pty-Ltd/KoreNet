"""Scheduled bank ledger / settlement puller.

Run as a one-shot job (CronJob entrypoint):

    python -m korenet_infrastructure.banking_rails.ledger_puller

Pulls statements from every configured bank (``BANK_LEDGER_ACCOUNTS`` env, a JSON
map of BIC -> account) and ingests their ledger/settlement events in parallel via
``RailDispatcher.pull_and_ingest_all``. Banks without statement retrieval wired
are skipped explicitly (fail-closed, never silent). Emits a structured JSON
summary to stdout.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
from datetime import datetime, timedelta, timezone


def _configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            '{"level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}'
        )
    )
    root = logging.getLogger("korenet.banking_rails")
    root.setLevel(logging.INFO)
    root.handlers.clear()
    root.addHandler(handler)


def _hydrate_secret_files(directory: str | None = None) -> list[str]:
    """Load bank API credentials from a CSI-mounted secrets directory into env.

    The Secret Store CSI driver mounts each Key Vault secret as a file named by
    its ``objectAlias`` (set to the exact env var name, e.g. ``FNB_CLIENT_ID``).
    CSI-synced k8s Secrets are ephemeral for CronJob pods, so we read the mounted
    files directly. Existing env vars take precedence (never overwritten).

    Returns the list of env var names hydrated (for the run summary). Never
    raises — a missing mount dir simply yields nothing (fail-closed: connectors
    then skip for missing creds).
    """
    directory = directory or os.environ.get("BANK_SECRETS_DIR", "/mnt/bank-secrets")
    # Placeholder values used to pre-create Key Vault secrets so the CSI mount
    # succeeds before real credentials are supplied. Treated as "unset" so the
    # connectors fail-closed (skip) until a real value replaces the placeholder.
    sentinels = {"", "REPLACE_ME", "PENDING", "CHANGEME", "TBD"}
    hydrated: list[str] = []
    pending: dict[str, str] = {}
    try:
        if not os.path.isdir(directory):
            return hydrated
        for name in os.listdir(directory):
            path = os.path.join(directory, name)
            if not os.path.isfile(path):
                continue
            env_name = name.strip()  # CSI file name == objectAlias == env var name
            if not env_name or (env_name in os.environ and os.environ[env_name]):
                continue
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    value = fh.read().strip()
            except OSError:
                continue
            if value and value not in sentinels:
                pending[env_name] = value
    except OSError:
        return hydrated
    for env_name, value in pending.items():
        os.environ[env_name] = value
        hydrated.append(env_name)
        # Un-aliased mounts hydrate hyphenated names (e.g.
        # "korenet-sql-connection-string") that canonical env lookups
        # never match — also export the normalised form.
        canonical = re.sub(r"[^A-Za-z0-9]+", "_", env_name).upper()
        if canonical != env_name and canonical not in os.environ:
            os.environ[canonical] = value
    # G-P0-010 credential-shape guard: reject placeholder/short/repeated/
    # identical credential values (e.g. FNB_CLIENT_ID == FNB_CLIENT_SECRET)
    # by marking them unset — fail-closed, never raises, sibling banks
    # unaffected. Env var names and rule names are logged, never values.
    from .credential_guard import scrub_credential_env

    rejected = scrub_credential_env(
        os.environ, scope="ledger-puller-secret-hydrate"
    )
    if rejected:
        rejected_names = {name for name, _rule in rejected}
        hydrated = [name for name in hydrated if name not in rejected_names]
    return hydrated


def _load_accounts() -> dict[str, str]:
    raw = os.environ.get("BANK_LEDGER_ACCOUNTS", "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"invalid BANK_LEDGER_ACCOUNTS JSON: {exc}")
    if not isinstance(data, dict):
        raise SystemExit("BANK_LEDGER_ACCOUNTS must be a JSON object of BIC->account")
    return {str(k): str(v) for k, v in data.items()}


def _persist_rail_sync(entries, skipped_labels, errors) -> int:
    """Record per-rail pull freshness into rail_sync_ledger.

    Writes rows under service_name='bank-ledger-puller' (additive telemetry —
    never touches other services' gate rows). last_ack_at advances only on a
    successful pull; failures leave the last good ack intact. Returns the number
    of rows upserted. Never raises — persistence failure must not fail the run.
    """
    try:
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            pyodbc_connect,
            resolve_sql_connection_string,
            sync_ledger_database_name,
        )

        dsn = resolve_sql_connection_string()
        if not dsn:
            return 0

        svc = "bank-ledger-puller"
        rows: dict[str, tuple[bool, str]] = {}  # bic -> (synced, last_ack expr)
        for bic, _account, label in entries:
            rows.setdefault(
                bic,
                (label not in errors and label not in skipped_labels, bic),
            )
        if not rows:
            return 0
        conn = pyodbc_connect(dsn, database=sync_ledger_database_name())
        try:
            cur = conn.cursor()
            for bic, (synced, _rail) in rows.items():
                cur.execute(
                    """MERGE rail_sync_ledger WITH (HOLDLOCK) AS target
                       USING (SELECT ? AS service_name, ? AS rail_name,
                                     ? AS is_synced, ? AS last_ack_at) AS source
                          ON target.service_name = source.service_name
                         AND target.rail_name = source.rail_name
                       WHEN MATCHED THEN UPDATE
                           SET is_synced = source.is_synced,
                               last_ack_at = COALESCE(source.last_ack_at,
                                                      target.last_ack_at),
                               updated_at = SYSUTCDATETIME()
                       WHEN NOT MATCHED THEN INSERT
                           (service_name, rail_name, is_synced, last_ack_at, updated_at)
                           VALUES (source.service_name, source.rail_name,
                                   source.is_synced, source.last_ack_at,
                                   SYSUTCDATETIME());""",
                    (svc, bic, synced, datetime.now(timezone.utc) if synced else None),
                )
            conn.commit()
            return len(rows)
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001 - observability must not fail the run
        logging.getLogger("korenet.banking_rails").error(
            "rail_sync_ledger persist failed: %s", exc
        )
        return 0


def run_pull_cycle() -> dict:
    hydrated_secrets = _hydrate_secret_files()
    accounts = _load_accounts()
    window_hours = int(os.environ.get("BANK_LEDGER_WINDOW_HOURS", "24") or "24")
    until = datetime.now(timezone.utc)
    since = until - timedelta(hours=window_hours)

    from .account_registry import load_registry, pull_entries
    from .rail_dispatcher import RailDispatcher

    dispatcher = RailDispatcher()
    # Connectors are INTEGRATION_READY; credentials are sourced from env/secrets
    # by each connector's own configuration.
    if hasattr(dispatcher, "initialize"):
        try:
            dispatcher.initialize({})
        except Exception as exc:  # noqa: BLE001 - surfaced in summary, not fatal
            logging.getLogger("korenet.banking_rails").error(
                "dispatcher initialize failed: %s", exc
            )

    # Registration is independent of connection: ensure statement-capable
    # connectors are present even if the OAuth cascade in initialize() aborted.
    statement_connectors = []
    if hasattr(dispatcher, "ensure_statement_connectors"):
        try:
            statement_connectors = dispatcher.ensure_statement_connectors()
        except Exception as exc:  # noqa: BLE001
            logging.getLogger("korenet.banking_rails").error(
                "ensure_statement_connectors failed: %s", exc
            )

    # Account registry — multiple labelled accounts per bank. Built-ins plus any
    # BANK_LEDGER_REGISTRY config overrides (real account numbers / BICs).
    registry = load_registry()
    entries, registry_skipped = pull_entries(registry)

    reg_results, reg_skipped_labels, reg_errors = dispatcher.pull_and_ingest_accounts(
        entries, since=since.isoformat(), until=until.isoformat()
    )

    # Legacy flat BANK_LEDGER_ACCOUNTS map (BIC -> account), still honoured.
    legacy_results, legacy_skipped, legacy_errors = dispatcher.pull_and_ingest_all(
        accounts, since=since.isoformat(), until=until.isoformat()
    )

    results = list(reg_results) + list(legacy_results)
    sync_persisted = _persist_rail_sync(entries, reg_skipped_labels, reg_errors)
    return {
        "railSyncPersisted": sync_persisted,
        "registryAccounts": len(registry),
        "registryPullable": len(entries),
        "registryUnfilled": [s["label"] for s in registry_skipped],
        "statementConnectors": list(statement_connectors),
        "credentialsHydrated": list(hydrated_secrets),
        "legacyBanksConfigured": len(accounts),
        "ingested": sum(1 for r in results if r.ok),
        "ingestFailed": sum(1 for r in results if not r.ok),
        "skippedNoRetrieval": list(reg_skipped_labels) + list(legacy_skipped),
        "pullErrors": {**reg_errors, **legacy_errors},
        "windowHours": window_hours,
    }


def main() -> int:
    _configure_logging()
    summary = run_pull_cycle()
    print(json.dumps(summary, separators=(",", ":")))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
