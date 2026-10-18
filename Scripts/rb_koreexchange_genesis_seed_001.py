#!/usr/bin/env python3
"""RB-KOREEXCHANGE-GENESIS-SEED-001 — seed KoreExchange configuration.

Seeds the canonical exchange configuration surface created by
``db/azure-sql/130_koreexchange_genesis_schema.sql``:

  * exchange.asset_definitions   — what each asset IS (never what it is worth)
  * exchange.custody_accounts    — where an asset is held (mappings, not balances)
  * exchange.markets             — market config: tick/lot, precision, fees,
                                   order types, risk limits — all born UNFUNDED
  * exchange.trading_pairs       — the tradable view of each market

Doctrine (OMEGAPRIME audit / AGENTS.md / shadow-mode-governance):

  * This runbook seeds CONFIGURATION ONLY. It writes no balances, moves no
    value, and cannot arm or activate a market. Every market is created with
    market_status = 'UNFUNDED' and live_trading_enabled = 0.
  * An empty but correctly configured market is preferable to a funded-looking
    market supported by fictitious assets.
  * Asset definitions are bound to evidence: on-chain assets carry the
    deployment manifest path plus the contract's runtime-code sha256 (or the
    sealed evidence-envelope hash); registry-sourced assets land as
    UNVERIFIED; nothing is ever presented as funded.
  * Idempotent — every write is a MERGE keyed on the natural key; re-running
    is a no-op.

Gate (canonical KoreNet runbook contract):

  * KORENET_RUNBOOK_ID must equal the runbook id
  * KORENET_CONFIRMATION_PHRASE must equal
        CONFIRM RUNBOOK EXECUTION: RB-KOREEXCHANGE-GENESIS-SEED-001
  * parameters.executionIntentObject = {"runbookId": ...,
        "requestedAction": "SEED_EXCHANGE_CONFIGURATION"}
  * parameters.execute = true commits; anything else is a dry run.

Parameters (KORENET_RUNBOOK_PARAMETERS JSON):

  manifestDir     override for the deployment-manifest directory
                  (default: <repo>/KoreNet.Blockchain/deployments)
  evidenceDir     override for the sovereign-liquidity evidence directory
                  (default: <repo>/evidence/sovereign-liquidity/contracts)
  markets         optional list of extra markets to seed — each leg must
                  resolve to a seeded asset definition; all are UNFUNDED
  execute         true to write

Any balance-ish parameter is refused outright: balances originate only from
RB-KOREEXCHANGE-ASSET-REGISTER-001 against verifiable evidence.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

for _d in [*Path(__file__).resolve().parents, Path.cwd()]:
    if (_d / "Scripts" / "korenet_mssql.py").exists():
        sys.path.insert(0, str(_d / "Scripts"))
        break

RUNBOOK_ID = "RB-KOREEXCHANGE-GENESIS-SEED-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "SEED_EXCHANGE_CONFIGURATION"
REPO = Path(__file__).resolve().parents[1]

# A caller who supplies a figure is trying to decide a balance rather than read
# it from evidence — refuse outright (vault_attributions doctrine).
FORBIDDEN_PARAMETERS = (
    "amount", "balance", "verifiedBalance", "liquidity", "initialLiquidity",
    "orderBook", "openOrders", "liveTrading", "live_trading_enabled",
    "marketStatus", "fund", "seedLiquidity",
)

REQUIRED_TABLES = (
    "asset_definitions", "custody_accounts", "verified_balances",
    "quarantined_assets", "markets", "trading_pairs",
    "liquidity_allocations", "market_status_history", "audit_events",
)

# Fiat settlement-currency definitions (configuration only — classed as
# FIAT_CUSTODY_CLAIM, UNVERIFIED: custody is a separate evidence question).
FIAT_DEFINITIONS = [
    {"code": "ZAR", "name": "South African Rand"},
    {"code": "USD", "name": "United States Dollar"},
    {"code": "EUR", "name": "Euro"},
]

# Default market — the only pair with on-chain LP evidence in the M1 mainnet
# deployment manifest (liquidityPair KUSDv2/KSOVv2). Config only; UNFUNDED.
DEFAULT_MARKETS = [
    {
        "market_id": "KUSDV2-KSOVV2",
        "base": "KUSDV2",
        "quote": "KSOVV2",
        "tick_size": "0.000001",
        "lot_size": "0.000001",
        "price_precision": 6,
        "quantity_precision": 6,
        "maker_fee_bps": "5.0",
        "taker_fee_bps": "10.0",
        "min_notional": "0",
        "allowed_order_types": ["LIMIT"],
        "risk_limits": {"maxOrderNotional": "0", "note": "seeded UNFUNDED"},
    }
]

# Contract labels that are token contracts (assets) vs infrastructure (not).
TOKEN_LABELS = {"KoreStableV2": "KUSDV2", "KoreSovereignV2": "KSOVV2"}
SKIP_LABELS = {
    "MonetaryLayerV2", "KoreTimelock", "ReserveAttestationRegistry",
    "DissolutionClaimRegistry", "PrivateKoreLiquidityFactory",
}
# Additional token addresses known from the M1 estate (kKUSD bridge token).
M1_EXTRA_TOKENS = {
    "0x144319b2c2c150DC1702086ec591c171Bcd487bB": {
        "code": "KKUSD", "symbol": "kKUSD",
        "name": "Kore Bridged KUSD", "asset_class": "WRAPPED_ASSET",
    }
}


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "exchange.genesis.config.seed",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "seedsBalances": False,
                "armsMarkets": False,
                **extra,
            },
            indent=2,
            default=str,
        )
    )


def fail(correlation_id: str, reason: str, **extra: Any) -> None:
    emit("FAILED", correlation_id, reason, **extra)
    raise SystemExit(1)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_parameters(correlation_id: str) -> dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        fail(correlation_id, "invalid runbook parameters", error=str(exc))
    if not isinstance(parameters, dict):
        fail(correlation_id, "runbook parameters must be an object")
    return parameters


def validate_gate(parameters: dict[str, Any], correlation_id: str) -> bool:
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        fail(correlation_id, "runbook id mismatch")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        fail(correlation_id, "confirmation phrase mismatch")
    supplied = [name for name in FORBIDDEN_PARAMETERS if name in parameters]
    if supplied:
        fail(
            correlation_id,
            "this runbook seeds configuration only; balances originate "
            "from RB-KOREEXCHANGE-ASSET-REGISTER-001 against evidence",
            forbiddenParameters=supplied,
        )
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        fail(correlation_id, "executionIntentObject is required")
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != REQUESTED_ACTION
    ):
        fail(correlation_id, "execution intent mismatch")
    return parameters.get("execute") is True


def _latest_manifest(manifest_dir: Path) -> Path | None:
    candidates = sorted(glob.glob(str(manifest_dir / "m1-mainnet-*.json")))
    return Path(candidates[-1]) if candidates else None


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def build_asset_plan(parameters: dict[str, Any]) -> tuple[list[dict], list[dict], list[str]]:
    """Collect asset definitions and custody mappings from verifiable evidence.

    Returns (asset_definitions, custody_accounts, notes). Nothing here decides
    a balance — these are identity records only.
    """
    notes: list[str] = []
    assets: dict[str, dict] = {}
    custody: dict[str, dict] = {}

    manifest_dir = Path(parameters.get("manifestDir") or REPO / "KoreNet.Blockchain" / "deployments")
    evidence_dir = Path(parameters.get("evidenceDir") or REPO / "evidence" / "sovereign-liquidity" / "contracts")

    # --- M1 Ethereum-mainnet deployment manifest --------------------------
    manifest = _latest_manifest(manifest_dir)
    if manifest is not None:
        doc = _load_json(manifest)
        manifest_hash = _sha256_file(manifest)
        chain_id = doc.get("chainId")
        network = "ethereum-mainnet" if chain_id == 1 else f"chain-{chain_id}"
        for label, contract in (doc.get("contracts") or {}).items():
            address = contract.get("address")
            runtime_hash = contract.get("runtimeCodeSha256")
            if label in SKIP_LABELS or not address:
                continue
            code = TOKEN_LABELS.get(label)
            if code is None:
                code = label.upper()
            assets[code] = {
                "asset_code": code,
                "symbol": code,
                "name": label,
                "asset_class": "KORECHAIN_ISSUED",
                "network": network,
                "contract_address": address,
                "decimals": None,
                "custody_location": "ethereum-mainnet",
                "wallet_address": None,
                "evidence_ref": str(manifest),
                "evidence_hash": runtime_hash or manifest_hash,
                "classification": "VERIFIED_DEFINITION",
                "provenance": [
                    {"kind": "deployment_manifest", "ref": str(manifest),
                     "sha256": manifest_hash},
                    {"kind": "deploy_tx",
                     "ref": contract.get("deployTxHash")},
                ],
            }
        for address, spec in M1_EXTRA_TOKENS.items():
            assets[spec["code"]] = {
                "asset_code": spec["code"],
                "symbol": spec["symbol"],
                "name": spec["name"],
                "asset_class": spec["asset_class"],
                "network": network,
                "contract_address": address,
                "decimals": None,
                "custody_location": "ethereum-mainnet",
                "wallet_address": None,
                "evidence_ref": str(manifest),
                "evidence_hash": manifest_hash,
                "classification": "VERIFIED_DEFINITION",
                "provenance": [
                    {"kind": "deployment_manifest", "ref": str(manifest),
                     "sha256": manifest_hash},
                ],
            }
        notes.append(f"m1 manifest: {manifest.name} sha256:{manifest_hash[:16]}…")
    else:
        notes.append("no m1-mainnet deployment manifest found")

    # --- KoreChain sovereign-liquidity address registry (sealed envelope) --
    registry = evidence_dir / "address-registry-v1.json"
    if registry.is_file():
        doc = _load_json(registry)
        envelope_hash = _sha256_file(registry)
        network = doc.get("network") or "korechain-production"
        registry_status = doc.get("status")
        kbtc = doc.get("kbtc")
        if kbtc:
            assets["KBTC"] = {
                "asset_code": "KBTC",
                "symbol": "kBTC",
                "name": "Kore wrapped Bitcoin (KoreChain)",
                "asset_class": "WRAPPED_ASSET",
                "network": network,
                "contract_address": kbtc,
                "decimals": None,
                "custody_location": network,
                "wallet_address": doc.get("btcVault"),
                "evidence_ref": str(registry),
                "evidence_hash": envelope_hash,
                "classification": (
                    "VERIFIED_DEFINITION"
                    if registry_status == "ATTESTED"
                    else "UNVERIFIED"
                ),
                "provenance": [
                    {"kind": "sealed_envelope", "ref": str(registry),
                     "sha256": envelope_hash,
                     "envelopeStatus": registry_status},
                ],
            }
        # Custody mappings for every named custody address in the envelope.
        for key, custody_id, asset_code in (
            ("treasurySafe", "CUST-KORECHAIN-TREASURYSAFE", "KUSDV2"),
            ("btcVault", "CUST-KORECHAIN-BTCVAULT", "KBTC"),
            ("stableVault", "CUST-KORECHAIN-STABLEVAULT", "KUSDV2"),
            ("ethVault", "CUST-KORECHAIN-ETHVAULT", "ETH"),
            ("bridgeEscrow", "CUST-KORECHAIN-BRIDGEESCROW", "KBTC"),
            ("centralBankEscrow", "CUST-KORECHAIN-CBESCROW", "KUSDV2"),
        ):
            addr = doc.get(key)
            if not addr:
                continue
            custody[custody_id] = {
                "custody_account_id": custody_id,
                "asset_code": asset_code,
                "custody_source": "ONCHAIN_WALLET",
                "vault_id": None,
                "wallet_address": addr,
                "network": network,
                "status": "CONFIRMED" if registry_status == "ATTESTED" else "MAPPED",
                "evidence_ref": str(registry),
            }
        notes.append(
            f"korechain registry: sha256:{envelope_hash[:16]}… status={registry_status}"
        )
    else:
        notes.append("no korechain address-registry envelope found")

    # --- Custody-only assets --------------------------------------------------
    # A custody mapping may name an asset that has no token-contract evidence
    # in scope (e.g. the registry's ethVault holds native ETH). Register a thin
    # UNVERIFIED definition so the FK holds; custody evidence alone never makes
    # an asset VERIFIED_DEFINITION.
    for c in list(custody.values()):
        if c["asset_code"] in assets:
            continue
        code = c["asset_code"]
        assets[code] = {
            "asset_code": code,
            "symbol": code,
            "name": code,
            "asset_class": "NATIVE_CRYPTO",
            "network": c.get("network"),
            "contract_address": None,
            "decimals": None,
            "custody_location": c.get("network"),
            "wallet_address": c.get("wallet_address"),
            "evidence_ref": c.get("evidence_ref"),
            "evidence_hash": None,
            "classification": "UNVERIFIED",
            "provenance": [
                {"kind": "custody_only", "ref": c.get("evidence_ref"),
                 "custody_account": c["custody_account_id"]},
            ],
        }
        notes.append(
            f"{code}: custody-only asset — registered UNVERIFIED "
            f"(custody {c['custody_account_id']})"
        )

    # --- Fiat settlement-currency definitions (config, never balances) -----
    for fiat in FIAT_DEFINITIONS:
        assets.setdefault(
            fiat["code"],
            {
                "asset_code": fiat["code"],
                "symbol": fiat["code"],
                "name": fiat["name"],
                "asset_class": "FIAT_CUSTODY_CLAIM",
                "network": None,
                "contract_address": None,
                "decimals": 2,
                "custody_location": "KOREVAULT",
                "wallet_address": None,
                "evidence_ref": None,
                "evidence_hash": None,
                "classification": "UNVERIFIED",
                "provenance": [{"kind": "iso4217", "ref": "settlement-currency"}],
            },
        )

    return list(assets.values()), list(custody.values()), notes


def build_market_plan(parameters: dict[str, Any], assets: list[dict]) -> tuple[list[dict], list[str]]:
    known = {a["asset_code"] for a in assets}
    notes: list[str] = []
    requested = parameters.get("markets")
    markets = list(DEFAULT_MARKETS)
    if isinstance(requested, list):
        for m in requested:
            if not isinstance(m, dict) or not m.get("market_id"):
                notes.append("ignored malformed market entry (missing market_id)")
                continue
            markets.append(
                {
                    "market_id": str(m["market_id"]),
                    "base": str(m.get("base", "")),
                    "quote": str(m.get("quote", "")),
                    "tick_size": str(m.get("tick_size", "0.000001")),
                    "lot_size": str(m.get("lot_size", "0.000001")),
                    "price_precision": int(m.get("price_precision", 6)),
                    "quantity_precision": int(m.get("quantity_precision", 6)),
                    "maker_fee_bps": str(m.get("maker_fee_bps", "5.0")),
                    "taker_fee_bps": str(m.get("taker_fee_bps", "10.0")),
                    "min_notional": str(m.get("min_notional", "0")),
                    "allowed_order_types": m.get("allowed_order_types", ["LIMIT"]),
                    "risk_limits": m.get("risk_limits", {}),
                }
            )
    planned: list[dict] = []
    for m in markets:
        missing = [leg for leg in (m["base"], m["quote"]) if leg not in known]
        if missing:
            notes.append(
                f"market {m['market_id']} skipped — legs not registered: {missing}"
            )
            continue
        planned.append(m)
    return planned, notes


UPSERT_ASSET_SQL = r"""
MERGE exchange.asset_definitions WITH (HOLDLOCK) AS tgt
USING (SELECT ? AS asset_code) AS src
  ON tgt.asset_code = src.asset_code
