#!/usr/bin/env python3
"""RB-KOREEXCHANGE-ASSET-REGISTER-001 — register evidence-verified balances.

Moves nothing. For each registered exchange asset this runbook reconciles the
internal ledger claim against external evidence and records the LEAST of the
two in ``exchange.verified_balances`` — the only sanctioned origin of an
exchange balance (schema: db/azure-sql/130_koreexchange_genesis_schema.sql).

Evidence sources, in order of strength:

  VAULT_ATTRIBUTION   — settlement.vault_attributions (bank-confirmed
                        statement credits). internal = the vault's reported
                        balance row; external = sum(attributions). Any excess
                        of reported over evidenced is quarantined as
                        UNSUPPORTED_RESERVE_CLAIM — the "simply written" part.
  POR_ASSET_LINE      — sovereign.proof_of_reserves_asset_lines where
                        IsVerified = 1. internal = ReportedValue, external =
                        VerifiedValue. A non-zero Discrepancy quarantines the
                        delta.
  EVIDENCE_ENVELOPE   — a LICK-sealed JSON envelope (status = ATTESTED) whose
                        sha256 is recomputed and whose confirmedBalance is the
                        external figure. Used for on-chain assets whose balance
                        was read by a separate verification pass (e.g. web3
                        balanceOf evidence captured into the pack).
  ONCHAIN_READ        — reserved for a future live read path; today an
                        on-chain asset with no internal ledger claim and no
                        envelope is quarantined SHADOW_LEDGER rather than
                        trusted blindly.

Doctrine:

  * The figure is evidence, never an argument — amount/balance parameters are
    refused outright.
  * Recognise-once — exchange.verified_balances.evidence_ref is UNIQUE; the
    same evidence cannot fund two balances or be replayed.
  * verified_balance can never exceed either side (schema CHECK enforces).
  * A quarantined asset is an audit record, not a balance — it can never be
    presented as funded liquidity.
  * Double-counting prevention: the internal claim is only *read*; vault
    rows are never mutated by this runbook. Internal allocation does not
    increase total assets held.

Gate (canonical KoreNet runbook contract):

  * KORENET_RUNBOOK_ID must equal the runbook id
  * KORENET_CONFIRMATION_PHRASE must equal
        CONFIRM RUNBOOK EXECUTION: RB-KOREEXCHANGE-ASSET-REGISTER-001
  * parameters.executionIntentObject = {"runbookId": ...,
        "requestedAction": "REGISTER_EVIDENCE_VERIFIED_BALANCES"}
  * parameters.execute = true commits; anything else is a dry run that emits
    the full per-asset truth table.

Parameters (KORENET_RUNBOOK_PARAMETERS JSON):

  assetCode           optional single-asset filter (default: all registered)
  vaultIds            optional list of vault ids to reconcile for
                      VAULT_ATTRIBUTION evidence
  evidenceEnvelopes   optional list of sealed-envelope file paths carrying
                      {assetCode, network, contractAddress, walletAddress,
                      confirmedBalance, blockNumber}
  quarantineClaims    optional list of {sourceRef, assetCode, disputeReason}
                      — claimed figures are READ from sourceRef (a JSON file
                      or ledger row), never from the parameters themselves
  execute             true to write
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

for _d in [*Path(__file__).resolve().parents, Path.cwd()]:
    if (_d / "Scripts" / "korenet_mssql.py").exists():
        sys.path.insert(0, str(_d / "Scripts"))
        break

RUNBOOK_ID = "RB-KOREEXCHANGE-ASSET-REGISTER-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "REGISTER_EVIDENCE_VERIFIED_BALANCES"

FORBIDDEN_PARAMETERS = (
    "amount", "balance", "verifiedBalance", "internalLedgerBalance",
    "externalVerifiedBalance", "confirmedBalance", "supply", "mint",
)

DISPUTE_REASONS = {
    "WRONG_NETWORK", "WRONG_CONTRACT", "STALE_WALLET_INDEX",
    "DECIMAL_MISMATCH", "MISSING_CUSTODY", "LEDGER_SYNC_FAILURE",
    "DUPLICATE_ISSUANCE", "GENESIS_MISALLOCATION", "TEST_CONTAMINATION",
    "SHADOW_LEDGER", "UNCONFIRMED_TX", "UNSUPPORTED_RESERVE_CLAIM",
}

# --- discovery queries ------------------------------------------------------

# The vault surface exists under both dbo."VaultBalances" (EF) and
# fabric.VaultBalances (model) depending on the estate; resolved dynamically.
TABLE_EXISTS_SQL = (
    "SELECT CASE WHEN EXISTS(SELECT 1 FROM INFORMATION_SCHEMA.TABLES "
    "WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?) THEN 1 ELSE 0 END"
)

VAULT_ATTRIBUTED_SQL = r"""
SELECT a.vault_id, a.currency, SUM(a.amount) AS evidenced_total,
       COUNT(*) AS attribution_count
  FROM settlement.vault_attributions a
 GROUP BY a.vault_id, a.currency
