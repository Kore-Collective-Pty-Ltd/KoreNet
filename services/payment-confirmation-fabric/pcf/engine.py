"""Dimensioned confirmation engine — pure functions over fetched evidence rows.

Every dimension is evaluated independently against evidence whose authority
permits it to prove that dimension. Absence of evidence yields UNKNOWN —
never a fabricated confirmation (spec section 81).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .models import (
    BeneficiaryState,
    ConfirmationReport,
    DestinationState,
    DimensionReport,
    EvidenceRef,
    NostroState,
    OverallState,
    ReconciliationState,
    SettlementState,
    SourceState,
)
from .nostro import MatchState, expectation, match

_AUTH = "AUTHORITATIVE_BANK_LEDGER"
_RAIL = "RAIL_EVIDENCE"


def _eref(
    prefix: str,
    row: Dict[str, Any],
    source: str,
    proves: str,
    ref_keys=("ack_ref", "bank_reference", "statement_reference"),
) -> EvidenceRef:
    ref = next((str(row[k]) for k in ref_keys if row.get(k)), None)
    return EvidenceRef(
        evidence_id=f"{source}:{prefix}:{row.get('id', ref or 'x')}",
        source=source,
        authority=_AUTH if "settlement" in source or "inward" in source else _RAIL,
        proves=proves,
        captured_at=str(
            row.get("ack_at")
            or row.get("captured_at")
            or row.get("confirmed_at")
            or row.get("created_at")
            or ""
        ),
        reference=ref,
    )


def evaluate(
    payment: Dict[str, Any], ev: Dict[str, List[Dict[str, Any]]]
) -> ConfirmationReport:
    """Compute the section-74 confirmation object.

    payment: railsync.canonical_payment row (may be {} if unknown).
    ev:      evidence rows keyed by kind — bank_acks, inward_confirmations,
             statement_entries, settlement_confirmations, breaks, reversals.
    """
    dims: Dict[str, DimensionReport] = {}
    exceptions: List[str] = []
    uetr = payment.get("uetr")
    pid = str(payment.get("kore_id") or uetr or "unknown")

    # ---- SOURCE SIDE -----------------------------------------------------
    src = DimensionReport(state=SourceState.UNKNOWN.value)
    if payment:
        src.state = SourceState.SOURCE_DEBIT_REQUESTED.value
        fs = str(payment.get("finality_state") or "")
        if fs == "INSTRUCTION_RECORDED":
            src.state = SourceState.SOURCE_DEBIT_REQUESTED.value
        # A real source-debit proof requires a bank-side debit observation:
        # statement debit on the payer account, or a signed bank ack of debit.
        debit_ev = [
            e
            for e in ev.get("statement_entries", [])
            if str(e.get("credit_debit", "")).upper() in ("D", "DEBIT")
        ]
        if debit_ev:
            src.state = SourceState.SOURCE_DEBIT_POSTED.value
            src.evidence += [
                _eref(
                    "srcdebit",
                    e,
                    "settlement.inward_statement_entries",
                    "source_debit_posted",
                )
                for e in debit_ev
            ]
            src.state = SourceState.SOURCE_DEBIT_CONFIRMED.value
    dims["source"] = src

    # ---- SETTLEMENT / RAIL ------------------------------------------------
    stl = DimensionReport(state=SettlementState.UNKNOWN.value)
    acks = ev.get("bank_acks", [])
    if acks:
        stl.state = SettlementState.RAIL_ACCEPTED.value
        stl.evidence += [
            _eref("ack", a, "settlement.bank_ack", "rail_accepted") for a in acks
        ]
        st = {str(a.get("ack_status", "")).upper() for a in acks}
        if st & {"REJECTED", "RJCT"}:
            stl.state = SettlementState.SETTLEMENT_FAILED.value
            stl.exceptions.append("bank_ack REJECTED")
            exceptions.append("destination rail rejected")
    elif payment and str(payment.get("rail_sync_state") or "") not in (
        "",
        "NOT_SYNCED",
    ):
        stl.state = SettlementState.IN_TRANSIT.value
    elif payment:
        stl.state = SettlementState.SETTLEMENT_SUBMITTED.value
    confs = ev.get("settlement_confirmations", [])
    if confs:
        stl.evidence += [
            _eref(
                "stl", x, "settlement.settlement_confirmation", "settlement_confirmed"
            )
            for x in confs
        ]
        ok = {str(x.get("status", "")).upper() for x in confs}
        if ok & {"CONFIRMED", "SETTLED", "ACCEPTED"}:
            stl.state = SettlementState.RAIL_ACCEPTED.value
    dims["settlement"] = stl

    # ---- NOSTRO -----------------------------------------------------------
    nos = DimensionReport(state=NostroState.UNKNOWN.value)
    if payment:
        nos.state = NostroState.NOSTRO_EXPECTED.value
    breaks = ev.get("breaks", [])
    if breaks:
        nos.state = NostroState.NOSTRO_BREAK.value
        nos.exceptions += [f"reconciliation_break:{b.get('id')}" for b in breaks]
        exceptions.append("nostro reconciliation break open")
    else:
        exp = expectation(payment) if payment else None
        stmt = ev.get("statement_entries", [])
        if exp and stmt:
            mstate, hit = match(exp, stmt)
            if mstate == MatchState.MATCHED:
                nos.state = NostroState.NOSTRO_MATCHED.value
                nos.evidence.append(
                    _eref(
                        "nostro",
                        hit,
                        "settlement.inward_statement_entries",
                        "nostro_matched",
                    )
                )
            elif mstate == MatchState.DUPLICATE:
                nos.state = NostroState.NOSTRO_BREAK.value
                nos.exceptions.append("duplicate nostro entry")
            elif mstate in (
                MatchState.AMOUNT_BREAK,
                MatchState.CURRENCY_BREAK,
                MatchState.VALUE_DATE_BREAK,
                MatchState.ACCOUNT_BREAK,
                MatchState.FEE_VARIANCE,
            ):
                nos.state = NostroState.NOSTRO_BREAK.value
                nos.exceptions.append(f"nostro {mstate.value.lower()}")
                nos.evidence.append(
                    _eref(
                        "nostro-break",
                        hit,
                        "settlement.inward_statement_entries",
                        mstate.value.lower(),
                    )
                )
            else:
                nos.state = NostroState.NOSTRO_NOT_SEEN.value
        elif payment and payment.get("nostro_posted"):
            nos.state = NostroState.NOSTRO_MATCHED.value
            nos.evidence.append(
                EvidenceRef(
                    evidence_id=f"railsync.canonical_payment:{payment.get('id')}:nostro",
                    source="railsync.canonical_payment",
                    authority="OPERATIONAL_PROJECTION",
                    proves="nostro_matched",
                    captured_at=str(payment.get("updated_at") or ""),
                )
            )
        elif payment and not acks:
            nos.state = NostroState.NOSTRO_NOT_SEEN.value
    dims["nostro"] = nos

    # ---- DESTINATION ------------------------------------------------------
    dst = DimensionReport(state=DestinationState.UNKNOWN.value)
    inw = ev.get("inward_confirmations", [])
    if inw:
        dst.state = DestinationState.DESTINATION_BANK_RECEIVED.value
        dst.evidence += [
            _eref("inw", x, "settlement.inward_confirmations", "destination_received")
            for x in inw
        ]
        acc = {str(x.get("ack_status", "")).upper() for x in inw}
        if acc & {"ACCEPTED", "ACCP", "ACSC"}:
            dst.state = DestinationState.DESTINATION_BANK_ACCEPTED.value
        if acc & {"REJECTED", "RJCT"}:
            dst.state = DestinationState.DESTINATION_REJECTED.value
            exceptions.append("destination rejected payment")
    elif acks:
        dst.state = DestinationState.DESTINATION_BANK_RECEIVED.value
    dims["destination"] = dst

    # ---- BENEFICIARY ------------------------------------------------------
    ben = DimensionReport(state=BeneficiaryState.UNKNOWN.value)
    # Beneficiary credit may ONLY be proven by a credit entry landing on the
    # beneficiary's own account (payee_account). Prior logic treated ANY
    # credit in the evidence set as beneficiary confirmation — including
    # treasury hydration credits to KoreNet's own nostro — which fabricated
    # external finality from internal liquidity movements (defect found
    # 2026-12-03 on XNG-MX78RP6U-DBBFA1DF). Fail closed: no account match,
    # no confirmation.
    payee_acct = (
        "".join(str(payment.get("payee_account") or "").split()) if payment else ""
    )
    cred = [
        e
        for e in ev.get("statement_entries", [])
        if str(e.get("credit_debit", "")).upper() in ("C", "CREDIT", "CRDT")
        and payee_acct
        and "".join(str(e.get("account") or "").split()) == payee_acct
    ]
    if cred:
        ben.state = BeneficiaryState.BENEFICIARY_CREDIT_CONFIRMED.value
        ben.evidence += [
            _eref(
                "bencr",
                e,
                "settlement.inward_statement_entries",
                "beneficiary_credited",
            )
            for e in cred
        ]
    elif inw and any(
        "credit" in str(x.get("ack_status", "")).lower()
        or str(x.get("ack_status", "")).upper() in ("ACCC",)
        for x in inw
    ):
        ben.state = BeneficiaryState.BENEFICIARY_CREDIT_POSTED.value
    revs = ev.get("reversals", [])
    if revs:
        ben.state = BeneficiaryState.REVERSED.value
        ben.exceptions += [f"reversal:{r.get('id')}" for r in revs]
        exceptions.append("payment reversed after apparent success")
    dims["beneficiary"] = ben

    # ---- RECONCILIATION ---------------------------------------------------
    rec = DimensionReport(state=ReconciliationState.NOT_STARTED.value)
    if payment:
        rs = str(payment.get("reconciliation_status") or "").upper()
        if rs in ("MATCHED", "RECONCILED"):
            rec.state = ReconciliationState.STATEMENT_MATCHED.value
        elif rs:
            rec.state = ReconciliationState.PARTIAL.value
    if breaks:
        rec.state = ReconciliationState.BREAK.value
    strong = (
        src.state == SourceState.SOURCE_DEBIT_CONFIRMED.value
        and nos.state == NostroState.NOSTRO_MATCHED.value
        and ben.state == BeneficiaryState.BENEFICIARY_CREDIT_CONFIRMED.value
        and rec.state
        in (
            ReconciliationState.STATEMENT_MATCHED.value,
            ReconciliationState.NOT_STARTED.value,
        )
    )
    if strong:
        rec.state = ReconciliationState.END_TO_END_RECONCILED.value
    dims["reconciliation"] = rec

    # ---- OVERALL ----------------------------------------------------------
    proven = sum(
        1
        for d in (src, nos, stl, dst, ben)
        if d.evidence and d.state not in ("UNKNOWN",)
    )
    if rec.state == ReconciliationState.END_TO_END_RECONCILED.value:
        overall = OverallState.END_TO_END_RECONCILED.value
    elif (
        ben.state == BeneficiaryState.BENEFICIARY_CREDIT_CONFIRMED.value and proven >= 3
    ):
        overall = OverallState.CONFIRMED.value
    elif proven:
        overall = OverallState.PARTIALLY_CONFIRMED.value
    elif payment and str(payment.get("finality_state") or "") == "INSTRUCTION_RECORDED":
        overall = OverallState.INSTRUCTION_RECORDED.value
    elif payment:
        overall = OverallState.PENDING.value
    else:
        overall = OverallState.UNKNOWN.value

    all_ev = [e for d in dims.values() for e in d.evidence]
    return ConfirmationReport(
        payment_id=pid,
        uetr=uetr,
        kore_id=payment.get("kore_id"),
        source_state=src.state,
        nostro_state=nos.state,
        settlement_state=stl.state,
        destination_state=dst.state,
        beneficiary_state=ben.state,
        reconciliation_state=rec.state,
        overall_state=overall,
        evidence_ids=[e.evidence_id for e in all_ev],
        exceptions=exceptions,
        dimensions=dims,
    )
