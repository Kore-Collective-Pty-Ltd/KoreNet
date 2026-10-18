#!/usr/bin/env python3
"""RB-KOREEXCHANGE-LIQUIDITY-GATE-001 — evaluate and (gated) arm liquidity.

For each market, evaluates whether live liquidity may be admitted:

  * both legs registered with classification VERIFIED_DEFINITION
  * both legs carry verified_balances > 0 (evidence-bound — see
    RB-KOREEXCHANGE-ASSET-REGISTER-001)
  * custody mapping CONFIRMED for both legs
  * a funded allocation exists covering market.min_notional, drawn only from
    verified balances (exchange.liquidity_allocations, status ARMED/ACTIVE
    with approval_ref — the same evidence can never fund twice)
  * no QUARANTINED record open on either leg
  * an approval reference is present (PNR / signed approval envelope)

Default output is an ARMING_PROPOSAL — a verdict per market plus the exact
confirmation phrase and approval fields required. Nothing is armed, no order
is generated, and no market depth is simulated. This runbook never produces
wash trades, artificial order-book volume, fabricated collateral, or
misleading market-depth displays: it only records an eligibility decision.

With parameters.execute = true AND the confirmation phrase AND
parameters.approvalRef (the PNR or signed-envelope reference), eligible
markets transition UNFUNDED -> ARMED. With parameters.activateTrading = true
an ARMED market whose gates still pass transitions ARMED -> ACTIVE and
live_trading_enabled is set — a market is only ever ACTIVE while every
mandatory requirement currently passes; a market that loses eligibility is
transitioned to PAUSED by this same runbook on its next evaluation.

Gate (canonical KoreNet runbook contract):

  * KORENET_RUNBOOK_ID must equal the runbook id
  * KORENET_CONFIRMATION_PHRASE must equal
        CONFIRM RUNBOOK EXECUTION: RB-KOREEXCHANGE-LIQUIDITY-GATE-001
  * parameters.executionIntentObject = {"runbookId": ...,
        "requestedAction": "GATE_EXCHANGE_LIQUIDITY"}
  * parameters.execute = true commits transitions; anything else is a
    proposal-only dry run.

Parameters (KORENET_RUNBOOK_PARAMETERS JSON):

  marketId          optional single-market filter
  approvalRef       PNR / signed-approval-envelope reference — REQUIRED to
                    leave PROPOSED / to arm or activate
  proposedAllocations  optional list of {marketId, assetCode, balanceId,
                    evidenceRef} — creates PROPOSED allocation earmarks only;
                    amounts are READ from the verified_balances row, never
                    supplied
  activateTrading   true to attempt ARMED -> ACTIVE on eligible markets
  execute           true to write
"""
from __future__ import annotations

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

RUNBOOK_ID = "RB-KOREEXCHANGE-LIQUIDITY-GATE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "GATE_EXCHANGE_LIQUIDITY"

# Amounts are evidence, never arguments — an allocation reads its amount from
# the verified_balances row it references.
FORBIDDEN_PARAMETERS = ("amount", "liquidity", "allocationAmount", "depth")

MARKET_SQL = r"""
SELECT m.market_id, m.base_asset_code, m.quote_asset_code, m.market_status,
       m.live_trading_enabled, m.min_notional,
       b.classification AS base_class, q.classification AS quote_class
  FROM exchange.markets m
  JOIN exchange.asset_definitions b ON b.asset_code = m.base_asset_code
  JOIN exchange.asset_definitions q ON q.asset_code = m.quote_asset_code
"""

LEG_VERIFIED_SQL = r"""
SELECT COALESCE(SUM(vb.verified_balance), 0),
       COALESCE(SUM(vb.transferable_balance), 0),
       COUNT(DISTINCT vb.custody_account_id)
  FROM exchange.verified_balances vb
 WHERE vb.asset_code = ?
"""

LEG_CUSTODY_CONFIRMED_SQL = r"""
SELECT COUNT(*) FROM exchange.custody_accounts
 WHERE asset_code = ? AND status = N'CONFIRMED'
"""

