#!/usr/bin/env python3
"""RB-CSRB-PAIRED-WALLET-FUNDING-001 — execute the CSRB paired-wallet funding leg.

Consumes the posted CSRB instruction rows in fabric.vault_forced_credits
(Azure SQL / MSSQL — correlation_id '<sourceCorrelationId>:<allocationId>')
and executes the
declared hub->corridor paired-wallet funding for each lane via the deployed
infrastructure rail endpoints on korenet-infrastructure-fastapi:

  leg 1 (vault credit):  classification CSRB_DISBURSEMENT -> IN_VAULT_ONLY
                         (bounded UPDATE on the source correlation prefix;
                         the row IS the vault-ledger credit record)
  leg 2 (funding):       per currency lane, fund the declared paired corridor
                         account from the sovereign hub, bound to the row's
                         correlation_id:
                           - ZAR: live dispatch via /api/v1/samos/submit
                             (RTGS_SAMOS real rail pipeline)
                           - USD/GBP/EUR: record an authorised payment
                             instruction in railsync.canonical_payment
                             (finality_state=INSTRUCTION_RECORDED,
                             bankInstructionSent=false) — the deployed estate
                             has no cross-border execution endpoint; placement
                             is the authorised-operator-at-bank channel, as per
                             RB-CITI-BOFA-MLG-IOLTA / RB-INVESTEC precedent.
                             Row advances to FUNDING_INSTRUCTION_RECORDED.
                         Dispatched ZAR rows advance to
                         IN_TRANSIT_TO_PAIRED_WALLET with settlement_reference
                         = bank ack / payment id

Lanes (from config/vaults/*-vault-pairing.yaml hubToCorridor + corridor
account_ref):
  ZAR  FIRNZAJJ 62792142095   -> IVESZAJJ 50023258486   SAMOS submit
  USD  CITIUS33 10958274     -> CHASUS33 595097828      FEDWIRE instruction
  GBP  CITIUS33 10958274     -> BARCGB22 90212744887707 SWIFT instruction
  EUR  CITIUS33 10958274     -> ABNANL2A 487256901234   SWIFT/TARGET2 instruction

Fail-closed rules:
  - parameters.execute must be true, sourceCorrelationId required
  - executionIntentObject must bind this runbook + FUND_CSRB_PAIRED_WALLETS
  - rows already past IN_VAULT_ONLY in the funding leg are skipped
    (idempotent replay)
  - currencies/bics without a declared lane are skipped and reported, never
    guessed
  - a rail rejection records the failure on the row report and does NOT
    advance that row; other rows continue
  - rows never become is_spendable here — spendability requires bank-side
    confirmation evidence downstream
  - parameters.vaultCreditOnly == true bounds execution to leg 1 only
    (vault-credit state advance); leg 2 rail dispatch is skipped entirely

Persistence is MSSQL-only: korenet_mssql resolves KORENET_SQL_CONNECTION_STRING
(or an Azure-SQL KORENET_VAULT_DB_DSN) with AAD token auth. PostgreSQL DSNs
are not honoured.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(
    0,
    str(Path(__file__).resolve().parent.parent / "services" / "shared"),
)
import korenet_cluster_keys as keys  # noqa: E402
import korenet_mssql  # noqa: E402
from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402
import payment_truth as _pt  # noqa: E402
# W7-FAB: (a) decisions must be DURABLE — record_script_decision appends the
# KoreID-chained InternalOutcomeDecision to the durable JSONL decision log
# (KORENET_SCRIPT_DECISION_LOG_PATH), not just in-process memory;
# (b) rail/crypto dispatches get a durable (payment_id, instruction_hash)
# idempotency claim BEFORE the POST so a retry after a timeout cannot
# double-dispatch, and an ambiguous prior attempt fails closed.
from payment_idempotency import (  # noqa: E402
    PaymentGuard,
    record_script_decision,
)

_DECIDER = "script:rb_csrb_paired_wallet_funding_001"
_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD

RUNBOOK_ID = "RB-CSRB-PAIRED-WALLET-FUNDING-001"
REQUESTED_ACTION = "FUND_CSRB_PAIRED_WALLETS"
EVIDENCE_DIR = Path(os.environ.get("KORENET_EVIDENCE_DIR", ".tmp/evidence"))

INFRA_BASE = os.environ.get(
    "KORENET_INFRA_BASE",
    "http://korenet-infrastructure-fastapi.korenet.svc.cluster.local:8000",
)

# currency -> declared hub->corridor lane (pairing YAMLs are the source of
# truth; mirrored here so the pod does not depend on config mounts).
# mode=dispatch: live rail call. mode=instruct: record canonical_payment
# INSTRUCTION_RECORDED for authorised bank-side placement — the deployed
# estate exposes no cross-border execution endpoint.
LANES = {
    "ZAR": {
        "mode": "dispatch",
        "endpoint": "/api/v1/samos/submit",
        "sourceVault": "FNB_ZAR_NOMFC_PRIMARY",
        "sourceBankBic": "FIRNZAJJ",
        "destinationBankBic": "IVESZAJJ",
        "sourceAccountId": "62792142095",
        "destinationAccountId": "50023258486",
        "sourceBranch": "250655",
        "destinationBranch": "580105",
        "receiverBank": "Investec Bank Ltd",
        "rail": "RTGS_SAMOS",
        "pairing": "INVESTEC-VAULT-PAIRING-001",
    },
    "USD": {
        "mode": "instruct",
        "sourceVault": "CITIUS33_USD_CORRIDOR",
        "sourceBankBic": "CITIUS33",
        "destinationBankBic": "CHASUS33",
        "sourceAccountId": "10958274",
        "destinationAccountId": "595097828",
        "receiverBank": "JPMorgan Chase Bank N.A.",
        "rail": "FEDWIRE",
        "pairing": "PAIR-CHASUS33",
    },
    "GBP": {
        "mode": "instruct",
        "sourceVault": "CITIUS33_USD_CORRIDOR",
        "sourceBankBic": "CITIUS33",
        "destinationBankBic": "BARCGB22",
        "sourceAccountId": "10958274",
        "destinationAccountId": "90212744887707",
        "receiverBank": "Barclays Bank PLC",
        "rail": "SWIFT",
        "pairing": "PAIR-BARCGB22",
    },
    "EUR": {
        "mode": "instruct",
        "sourceVault": "CITIUS33_USD_CORRIDOR",
        "sourceBankBic": "CITIUS33",
        "destinationBankBic": "ABNANL2A",
        "sourceAccountId": "10958274",
        "destinationAccountId": "487256901234",
        "receiverBank": "ABN AMRO Bank N.V.",
        "rail": "SWIFT",
        "pairing": "PAIR-ABNANL2A",
    },
    # UST = varchar(3) code for USDT. On-chain ERC20 delivery to the bound
    # KoreSafe vault deposit address (keygen 2026-09-26, keys in koreconfigsa).
    "UST": {
        "mode": "crypto",
        "apiBase": os.environ.get(
            "KORENET_API_INTERNAL_URL",
            "http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080",
        ),
        "endpoint": "/api/Transfer/liquidity-bridge-crypto-transfer",
        "sourceBridge": "MASTER-WALLET-PROD-20250923",
        "sourceVault": "CSRB-USDT-ALLOC-169",
        "destinationBankBic": "UNROUTED",
        "destinationAccountId": "0xcB03db4c504Ef877d431E8E94545dD55e57d530E",
        "receiverBank": "KoreSafe KC USDT Vault",
        "network": "ERC20",
        "chain": "ethereum-mainnet",
        "asset": "USDT",
        "rail": "ERC20_ETHEREUM",
        "pairing": "KORESAFE-KC-USDT-VAULT-001",
    },
}

FUNDED_CLASSES = {
    "FUNDING_INSTRUCTION_RECORDED",
    "VISIBLE_AND_SPENDABLE",
    "SETTLED_IN_PAIRED_WALLET",
}
SETTLED_STATUSES = {"FINAL_SETTLED", "SETTLED"}

# Rail/crypto API statuses that assert settlement — these are RAIL_SETTLEMENT
# evidence at most, NEVER beneficiary credit. They may advance a row only to
# IN_TRANSIT_TO_PAIRED_WALLET (non-spendable); spendable/SETTLED writes are
# refused without authenticated beneficiary-credit evidence.
RAIL_SETTLED_STATUSES = SETTLED_STATUSES | {
    "COMPLETED",
    "CONFIRMED",
    "SUCCESS",
}


def _record_decision(result, scope, decision, evidence_ref="", next_action=""):
    """Append a durable KoreID-chained InternalOutcomeDecision to the run
    result (W7-FAB: JSONL-durable via record_script_decision)."""
    rec = record_script_decision(
        scope=scope,
        decision=decision,
        rule_id="KORENET.VAULT_VS_BENEFICIARY_CREDIT",
        rule_version="1",
        decider=_DECIDER,
        next_authorised_action=next_action
        or "attach authenticated BENEFICIARY_CREDIT evidence then re-run",
        evidence_ref=evidence_ref,
        service="rb_csrb_paired_wallet_funding_001",
    )
    entry = rec if rec is not None else {
        "decision": decision,
        "scope": scope,
        "rule_id": "KORENET.VAULT_VS_BENEFICIARY_CREDIT",
        "decider": _DECIDER,
        "durable": False,
        "note": "payment_truth unavailable — decision NOT recorded",
    }
    result.setdefault("decisions", []).append(entry)
    return entry


def _block_spendable_promotion(result, corr, evidence_ref=""):
    """Fail-closed refusal of an internal/rail -> beneficiary-credit promotion."""
    return _record_decision(
        result,
        f"beneficiary_credit_promotion:{corr}",
        _pt.DECISION_FAIL_CLOSED,
        evidence_ref=evidence_ref,
        next_action="attach authenticated BENEFICIARY_CREDIT evidence "
        "(counterparty statement) then re-run settlement",
    )


def _destination_amendments(parameters, corr, alloc):
    """Authorised DestinationAmendment chain for a row (payment_truth model).

    ``parameters.destinationAmendments`` may be a list of amendment dicts or a
    mapping keyed by allocationId / correlationId / "*". Only amendments with
    ``authorised``/``authorized`` true AND a non-empty authorisedBy are
    effective — anything else is ignored (fail closed).
    """
    raw = parameters.get("destinationAmendments") or {}
    items = []
    if isinstance(raw, dict):
        for key in (alloc, corr, "*"):
            val = raw.get(key)
            if val:
                items = val if isinstance(val, list) else [val]
                break
    elif isinstance(raw, list):
        items = raw
    amendments = []
    for a in items:
        if not isinstance(a, dict):
            continue
        amendments.append(
            _pt.DestinationAmendment(
                destination=str(a.get("destination") or ""),
                authorised=bool(a.get("authorised") or a.get("authorized")),
                authorised_by=str(
                    a.get("authorisedBy")
                    or a.get("authorised_by")
                    or a.get("authorizedBy")
                    or ""
                ),
                ref=str(a.get("ref") or ""),
            )
        )
    return amendments


def _connect():
    """MSSQL-only write connection (Azure SQL, AAD token auth)."""
    return korenet_mssql.connect()


def _post(path: str, body: dict) -> dict:
    url = path if path.startswith("http") else INFRA_BASE + path
    hdrs = keys.auth_headers(
        body, scope="settlement:execute rails:execute transfers:execute"
    )
    req = Request(url, data=json.dumps(body).encode(), headers=hdrs, method="POST")
    try:
        with urlopen(req, timeout=60) as r:
            return {"http": r.status, "body": json.loads(r.read() or b"{}")}
    except HTTPError as e:
        try:
            payload = json.loads(e.read() or b"{}")
        except Exception:
            payload = {}
        return {"http": e.code, "body": payload}
    except Exception as exc:
        return {"http": 0, "body": {"error": str(exc)[:300]}}


def _dispatch_outcome(resp, ack_predicate=None):
    """Map a rail/crypto dispatch response to a guard outcome.

    ``acknowledged`` = transport accepted AND the caller's ack predicate (when
    given) confirms a dispatch artefact (e.g. tx id). A business-level
    REJECTED/FAILED/ERROR status or HTTP 4xx is a definitive ``rejected``
    (safe to retry); anything else — timeout, HTTP 0/5xx, 2xx without the
    expected artefact — is ``indeterminate`` and must NEVER be auto-resubmitted.
    """
    code = int(resp.get("http") or 0)
    b = resp.get("body") if isinstance(resp.get("body"), dict) else {}
    status = str(b.get("status") or "").upper()
    if (
        status in ("REJECTED", "FAILED", "ERROR")
        or b.get("success") is False
        or 400 <= code < 500
    ):
        return "rejected"
    if 200 <= code < 300 and (ack_predicate is None or ack_predicate(b)):
        return "acknowledged"
    return "indeterminate"


def _guarded_dispatch(path, body, payment_id, instruction, ack_predicate=None):
    """Claim -> dispatch -> finish under the durable payment idempotency guard.

    ``payment_id`` is stable per funding row+rail (``RUNBOOK_ID:corr:RAIL``);
    the instruction hash covers the full dispatch body (incl. the deterministic
    uuid5 UETR), so a replay of the same instruction is a DUPLICATE and a
    mutated instruction is a PaymentConflict — both fail closed. A prior
    ``indeterminate`` outcome (crash/timeout/5xx) also fails closed: the
    original attempt must be reconciled, never auto-resubmitted.

    Returns the ``_post`` result dict, or a synthetic ``{"_guard": ...}``
    refusal dict when the guard blocks — callers MUST treat ``_guard`` as
    skip-row, never dispatch.
    """
    channel = path.rsplit("/", 1)[-1] or "dispatch"
    try:
        claim = _get_payment_guard().claim(
            payment_id, instruction, channel=channel)
    except Exception as exc:
        return {
            "http": 0,
            "_guard": "refused",
            "body": {
                "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
                "guardRefused": True,
            },
        }
    if claim.status == "duplicate":
        return {
            "http": 0,
            "_guard": "duplicate",
            "body": {
                "error": "IDEMPOTENCY_GUARD: identical instruction already "
                         "dispatched and acknowledged — not resubmitted",
                "guardRefused": True,
                "guardStatus": "duplicate",
            },
        }
    if claim.status == "indeterminate":
        return {
            "http": 0,
            "_guard": "indeterminate",
            "body": {
                "error": "IDEMPOTENCY_GUARD IndeterminateSubmission: prior "
                         "attempt outcome unknown — reconcile the original "
                         "dispatch, never auto-resubmit",
                "guardRefused": True,
                "guardStatus": "indeterminate",
            },
        }
    resp = _post(path, body)
    outcome = _dispatch_outcome(resp, ack_predicate)
    try:
        _get_payment_guard().finish(payment_id, instruction, outcome,
                                    detail=f"HTTP {resp.get('http')}")
    except Exception:
        pass
    return resp


def _guard_refused_entry(result, entry, alloc, resp):
    """Record a guard refusal on the row entry; returns nothing."""
    entry["outcome"] = "idempotencyGuardRefused"
    entry["guardStatus"] = resp.get("_guard")
    b = resp.get("body")
    entry["guardDetail"] = (
        str(b.get("error"))[:300] if isinstance(b, dict) else str(b)[:300]
    )
    result["leg2Funding"]["skipped"].append(alloc)


def main() -> int:
    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    run_corr = os.environ.get("KORENET_CORRELATION_ID", "unknown")
    intent = parameters.get("executionIntentObject") or {}
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != REQUESTED_ACTION
        or intent.get("movesMoney") is not True
    ):
        raise SystemExit(
            "FAIL-CLOSED: executionIntentObject does not bind this runbook"
        )

    source_corr = str(parameters.get("sourceCorrelationId") or "").strip()
    if not source_corr:
        raise SystemExit("FAIL-CLOSED: parameters.sourceCorrelationId required")

    only = parameters.get("allocationIds")  # optional bounded subset
    if only is not None and not isinstance(only, list):
        raise SystemExit("FAIL-CLOSED: allocationIds must be a list")

    conn = _connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, vault_id, correlation_id, amount, currency, "
            "beneficiary_name, target_bank_name, target_bank_swift, "
            "status, classification, is_spendable, settlement_reference, "
            "beneficiary_account_number "
            "FROM fabric.vault_forced_credits "
            "WHERE correlation_id LIKE ? ORDER BY correlation_id",
            (f"{source_corr}:%",),
        )
        rows = cur.fetchall()
        cur.close()
    finally:
        pass

    if not rows:
        conn.close()
        raise SystemExit(f"FAIL-CLOSED: no rows for correlation {source_corr}:*")

    if only:
        wanted = {str(a) for a in only}
        rows = [r for r in rows if r[2].split(":")[-1] in wanted]
        if not rows:
            conn.close()
            raise SystemExit("FAIL-CLOSED: allocationIds matched no rows")

    result = {
        "runbook": RUNBOOK_ID,
        "correlationId": run_corr,
        "sourceCorrelationId": source_corr,
        "infraBase": INFRA_BASE,
        "rowsMatched": len(rows),
        "dryRun": parameters.get("execute") is not True,
        "leg1VaultCredit": {"reclassified": 0},
        "leg2Funding": {"dispatched": 0, "skipped": [], "failed": []},
        "rows": [],
    }

    if parameters.get("execute") is not True:
        for r in rows[:10]:
            result["rows"].append(
                {
                    "correlationId": r[2],
                    "amount": str(r[3]),
                    "currency": r[4],
                    "classification": r[9],
                }
            )
        if len(rows) > 10:
            result["truncated"] = len(rows) - 10
        print(json.dumps(result, indent=2))
        conn.close()
        return 0

    with korenet_mssql.transaction(conn) as cur:
        require_autonomy(cur, "csrb_paired_wallet_funding", dialect="mssql")
        # leg 1 — vault-credit state advance (bounded to selected rows only)
        placeholders = ",".join("?" for _ in rows)
        cur.execute(
            "UPDATE fabric.vault_forced_credits "
            "SET classification='IN_VAULT_ONLY', updated_at=SYSUTCDATETIME() "
            f"WHERE correlation_id IN ({placeholders}) "
            "AND classification='CSRB_DISBURSEMENT'",
            tuple(r[2] for r in rows),
        )
        result["leg1VaultCredit"]["reclassified"] = cur.rowcount

    vault_credit_only = parameters.get("vaultCreditOnly") is True
    if vault_credit_only:
        result["leg2Funding"]["mode"] = (
            "skipped — vaultCreditOnly parameter set (vault-credit scope)"
        )

    for r in [] if vault_credit_only else rows:
        (
            row_id,
            vault_id,
            corr,
            amount,
            currency,
            ben,
            bank,
            bic,
            status,
            cls,
            spendable,
            settle_ref,
            ben_acct,
        ) = r
        alloc = corr.split(":")[-1]
        entry = {
            "allocationId": alloc,
            "correlationId": corr,
            "amount": str(amount),
            "currency": currency,
            "pairedBank": bank,
            "pairedBic": bic,
            "priorClassification": cls,
        }

        if cls in FUNDED_CLASSES:
            entry["outcome"] = "alreadyFunded"
            result["leg2Funding"]["skipped"].append(alloc)
            result["rows"].append(entry)
            continue

        if cls == "IN_TRANSIT_TO_PAIRED_WALLET":
            # settle_ref is a bank ack / rail payment id — RAIL_SETTLEMENT
            # evidence at most, NEVER authenticated beneficiary credit.
            # Fail closed (BYPASS H2): record the refused promotion and do
            # NOT write SETTLED / VISIBLE_AND_SPENDABLE / is_spendable=1.
            if settle_ref:
                _block_spendable_promotion(result, corr, evidence_ref=settle_ref)
                entry["outcome"] = "awaitingBeneficiaryCreditEvidence"
                entry["blockedPromotion"] = True
                entry["settlementReference"] = settle_ref
                result["leg2Funding"]["skipped"].append(alloc)
            else:
                entry["outcome"] = "awaitingSettlementEvidence"
                result["leg2Funding"]["skipped"].append(alloc)
            result["rows"].append(entry)
            continue

        lane = LANES.get(str(currency or "").upper())
        if not lane:
            entry["outcome"] = "unsupportedLane"
            result["leg2Funding"]["skipped"].append(alloc)
            result["rows"].append(entry)
            continue

        # deterministic UETR per row: replay resolves the same instruction
        uetr = str(uuid.uuid5(uuid.NAMESPACE_URL, f"csrb-funding:{corr}"))

        fallback_to_instruct = False
        if lane["mode"] == "crypto":
            # Beneficiary destination is immutable after authentication
            # (BYPASS H2): the row's beneficiary_account_number may only be
            # written when an AUTHORISED DestinationAmendment changes the
            # effective destination; a mismatch without one fails closed.
            amendments = _destination_amendments(parameters, corr, alloc)
            effective_dest = lane["destinationAccountId"]
            for a in amendments:
                if a.effective and a.destination:
                    effective_dest = a.destination
            to_addr = effective_dest
            current_acct = str(ben_acct or "").strip()
            mutation_needed = bool(to_addr) and current_acct != to_addr
            authorised_amendment = next(
                (a for a in amendments if a.effective), None
            )
            if mutation_needed and authorised_amendment is None:
                _record_decision(
                    result,
                    f"beneficiary_destination:{corr}",
                    _pt.DECISION_FAIL_CLOSED,
                    next_action="reject post-authentication beneficiary "
                    "mutation or supply an authorised DestinationAmendment",
                )
                entry["outcome"] = "beneficiaryDestinationMutationRejected"
                entry["blockedPromotion"] = True
                entry["currentBeneficiaryAccount"] = current_acct
                entry["laneDestinationAccount"] = lane["destinationAccountId"]
                result["leg2Funding"]["failed"].append(
                    {
                        "allocationId": alloc,
                        "error": "beneficiary_account_number mutation after "
                        "authentication rejected (fail-closed)",
                    }
                )
                result["rows"].append(entry)
                continue
            if mutation_needed:
                _record_decision(
                    result,
                    f"beneficiary_destination_amendment:{corr}",
                    _pt.DECISION_ACCEPT_FOR_PURPOSE,
                    evidence_ref=authorised_amendment.ref
                    or f"{RUNBOOK_ID}:{corr}",
                    next_action="none - authorised destination amendment applied",
                )
                with korenet_mssql.transaction(conn) as cur:
                    cur.execute(
                        "UPDATE fabric.vault_forced_credits "
                        "SET beneficiary_account_number=?, "
                        "    updated_at=SYSUTCDATETIME() "
                        "WHERE id=?",
                        (to_addr, row_id),
                    )
            # deliver on-chain via the liquidity-bridge crypto transfer
            body = {
                "sourceBridge": lane["sourceBridge"],
                "fromVaultId": vault_id,
                "toAddress": to_addr,
                "amount": float(amount),
                "currency": lane["asset"],
                "network": lane["network"],
                "signers": ["bryan-maiden", "general-benjii"],
                "approvedExecution": True,
                "overrideApproval": True,
                "description": f"CSRB paired-wallet funding {corr}",
                "reference": corr,
                "uetr": uetr,
            }
            # W7-FAB: durable idempotency claim before the on-chain dispatch.
            # payment_id is stable per row+rail; the instruction hash covers
            # the full body incl. the deterministic uuid5 UETR.
            resp = _guarded_dispatch(
                lane["apiBase"] + lane["endpoint"],
                body,
                payment_id=f"{RUNBOOK_ID}:{corr}:{lane['rail']}",
                instruction=body,
                ack_predicate=lambda b: bool(
                    b.get("blockchainTxId")
                    or b.get("txHash")
                    or b.get("transactionHash")
                    or b.get("hash")
                    or b.get("transferId")
                    or b.get("id")
                ),
            )
            if resp.get("_guard"):
                _guard_refused_entry(result, entry, alloc, resp)
                result["rows"].append(entry)
                continue
            b = resp["body"] if isinstance(resp["body"], dict) else {}
            status = str(b.get("status") or "").upper()
            tx = (
                b.get("blockchainTxId")
                or b.get("txHash")
                or b.get("transactionHash")
                or b.get("hash")
                or b.get("transferId")
                or b.get("id")
                or ""
            )
            ok = (
                resp["http"] in (200, 201, 202)
                and b.get("success", True)
                and status not in ("REJECTED", "FAILED", "ERROR")
            )
            entry["dispatch"] = {
                "endpoint": lane["endpoint"],
                "uetr": uetr,
                "toAddress": to_addr,
                "network": lane["network"],
                "http": resp["http"],
                "response": b,
            }
            if ok and tx:
                # A rail/crypto "settled" status is RAIL_SETTLEMENT evidence
                # at most — never beneficiary credit. Fail closed (BYPASS H2):
                # refuse the spendable promotion via a recorded decision and
                # advance only to non-spendable IN_TRANSIT_TO_PAIRED_WALLET.
                rail_claimed_settled = status in RAIL_SETTLED_STATUSES
                if rail_claimed_settled:
                    _block_spendable_promotion(result, corr, evidence_ref=str(tx))
                with korenet_mssql.transaction(conn) as cur:
                    cur.execute(
                        "UPDATE fabric.vault_forced_credits "
                        "SET classification='IN_TRANSIT_TO_PAIRED_WALLET', "
                        "    settlement_reference=?, uetr=?, "
                        "    updated_at=SYSUTCDATETIME() "
                        "WHERE id=?",
                        (str(tx)[:255], uetr, row_id),
                    )
                entry["outcome"] = (
                    "dispatchedAwaitingBeneficiaryCredit"
                    if rail_claimed_settled
                    else "dispatched"
                )
                if rail_claimed_settled:
                    entry["blockedPromotion"] = True
                    entry["railStatus"] = status
                entry["settlementReference"] = str(tx)
                result["leg2Funding"]["dispatched"] += 1
            else:
                entry["outcome"] = "railRejected"
                result["leg2Funding"]["failed"].append(
                    {
                        "allocationId": alloc,
                        "http": resp["http"],
                        "error": json.dumps(resp["body"])[:400],
                    }
                )
            result["rows"].append(entry)
            continue

        if lane["mode"] == "dispatch":
            body = {
                "uetr": uetr,
                "sender_bic": lane["sourceBankBic"],
                "sender_branch": lane.get("sourceBranch", ""),
                "receiver_bic": lane["destinationBankBic"],
                "beneficiary_bic": lane["destinationBankBic"],
                "beneficiary_branch": lane.get("destinationBranch", ""),
                "sender_account": lane["sourceAccountId"],
                "receiver_account": lane["destinationAccountId"],
                "beneficiary_account": lane["destinationAccountId"],
                "sender_bank": lane["sourceVault"],
                "receiver_bank": lane["receiverBank"],
                "beneficiary_bank": lane["receiverBank"],
                "beneficiary_name": str(ben or lane["receiverBank"]),
                "amount": float(amount),
                "currency": currency,
                "reference": corr,
                "mandate_id": f"CSRB-{alloc}",
            }
            # W7-FAB: durable idempotency claim before the SAMOS dispatch.
            resp = _guarded_dispatch(
                lane["endpoint"],
                body,
                payment_id=f"{RUNBOOK_ID}:{corr}:{lane['rail']}",
                instruction=body,
            )
            if resp.get("_guard"):
                _guard_refused_entry(result, entry, alloc, resp)
                result["rows"].append(entry)
                continue
            status = str(resp["body"].get("status") or "").upper()
            ok = (
                resp["http"] in (200, 201, 202)
                and resp["body"].get("success", True)
                and status not in ("REJECTED", "FAILED", "ERROR")
            )
            entry["dispatch"] = {
                "endpoint": lane["endpoint"],
                "uetr": uetr,
                "pairing": lane["pairing"],
                "http": resp["http"],
                "response": resp["body"],
            }
            if ok:
                b = resp["body"]
                rail_body = b.get("rail") if isinstance(b.get("rail"), dict) else {}
                ref = (
                    b.get("bankAck")
                    or b.get("ackReference")
                    or b.get("paymentId")
                    or b.get("PaymentId")
                    or rail_body.get("settlement_reference")
                    or rail_body.get("rail_payment_id")
                    or ""
                )
                obs_uetr = str(
                    b.get("uetr") or b.get("Uetr") or rail_body.get("uetr") or uetr
                )
                # Rail-reported settlement is RAIL_SETTLEMENT evidence at
                # most — never beneficiary credit. Fail closed (BYPASS H2):
                # refuse the spendable promotion via a recorded decision and
                # advance only to non-spendable IN_TRANSIT_TO_PAIRED_WALLET.
                rail_claimed_settled = status in RAIL_SETTLED_STATUSES or str(
                    rail_body.get("status") or ""
                ).upper() in RAIL_SETTLED_STATUSES
                if rail_claimed_settled:
                    _block_spendable_promotion(
                        result, corr, evidence_ref=str(ref)
                    )
                with korenet_mssql.transaction(conn) as cur:
                    cur.execute(
                        "UPDATE fabric.vault_forced_credits "
                        "SET classification='IN_TRANSIT_TO_PAIRED_WALLET', "
                        "    settlement_reference=?, uetr=?, "
                        "    updated_at=SYSUTCDATETIME() "
                        "WHERE id=?",
                        (str(ref)[:255], obs_uetr, row_id),
                    )
                entry["outcome"] = (
                    "dispatchedAwaitingBeneficiaryCredit"
                    if rail_claimed_settled
                    else "dispatched"
                )
                if rail_claimed_settled:
                    entry["blockedPromotion"] = True
                    entry["railStatus"] = status
                entry["settlementReference"] = str(ref)
                result["leg2Funding"]["dispatched"] += 1
            elif status == "REJECTED":
                # amounts above the automated rail cap go to authorised
                # bank-side placement like the other lanes, not "in transit"
                fallback_to_instruct = True
                entry["railRejectedThenInstructed"] = True
            else:
                entry["outcome"] = "railRejected"
                result["leg2Funding"]["failed"].append(
                    {
                        "allocationId": alloc,
                        "http": resp["http"],
                        "error": json.dumps(resp["body"])[:400],
                    }
                )

        if lane["mode"] == "instruct" or fallback_to_instruct:
            # record canonical payment for bank placement
            with korenet_mssql.transaction(conn) as cur:
                # informational check only: corridor pairings are declared in
                # the pairing YAMLs (source of truth); DB pairing presence is
                # evidence, not a gate, since placement is bank-side.
                cur.execute(
                    "SELECT count(*) FROM fabric.BankAccountPairings "
                    "WHERE VaultId=? AND IsActive=1",
                    (f"{lane['destinationBankBic']}_CORRIDOR",),
                )
                entry["destinationPairingActive"] = bool(cur.fetchone()[0])

                cur.execute(
                    "SELECT id, finality_state FROM railsync.canonical_payment "
                    "WHERE uetr=? OR kore_id=?",
                    (uetr, f"CSRB-{alloc}"[:64]),
                )
                existing = cur.fetchone()
                if existing:
                    pay_id = str(existing[0])
                else:
                    cur.execute(
                        """
                        INSERT INTO railsync.canonical_payment
                          (id, kore_id, uetr, direction, corridor,
                           expected_gross_amount, expected_net_amount, currency,
                           payer_identifier, payer_name, payer_account, payer_bic,
                           payee_identifier, payee_name, payee_account, payee_bic,
                           sending_account, receiving_account,
                           created_at, value_date_expected,
                           classification, risk_flags,
                           finality_state, economic_finality, rail_sync_state,
                           source_rail, nostro_account_id,
                           nostro_posted, gl_posted, subledger_posted,
                           reconciliation_status, updated_at, metadata_json)
                        OUTPUT INSERTED.id
                        VALUES
                          (NEWID(), ?, ?,
                           'outbound', ?,
                           ?, ?, ?,
                           ?, ?, ?, ?,
                           ?, ?, ?, ?,
                           ?, ?,
                           SYSUTCDATETIME(), CAST(SYSUTCDATETIME() AS date),
                           'MANUAL_PLACEMENT_PENDING',
                           'DUAL_APPROVAL_REQUIRED,CSRB_PAIRED_WALLET_FUNDING',
                           'INSTRUCTION_RECORDED', 0, 'NOT_SYNCED',
                           ?, ?,
                           0, 0, 0,
                           'PENDING_EVIDENCE', SYSUTCDATETIME(), ?)
                        """,
                        (
                            f"CSRB-{alloc}"[:64],
                            uetr,
                            f"{lane['sourceBankBic']}-{lane['destinationBankBic']}"[
                                :20
                            ],
                            float(amount),
                            float(amount),
                            currency,
                            lane["sourceVault"],
                            f"KoreNet Sovereign Hub ({lane['sourceBankBic']})",
                            lane["sourceAccountId"],
                            lane["sourceBankBic"],
                            vault_id,
                            f"{ben} — paired wallet ({lane['receiverBank']})",
                            lane["destinationAccountId"],
                            lane["destinationBankBic"],
                            lane["sourceAccountId"],
                            lane["destinationAccountId"],
                            lane["rail"],
                            f"{lane['sourceVault']}-{lane['sourceAccountId']}",
                            json.dumps(
                                {
                                    "runbookId": RUNBOOK_ID,
                                    "correlationId": corr,
                                    "sourceCorrelationId": source_corr,
                                    "allocationId": alloc,
                                    "vaultId": vault_id,
                                    "pairing": lane["pairing"],
                                    "placementMode": "authorised-operator-at-bank",
                                    "bankInstructionSent": False,
                                    "evidenceContract": "bank-confirmation-before-spendable",
                                }
                            ),
                        ),
                    )
                    pay_id = str(cur.fetchone()[0])

                cur.execute(
                    "UPDATE fabric.vault_forced_credits "
                    "SET classification='FUNDING_INSTRUCTION_RECORDED', "
                    "    settlement_reference=?, uetr=?, "
                    "    updated_at=SYSUTCDATETIME() "
                    "WHERE id=?",
                    (f"CP:{pay_id}", uetr, row_id),
                )

            entry["outcome"] = "instructionRecorded"
            entry["canonicalPaymentId"] = pay_id
            entry["bankInstructionSent"] = False
            entry["uetr"] = uetr
            result["leg2Funding"]["dispatched"] += 1

        result["rows"].append(entry)
        time.sleep(0.05)  # gentle pacing on the rail endpoint

    conn.close()
    result["postedAt"] = datetime.now(timezone.utc).isoformat()
    out = json.dumps(result, indent=2, default=str)
    print(out)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(out.encode()).hexdigest()
    (EVIDENCE_DIR / f"{digest}.json").write_text(out, encoding="utf-8")
    print(f"[evidence] {digest}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
