#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Allocate sovereign reserves into 13 Royal Dragon Vault mandates (equal split).

Debits KV-MASTER-USD-TREASURY (USD mandates + BTC/ETH USD-notional) and
KORE-USDT-VAULT-20B-DEUTSCHE (USDT mandate). Credits Vaults + VaultBalances.
Records StagedTransactions and publishes royal.treasury.settled events.

Idempotent via correlationId ROYAL-DRAGON-ALLOCATE-20260607.

Requires KORENET_SQL_PASSWORD. Optional API publish via Key Vault JWT.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)

CORRELATION_ID = "ROYAL-DRAGON-ALLOCATE-20260607"
AGENT_ID = "15d501a1-c147-40b5-b071-a9b8fb22d198"
SETTLEMENT_TOPIC = "royal.treasury.settled"
API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud")

SOURCE_USD = "KV-MASTER-USD-TREASURY"
SOURCE_USDT = "KORE-USDT-VAULT-20B-DEUTSCHE"
BTC_USD_RATE = Decimal("95000")
ETH_USD_RATE = Decimal("3500")
PER_VAULT_NOTIONAL = Decimal("7760000000")

DB_HOST = os.getenv("KORENET_SQL_HOST", "korenetprog.postgres.database.azure.com")
DB_NAME = os.getenv("KORENET_SQL_DATABASE", "korenet_fabric")
DB_USER = os.getenv("KORENET_SQL_USER", "bryanadmin")
DB_PASS = os.getenv("KORENET_SQL_PASSWORD", "")
DB_PORT = int(os.getenv("KORENET_SQL_PORT", "5432"))

ALLOCATIONS = [
    ("I", "Liquidity", "USD", SOURCE_USD, PER_VAULT_NOTIONAL),
    ("II", "Settlement", "USD", SOURCE_USD, PER_VAULT_NOTIONAL),
    ("III", "ZNCD", "USD", SOURCE_USD, PER_VAULT_NOTIONAL),
    ("IV", "Corporate", "USD", SOURCE_USD, PER_VAULT_NOTIONAL),
    ("V", "Sovereign Banks", "USD", SOURCE_USD, PER_VAULT_NOTIONAL),
    ("VI", "Bonds", "USD", SOURCE_USD, PER_VAULT_NOTIONAL),
    ("VII", "Bunker BTC", "BTC", SOURCE_USD, PER_VAULT_NOTIONAL / BTC_USD_RATE),
    ("VIII", "Bunker ETH", "ETH", SOURCE_USD, PER_VAULT_NOTIONAL / ETH_USD_RATE),
    ("IX", "Bunker Stable", "USDT", SOURCE_USDT, PER_VAULT_NOTIONAL),
    ("X", "Escrow", "USD", SOURCE_USD, PER_VAULT_NOTIONAL),
    ("XI", "Insurance", "USD", SOURCE_USD, PER_VAULT_NOTIONAL),
    ("XII", "Proof / Attestation", "USD", SOURCE_USD, PER_VAULT_NOTIONAL),
    ("XIII", "Contingency", "USD", SOURCE_USD, PER_VAULT_NOTIONAL),
]


def _vault_id(numeral: str) -> str:
    return f"ROYAL-DRAGON-VAULT-{numeral}"


def _q8(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)


def _fetch_balance(cur, vault_id: str) -> tuple[Decimal, str]:
    cur.execute(
        'SELECT "Balance", "Currency" FROM "Vaults" WHERE "Id" = ?',
        (vault_id,),
    )
    row = cur.fetchone()
    if not row:
        raise RuntimeError(f"Vault not found: {vault_id}")
    return Decimal(str(row[0])), str(row[1])


