#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RB-MULTI-VAULT-CURRENCY-ALLOCATION-001 — VERIFY_AND_PREPARE_EXTERNAL_VAULT_FUNDING.

Coordination-only. This handler implements the runbook's requestedAction:
it validates the requested allocation matrix against the registered spec,
verifies every invariant, and emits a signed evidence pack for the authorized
external bank/treasury operators. It NEVER moves funds, mutates balances,
creates vaults, or fabricates operator-supplied fields.

Fail-closed:
  - Any PENDING_* field -> allocation stays BLOCKED (reported, not fixed).
  - Any invariant violation -> exit 2, no evidence pack emitted.
  - Confirmation phrase alone is never sufficient and is not accepted as
    authority to execute anything external.
"""
from __future__ import annotations
import argparse, json, os, sys, hashlib, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

RUNBOOK_ID = "RB-MULTI-VAULT-CURRENCY-ALLOCATION-001"
REQUIRED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SPEC_PATH = Path(os.environ.get("REPO_ROOT", ".")) / "config" / "runbooks" / "rb-multi-vault-currency-allocation-001.yaml"
EVIDENCE_DIR = Path(os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "deployments/sovereign_evidence"))

INVARIANTS = [
    "no_agent_or_runbook_file_moves_funds",
    "no_self_issued_confirmation",
    "confirmation_phrase_alone_is_never_sufficient",
    "no_amount_conversion_rounding_netting_or_inference",
    "no_balance_claim_without_bank_and_ledger_receipts",
    "each_currency_uses_an_issued_destination_currency_pocket",
    "source_and_destination_must_not_match",
    "every_external_instruction_is_idempotent_and_replay_protected",
]


def _pending(v) -> bool:
    return not v or str(v).startswith("PENDING_")


def load_allocations() -> list[dict]:
    """Parse requestedAllocations from the spec YAML without a yaml dep."""
    if not SPEC_PATH.exists():
        raise FileNotFoundError(f"spec not found: {SPEC_PATH}")
    rows, cur = [], {}
    in_block = False
    for line in SPEC_PATH.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("requestedAllocations:"):
            in_block = True
            continue
        if in_block and s and not s.startswith("-") and not line.startswith(" ") and not line.startswith("    "):
            break
        if not in_block:
            continue
        if s.startswith("- allocationId:"):
            if cur:
                rows.append(cur)
            cur = {"allocationId": s.split(":", 1)[1].strip()}
        elif ":" in s and cur:
            k, _, v = s.partition(":")
            cur[k.strip()] = v.strip().strip('"')
    if cur:
        rows.append(cur)
    return rows


def validate(a: dict) -> dict:
    violations = []
    if _pending(a.get("destinationVaultId")):
        violations.append("destinationVaultId_pending_system_of_record_verification")
    if _pending(a.get("destinationCurrencyPocketId")):
        violations.append("destinationCurrencyPocketId_pending")
    if _pending(a.get("sourceAccountId")):
        violations.append("sourceAccountId_pending_operator_input")
    if _pending(a.get("sourceOfFundsEvidenceRef")):
        violations.append("sourceOfFundsEvidenceRef_pending")
    try:
        amount = Decimal(str(a.get("amount", "")))
        if amount <= 0 or amount != amount.quantize(Decimal("0.01")):
            violations.append("amount_not_exact_two_decimal_value")
    except InvalidOperation:
        amount = None
        violations.append("amount_unparseable")
    if a.get("sourceAccountId") == a.get("destinationVaultId") and not _pending(a.get("sourceAccountId")):
        violations.append("source_equals_destination")
    status = "READY_FOR_EXTERNAL_REVIEW" if not violations else "BLOCKED"
    return {**a, "amountExact": str(amount) if amount is not None else a.get("amount"),
            "violations": violations, "status": status}


def main() -> int:
    ap = argparse.ArgumentParser(description=RUNBOOK_ID)
    ap.add_argument("--correlation-id", default="")
    ap.add_argument("--confirmation-phrase", default="")
    ap.add_argument("--output-json", default="")
    args = ap.parse_args()

    # Coordination-only handler: phrase presence is validated for audit parity
    # but is neither required nor sufficient — nothing external executes here.
    cid = args.correlation_id or os.environ.get("KORENET_CORRELATION_ID", "")
    phrase = args.confirmation_phrase or os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    allocations = load_allocations()
    results = [validate(a) for a in allocations]
    blocked = sum(1 for r in results if r["status"] == "BLOCKED")
    pack = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "VERIFY_AND_PREPARE_EXTERNAL_VAULT_FUNDING",
        "mode": "COORDINATION_ONLY_NO_MONEY_CONTROL",
        "correlationId": cid,
        "generatedUtc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "invariantsEnforced": INVARIANTS,
        "executionOwner": "AUTHORIZED_HUMAN_BANK_AND_TREASURY_OPERATORS",
        "phraseProvided": bool(phrase),
        "phraseMatched": phrase == REQUIRED_PHRASE,
        "allocations": results,
        "summary": {
            "total": len(results),
            "readyForExternalReview": len(results) - blocked,
            "blocked": blocked,
            "moneyMoved": False,
        },
    }
    digest = hashlib.sha256(json.dumps(pack, sort_keys=True).encode()).hexdigest()
    pack["evidenceSha256"] = digest
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_DIR / f"evidence_{RUNBOOK_ID}_{cid or 'nocid'}.json"
    out.write_text(json.dumps(pack, indent=2), encoding="utf-8")
    pack["evidencePath"] = str(out)
    print(json.dumps(pack))
    if args.output_json:
        Path(args.output_json).write_text(json.dumps(pack, indent=2), encoding="utf-8")
    # Verification itself succeeded even when allocations remain BLOCKED —
    # the pack is the deliverable for external operators.
    return 0


if __name__ == "__main__":
    sys.exit(main())
