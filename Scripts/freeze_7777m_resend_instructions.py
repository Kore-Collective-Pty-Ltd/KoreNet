#!/usr/bin/env python3
"""Freeze the 15 Oct owner re-sends of the 7.777M SBSA / JPM legs.

payments.payment_instructions 15002 (ZAR, SBSA) and 15003 (USD, JPM) re-instruct
the full 7.777M because bank confirmation of the originals was missing. That
breaks NO_RECREDIT: missing evidence is not payment failure. Both are on the
no-recredit register; this also takes them out of SPENDABLE so nothing can pick
them up. Status-only: no amount, balance, ledger posting or bank message.

Each freeze appends an INSTRUCTION_FROZEN ledger event (prior status in the
payload) in the same transaction. Dry run by default. Writing requires --apply,
the confirmation phrase and an ARMED autonomy latch. Idempotent; refuses if a
row no longer matches the expected UETR, amount, currency or a freezable status.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Scripts.supersede_7777m_ledger_events import INSERT, connect, ev_hash  # noqa: E402

RUN_ID = "FRZ-7777M-20261102"
CONFIRM_PHRASE = "FREEZE 7777M RESEND INSTRUCTIONS"
FROZEN = "FROZEN"
FREEZABLE = frozenset({"SPENDABLE"})
# Defensive guard: this script may ONLY transition instructions to FROZEN.
# Freezing is a safety action (NO_RECREDIT); it must never set a terminal
# credit status such as SETTLED/CREDITED, which would assert funds moved.
TERMINAL_CREDIT_STATUSES = frozenset(
    {"SETTLED", "CREDITED", "SETTLED_CREDITED", "PAID", "COMPLETED"}
)
assert FROZEN not in TERMINAL_CREDIT_STATUSES
REGISTER = "config/omegafinal/no-recredit-register.v1.yaml"

TARGETS: List[Dict[str, Any]] = [
    dict(
        instruction_pk=15002,
        uetr="c2030c59-7dd3-42c3-afdc-a5b983179615",
        currency="ZAR",
        amount=7777777.77,
        original_uetr="1819cd40-a549-476f-80c3-d62dbfe42683",
        external_reference="INSTR-ZA-7822D34E7DC5",
    ),
    dict(
        instruction_pk=15003,
        uetr="cc9cf5a5-7a78-4c08-b928-e166b0216e13",
        currency="USD",
        amount=7777777.77,
        original_uetr="f3787b54-0ac9-4c2c-957f-fe44281d1729",
        external_reference="INSTR-US-78214D0F323E",
    ),
]


def build_event(t: Dict[str, Any], i: int, prior_status: str) -> Dict[str, Any]:
    ev = dict(
        LedgerEventId=f"LE-{RUN_ID}-{i:04d}",
        CorrelationId=f"{RUN_ID}-{t['instruction_pk']}",
        UETR=t["uetr"],
        ExternalReference=t["external_reference"],
        EventType="INSTRUCTION_FROZEN",
        Currency=t["currency"],
        Amount=t["amount"],
        SourceAuthorityLevel=1,
        ClaimedAuthorityLevel=1,
        AuthorityBasis="OWNER_INSTRUCTION_NO_RECREDIT",
        EvidenceType="NO_RECREDIT_REGISTER",
        EvidenceReference=f"{REGISTER}#{t['original_uetr']}",
        ReconciliationState="EVIDENCE_REQUIRED",
        ConfirmationState="UNVERIFIED",
        SettlementState="NOT_DISPATCHED",
        FinalityState="BLOCKED_EXTERNAL",
        RawPayloadReference=f"payments.payment_instructions:{t['instruction_pk']}",
        PriorStatus=prior_status,
        NewStatus=FROZEN,
    )
    # Audit guard: the ledger event must record the FROZEN transition only —
    # never a terminal credit status.
    assert ev["NewStatus"] == FROZEN
    assert ev["NewStatus"] not in TERMINAL_CREDIT_STATUSES
    return ev


def check_row(t: Dict[str, Any], row: Any) -> str:
    """Return the current status, or raise if the row isn't the expected re-send."""
    if row is None:
        raise SystemExit(f"instruction {t['instruction_pk']} not found; refusing")
    uetr, amount, currency, status = row
    if (
        str(uetr).lower() != t["uetr"]
        or round(float(amount), 2) != t["amount"]
        or str(currency) != t["currency"]
    ):
        raise SystemExit(
            f"instruction {t['instruction_pk']} does not match target; refusing"
        )
    status = str(status)
    if status != FROZEN and status not in FREEZABLE:
        raise SystemExit(
            f"instruction {t['instruction_pk']} is {status}, not freezable; refusing"
        )
    return status