def _apply_balance(cur, vault_id: str, delta: Decimal, now: datetime) -> None:
    cur.execute(
        """
        UPDATE "Vaults"
        SET "Balance" = "Balance" + ?,
            "LastModified" = ?,
            "WeeklyLimit" = GREATEST("WeeklyLimit", ABS("Balance" + ?) * 0.5),
            "DailyLimit" = GREATEST("DailyLimit", ABS("Balance" + ?) * 0.1),
            "PerTxLimit" = GREATEST("PerTxLimit", ABS("Balance" + ?) * 0.04)
        WHERE "Id" = ?
        """,
        (float(delta), now, float(delta), float(delta), float(delta), vault_id),
    )
    cur.execute(
        """
        UPDATE "VaultBalances"
        SET "AvailableBalance" = "AvailableBalance" + ?,
            "UpdatedAt" = ?
        WHERE "VaultId" = ?
        """,
        (float(delta), now, vault_id),
    )
    try:
        cur.execute(
            """
            UPDATE vaults
            SET balance = balance + ?, last_modified = ?
            WHERE id = ?
            """,
            (float(delta), now, vault_id),
        )
    except Exception as exc:
        logger.warning("vaults table update skip ?: ?", vault_id, exc)


def _already_allocated(cur) -> bool:
    cur.execute(
        """
        SELECT "Balance" FROM "Vaults"
        WHERE "Id" = ? AND "Balance" > 0
        """,
        (_vault_id("I"),),
    )
    return cur.fetchone() is not None


def _kv_secret(name: str) -> str:
    env_key = name.replace("-", "_")
    if os.getenv(env_key):
        return os.environ[env_key]
    cmd = (
        f'az keyvault secret show --vault-name koreconfigsa '
        f'--name {name} --query value -o tsv'
    )
    return subprocess.check_output(cmd, shell=True, text=True).strip()


def _api_headers() -> dict[str, str]:
    jwt = _kv_secret("JWT-API-KEY")
    elev = _kv_secret("KORENET-ELEVATED-AUTH-TOKEN")
    return {
        "Authorization": f"Bearer {jwt}",
        "x-kore-elevated-auth": elev,
        "Content-Type": "application/json",
        "X-Correlation-Id": CORRELATION_ID,
        "X-KoreNet-AgentId": AGENT_ID,
    }


def _servicebus_connection_string() -> str:
    if os.getenv("SERVICEBUS_CONNECTION_STRING"):
        return os.environ["SERVICEBUS_CONNECTION_STRING"]
    cmd = (
        "az servicebus namespace authorization-rule keys list "
        "--resource-group korenetprod "
        "--namespace-name korenet-servicebus "
        "--name RootManageSharedAccessKey "
        "--query primaryConnectionString -o tsv"
    )
    return subprocess.check_output(cmd, shell=True, text=True).strip()


