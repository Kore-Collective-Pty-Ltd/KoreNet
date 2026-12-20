#!/usr/bin/env python3
"""Prepare an offline BofA journal proposal. Never submit, sign, or confirm it."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

AMOUNT_USD = "100000.00"
SOURCE_ACCOUNT = "488134XXXXXX0985"
DESTINATION_ACCOUNT = "138135116634"


def build_payload() -> dict[str, Any]:
    """Return the existing proposed inputs, not an executable payment request."""
    return {
        "journalId": None,
        "journalType": "INTERNAL_BANK_JOURNAL_ENTRY",
        "sourceAccount": SOURCE_ACCOUNT,
        "sourceAccountHolder": "KORE COLLECTIVE PTY LTD",
        "destinationAccount": DESTINATION_ACCOUNT,
        "destinationAccountHolder": "MEDIA LAW GROUP IOLTA",
        "amount": AMOUNT_USD,
        "currency": "USD",
        "purpose": "Legal Fees",
        "reference": "Kore Collective",
        "koreId": None,
        "uetr": None,
        "trn": None,
        "settlement": "T+0",
        "ioltaDesignation": True,
        "settlementRail": "LOCAL_BOOK",
    }


def build_proposal(*, correlation_id: str, timestamp_utc: str) -> dict[str, Any]:
    """Create a redacted, unsigned draft with explicit unresolved prerequisites."""
    if not correlation_id.strip() or not timestamp_utc.strip():
        raise ValueError("Correlation and report timestamp are required")
    payload = build_payload()
    for field in ("sourceAccount", "destinationAccount"):
        payload[field] = "*" * (len(payload[field]) - 4) + payload[field][-4:]
    return {
        "eventType": "journal.proposal.prepared",
        "source": Path(__file__).name,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": timestamp_utc,
        "severity": "INFO",
        "status": "DRAFT_REQUIRES_REVIEW",
        "mode": "OFFLINE_PROPOSAL_ONLY",
        "executionPerformed": False,
        "signed": False,
        "bankVerified": False,
        "postingReference": None,
        "proposedInputs": payload,
        "inputProvenance": "Existing script configuration; not verified bank records",
        "amountRepresentation": "Exact decimal string in USD; no arithmetic or rounding",
        "redaction": "Account values masked except last four characters; source mapping retained in code",
        "identifierStatus": "No transaction identifiers issued; correlation identifies this draft only",
        "unresolvedPrerequisites": [
            "Authorized human review of amount, account mapping and purpose",
            "Independent verification of account ownership and IOLTA designation",
            "Bank-confirmed funds and applicable approval evidence",
            "Separately approved execution route and authentic bank acknowledgement",
        ],
        "auditDelivery": {
            "mode": "LOCAL_ONLY",
            "eventBusPublished": False,
            "teamsNotified": False,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="Write a new redacted draft file; never overwrite"
    )
    args = parser.parse_args(argv)
    correlation_id = str(uuid.uuid4())
    timestamp_utc = datetime.now(timezone.utc).isoformat()
    proposal = build_proposal(
        correlation_id=correlation_id, timestamp_utc=timestamp_utc
    )
    serialized = json.dumps(proposal, indent=2) + "\n"
    if args.output is not None:
        try:
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(serialized)
        except OSError as error:
            print(
                json.dumps(
                    {
                        "eventType": "journal.proposal.write_failed",
                        "source": Path(__file__).name,
                        "correlationId": correlation_id,
                        "causationId": correlation_id,
                        "timestampUtc": timestamp_utc,
                        "severity": "HIGH",
                        "errorType": type(error).__name__,
                        "executionPerformed": False,
                        "auditDelivery": "LOCAL_STDERR_ONLY",
                    }
                ),
                file=sys.stderr,
            )
            return 1
    print(serialized, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
