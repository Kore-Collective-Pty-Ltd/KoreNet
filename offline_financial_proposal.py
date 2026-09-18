"""Shared local-only proposal reporting for retired financial execution scripts."""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ProposalArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.exit(2, "Invalid arguments; only --output and --help are supported. No execution performed.\n")


def _redact(candidate: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(candidate)
    value = str(result.get("value", ""))
    field = str(result.get("field", "")).replace("_", "").lower()
    if field == "name" or any(word in field for word in ("account", "iban", "wallet", "address", "beneficiary", "holder")):
        result["value"] = "[REDACTED]"
        result["redacted"] = True
    elif result.get("literalType") == "string":
        visible = (
            field == "currency" and re.fullmatch(r"[A-Z]{3}", value) is not None
        ) or (
            "amount" in field and re.fullmatch(r"[+-]?\d+(?:\.\d+)?", value) is not None
        )
        result["value"] = value if visible else "[REDACTED]"
        result["redacted"] = not visible
    else:
        result["redacted"] = False
    return result


def build_proposal(
    definition: dict[str, Any], *, correlation_id: str, timestamp_utc: str
) -> dict[str, Any]:
    if not correlation_id.strip() or not timestamp_utc.strip():
        raise ValueError("Correlation and report timestamp are required")
    return {
        "schemaVersion": "1.0",
        "eventType": "financial.proposal.prepared",
        "source": definition["source"],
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
        "transactionIdentifiers": {"journalId": None, "koreId": None, "uetr": None, "trn": None},
        "sourceProvenance": {
            "sha256BeforeConversion": definition["sha256BeforeConversion"],
            "extraction": "Static scalar literal inventory; original script was not executed",
            "candidateMeaning": "Unclassified source literals, not selected instructions or verified facts",
            "numericRepresentation": "Original numeric source lexemes as strings; no evaluation or rounding",
            "scope": "Allowlisted scalar literals including signed numbers and parenthesized multiline strings (30-line bound); runtime expressions and collections are not reconstructed",
            "redaction": "Account/name fields and free-text strings withheld; only numeric literals, decimal amount strings and three-letter currency candidates are displayed",
        },
        "sourceLiteralCandidates": [_redact(item) for item in definition["candidates"]],
        "unresolvedFields": deepcopy(definition["unresolvedFields"]),
        "unresolvedPrerequisites": [
            "Review candidate roles and select intended inputs; conflicting literals are not reconciled",
            "Review original source for nested transactions and fields outside this scalar inventory",
            "Verify counterparties, account mapping, bank funds and applicable approval evidence",
            "Use a separately authorized execution route; this tool has none",
        ],
        "auditDelivery": {"mode": "LOCAL_ONLY", "eventBusPublished": False, "teamsNotified": False},
        "exitCodeMeaning": "Zero means a draft was generated, not executed, approved or settled",
    }


def run_cli(definition: dict[str, Any], argv: list[str] | None = None) -> int:
    parser = ProposalArgumentParser(
        description="Generate a redacted offline draft. Never signs, submits or confirms payments.",
        allow_abbrev=False,
    )
    parser.add_argument("--output", type=Path, help="New local draft file; never overwrite or create parent directories")
    args = parser.parse_args(argv)
    correlation_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()
    proposal = build_proposal(definition, correlation_id=correlation_id, timestamp_utc=timestamp)
    serialized = json.dumps(proposal, indent=2, ensure_ascii=True) + "\n"
    if args.output is not None:
        try:
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(serialized)
        except OSError as error:
            print(json.dumps({
                "eventType": "financial.proposal.write_failed", "source": definition["source"],
                "correlationId": correlation_id, "causationId": correlation_id,
                "timestampUtc": timestamp, "severity": "HIGH", "errorType": type(error).__name__,
                "executionPerformed": False, "auditDelivery": "LOCAL_STDERR_ONLY",
            }), file=sys.stderr)
            return 1
    print(serialized, end="")
    return 0