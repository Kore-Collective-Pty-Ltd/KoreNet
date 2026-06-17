"""Canonical sender/receiver/beneficiary party data for GFO-36 four-payment batch."""
from __future__ import annotations

from typing import Any, Dict, List

CORRELATION_ID = "SOV-GFO36-KORE-COLLECTIVE-20260521"

GFO36_PAYMENTS: List[Dict[str, str]] = [
    {
        "key": "pappas_1b_ms",
        "koreId": "KID-TXN-7459d9d5-aee2-4b64-a7a3-318e14e2708d",
        "uetr": "9c45120d-50b4-4df3-be7f-b89b72c5d8a1",
        "amount": "1000000000",
        "currency": "USD",
    },
    {
        "key": "mlg_wf_10m",
        "koreId": "KOREID-GFO36-WF-8d94238a54c7",
        "uetr": "d5f56491-d9f4-42e5-9cfd-b3957692715b",
        "amount": "10000000",
        "currency": "USD",
    },
    {
        "key": "mlg_bofa_10m",
        "koreId": "KOREID-RERUN-10-3F645D883891",
        "uetr": "c2055e1f-11b9-48ba-bc0f-60e16fce0000",
        "amount": "10000000",
        "currency": "USD",
    },
    {
        "key": "groth_600m",
        "koreId": "KORE-TXN-26052611-21F0CCA0",
        "uetr": "fb5ac38a-f355-4998-a015-22b7507edff6",
        "amount": "600000000",
        "currency": "USD",
    },
]

# sender = ordering / dispatch rail; receiver = beneficiary institution (creditor agent).
PARTY_BY_KEY: Dict[str, Dict[str, Any]] = {
    "pappas_1b_ms": {
        "transaction_id": "TXN-GFO36-PAPPAS-MS-1B",
        "sender_bic": "MSNYUS33",
        "sender_bank": "Morgan Stanley & Co. LLC",
        "receiver_bic": "CITIUS33",
        "receiver_bank": "Citibank, N.A.",
        "beneficiary_name": (
            "Elaine D. Papas, Attorney at Law, Escrow Account "
            "for the benefit of US Energy Group Inc."
        ),
        "beneficiary_account": "6877035346",
        "beneficiary_bic": "CITIUS33",
        "beneficiary_bank": "Citibank, N.A.",
        "rail": "PACS008_MORGAN_STANLEY",
    },
    "mlg_wf_10m": {
        "transaction_id": "TXN-GFO36-MLG-WF-4AE601F9B219",
        "sender_bic": "CITIUS33",
        "sender_bank": "Citibank, N.A.",
        "receiver_bic": "WFBIUS6S",
        "receiver_bank": "Wells Fargo Bank, N.A.",
        "beneficiary_name": "Media Law Group IOLTA Account",
        "beneficiary_account": "2861998850",
        "beneficiary_bic": "WFBIUS6S",
        "beneficiary_bank": "Wells Fargo Bank, N.A.",
        "rail": "FEDWIRE",
    },
    "mlg_bofa_10m": {
        "transaction_id": "TXN-10M-MLG-BOFA-IOLTA-20260526115710-D6237461",
        "sender_bic": "CITIUS33",
        "sender_bank": "Citibank, N.A.",
        "receiver_bic": "BOFAUS3N",
        "receiver_bank": "Bank of America, N.A.",
        "beneficiary_name": "Media Law Group IOLTA Account",
        "beneficiary_account": "138135116634",
        "beneficiary_bic": "BOFAUS3N",
        "beneficiary_bank": "Bank of America, N.A.",
        "rail": "BOFA_FEDWIRE",
    },
    "groth_600m": {
        "transaction_id": "TXN-GFO36-GROTH-600M-JPM",
        "sender_bic": "CHASUS33",
        "sender_bank": "JPMorgan Chase Bank, N.A.",
        "receiver_bic": "CHASUS33",
        "receiver_bank": "JPMorgan Chase Bank, N.A.",
        "beneficiary_name": "Groth Law Firm, Ltd.",
        "beneficiary_account": "755201590",
        "beneficiary_bic": "CHASUS33",
        "beneficiary_bank": "JPMorgan Chase Bank, N.A.",
        "rail": "FEDWIRE",
    },
}


def party_fields(payment_key: str) -> Dict[str, Any]:
    if payment_key not in PARTY_BY_KEY:
        raise KeyError(f"Unknown GFO-36 payment key: {payment_key}")
    return dict(PARTY_BY_KEY[payment_key])


def transaction_data_payload(
    payment_key: str,
    *,
    repair_tag: str = "gfo36_party_backfill",
    extra: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    party = party_fields(payment_key)
    payload: Dict[str, Any] = {
        "correlationId": CORRELATION_ID,
        "paymentKey": payment_key,
        "transactionId": party["transaction_id"],
        "repair": repair_tag,
        "senderBank": party["sender_bank"],
        "senderBic": party["sender_bic"],
        "receiverBank": party["receiver_bank"],
        "receiverBic": party["receiver_bic"],
        "beneficiaryBank": party["beneficiary_bank"],
        "beneficiaryBic": party["beneficiary_bic"],
        "beneficiaryAccount": party["beneficiary_account"],
        "beneficiaryName": party["beneficiary_name"],
        "rail": party["rail"],
    }
    if extra:
        payload.update(extra)
    return payload