WHEN MATCHED THEN UPDATE SET
    symbol = ?, name = ?, asset_class = ?, network = ?, contract_address = ?,
    decimals = ?, custody_location = ?, wallet_address = ?, evidence_ref = ?,
    evidence_hash = ?, classification = ?, provenance = ?, runbook_id = ?,
    correlation_id = ?, updated_at = SYSUTCDATETIME()
WHEN NOT MATCHED THEN INSERT (
    asset_code, symbol, name, asset_class, network, contract_address, decimals,
    custody_location, wallet_address, evidence_ref, evidence_hash,
    classification, provenance, runbook_id, correlation_id
) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?);
"""

UPSERT_CUSTODY_SQL = r"""
MERGE exchange.custody_accounts WITH (HOLDLOCK) AS tgt
USING (SELECT ? AS custody_account_id) AS src
  ON tgt.custody_account_id = src.custody_account_id
WHEN MATCHED THEN UPDATE SET
    asset_code = ?, custody_source = ?, vault_id = ?, wallet_address = ?,
    network = ?, status = ?, evidence_ref = ?, runbook_id = ?,
    correlation_id = ?, updated_at = SYSUTCDATETIME()
WHEN NOT MATCHED THEN INSERT (
    custody_account_id, asset_code, custody_source, vault_id, wallet_address,
    network, status, evidence_ref, runbook_id, correlation_id
) VALUES (?,?,?,?,?,?,?,?,?,?);
"""

UPSERT_MARKET_SQL = r"""
MERGE exchange.markets WITH (HOLDLOCK) AS tgt
USING (SELECT ? AS market_id) AS src
  ON tgt.market_id = src.market_id