"""

VAULT_BALANCE_SQL = r"""
SELECT "VaultId", "Currency", "AvailableBalance", "ReservedBalance"
  FROM dbo."VaultBalances"
"""

POR_LINES_SQL = r"""
SELECT l.Id, l.AssetCode, l.ReportedValue, l.VerifiedValue, l.Discrepancy,
       l.Currency, p.AttestationNumber, p.MerkleRoot, l.IsVerified
  FROM sovereign.proof_of_reserves_asset_lines l
  JOIN sovereign.proof_of_reserves p ON p.Id = l.ProofOfReservesId
"""

REGISTERED_ASSETS_SQL = (
    "SELECT asset_code, symbol, asset_class, network, contract_address, "
    "custody_location, wallet_address, classification "
    "FROM exchange.asset_definitions"
)

# --- writes ------------------------------------------------------------------

UPSERT_CUSTODY_SQL = r"""
MERGE exchange.custody_accounts WITH (HOLDLOCK) AS tgt
USING (SELECT ? AS custody_account_id) AS src
  ON tgt.custody_account_id = src.custody_account_id
WHEN MATCHED THEN UPDATE SET
    status = ?, evidence_ref = ?, runbook_id = ?, correlation_id = ?,
    updated_at = SYSUTCDATETIME()
WHEN NOT MATCHED THEN INSERT (
    custody_account_id, asset_code, custody_source, vault_id, wallet_address,
    network, status, evidence_ref, runbook_id, correlation_id
) VALUES (?,?,?,?,?,?,?,?,?,?);
"""

INSERT_BALANCE_SQL = r"""
INSERT INTO exchange.verified_balances
    (asset_code, custody_account_id, internal_ledger_balance,
     external_verified_balance, verified_balance, transferable_balance,
     verification_method, evidence_ref, source_ref, runbook_id,
     correlation_id)
VALUES (?,?,?,?,?,?,?,?,?,?,?);
"""

INSERT_QUARANTINE_SQL = r"""
INSERT INTO exchange.quarantined_assets
    (asset_code, claimed_balance, claimed_source, dispute_reason, detail,
     evidence_ref, runbook_id, correlation_id)
VALUES (?,?,?,?,?,?,?,?);
"""

AUDIT_SQL = r"""
INSERT INTO exchange.audit_events
    (event_type, correlation_id, causation_id, actor, runbook_id, payload)
VALUES (?,?,?,?,?,?);
"""

# An asset discovered through balance evidence (a vault row or PoR line the
# seed never knew about) gets a minimal UNVERIFIED definition so custody and
# balance rows satisfy the FK. Discovery via evidence alone never promotes a
# definition past UNVERIFIED — that requires VERIFIED_DEFINITION evidence.
ENSURE_ASSET_SQL = r"""
MERGE exchange.asset_definitions WITH (HOLDLOCK) AS tgt
USING (SELECT ? AS asset_code) AS src
  ON tgt.asset_code = src.asset_code
