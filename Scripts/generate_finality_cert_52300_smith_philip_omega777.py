from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from generate_korenation_paypack_and_finality_cert import generate_finality_certificate_pdf

# W20-RESIDUAL truthNote: certificate fields below are document/evidence
# generation inputs only. finality_hash is NOT minted here — it must be supplied
# via FINALITY_HASH env from real settlement/finality evidence, else the
# certificate honestly reports UNVERIFIED-NOT-EVIDENCED.
# W21-MICRO truthNote: settlement_time_utc, blockchain_anchor and uetr are
# evidence-claim fields of the same class — the referenced paypack evidence
# file is not present in this tree, so they are env-gated and default to
# UNVERIFIED-NOT-EVIDENCED rather than asserting unevidenced values.


def main() -> None:
    # Anchored from: deployments/sovereign_evidence/emergency_payroll/EPR-RB-20260607211128-BCB3D24B/paypack_confirmed_settlements.json
    runbook_id = "EPR-RB-20260607211128-BCB3D24B"
    audit_reference = "70c9be17ac14eb27f8897fc1"
    beneficiary_id = "EMP-494692"

    tx = {
        "certificate_id": f"FSC-{runbook_id}-{beneficiary_id}-USD52300",
        "runbook_id": runbook_id,
        "exec_id": f"{runbook_id}:{beneficiary_id}",
        "correlation_id": audit_reference,
        "settlement_time_utc": os.environ.get(
            "SETTLEMENT_TIME_UTC", "UNVERIFIED-NOT-EVIDENCED"
        ),
        "blockchain_anchor": os.environ.get(
            "BLOCKCHAIN_ANCHOR", "UNVERIFIED-NOT-EVIDENCED"
        ),
        # W20-RESIDUAL: was hardcoded "ACCC-928b7513-..." — a fabricated finality
        # identifier. Now evidence-derived: env-supplied or honest UNVERIFIED.
        "finality_hash": os.environ.get(
            "FINALITY_HASH", "UNVERIFIED-NOT-EVIDENCED"
        ),

        "originator_name": "KORE COLLECTIVE PTY LTD (Emergency Payroll)",
        "originator_bank": "Omega777 Payroll Treasury",
        "beneficiary_name": "Smith Phillippus Lodewyk Jacobus (Smith Philip)",
        "beneficiary_bank": "SWIFT_MX Corridor Bank",
        "beneficiary_account": "9030028229428",
        "beneficiary_account_type": "Payroll Account",
        "formatted_amount": "$52,300.00 USD",
        "currency": "USD",
        "uetr": os.environ.get("UETR", "UNVERIFIED-NOT-EVIDENCED"),
        "kore_id": "EPR-EPR-RB-20260607211128-BCB3D24B-EMP-494692",
    }

    output_dir = Path("artifacts/paypack_and_finality_777")
    output_dir.mkdir(parents=True, exist_ok=True)

    out = generate_finality_certificate_pdf(tx, output_dir)

    # Also provide a stable alias filename for easy retrieval
    alias = output_dir / "FINALITY_SETTLEMENT_CERTIFICATE_52300_USD_SMITH_PHILIP_PAYROLL_OMEGA777.pdf"
    alias.write_bytes(out.read_bytes())

    print("FINALITY_CERT_PDF=" + str(out.resolve()))
    print("FINALITY_CERT_ALIAS=" + str(alias.resolve()))


if __name__ == "__main__":
    main()
