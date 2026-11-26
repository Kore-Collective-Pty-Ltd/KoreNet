"""Evaluate USETTL deployment evidence without using network or changing state."""

import argparse
import json
from pathlib import Path


COMMON = (
    "nodeDeskReadiness", "registryLegalEntityMatch", "signedPairingVerified",
    "bankWorkloadReadiness", "dataGovernanceReadiness", "observerReadiness",
    "memberNodeReadiness", "meshRouteReadiness", "fabricIngestionReadiness",
    "productionApproval", "bankAcceptance",
)

ROUTES = {
    "RB-USETTL-KUSDV2-DLT-PREFLIGHT-001": (
        "authorizedPermissionedLedger", "memberAuthorization",
        "ledgerFinalityTest", "settlementAssetApproval",
        "externalLegEvidencePath", "tokenIssuerAndContractVerification",
        "regulatoryAndAccountingTreatment", "reserveAndLiabilityEvidence",
        "redemptionAndFiatPayoutTerms", "duplicatePayoutPreventionTest",
    ),
    "RB-USETTL-DLT-BROADCAST-PREFLIGHT-001": (
        "authorizedBroadcastNetwork", "broadcastInclusionProof",
        "replayProtectionTest", "bankBookingEvidencePath",
    ),
    "RB-USETTL-DLT-NATIVE-PREFLIGHT-001": (
        "authorizedPermissionedLedger", "memberAuthorization",
        "ledgerFinalityTest", "settlementAssetApproval",
        "externalLegEvidencePath",
    ),
    "RB-USETTL-BANK-H2H-PREFLIGHT-001": (
        "bankApprovedProductionEndpoint", "bankAuthenticationTest",
        "bankBookingEvidencePath", "reconciliationTest",
        "duplicatePreventionTest",
    ),
}


def evaluate(runbook_id, request):
    if not isinstance(request, dict):
        raise ValueError("input must be a JSON object")
    institution = request.get("institutionId")
    if not isinstance(institution, str) or not institution.strip():
        raise ValueError("institutionId is required")
    evidence = request.get("evidence", {})
    if not isinstance(evidence, dict):
        raise ValueError("evidence must be a JSON object")

    missing = []
    for key in COMMON + ROUTES[runbook_id]:
        record = evidence.get(key)
        if not (
            isinstance(record, dict)
            and record.get("institutionId") == institution
            and isinstance(record.get("reference"), str)
            and record["reference"].strip()
        ):
            missing.append(key)

    # References are structurally checked here. Their underlying evidence is
    # verified by the operator and approval workflow before any activation.
    return {
        "runbookId": runbook_id,
        "institutionId": institution,
        "status": "BLOCKED" if missing else "REFERENCES_PRESENT",
        "missingEvidence": missing,
        "activationPerformed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runbook-id", choices=ROUTES, required=True)
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    try:
        request = json.loads(args.input.read_text(encoding="utf-8"))
        result = evaluate(args.runbook_id, request)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    return 2 if result["missingEvidence"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