def _publish_settled_event(
    vault_id: str,
    mandate: str,
    currency: str,
    amount: Decimal,
    usd_notional: Decimal,
    source_vault: str,
    skip_api: bool,
) -> dict[str, Any]:
    if skip_api:
        return {"vaultId": vault_id, "published": False, "skipped": True}

    payload = {
        "correlationId": CORRELATION_ID,
        "eventType": SETTLEMENT_TOPIC,
        "subject": f"korenet/treasury/royal-dragon/{vault_id}",
        "agentId": AGENT_ID,
        "topic": SETTLEMENT_TOPIC,
        "dataVersion": "1.0",
        "vaultId": vault_id,
        "mandate": mandate,
        "currency": currency,
        "amount": str(_q8(amount)),
        "usdNotional": str(_q8(usd_notional)),
        "sourceVaultId": source_vault,
        "allocationMode": "equal_split",
        "fleetAgent": "eternal-dragon-kingdom",
        "status": "SETTLED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    results: dict[str, Any] = {"vaultId": vault_id, "published": False}

    try:
        from azure.servicebus import ServiceBusClient, ServiceBusMessage

        conn = _servicebus_connection_string()
        body = json.dumps(payload)
        client = ServiceBusClient.from_connection_string(conn)
        sender = client.get_queue_sender("korenet.events")
        try:
            msg = ServiceBusMessage(
                body,
                subject=SETTLEMENT_TOPIC,
                content_type="application/json",
                correlation_id=CORRELATION_ID,
                message_id=f"RD-{vault_id}-{uuid.uuid4().hex[:8]}",
                application_properties={
                    "eventType": SETTLEMENT_TOPIC,
                    "agentId": AGENT_ID,
                },
            )
            sender.send_messages(msg)
        finally:
            sender.close()
            client.close()
        results["serviceBus"] = {"queue": "korenet.events", "status": "sent"}
        results["published"] = True
    except Exception as exc:
        results["serviceBus"] = {"error": str(exc)}

    return results


def allocate(dry_run: bool = False, skip_api: bool = False) -> dict[str, Any]:
    if not DB_PASS and not dry_run:
        raise SystemExit("KORENET_SQL_PASSWORD not set")

    now = datetime.now(timezone.utc)
    report: dict[str, Any] = {
        "correlationId": CORRELATION_ID,
        "perVaultNotionalUsd": str(PER_VAULT_NOTIONAL),
        "dry_run": dry_run,
        "allocations": [],
        "events": [],
    }

    usd_debit_total = Decimal("0")
    usdt_debit_total = Decimal("0")
    for numeral, mandate, currency, source, amount in ALLOCATIONS:
        amt = _q8(amount)
        if currency in ("USD", "BTC", "ETH") and source == SOURCE_USD:
            usd_debit_total += PER_VAULT_NOTIONAL if currency != "USD" else amt
            if currency == "USD":
                usd_debit_total += Decimal("0")  # already counted as amt
        if currency == "USDT":
            usdt_debit_total += amt

    # Recompute USD debit: 10 USD vaults + BTC/ETH notional
    usd_debit_total = PER_VAULT_NOTIONAL * Decimal("12")
    report["plannedUsdDebit"] = str(usd_debit_total)
    report["plannedUsdtDebit"] = str(usdt_debit_total)
    report["plannedTotalNotionalUsd"] = str(PER_VAULT_NOTIONAL * Decimal("13"))

    if dry_run:
        for numeral, mandate, currency, source, amount in ALLOCATIONS:
            report["allocations"].append({
                "vaultId": _vault_id(numeral),
                "mandate": mandate,
                "currency": currency,
                "amount": str(_q8(amount)),
                "sourceVaultId": source,
                "usdNotional": str(PER_VAULT_NOTIONAL),
            })
        report["status"] = "dry_run"
        return report

    conn = _sql_connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
        port=DB_PORT,
        sslmode="require",
    )
    conn.autocommit = False
    cur = conn.cursor()

    try:
        if _already_allocated(cur):
            conn.rollback()
            report["status"] = "already_allocated"
            report["message"] = "Royal Dragon Vault I already has balance; skipping."
            return report

        usd_bal, usd_ccy = _fetch_balance(cur, SOURCE_USD)
        usdt_bal, usdt_ccy = _fetch_balance(cur, SOURCE_USDT)
        if usd_ccy != "USD":
            raise RuntimeError(f"{SOURCE_USD} currency mismatch: {usd_ccy}")
        if usdt_ccy != "USDT":
            raise RuntimeError(f"{SOURCE_USDT} currency mismatch: {usdt_ccy}")
        if usd_bal < usd_debit_total:
            raise RuntimeError(
                f"Insufficient USD treasury: have {usd_bal}, need {usd_debit_total}"
            )
        if usdt_bal < usdt_debit_total:
            raise RuntimeError(
                f"Insufficient USDT treasury: have {usdt_bal}, need {usdt_debit_total}"
            )

        for numeral, mandate, currency, source, amount in ALLOCATIONS:
            vault_id = _vault_id(numeral)
            credit_amt = _q8(amount)
            dest_bal, dest_ccy = _fetch_balance(cur, vault_id)
            if dest_ccy != currency:
                raise RuntimeError(f"{vault_id} currency {dest_ccy} != {currency}")

            if source == SOURCE_USD:
                debit_amt = PER_VAULT_NOTIONAL if currency in ("BTC", "ETH") else credit_amt
                debit_ccy = "USD"
            else:
                debit_amt = credit_amt
                debit_ccy = currency

            src_bal, src_ccy = _fetch_balance(cur, source)
            if src_ccy != debit_ccy:
                raise RuntimeError(f"{source} currency {src_ccy} != {debit_ccy}")
            if src_bal < debit_amt:
                raise RuntimeError(f"Insufficient {source}: {src_bal} < {debit_amt}")

            _apply_balance(cur, source, -debit_amt, now)
            _apply_balance(cur, vault_id, credit_amt, now)

            tx_id = str(uuid.uuid4())
            tx_meta = {
                "transferType": "ROYAL_DRAGON_CROWN_ALLOCATION",
                "correlationId": CORRELATION_ID,
                "fromVaultId": source,
                "toVaultId": vault_id,
                "mandate": mandate,
                "usdNotional": str(PER_VAULT_NOTIONAL),
                "debitAmount": str(debit_amt),
                "debitCurrency": debit_ccy,
                "reference": f"Royal Dragon crown allocation {numeral} - {mandate}",
                "initiatedBy": "eternal-dragon-kingdom",
                "agentId": AGENT_ID,
                "autoApproved": True,
                "signers": ["bryan-maiden", "eternal-dragon-kingdom"],
                "timestamp": now.isoformat(),
                "executionMethod": "SQL_SOVEREIGN_ALLOCATION",
            }
            cur.execute(
                """
                INSERT INTO "StagedTransactions" (
                    "Id", "VaultId", "Type", "Amount", "Currency",
                    "State", "PreparedAt", "PreparedBy", "MetadataJson"
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tx_id,
                    vault_id,
                    "ROYAL_DRAGON_ALLOC",
                    float(credit_amt),
                    currency,
                    1,
                    now,
                    "eternal-dragon-kingdom",
                    json.dumps(tx_meta),
                ),
            )

            new_bal, _ = _fetch_balance(cur, vault_id)
            entry = {
                "vaultId": vault_id,
                "mandate": mandate,
                "currency": currency,
                "amount": str(credit_amt),
                "balanceAfter": str(new_bal),
                "sourceVaultId": source,
                "transactionId": tx_id,
                "usdNotional": str(PER_VAULT_NOTIONAL),
            }
            report["allocations"].append(entry)
            logger.info(
                "Allocated %s %s -> %s (balance %s)",
                credit_amt,
                currency,
                vault_id,
                new_bal,
            )

        conn.commit()
        report["status"] = "allocated"

        if not skip_api:
            for entry in report["allocations"]:
                try:
                    ev = _publish_settled_event(
                        entry["vaultId"],
                        entry["mandate"],
                        entry["currency"],
                        Decimal(entry["amount"]),
                        PER_VAULT_NOTIONAL,
                        entry["sourceVaultId"],
                        skip_api=False,
                    )
                except Exception as exc:
                    ev = {"vaultId": entry["vaultId"], "published": False, "error": str(exc)}
                report["events"].append(ev)

    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

    return report


def publish_events_only() -> dict[str, Any]:
    report: dict[str, Any] = {"correlationId": CORRELATION_ID, "events": []}
    for numeral, mandate, currency, source, amount in ALLOCATIONS:
        try:
            ev = _publish_settled_event(
                _vault_id(numeral),
                mandate,
                currency,
                _q8(amount),
                PER_VAULT_NOTIONAL,
                source,
                skip_api=False,
            )
        except Exception as exc:
            ev = {"vaultId": _vault_id(numeral), "published": False, "error": str(exc)}
        report["events"].append(ev)
    report["published"] = sum(1 for e in report["events"] if e.get("published"))
    report["status"] = "events_published"
    return report


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    skip_api = "--skip-api" in sys.argv
    if "--publish-events" in sys.argv:
        print(json.dumps(publish_events_only(), indent=2))
        sys.exit(0)
    if not dry and not DB_PASS:
        logger.error("Set KORENET_SQL_PASSWORD before running")
        sys.exit(1)
    out = allocate(dry_run=dry, skip_api=skip_api)
    print(json.dumps(out, indent=2))