WHEN MATCHED THEN UPDATE SET
    tick_size = ?, lot_size = ?, price_precision = ?, quantity_precision = ?,
    maker_fee_bps = ?, taker_fee_bps = ?, min_notional = ?,
    allowed_order_types = ?, risk_limits = ?, runbook_id = ?,
    correlation_id = ?, updated_at = SYSUTCDATETIME()
WHEN NOT MATCHED THEN INSERT (
    market_id, base_asset_code, quote_asset_code, tick_size, lot_size,
    price_precision, quantity_precision, maker_fee_bps, taker_fee_bps,
    min_notional, allowed_order_types, risk_limits, market_status,
    live_trading_enabled, runbook_id, correlation_id
) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,N'UNFUNDED',0,?,?);
"""

UPSERT_PAIR_SQL = r"""
MERGE exchange.trading_pairs WITH (HOLDLOCK) AS tgt
USING (SELECT ? AS pair_id) AS src
  ON tgt.pair_id = src.pair_id
WHEN MATCHED THEN UPDATE SET
    runbook_id = ?, correlation_id = ?, updated_at = SYSUTCDATETIME()
WHEN NOT MATCHED THEN INSERT (
    pair_id, market_id, base_asset_code, quote_asset_code, status,
    runbook_id, correlation_id
) VALUES (?,?,?,?,N'UNFUNDED',?,?);
"""

AUDIT_SQL = r"""
INSERT INTO exchange.audit_events
    (event_type, correlation_id, causation_id, actor, runbook_id, payload)
