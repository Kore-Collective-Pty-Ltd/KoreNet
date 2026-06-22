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
import sys
from datetime import datetime, timedelta, timezone


def _configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter('{"level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}')
    )
    root = logging.getLogger("korenet.banking_rails")
    root.setLevel(logging.INFO)
    root.handlers.clear()
    root.addHandler(handler)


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


def run_pull_cycle() -> dict:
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
    return {
        "registryAccounts": len(registry),
        "registryPullable": len(entries),
        "registryUnfilled": [s["label"] for s in registry_skipped],
        "statementConnectors": list(statement_connectors),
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
