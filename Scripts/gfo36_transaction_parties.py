"""Canonical sender/receiver/beneficiary party data for GFO-36 four-payment batch."""
from __future__ import annotations

from typing import Any, Dict, List

CORRELATION_ID = "SOV-GFO36-KORE-COLLECTIVE-20260521"
KORE_COLLECTIVE_REF = "Kore Collective"
PURPOSE_ATTORNEY = "SOV-KC-ATTORNEY-DISB"
PURPOSE_LEGAL_TRUST = "SOV-KC-LEGAL-TRUST-IOLTA"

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
        "label": "Pappas $1B Morgan Stanley PACS.008",
        "runbook_id": "RB-CITI-PAPPAS-1B-USD-GFO36-T0",
        "reference_line": f"{KORE_COLLECTIVE_REF} - Attorney disbursement GFO-36 T+0",
        "payment_reference": "T+0 OmniFinal-MX GFO 36-step PACS.008 USD 1B",
        "remittance_info": "PACS.008 only - no MT103 - T+0 OmniFinal-FX/GFO 36-step",
        "purpose_code": PURPOSE_ATTORNEY,
        "gfo_protocol": "GFO-36",
        "settlement": "T+0",
        "sender_account": "9401238847",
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
        "label": "MLG IOLTA $10M Wells Fargo (Citi treasury GFO-777)",
        "runbook_id": "RB-CITI-MLG-WF-10M-USD-GFO36-T0",
        "reference_line": f"{KORE_COLLECTIVE_REF} - MLG IOLTA WF GFO-36 T+0",
        "payment_reference": f"{KORE_COLLECTIVE_REF} - MLG IOLTA WF GFO-36 T+0",
        "remittance_info": f"{KORE_COLLECTIVE_REF} - MLG IOLTA WF GFO-36 T+0",
        "purpose_code": PURPOSE_LEGAL_TRUST,
        "gfo_protocol": "GFO-36",
        "settlement": "T+0",
        "sender_account": "1095827401",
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
        "label": "MLG IOLTA $10M Bank of America (Citi treasury GFO-777)",
        "runbook_id": "RB-CITI-MLG-BOFA-10M-USD-GFO36-T0",
        "reference_line": f"{KORE_COLLECTIVE_REF} - MLG IOLTA BoA GFO-36 T+0",
        "payment_reference": f"{KORE_COLLECTIVE_REF} - MLG IOLTA BoA GFO-36 T+0",
        "remittance_info": f"{KORE_COLLECTIVE_REF} - MLG IOLTA BoA GFO-36 T+0",
        "purpose_code": PURPOSE_LEGAL_TRUST,
        "gfo_protocol": "GFO-36",
        "settlement": "T+0",
        "sender_account": "1095827401",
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
        "label": "Groth $600M JPM IOLTA",
        "runbook_id": "RB-JPM-GROTH-600M-USD-GFO36-T0",
        "reference_line": (
            f"{KORE_COLLECTIVE_REF} - Groth IOLTA escrow GFO-36 T+0 sovereign override"
        ),
        "payment_reference": (
            f"{KORE_COLLECTIVE_REF} - Groth IOLTA escrow GFO-36 T+0 sovereign override"
        ),
        "remittance_info": (
            f"{KORE_COLLECTIVE_REF} - Groth IOLTA escrow GFO-36 T+0 sovereign override"
        ),
        "purpose_code": PURPOSE_ATTORNEY,
        "gfo_protocol": "GFO-36",
        "settlement": "T+0",
        "sender_account": "JPM-KORE-COLLECTIVE-TREASURY",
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


def transaction_column_values(payment_key: str, payment: Dict[str, str]) -> Dict[str, Any]:
    """Map canonical party metadata to transactions table columns."""
    party = party_fields(payment_key)
    return {
        "sender_bic": party["sender_bic"],
        "sender_bank": party["sender_bank"],
        "sender_account": party["sender_account"],
        "receiver_bic": party["receiver_bic"],
        "receiver_bank": party["receiver_bank"],
        "beneficiary_name": party["beneficiary_name"],
        "beneficiary_account": party["beneficiary_account"],
        "beneficiary_bic": party["beneficiary_bic"],
        "beneficiary_bank": party["beneficiary_bank"],
        "amount": float(payment["amount"]),
        "currency": payment["currency"],
        "transaction_reference": party["transaction_id"],
        "end_to_end_id": party["transaction_id"],
        "payment_reference": party["payment_reference"],
        "reference_line": party["reference_line"],
        "remittance_info": party["remittance_info"],
        "runbook_id": party["runbook_id"],
        "purpose_code": party["purpose_code"],
        "gfo_protocol": party["gfo_protocol"],
        "settlement": party["settlement"],
        "correlation_id": CORRELATION_ID,
        "payment_key": payment_key,
        "rail": party["rail"],
        "label": party["label"],
    }


def settlement_party_row(payment_key: str, payment: Dict[str, str]) -> Dict[str, Any]:
    cols = transaction_column_values(payment_key, payment)
    return {
        "kore_id": payment["koreId"],
        "uetr": payment["uetr"],
        "sender_bic": cols["sender_bic"],
        "sender_bank": cols["sender_bank"],
        "sender_account": cols["sender_account"],
        "receiver_bic": cols["receiver_bic"],
        "receiver_bank": cols["receiver_bank"],
        "beneficiary_name": cols["beneficiary_name"],
        "beneficiary_account": cols["beneficiary_account"],
        "beneficiary_bic": cols["beneficiary_bic"],
        "beneficiary_bank": cols["beneficiary_bank"],
        "rail": cols["rail"],
        "amount": cols["amount"],
        "currency": cols["currency"],
    }


def payment_reference_row(payment_key: str, payment: Dict[str, str]) -> Dict[str, Any]:
    cols = transaction_column_values(payment_key, payment)
    return {
        "kore_id": payment["koreId"],
        "transaction_reference": cols["transaction_reference"],
        "end_to_end_id": cols["end_to_end_id"],
        "payment_reference": cols["payment_reference"],
        "reference_line": cols["reference_line"],
        "remittance_info": cols["remittance_info"],
        "runbook_id": cols["runbook_id"],
        "purpose_code": cols["purpose_code"],
        "gfo_protocol": cols["gfo_protocol"],
        "settlement": cols["settlement"],
        "correlation_id": cols["correlation_id"],
        "payment_key": cols["payment_key"],
        "label": cols["label"],
    }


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
        "transactionReference": party["transaction_id"],
        "endToEndId": party["transaction_id"],
        "label": party["label"],
        "runbookId": party["runbook_id"],
        "referenceLine": party["reference_line"],
        "reference": party["reference_line"],
        "paymentReference": party["payment_reference"],
        "remittanceInfo": party["remittance_info"],
        "purposeCode": party["purpose_code"],
        "gfoProtocol": party["gfo_protocol"],
        "settlement": party["settlement"],
        "senderAccount": party["sender_account"],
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
