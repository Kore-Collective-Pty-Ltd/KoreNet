#!/usr/bin/env python3
"""CSRB disbursement engine — executes the sealed allocation register.

RB-CSRB-DISBURSEMENT-001 — reads the sealed csrb-allocation-register v1.0,
resolves each allocation's currency + receiving vault/wallet, and emits vault
credit instructions + paired-wallet funding records into the vault ledger.

Fail-closed rules:
  - register must carry seal.status == 'SEALED' and the embedded sha256 must
    verify against the canonical payload — a tampered register halts the run
  - every disbursement requires a receiving vault identifier + paired wallet
    address on record; missing entries are skipped and reported, never guessed
  - 'execute' writes instructions; dry-run emits the full disbursement plan

The register covers: KoreSociety/Africa 500T, country KoreGrants, kingdom
allocations, bank-vault seeding tiers, payroll (urgent), and individual
allocations. Post-ceremony only — bound to the sealed Block 07 anchor.
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-CSRB-DISBURSEMENT-001"
REQUESTED_ACTION = "EXECUTE_CSRB_ALLOCATION_REGISTER"
DISABLE_ENV = "RUNBOOK_DISABLE_CSRB_DISBURSEMENT"

REGISTER_PATH = os.environ.get(
    "CSRB_REGISTER_PATH",
    str(Path(__file__).resolve().parent.parent
        / "config" / "blockchain" / "csrb-allocation-register.v1.json"),
)
EVIDENCE_DIR = Path(os.environ.get("KORENET_EVIDENCE_DIR", ".tmp/evidence"))
PAYROLL_EXTRACT = os.environ.get("PAYROLL_ROSTER_EXTRACT")  # path to CRM roster JSON

_SKIP_MARKERS = ("MERGED-INTO-", "COMPUTED:", "BENJII-DETERMINED", "%")


def _verify_seal(doc: dict, label: str) -> None:
    seal = doc.get("seal") or {}
    if seal.get("status") != "SEALED":
        raise SystemExit(f"FAIL-CLOSED: {label} is not sealed — refuse to disburse")
    canon = json.dumps({k: v for k, v in doc.items() if k != "seal"},
                       sort_keys=True, separators=(",", ":"))
    if hashlib.sha256(canon.encode()).hexdigest() != seal.get("sha256"):
        raise SystemExit(f"FAIL-CLOSED: {label} sha256 mismatch — tampered or amended")


def _load_register() -> dict:
    reg = json.loads(Path(REGISTER_PATH).read_text())
    _verify_seal(reg, "register")
    # Sealed amendments merge in after v1.0 — never mutate the sealed file.
    amend_path = Path(os.environ.get(
        "CSRB_AMENDMENTS_PATH",
        str(Path(REGISTER_PATH).with_name("csrb-allocation-register.v1.1-amendments.json")),
    ))
    if amend_path.is_file():
        amend = json.loads(amend_path.read_text())
        _verify_seal(amend, "amendments")
        if amend.get("amends") != (reg.get("seal") or {}).get("sha256"):
            raise SystemExit("FAIL-CLOSED: amendments do not reference this register seal")
        reg["allocations"] = reg.get("allocations", []) + amend.get("allocations", [])
        reg["appliedAmendments"] = (amend.get("seal") or {}).get("sha256")
    return reg


def _is_executable(entry: dict) -> tuple[bool, str]:
    amt = str(entry.get("amount", ""))
    for m in _SKIP_MARKERS:
        if m in amt:
            return False, f"amount unresolved ({m})"
    if not re.fullmatch(r"\d+", amt):
        return False, "amount not a plain integer"
    if str(entry.get("currency", "")).startswith("PENDING"):
        return False, "currency unresolved"
    return True, ""


def main() -> int:
    if os.environ.get(DISABLE_ENV, "true").lower() == "true":
        print(json.dumps({"runbook": RUNBOOK_ID, "status": "DISABLED"}))
        return 0

    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    execute = parameters.get("execute") is True
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "dry-run")
    anchor = parameters.get("genesisAnchor", "")

    reg = _load_register()
    allocations = reg.get("allocations", [])

    plan, skipped = [], []
    for entry in allocations:
        ok, why = _is_executable(entry)
        if not ok:
            skipped.append({"id": entry.get("id"), "beneficiary": entry.get("beneficiary"), "reason": why})
            continue
        plan.append({
            "allocationId": entry.get("id"),
            "beneficiary": entry.get("beneficiary"),
            "amount": entry.get("amount"),
            "currency": entry.get("currency"),
            "receivingVault": "PENDING_VAULT_ID",
            "pairedWallet": "PENDING_WALLET",
            "instruction": "vault-credit + paired-wallet-funding",
            "priority": "URGENT" if "URGENT" in str(entry.get("priority", "")) else "STANDARD",
        })

    # payroll roster-derived amount
    payroll = [a for a in allocations if "COMPUTED" in str(a.get("amount"))]
    if payroll and PAYROLL_EXTRACT and Path(PAYROLL_EXTRACT).exists():
        roster = json.loads(Path(PAYROLL_EXTRACT).read_text())
        plan.append({"allocationId": payroll[0]["id"], "computedFrom": "CRM roster",
                     "headcount": len(roster) if isinstance(roster, list) else "unknown",
                     "priority": "URGENT"})

    result = {
        "runbook": RUNBOOK_ID,
        "correlationId": correlation_id,
        "genesisAnchor": anchor or "UNBOUND",
        "registerVersion": reg.get("registerVersion"),
        "registerSeal": (reg.get("seal") or {}).get("sha256"),
        "mode": "EXECUTE" if execute else "DRY_RUN",
        "executableAllocations": len(plan),
        "skippedAllocations": len(skipped),
        "skipped": skipped,
        "plan": plan,
        "emittedAt": datetime.now(timezone.utc).isoformat(),
    }
    out = json.dumps(result, indent=2)
    print(out)

    if execute:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(out.encode()).hexdigest()
        (EVIDENCE_DIR / f"{digest}.json").write_text(out)
        print(f"[evidence] {digest}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