VALUES (?,?,?,?,?,?);
"""

CHECK_SCHEMA_SQL = r"""
SELECT t.name
  FROM sys.tables t
  JOIN sys.schemas s ON s.schema_id = t.schema_id
 WHERE s.name = 'exchange'
"""


def _apply(cur, connection, assets, custody, markets, correlation_id, actor) -> dict:
    written = {"assets": 0, "custody": 0, "markets": 0, "pairs": 0}
    for a in assets:
        provenance = json.dumps(a["provenance"], sort_keys=True)
        cur.execute(
            UPSERT_ASSET_SQL,
            (
                a["asset_code"], a["symbol"], a["name"], a["asset_class"],
                a["network"], a["contract_address"], a["decimals"],
                a["custody_location"], a["wallet_address"], a["evidence_ref"],
                a["evidence_hash"], a["classification"], provenance,
                RUNBOOK_ID, correlation_id,
                # INSERT branch
                a["asset_code"], a["symbol"], a["name"], a["asset_class"],
                a["network"], a["contract_address"], a["decimals"],
                a["custody_location"], a["wallet_address"], a["evidence_ref"],
                a["evidence_hash"], a["classification"], provenance,
                RUNBOOK_ID, correlation_id,
            ),
        )
        written["assets"] += 1
    for c in custody:
        cur.execute(
            UPSERT_CUSTODY_SQL,
            (
                c["custody_account_id"], c["asset_code"], c["custody_source"],
                c["vault_id"], c["wallet_address"], c["network"], c["status"],
                c["evidence_ref"], RUNBOOK_ID, correlation_id,
                c["custody_account_id"], c["asset_code"], c["custody_source"],
                c["vault_id"], c["wallet_address"], c["network"], c["status"],
                c["evidence_ref"], RUNBOOK_ID, correlation_id,
            ),
        )
        written["custody"] += 1
    for m in markets:
        order_types = json.dumps(m["allowed_order_types"])
        risk = json.dumps(m["risk_limits"], sort_keys=True)
        cur.execute(
            UPSERT_MARKET_SQL,
            (
                m["market_id"], m["tick_size"], m["lot_size"],
                m["price_precision"], m["quantity_precision"],
                m["maker_fee_bps"], m["taker_fee_bps"], m["min_notional"],
                order_types, risk, RUNBOOK_ID, correlation_id,
                m["market_id"], m["base"], m["quote"], m["tick_size"],
                m["lot_size"], m["price_precision"], m["quantity_precision"],
                m["maker_fee_bps"], m["taker_fee_bps"], m["min_notional"],
                order_types, risk, RUNBOOK_ID, correlation_id,
            ),
        )
        written["markets"] += 1
        pair_id = f"PAIR-{m['market_id']}"
        cur.execute(
            UPSERT_PAIR_SQL,
            (
                pair_id, RUNBOOK_ID, correlation_id,
                pair_id, m["market_id"], m["base"], m["quote"],
                RUNBOOK_ID, correlation_id,
            ),
        )
        written["pairs"] += 1
        cur.execute(
            "INSERT INTO exchange.market_status_history "
            "(market_id, from_status, to_status, actor, reason, correlation_id) "
            "SELECT m.market_id, NULL, m.market_status, ?, ?, ? "
            "  FROM exchange.markets m "
            " WHERE m.market_id = ? "
            "   AND NOT EXISTS ("
            "       SELECT 1 FROM exchange.market_status_history h "
            "       WHERE h.market_id = m.market_id)",
            (actor, "genesis config seed", correlation_id, m["market_id"]),
        )
    cur.execute(
        AUDIT_SQL,
        (
            "exchange.genesis.config.seeded",
            correlation_id,
            correlation_id,
            actor,
            RUNBOOK_ID,
            json.dumps({"written": written}, sort_keys=True),
        ),
    )
    connection.commit()
    return written


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID") or str(uuid.uuid4())
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)
    actor = os.environ.get("KORENET_RUNBOOK_ACTOR", "runbook-executor")

    assets, custody, plan_notes = build_asset_plan(parameters)
    markets, market_notes = build_market_plan(parameters, assets)
    notes = plan_notes + market_notes

    if not markets and should_execute:
        fail(
            correlation_id,
            "no seedable markets — no asset pair resolved to registered "
            "asset definitions; an exchange with no evidenced pair is the "
            "correct output",
            notes=notes,
        )

    if not should_execute:
        emit(
            "DRY_RUN",
            correlation_id,
            "exchange configuration seed plan generated (no writes)",
            plan={
                "assetDefinitions": [
                    {k: a[k] for k in ("asset_code", "symbol", "asset_class",
                                       "network", "contract_address",
                                       "classification", "evidence_hash")}
                    for a in assets
                ],
                "custodyAccounts": custody,
                "markets": [{**m, "market_status": "UNFUNDED",
                             "live_trading_enabled": False} for m in markets],
            },
            notes=notes,
        )
        return

    try:
        import korenet_mssql
    except ImportError as exc:
        fail(correlation_id, "korenet_mssql helper is required", error=str(exc))

    try:
        connection = korenet_mssql.connect()
    except SystemExit as exc:
        fail(correlation_id, "cannot connect to KoreNetProd", error=str(exc))
    except Exception as exc:
        fail(correlation_id, "cannot connect to KoreNetProd", error=str(exc))

    try:
        with connection.cursor() as cur:
            cur.execute(CHECK_SCHEMA_SQL)
            present = {row[0] for row in cur.fetchall()}
            missing = [t for t in REQUIRED_TABLES if t not in present]
            if missing:
                connection.rollback()
                fail(
                    correlation_id,
                    "exchange schema incomplete — apply "
                    "db/azure-sql/130_koreexchange_genesis_schema.sql first",
                    missingTables=missing,
                )
            written = _apply(
                cur, connection, assets, custody, markets, correlation_id, actor
            )
    finally:
        connection.close()

    emit(
        "COMPLETED",
        correlation_id,
        "exchange configuration seeded — all markets UNFUNDED, "
        "no balances written, no market armed",
        written=written,
        markets=[m["market_id"] for m in markets],
        notes=notes,
    )


if __name__ == "__main__":
    run()