def _insert_event(cur, ev: Dict[str, Any], now: str) -> None:
    payload = json.dumps(ev, sort_keys=True)
    cur.execute(
        INSERT,
        ev["LedgerEventId"],
        ev["CorrelationId"],
        ev["UETR"],
        None,
        None,
        None,
        ev["ExternalReference"],
        None,
        None,
        None,
        None,
        "PAYMENT_INSTRUCTION",
        "PAYMENTS",
        "NO_RECREDIT_FREEZE",
        "mssql-discovery",
        "provenance-closure",
        "ZA",
        ev["EventType"],
        "NA",
        ev["Currency"],
        ev["Currency"],
        ev["Amount"],
        None,
        now,
        now,
        now,
        now,
        ev["SourceAuthorityLevel"],
        ev["ClaimedAuthorityLevel"],
        ev["AuthorityBasis"],
        "MSSQL",
        "KoreNetProd",
        ev["EvidenceType"],
        ev["EvidenceReference"],
        ev["ReconciliationState"],
        ev["ConfirmationState"],
        ev["SettlementState"],
        ev["FinalityState"],
        1.0,
        ev["RawPayloadReference"],
        ev_hash(payload),
        None,
        f"AUD-{ev['LedgerEventId']}",
    )


def apply() -> int:
    from korenet_infrastructure.gates.autonomy_latch import require_autonomy

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    conn = connect()
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            require_autonomy(cur, "freeze_7777m_resend_instructions", dialect="mssql")
            for i, t in enumerate(TARGETS, start=1):
                pk = t["instruction_pk"]
                row = cur.execute(
                    "SELECT uetr, amount, currency, status FROM payments.payment_instructions "
                    "WITH (UPDLOCK, HOLDLOCK) WHERE instruction_pk=?",
                    pk,
                ).fetchone()
                status = check_row(t, row)
                if status == FROZEN:
                    print(f"skip {pk}: already {FROZEN}")
                    continue
                # Governed write path: the UPDATE is pinned to the exact
                # expected UETR and prior status (optimistic concurrency),
                # runs inside the same transaction as the autonomy-latch
                # check, and is always accompanied by an INSTRUCTION_FROZEN
                # ledger audit event below. Status-only: no amount, balance,
                # ledger posting or bank message. It can only write FROZEN —
                # never a terminal credit status (see TERMINAL_CREDIT_STATUSES).
                assert FROZEN not in TERMINAL_CREDIT_STATUSES
                n = cur.execute(
                    "UPDATE payments.payment_instructions SET status=? "
                    "WHERE instruction_pk=? AND uetr=? AND status=?",
                    FROZEN,
                    pk,
                    t["uetr"],
                    status,
                ).rowcount
                if n != 1:
                    raise SystemExit(
                        f"instruction {pk}: updated {n} rows; rolling back"
                    )
                _insert_event(cur, build_event(t, i, status), now)
                print(f"froze {pk} ({status} -> {FROZEN})")
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    return 0


def main(argv: List[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--apply", action="store_true")
    p.add_argument("--confirm", default="")
    args = p.parse_args(argv)
    if not args.apply:
        for i, t in enumerate(TARGETS, start=1):
            print(json.dumps(build_event(t, i, "SPENDABLE"), indent=2))
        print("dry run: nothing written")
        return 0
    if args.confirm != CONFIRM_PHRASE:
        print(f"refusing: --confirm must be '{CONFIRM_PHRASE}'", file=sys.stderr)
        return 2
    return apply()


if __name__ == "__main__":
    sys.exit(main())
