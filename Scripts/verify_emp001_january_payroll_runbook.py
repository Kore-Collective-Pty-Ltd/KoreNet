"""
VERIFICATION-ONLY runbook for EMP-001 January payroll.

RB-EMP001-JAN-PAYROLL-VERIFY-001

This script is intentionally INCAPABLE of moving money or setting any
customer-visible / spendable state. It:
  1. Confirms it is running in verification/dry-run mode (refuses otherwise).
  2. Runs the preflight gates (EMP-001 KYC VERIFIED, sanctions CLEAR).
  3. Checks for an INDEPENDENT Standard Bank credit confirmation
     (MT940 / credit advice) supplied as evidence. Absent that, customer-visible
     is reported NOT eligible.
  4. Emits the honest reconciliation document.

Hard guarantees (do not remove):
  - No treasury transfer, no payment, no ledger mutation, no visibility flip.
  - Customer-visible is NEVER derived from the KMIRROR/ETH (self-issued token) leg
    or from an internal ASSUMED_FULL_BANK_CREDIT record.
"""

import asyncio
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone

RUNBOOK_ID = "RB-EMP001-JAN-PAYROLL-VERIFY-001"
RECON_MODULE_CANDIDATES = [
    "Scripts/generate_emp001_honest_reconciliation.py",
    "Scripts/generate_emp001_honest_reconciliation.py",
]
OUT = "artifacts/reconciliation/emp001_january_verification_result.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_recon_module():
    for rel in RECON_MODULE_CANDIDATES:
        path = os.path.join(os.environ.get("REPO_ROOT", os.getcwd()), rel)
        if os.path.exists(path):
            spec = importlib.util.spec_from_file_location("emp001_recon", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise FileNotFoundError(
        "Reconciliation generator not found in: " + ", ".join(RECON_MODULE_CANDIDATES)
    )


def _bank_confirmation_present() -> tuple[bool, str]:
    """An independent Standard Bank credit confirmation must be supplied as a real
    evidence file (e.g. MT940 / credit advice). Verification never fabricates one."""
    path = os.environ.get("KORENET_STDBANK_CREDIT_CONFIRMATION", "").strip()
    if not path:
        return False, "No KORENET_STDBANK_CREDIT_CONFIRMATION evidence provided."
    if not os.path.exists(path):
        return False, f"Evidence path does not exist: {path}"
    return True, f"Independent bank confirmation evidence present: {path}"


async def main() -> int:
    # 1. Enforce verification-only. The executor forces KORENET_DRY_RUN=1 for this
    #    runbook; if anything tried to run it "live", refuse.
    dry = os.environ.get("KORENET_DRY_RUN", "") == "1"
    verify_only = os.environ.get("KORENET_VERIFICATION_ONLY", "1") == "1"
    if not (dry and verify_only):
        print(
            json.dumps(
                {
                    "runbookId": RUNBOOK_ID,
                    "status": "REFUSED",
                    "reason": "This runbook is verification-only and must run with "
                    "KORENET_DRY_RUN=1 and KORENET_VERIFICATION_ONLY=1. It cannot "
                    "move money or set customer-visible state.",
                }
            )
        )
        return 2

    recon = _load_recon_module()
    settlement = recon.load_settlement_record()
    emp, ben = await recon.load_db()
    doc = recon.build(settlement, emp, ben)

    # Artifacts must land on a writable volume — the executor pod rootfs is
    # read-only, so prefer the governed evidence dir when present.
    evidence_dir = (
        os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "").strip()
        or os.environ.get("KORENET_EVIDENCE_DIR", "").strip()
    )
    artifact_dir = (
        os.path.join(evidence_dir, "reconciliation")
        if evidence_dir
        else "artifacts/reconciliation"
    )
    out_path = os.path.join(artifact_dir, "emp001_january_verification_result.json")
    recon_out_path = os.path.join(
        artifact_dir, "emp001_january_honest_reconciliation.json"
    )

    # 2. Preflight gates
    kyc_ok = (emp or {}).get("kyc_status") == "VERIFIED"
    sanctions_ok = (emp or {}).get("sanctions_status") == "CLEAR"

    # 3. Independent bank confirmation
    bank_ok, bank_msg = _bank_confirmation_present()

    customer_visible_eligible = bool(kyc_ok and sanctions_ok and bank_ok)

    result = {
        "runbookId": RUNBOOK_ID,
        "mode": "VERIFICATION_ONLY",
        "ranAt": _now(),
        "moneyMoved": False,
        "visibilityChanged": False,
        "preflight": {
            "kyc_verified": kyc_ok,
            "sanctions_clear": sanctions_ok,
            "standard_bank_credit_confirmed": bank_ok,
            "standard_bank_confirmation_detail": bank_msg,
        },
        "kmirror_eth_leg": doc["legs"]["kmirror_eth_leg"],
        "customer_visible_eligible": customer_visible_eligible,
        "determination": (
            "ELIGIBLE — independent Standard Bank credit confirmation present and "
            "KYC/sanctions clear. (Visibility still set only by a real, gated "
            "execution path, never by this verification run.)"
            if customer_visible_eligible
            else "NOT ELIGIBLE — customer-visible withheld. Requires independent "
            "Standard Bank credit confirmation; KMIRROR/ETH on-chain confirmation "
            "and ASSUMED_FULL_BANK_CREDIT do NOT satisfy this."
        ),
        "reconciliation_artifact": recon_out_path,
        "open_variances": doc["variances"],
    }

    os.makedirs(artifact_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, default=str)
    # Also (re)generate the full honest reconciliation artifact.
    with open(recon_out_path, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2, default=str)

    print(json.dumps(result, indent=2, default=str))
    print(f"\nVERIFICATION COMPLETE — no money moved, no visibility changed.")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