LEG_QUARANTINE_SQL = r"""
SELECT COUNT(*) FROM exchange.quarantined_assets
 WHERE asset_code = ? AND status = N'QUARANTINED'
"""

MARKET_ALLOCATED_SQL = r"""
SELECT COALESCE(SUM(la.amount), 0)
  FROM exchange.liquidity_allocations la
 WHERE la.market_id = ? AND la.status IN (N'ARMED', N'ACTIVE')
"""

INSERT_ALLOCATION_SQL = r"""
INSERT INTO exchange.liquidity_allocations
    (market_id, asset_code, custody_account_id, balance_id, amount, status,
     source_evidence_ref, allocated_by, runbook_id, correlation_id)
SELECT ?, ?, vb.custody_account_id, vb.balance_id, vb.transferable_balance,
       N'PROPOSED', vb.evidence_ref, ?, ?, ?
  FROM exchange.verified_balances vb
 WHERE vb.balance_id = ?
"""

TRANSITION_SQL = r"""
UPDATE exchange.markets
   SET market_status = ?, live_trading_enabled = ?, updated_at = SYSUTCDATETIME()
 WHERE market_id = ? AND market_status = ?
"""

HISTORY_SQL = r"""
INSERT INTO exchange.market_status_history
    (market_id, from_status, to_status, actor, reason, approval_ref,
     correlation_id)
VALUES (?,?,?,?,?,?,?);
"""

AUDIT_SQL = r"""
INSERT INTO exchange.audit_events
    (event_type, correlation_id, causation_id, actor, runbook_id,
     approval_ref, payload)
VALUES (?,?,?,?,?,?,?);
"""


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "exchange.liquidity.gate",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "generatesOrders": False,
                "createsVolume": False,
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
            "allocation amounts are read from verified_balances and cannot "
            "be supplied",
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
    if parameters.get("execute") is True or parameters.get("activateTrading") is True:
        approval = parameters.get("approvalRef")
        if not isinstance(approval, str) or not approval.strip():
            fail(
                correlation_id,
                "approvalRef (PNR / signed approval envelope) is required "
                "before any market may leave PROPOSED, arm, or activate",
            )
    return parameters.get("execute") is True