WHEN NOT MATCHED THEN INSERT (
    asset_code, symbol, name, asset_class, custody_location, classification,
    provenance, runbook_id, correlation_id
) VALUES (?,?,?,?,?,N'UNVERIFIED',?,?,?);
"""


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "exchange.asset.balance.register",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "createsValue": False,
                **extra,
            },
            indent=2,
            default=str,
        )
    )


def fail(correlation_id: str, reason: str, **extra: Any) -> None:
    emit("FAILED", correlation_id, reason, **extra)
    raise SystemExit(1)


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
    supplied = [n for n in FORBIDDEN_PARAMETERS if n in parameters]
    if supplied:
        fail(
            correlation_id,
            "the figure is read from evidence and cannot be supplied",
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
    for claim in parameters.get("quarantineClaims") or []:
        reason = claim.get("disputeReason") if isinstance(claim, dict) else None
        if reason not in DISPUTE_REASONS:
            fail(correlation_id, "invalid disputeReason", disputeReason=reason)
    return parameters.get("execute") is True


def _dec(value: Any) -> Decimal:
    return Decimal(str(value if value is not None else 0))


def _table_exists(cur, schema: str, table: str) -> bool:
    cur.execute(TABLE_EXISTS_SQL, (schema, table))
    return bool(cur.fetchone()[0])


def _load_envelope(path: Path, correlation_id: str) -> dict[str, Any]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if doc.get("status") != "ATTESTED":
        fail(correlation_id, "evidence envelope is not ATTESTED", file=str(path))
    required = ("assetCode", "confirmedBalance", "network")
    missing = [k for k in required if doc.get(k) is None]
    if missing:
        fail(
            correlation_id, "evidence envelope missing required fields",
            file=str(path), missing=missing,
        )
    doc["_sha256"] = digest
    doc["_path"] = str(path)
    return doc


def build_truth_table(
    cur, parameters: dict[str, Any], correlation_id: str
) -> tuple[list[dict], list[dict], list[str]]:
    """Reconcile registered assets against evidence.

    Returns (verified_rows, quarantine_rows, notes). verified_rows are shaped
    for exchange.verified_balances; quarantine_rows for quarantined_assets.
    """
    notes: list[str] = []
    verified: list[dict] = []
    quarantine: list[dict] = []

    cur.execute(REGISTERED_ASSETS_SQL)
    assets = {
        row[0]: {
            "asset_code": row[0], "symbol": row[1], "asset_class": row[2],
            "network": row[3], "contract_address": row[4],
            "custody_location": row[5], "wallet_address": row[6],
            "classification": row[7],
        }
        for row in cur.fetchall()
    }
    only = parameters.get("assetCode")
    if only:
        assets = {k: v for k, v in assets.items() if k == only}
        if not assets:
            fail(correlation_id, "assetCode is not registered", assetCode=only)

    # ---- VAULT_ATTRIBUTION path --------------------------------------------
    has_attributions = _table_exists(cur, "settlement", "vault_attributions")
    has_vault_balances = _table_exists(cur, "dbo", "VaultBalances")
    if has_attributions and has_vault_balances:
        cur.execute(VAULT_ATTRIBUTED_SQL)
        attributed = {r[0]: {"currency": r[1], "evidenced": _dec(r[2]),
                             "count": r[3]} for r in cur.fetchall()}
        cur.execute(VAULT_BALANCE_SQL)
        vault_balances = {
            r[0]: {"currency": r[1], "available": _dec(r[2]),
                   "reserved": _dec(r[3])}
            for r in cur.fetchall()
        }
        wanted_vaults = set(parameters.get("vaultIds") or vault_balances.keys())
        for vault_id in sorted(wanted_vaults):
            vb = vault_balances.get(vault_id)
            if vb is None:
                continue
            code = (vb["currency"] or "").upper()
            if code not in assets:
                # register a thin definition so the truth table is complete
                assets[code] = {
                    "asset_code": code, "symbol": code,
                    "asset_class": "FIAT_CUSTODY_CLAIM", "network": None,
                    "contract_address": None, "custody_location": "KOREVAULT",
                    "wallet_address": None, "classification": "UNVERIFIED",
                }
            evidence = attributed.get(vault_id)
            external = _dec(evidence["evidenced"]) if evidence else Decimal(0)
            internal = _dec(vb["available"])
            custody_id = f"CUST-VAULT-{vault_id}"
            if external > 0:
                verified.append({
                    "asset_code": code,
                    "custody_account_id": custody_id,
                    "custody": {
                        "custody_source": "KOREVAULT", "vault_id": vault_id,
                        "wallet_address": None, "network": None,
                        "status": "CONFIRMED",
                        "evidence_ref": f"settlement.vault_attributions:{vault_id}",
                    },
                    "internal_ledger_balance": internal,
                    "external_verified_balance": external,
                    "verified_balance": min(internal, external),
                    "transferable_balance": min(internal, external),
                    "verification_method": "VAULT_ATTRIBUTION",
                    "evidence_ref": f"vault-attributions:{vault_id}:{code}",
                    "source_ref": vault_id,
                })
            if internal > external:
                quarantine.append({
                    "asset_code": code,
                    "claimed_balance": internal - external,
                    "claimed_source": f'dbo."VaultBalances":{vault_id}',
                    "dispute_reason": "UNSUPPORTED_RESERVE_CLAIM",
                    "detail": (
                        f"reported balance {internal} exceeds bank-evidenced "
                        f"attributions {external} — the excess was written, "
                        "not evidenced"
                    ),
                    "evidence_ref": f"settlement.vault_attributions:{vault_id}",
                })
            elif internal > 0 and external == 0:
                notes.append(
                    f"vault {vault_id}: balance {internal} {code} has zero "
                    "bank attribution — quarantined in full"
                )
    else:
        notes.append(
            "settlement.vault_attributions / dbo.VaultBalances not present — "
            "VAULT_ATTRIBUTION path skipped"
        )

    # ---- POR_ASSET_LINE path ------------------------------------------------
    if _table_exists(cur, "sovereign", "proof_of_reserves_asset_lines"):
        cur.execute(POR_LINES_SQL)
        for line_id, code, reported, verified_v, discrepancy, ccy, attn, \
                merkle, is_verified in cur.fetchall():
            if only and code != only:
                continue
            reported_d, verified_d = _dec(reported), _dec(verified_v)
            if not is_verified:
                # A line the attestation itself marks unverified can never
                # register a balance; a nonzero verified figure on an
                # unverified line is contradictory evidence — quarantine it.
                if verified_d > 0:
                    quarantine.append({
                        "asset_code": code,
                        "claimed_balance": verified_d,
                        "claimed_source": f"proof_of_reserves:{attn}",
                        "dispute_reason": "UNSUPPORTED_RESERVE_CLAIM",
                        "detail": (
                            f"PoR line {line_id} is flagged unverified "
                            f"(IsVerified=0) yet carries VerifiedValue "
                            f"{verified_d} — contradictory evidence"
                        ),
                        "evidence_ref": f"por-line:{line_id}",
                    })
                continue
            custody_id = f"CUST-POR-{attn}"
            verified.append({
                "asset_code": code,
                "custody_account_id": custody_id,
                "custody": {
                    "custody_source": "EXTERNAL_CUSTODIAN",
                    "vault_id": None, "wallet_address": None, "network": None,
                    "status": "CONFIRMED",
                    "evidence_ref": f"por:{attn}#line:{line_id}",
                },
                "internal_ledger_balance": reported_d,
                "external_verified_balance": verified_d,
                "verified_balance": min(reported_d, verified_d),
                "transferable_balance": min(reported_d, verified_d),
                "verification_method": "POR_ASSET_LINE",
                "evidence_ref": f"por-line:{line_id}",
                "source_ref": f"{attn}:{merkle}",
            })
            if reported_d > verified_d:
                quarantine.append({
                    "asset_code": code,
                    "claimed_balance": reported_d - verified_d,
                    "claimed_source": f"proof_of_reserves:{attn}",
                    "dispute_reason": "UNSUPPORTED_RESERVE_CLAIM",
                    "detail": (
                        f"PoR line {line_id} reported {reported_d} vs verified "
                        f"{verified_d} (attestation {attn})"
                    ),
                    "evidence_ref": f"por-line:{line_id}",
                })
    else:
        notes.append("sovereign.proof_of_reserves_asset_lines not present")

    # ---- EVIDENCE_ENVELOPE path ---------------------------------------------
    for item in parameters.get("evidenceEnvelopes") or []:
        env = _load_envelope(Path(item), correlation_id)
        code = str(env["assetCode"]).upper()
        if only and code != only:
            continue
        external = _dec(env["confirmedBalance"])
        custody_id = (
            f"CUST-ONCHAIN-{code}-{(env.get('walletAddress') or 'na')[-8:]}"
        )
        # A custody wallet that was actually read is CONFIRMED; a wallet under
        # an attested-but-undeployed contract is contradicted — SUSPENDED.
        custody_status = (
            "SUSPENDED" if env.get("contractDeployed") is False else "CONFIRMED"
        )
        # The internal side for an on-chain asset is the internal ledger's
        # claim (ledger.ledger_entries CUSTODY_ALLOCATION credits bound to
        # this custody account + currency). This runbook invents none: where
        # no ledger claim exists the asset is verified against an explicit
        # zero and the external evidence is quarantined rather than trusted.
        internal = Decimal(0)
        if _table_exists(cur, "ledger", "ledger_entries"):
            cur.execute(
                "SELECT ISNULL(SUM(amount_cents),0) FROM ledger.ledger_entries "
                "WHERE account_id = ? AND currency = ? AND entry_type = "
                "'CUSTODY_ALLOCATION'",
                (custody_id, code),
            )
            internal = _dec(cur.fetchone()[0])
        verified.append({
            "asset_code": code,
            "custody_account_id": custody_id,
            "custody": {
                "custody_source": "ONCHAIN_WALLET",
                "vault_id": None,
                "wallet_address": env.get("walletAddress"),
                "network": env.get("network"),
                "status": custody_status,
                "evidence_ref": env["_path"],
            },
            "internal_ledger_balance": internal,
            "external_verified_balance": external,
            "verified_balance": min(internal, external),
            "transferable_balance": min(internal, external),
            "verification_method": "EVIDENCE_ENVELOPE",
            "evidence_ref": f"envelope:{env['_sha256']}",
            "source_ref": env.get("blockNumber"),
        })
        if internal == 0 and external > 0:
            quarantine.append({
                "asset_code": code,
                "claimed_balance": external,
                "claimed_source": env["_path"],
                "dispute_reason": "SHADOW_LEDGER",
                "detail": (
                    "external evidence exists but the internal ledger has no "
                    "claim — verified at zero until an internal custody "
                    "record is created and re-verified"
                ),
                "evidence_ref": f"envelope:{env['_sha256']}",
            })
        elif internal > external:
            quarantine.append({
                "asset_code": code,
                "claimed_balance": internal - external,
                "claimed_source": f"ledger.ledger_entries:{custody_id}",
                "dispute_reason": "UNSUPPORTED_RESERVE_CLAIM",
                "detail": (
                    f"internal ledger claims {internal} but on-chain "
                    f"evidence supports only {external} — the excess was "
                    "written, not evidenced"
                ),
                "evidence_ref": f"envelope:{env['_sha256']}",
            })

    # ---- Explicit quarantine claims (figures read from source, not params) --
    for claim in parameters.get("quarantineClaims") or []:
        source_ref = str(claim["sourceRef"])
        claimed = Decimal(0)
        src = Path(source_ref)
        if src.is_file():
            # A quarantined claim is a claim, not evidence — read the file as
            # plain JSON; it does not need an ATTESTED seal.
            doc = json.loads(src.read_text(encoding="utf-8"))
            for key in ("claimed_balance", "claimedBalance", "reserve_eur",
                        "callable_eur", "balance", "amount"):
                if doc.get(key) is not None:
                    claimed = _dec(doc[key])
                    break
            if claimed == 0:
                vault = doc.get("vault") if isinstance(doc, dict) else None
                if isinstance(vault, dict):
                    for key in ("reserve_eur", "callable_eur",
                                "remaining_callable_eur"):
                        if vault.get(key) is not None:
                            claimed = _dec(vault[key])
                            break
        quarantine.append({
            "asset_code": str(claim["assetCode"]).upper(),
            "claimed_balance": claimed,
            "claimed_source": source_ref,
            "dispute_reason": claim["disputeReason"],
            "detail": claim.get("detail"),
            "evidence_ref": source_ref,
        })

    # ---- Anything registered with no evidence at all ------------------------
    evidenced_codes = {v["asset_code"] for v in verified}
    for code, asset in sorted(assets.items()):
        if code in evidenced_codes:
            continue
        notes.append(
            f"{code}: registered ({asset['classification']}) — no balance "
            "evidence found; no verified balance written"
        )

    return verified, quarantine, notes


def _apply(cur, connection, verified, quarantine, correlation_id, actor) -> dict:
    written = {"verifiedBalances": 0, "custodyAccounts": 0,
               "quarantined": 0, "skippedDuplicateEvidence": 0,
               "discoveredAssets": 0}
    # Register discovered asset definitions first so custody/balance FKs hold.
    # Class derives from the custody source that produced the evidence; a
    # quarantine-only claim is a custody claim by definition.
    class_for_source = {
        "KOREVAULT": "FIAT_CUSTODY_CLAIM",
        "EXTERNAL_CUSTODIAN": "FIAT_CUSTODY_CLAIM",
        "ONCHAIN_WALLET": "WRAPPED_ASSET",
        "INTERNAL_LEDGER": "INTERNAL_SETTLEMENT",
    }
    discovered: dict[str, dict] = {}
    for v in verified:
        discovered.setdefault(v["asset_code"], {
            "asset_class": class_for_source.get(
                v["custody"]["custody_source"], "FIAT_CUSTODY_CLAIM"
            ),
            "custody_location": v["custody"].get("vault_id")
                or v["custody"].get("network") or "EXTERNAL",
            "source": v["custody"].get("evidence_ref"),
        })
    for q in quarantine:
        discovered.setdefault(q["asset_code"], {
            "asset_class": "FIAT_CUSTODY_CLAIM",
            "custody_location": "DISPUTED",
            "source": q["claimed_source"],
        })
    for code, spec in sorted(discovered.items()):
        cur.execute(
            "SELECT classification FROM exchange.asset_definitions "
            "WHERE asset_code = ?",
            (code,),
        )
        if cur.fetchone() is not None:
            continue
        provenance = json.dumps(
            [{"kind": "balance_evidence", "ref": spec["source"]}]
        )
        cur.execute(
            ENSURE_ASSET_SQL,
            (code, code, code, code, spec["asset_class"],
             spec["custody_location"], provenance, RUNBOOK_ID, correlation_id),
        )
        written["discoveredAssets"] += 1
    for v in verified:
        # Custody is a mapping, not a balance — a wallet that was actually
        # observed is recorded even when it reads zero.
        c = v["custody"]
        cur.execute(
            UPSERT_CUSTODY_SQL,
            (
                v["custody_account_id"], c["status"], c["evidence_ref"],
                RUNBOOK_ID, correlation_id,
                v["custody_account_id"], v["asset_code"], c["custody_source"],
                c["vault_id"], c["wallet_address"], c["network"], c["status"],
                c["evidence_ref"], RUNBOOK_ID, correlation_id,
            ),
        )
        written["custodyAccounts"] += 1
        if v["verified_balance"] <= 0:
            continue  # an empty verified row proves nothing; quarantine carries it
        cur.execute(
            "SELECT 1 FROM exchange.verified_balances WHERE evidence_ref = ?",
            (v["evidence_ref"],),
        )
        if cur.fetchone() is not None:
            written["skippedDuplicateEvidence"] += 1
            continue  # recognise-once: evidence already consumed
        cur.execute(
            INSERT_BALANCE_SQL,
            (
                v["asset_code"], v["custody_account_id"],
                v["internal_ledger_balance"], v["external_verified_balance"],
                v["verified_balance"], v["transferable_balance"],
                v["verification_method"], v["evidence_ref"], str(v["source_ref"]),
                RUNBOOK_ID, correlation_id,
            ),
        )
        written["verifiedBalances"] += 1
        # A verified balance on the same evidence satisfies an open
        # SHADOW_LEDGER quarantine (internal claim now exists).
        cur.execute(
            "UPDATE exchange.quarantined_assets SET status = 'REMEDIATED', "
            "resolved_at = SYSUTCDATETIME() WHERE asset_code = ? AND "
            "dispute_reason = 'SHADOW_LEDGER' AND status = 'QUARANTINED' "
            "AND evidence_ref = ?",
            (v["asset_code"], v["evidence_ref"]),
        )
        if cur.rowcount > 0:
            written.setdefault("quarantinesResolved", 0)
            written["quarantinesResolved"] += cur.rowcount
    for q in quarantine:
        cur.execute(
            INSERT_QUARANTINE_SQL,
            (
                q["asset_code"], q["claimed_balance"], q["claimed_source"],
                q["dispute_reason"], q.get("detail"), q.get("evidence_ref"),
                RUNBOOK_ID, correlation_id,
            ),
        )
        written["quarantined"] += 1
    cur.execute(
        AUDIT_SQL,
        (
            "exchange.asset.balances.registered",
            correlation_id,
            correlation_id,
            actor,
            RUNBOOK_ID,
            json.dumps({"written": written}, sort_keys=True, default=str),
        ),
    )
    connection.commit()
    return written


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID") or str(uuid.uuid4())
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)
    actor = os.environ.get("KORENET_RUNBOOK_ACTOR", "runbook-executor")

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
            verified, quarantine, notes = build_truth_table(
                cur, parameters, correlation_id
            )
            truth_table = [
                {
                    "asset_id": v["asset_code"],
                    "internal_ledger_balance": str(v["internal_ledger_balance"]),
                    "verified_external_balance": str(
                        v["external_verified_balance"]
                    ),
                    "verified_balance": str(v["verified_balance"]),
                    "transferable_balance": str(v["transferable_balance"]),
                    "asset_classification": (
                        "VERIFIED" if v["verified_balance"] > 0 else "UNVERIFIED"
                    ),
                    "verification_method": v["verification_method"],
                    "provenance": [v["evidence_ref"], v["source_ref"]],
                }
                for v in verified
            ] + [
                {
                    "asset_id": q["asset_code"],
                    "internal_ledger_balance": str(q["claimed_balance"]),
                    "verified_external_balance": "0",
                    "verified_balance": "0",
                    "transferable_balance": "0",
                    "asset_classification": "QUARANTINED",
                    "dispute_reason": q["dispute_reason"],
                    "provenance": [q["claimed_source"]],
                }
                for q in quarantine
            ]
            if not should_execute:
                connection.rollback()
                emit(
                    "DRY_RUN",
                    correlation_id,
                    "asset truth table generated (no writes)",
                    assets=truth_table,
                    counts={
                        "verified": sum(
                            1 for v in verified if v["verified_balance"] > 0
                        ),
                        "unverified": sum(
                            1 for v in verified if v["verified_balance"] == 0
                        ),
                        "quarantined": len(quarantine),
                    },
                    notes=notes,
                )
                return
            written = _apply(
                cur, connection, verified, quarantine, correlation_id, actor
            )
    finally:
        connection.close()

    emit(
        "COMPLETED",
        correlation_id,
        "evidence-verified balances registered; unsupported claims quarantined",
        written=written,
        assets=truth_table,
        notes=notes,
    )


if __name__ == "__main__":
    run()
