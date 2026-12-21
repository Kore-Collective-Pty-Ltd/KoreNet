#!/usr/bin/env python3
"""Append a Wise-authenticated CANCELLED event for the Vale->Wise USD 10M leg.

Wise transfer 2398890377 (GFO-20260929073828-827E10A6, UETR 57d2d423-...) was
last recorded as incoming_payment_waiting. Wise's own API now reports it as
cancelled, and the profile 70201339 balances are zero, so no pay-in was ever
received. This records that terminal provider state as one immutable ledger
event. Evidence-only: no settlement, balance, instruction or transfer changes,
and nothing is (re)sent or (re)funded.

The status is re-read from Wise on every run; the event is written only if
Wise still says cancelled and the transfer matches the expected reference,
currency and amount. Dry run by default. Writing requires --apply, the
confirmation phrase and an ARMED autonomy latch. Idempotent on LedgerEventId.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Scripts.supersede_7777m_ledger_events import INSERT, connect, ev_hash  # noqa: E402

RUN_ID = "WISE-2398890377-CANCELLED"
LEDGER_EVENT_ID = f"LE-{RUN_ID}-0001"
CONFIRM_PHRASE = "RECORD WISE 2398890377 CANCELLED"
WISE_API = "https://api.transferwise.com"
TOKEN_VAULT, TOKEN_SECRET = "koreconfigsa", "WISE-API-TOKEN"

TARGET: Dict[str, Any] = dict(
    transfer_id=2398890377,
    profile_id=70201339,
    uetr="57d2d423-4836-4f45-b3f4-c3a8f579a0ff",
    workflow="GFO-20260929073828-827E10A6",
    reference="VALEBRIDGET0GFO10MUSDIPSGFO20260929073828827E10A6",
    currency="USD",
    amount=10000000.00,
    max_fee=10.00,
)


def _token() -> str:
    return (
        subprocess.check_output(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                TOKEN_VAULT,
                "--name",
                TOKEN_SECRET,
                "--query",
                "value",
                "-o",
                "tsv",
            ]
        )
        .decode()
        .strip()
    )


def fetch_transfer(transfer_id: int) -> Dict[str, Any]:
    req = urllib.request.Request(
        f"{WISE_API}/v1/transfers/{transfer_id}",
        headers={"Authorization": f"Bearer {_token()}"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def check_transfer(t: Dict[str, Any]) -> None:
    """Raise unless Wise reports the expected transfer as cancelled."""
    if int(t.get("id") or 0) != TARGET["transfer_id"]:
        raise SystemExit("Wise returned a different transfer; refusing")
    if (
        t.get("reference") != TARGET["reference"]
        or t.get("sourceCurrency") != TARGET["currency"]
        or not 0
        <= TARGET["amount"] - float(t.get("sourceValue") or 0)
        <= TARGET["max_fee"]
    ):
        raise SystemExit("Wise transfer does not match the Vale->Wise leg; refusing")
    if t.get("status") != "cancelled":
        raise SystemExit(f"Wise status is {t.get('status')!r}, not cancelled; refusing")


def build_event(t: Dict[str, Any]) -> Dict[str, Any]:
    return dict(
        LedgerEventId=LEDGER_EVENT_ID,
        CorrelationId=TARGET["workflow"],
        UETR=TARGET["uetr"],
        ExternalReference=str(TARGET["transfer_id"]),
        EventType="PROVIDER_TRANSFER_CANCELLED",
        Currency=TARGET["currency"],
        Amount=TARGET["amount"],
        SourceAuthorityLevel=4,
        ClaimedAuthorityLevel=4,
        AuthorityBasis="WISE_API_AUTHENTICATED",
        EvidenceType="WISE_TRANSFER_STATUS",
        EvidenceReference=f"{WISE_API}/v1/transfers/{TARGET['transfer_id']}#status=cancelled",
        ReconciliationState="RESOLVED_NOT_DELIVERED",
        ConfirmationState="REFUTED",
        SettlementState="CANCELLED",
        FinalityState="TERMINAL_CANCELLED",
        RawPayloadReference=f"wise:transfer:{t['id']}:created={t.get('created')}",
    )


def apply(ev: Dict[str, Any]) -> int:
    from korenet_infrastructure.gates.autonomy_latch import require_autonomy

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    conn = connect()
    try:
        cur = conn.cursor()
        require_autonomy(cur, "record_wise_2398890377_cancelled", dialect="mssql")
        if cur.execute(
            "SELECT COUNT(*) FROM ledger.LedgerEvents WHERE LedgerEventId=?",
            ev["LedgerEventId"],
        ).fetchone()[0]:
            print(f"skip existing {ev['LedgerEventId']}")
            conn.rollback()
            return 0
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
            "PROVENANCE",
            "RECONCILIATION",
            "WISE",
            "api.transferwise.com",
            "provenance-closure",
            "US",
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
            "WISE_API",
            str(TARGET["profile_id"]),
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
        conn.commit()
        print(f"inserted {ev['LedgerEventId']}")
        return 0
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def main(
    argv: List[str] | None = None,
    fetch: Callable[[int], Dict[str, Any]] = fetch_transfer,
) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--apply", action="store_true")
    p.add_argument("--confirm", default="")
    args = p.parse_args(argv)
    if args.apply and args.confirm != CONFIRM_PHRASE:
        print(f"refusing: --confirm must be '{CONFIRM_PHRASE}'", file=sys.stderr)
        return 2
    t = fetch(TARGET["transfer_id"])
    check_transfer(t)
    ev = build_event(t)
    if not args.apply:
        print(json.dumps(ev, indent=2))
        print("dry run: nothing written")
        return 0
    return apply(ev)


if __name__ == "__main__":
    sys.exit(main())