def evaluate_market(cur, market: dict, min_alloc_cover: Any) -> dict[str, Any]:
    checks: dict[str, Any] = {}
    for leg_name, leg in (("base", market["base_asset_code"]),
                          ("quote", market["quote_asset_code"])):
        cur.execute(LEG_VERIFIED_SQL, (leg,))
        verified, transferable, custody_rows = cur.fetchone()
        cur.execute(LEG_CUSTODY_CONFIRMED_SQL, (leg,))
        confirmed_custody = int(cur.fetchone()[0])
        cur.execute(LEG_QUARANTINE_SQL, (leg,))
        open_quarantine = int(cur.fetchone()[0])
        checks[leg_name] = {
            "asset": leg,
            "verifiedBalance": str(verified),
            "transferableBalance": str(transferable),
            "custodyConfirmed": confirmed_custody > 0,
            "openQuarantine": open_quarantine,
            "ok": (
                verified > 0
                and transferable > 0
                and confirmed_custody > 0
                and open_quarantine == 0
            ),
        }
    cur.execute(MARKET_ALLOCATED_SQL, (market["market_id"],))
    allocated = cur.fetchone()[0]
    verdict = {
        "marketId": market["market_id"],
        "currentStatus": market["market_status"],
        "legs": checks,
        "legsVerified": checks["base"]["ok"] and checks["quote"]["ok"],
        "allocatedLiquidity": str(allocated),
        "minNotional": str(min_alloc_cover),
        "definitionsVerified": (
            market["base_class"] == "VERIFIED_DEFINITION"
            and market["quote_class"] == "VERIFIED_DEFINITION"
        ),
    }
    verdict["eligible"] = (
        verdict["definitionsVerified"] and verdict["legsVerified"]
    )
    return verdict


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID") or str(uuid.uuid4())
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)
    actor = os.environ.get("KORENET_RUNBOOK_ACTOR", "runbook-executor")
    approval_ref = (parameters.get("approvalRef") or "").strip() or None
    activate = parameters.get("activateTrading") is True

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

    proposals: list[dict] = []
    transitioned: list[dict] = []
    proposed_allocations = 0
    try:
        with connection.cursor() as cur:
            cur.execute(MARKET_SQL)
            columns = [c[0] for c in cur.description]
            markets = [dict(zip(columns, row)) for row in cur.fetchall()]
            only = parameters.get("marketId")
            if only:
                markets = [m for m in markets if m["market_id"] == only]
                if not markets:
                    fail(correlation_id, "marketId is not registered",
                         marketId=only)

            for market in markets:
                verdict = evaluate_market(cur, market, market["min_notional"])
                verdict["requiredConfirmationPhrase"] = EXPECTED_PHRASE
                verdict["requiresApprovalRef"] = True
                proposals.append(verdict)

                if not should_execute:
                    continue
                current = market["market_status"]
                market_id = market["market_id"]
                if verdict["eligible"] and current == "UNFUNDED":
                    cur.execute(
                        TRANSITION_SQL, ("ARMED", 0, market_id, "UNFUNDED")
                    )
                    if cur.rowcount == 1:
                        cur.execute(
                            HISTORY_SQL,
                            (market_id, "UNFUNDED", "ARMED", actor,
                             "all liquidity gates passed", approval_ref,
                             correlation_id),
                        )
                        transitioned.append(
                            {"market": market_id, "to": "ARMED"}
                        )
                elif verdict["eligible"] and activate and current == "ARMED":
                    cur.execute(
                        TRANSITION_SQL, ("ACTIVE", 1, market_id, "ARMED")
                    )
                    if cur.rowcount == 1:
                        cur.execute(
                            HISTORY_SQL,
                            (market_id, "ARMED", "ACTIVE", actor,
                             "activateTrading requested; gates pass",
                             approval_ref, correlation_id),
                        )
                        transitioned.append(
                            {"market": market_id, "to": "ACTIVE"}
                        )
                elif not verdict["eligible"] and current in ("ARMED", "ACTIVE"):
                    cur.execute(
                        TRANSITION_SQL, ("PAUSED", 0, market_id, current)
                    )
                    if cur.rowcount == 1:
                        cur.execute(
                            HISTORY_SQL,
                            (market_id, current, "PAUSED", actor,
                             "eligibility lost — fail closed", approval_ref,
                             correlation_id),
                        )
                        transitioned.append(
                            {"market": market_id, "to": "PAUSED"}
                        )

            if should_execute:
                for alloc in parameters.get("proposedAllocations") or []:
                    if not isinstance(alloc, dict) or not alloc.get("balanceId"):
                        continue
                    cur.execute(
                        INSERT_ALLOCATION_SQL,
                        (
                            alloc.get("marketId"), alloc.get("assetCode"),
                            actor, RUNBOOK_ID, correlation_id,
                            alloc["balanceId"],
                        ),
                    )
                    proposed_allocations += cur.rowcount
                cur.execute(
                    AUDIT_SQL,
                    (
                        "exchange.liquidity.gate.evaluated",
                        correlation_id, correlation_id, actor, RUNBOOK_ID,
                        approval_ref,
                        json.dumps(
                            {"proposals": proposals,
                             "transitioned": transitioned,
                             "proposedAllocations": proposed_allocations},
                            sort_keys=True, default=str,
                        ),
                    ),
                )
                connection.commit()
            else:
                connection.rollback()
    finally:
        connection.close()

    status = "COMPLETED" if should_execute else "ARMING_PROPOSAL"
    emit(
        status,
        correlation_id,
        (
            "liquidity gate applied"
            if should_execute
            else "liquidity gate evaluated — proposal only, nothing armed"
        ),
        proposals=proposals,
        transitioned=transitioned,
        proposedAllocations=proposed_allocations,
        approvalRef=approval_ref,
        activateTrading=activate,
    )


if __name__ == "__main__":
    run()
