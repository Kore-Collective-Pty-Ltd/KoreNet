"""Read-only USETTL M1/KUSDv2 funding and PMIR DLT-leg shadow diagnostic.

No bank, chain, wallet, ledger or signing calls. Input is not authenticated.
Results never authorize dispatch or assert PRE_ACK, posting or settlement.
"""
import argparse
import json
from decimal import Decimal, InvalidOperation
from uuid import UUID

# Recorded candidates, not an approved or live registry.
CANDIDATES = {
    7777: frozenset({
        "0xe7f1725e7734ce288f8367e1bb143e90bb3f0512",
        "0x4e46a1fc8f86e6ed9aed7049db4e4e9e636f74eb",
    }),
    1: frozenset({"0x199a47637bb6e5e6e7c3b7241a69a5bf1996bba1"}),
}


def amount(value):
    if not isinstance(value, str):
        raise ValueError("amount must be an exact decimal string")
    try:
        result = Decimal(value)
        if not result.is_finite() or result <= 0 or result.as_tuple().exponent < -2:
            raise ValueError("invalid fiat amount")
        return result
    except InvalidOperation as exc:
        raise ValueError("invalid fiat amount") from exc


def evaluate(request):
    uetr = request["uetr"]
    if str(UUID(uetr)) != uetr:
        raise ValueError("canonical UETR required")
    value = amount(request["amount"])
    currency = request["currency"]
    if currency != "ZAR":
        raise ValueError("only ZAR shadow case is supported")
    chain_id = request["chainId"]
    candidates = CANDIDATES.get(chain_id, frozenset())
    contract = request.get("contract", "").lower()
    blockers = []
    if request.get("asset") != "KUSDv2" or request.get("classification") != "M1":
        blockers.append("ASSET_CLASSIFICATION_MISMATCH")
    if not candidates or contract not in candidates:
        blockers.append("UNRECOGNIZED_CONTRACT_CANDIDATE")
    if len(candidates) > 1:
        blockers.append("CONFLICTING_CHAIN_IDENTITY")
    if request.get("dltAsset") != "PMIR":
        blockers.append("DLT_ASSET_MUST_BE_PMIR")
    if request.get("mirrorMode") != "EVIDENCE_ONLY":
        blockers.append("VALUE_BEARING_MIRROR_NOT_SUPPORTED")
    # PMIR is the sole canonical DLT asset identifier for this diagnostic.
    # No settlement contract is selected from unverified or conflicting records.
    blockers.extend([
        "PMIR_DEPLOYED_CONTRACT_IDENTITY_UNVERIFIED",
        "PMIR_TRANCHE_BACKING_AND_REDEMPTION_UNVERIFIED",
        "PMIR_INSTITUTIONAL_ACCEPTANCE_UNVERIFIED",
    ])
    # This diagnostic cannot authenticate supplied claims or resolve the endpoint.
    blockers.extend([
        "LIVE_CONTRACT_IDENTITY_UNVERIFIED",
        "RESERVATION_AND_RESERVE_BACKING_UNVERIFIED",
        "ZAR_USD_CONVERSION_AND_REDEMPTION_UNVERIFIED",
        "BANK_ROUTE_AND_ACCEPTANCE_UNVERIFIED",
        "PAYMENT_STATE_UNVERIFIED",
        "AUTHORISED_RELEASE_UNVERIFIED",
    ])
    return {
        "mode": "SHADOW_ONLY",
        "uetr": uetr,
        "amount": format(value, ".2f"),
        "currency": currency,
        "candidateClassification": "M1",
        "candidateCarrier": "KUSDv2",
        "requestedDltAsset": "PMIR",
        "repositoryTokenSymbol": "PMIR",
        "dltSettlementStatus": "NOT_EXECUTED",
        "externalBankSettlementStatus": "UNVERIFIED",
        "pmirTransferPerformed": False,
        "status": "BLOCKED",
        "blockers": blockers,
        "preAckIssued": False,
        "bankAcknowledged": False,
        "creditFinal": False,
        "dispatchAuthorized": False,
        "valueMovement": False,
        "tokenMinted": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    with open(args.input, encoding="utf-8") as stream:
        result = evaluate(json.load(stream))
    print(json.dumps(result, indent=2))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
