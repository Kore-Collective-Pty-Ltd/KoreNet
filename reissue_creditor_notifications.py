"""Reissue creditor-side notifications (mesh forward) for the 4 payments.

RTN reissue already re-fired for 3 payments. This sends the creditor
bank/event notification directly via _mesh_forward_creditor with the
slug map the uninitialized dispatcher never published.
"""
import json
import sys
import uuid
from datetime import datetime, timezone

sys.path.insert(0, "/app")
import korenet_infrastructure.banking_rails.rail_dispatcher as rd
from korenet_infrastructure.banking_rails.agent_node_connector import (
    AgentNodeConnector,
    agent_node_url_for,
)
from korenet_infrastructure.banking_rails.base import (
    BankingRailType,
    PaymentRequest,
)

# Publish the creditor-slug map initialize() would have set.
rd._AGENT_NODE_BIC_SLUG_ALL = {
    "SBZAZAJJ": "standardbank", "CABLZAJJ": "capitec",
    "FIRNZAJJ": "fnb-bank", "IVESZAJJ": "investec",
}
rd._AGENT_NODE_BIC_SLUG = rd._AGENT_NODE_BIC_SLUG_ALL

CONNECTORS = {}


def get_connector(bic):
    if bic not in CONNECTORS:
        c = AgentNodeConnector(
            bank_name=bic, bic=bic, rail_type=BankingRailType.RTC,
            agent_node_url=agent_node_url_for(
                {"IVESZAJJ": "investec", "CABLZAJJ": "capitec"}[bic]
            ),
        )
        c.connect({})
        CONNECTORS[bic] = c
    return CONNECTORS[bic]


PAYMENTS = [
    dict(
        kore_id="OMEGA777-ZAR50000-CAP-SBZ-LEG2",
        uetr="4e9a8597-1358-435f-aa42-4e517d2dc5c0",
        amount=50000.00, rail=BankingRailType.RTC, sender_bic="CABLZAJJ",
        sender_name="CAPITEUS HOLDINGS (PTY) LTD", sender_account="1055662995",
        sender_branch="450105", sender_bank="Capitec Bank Limited",
        ben_name="Bryan Wayne Maiden", ben_account="10277185279",
        ben_bic="SBZAZAJJ", ben_branch="051001",
        ben_bank="Standard Bank of South Africa Limited",
        ref="OMEGA777-ZAR50000-CAP-SBZ-LEG2",
        rem="Omega777 rail dispatch leg2 R50000",
    ),
    dict(
        kore_id="KORE-TXN-CE950A95-98A1",
        uetr="d26aa64b-ddc6-43ee-a8e1-eac3a6536c04",
        amount=4000000.00, rail=BankingRailType.RTC, sender_bic="IVESZAJJ",
        sender_name="Investec Bank Limited", sender_account="50023258486",
        sender_branch="580105", sender_bank="Investec Bank Limited",
        ben_name="Kore Chain (Pty) Ltd", ben_account="63193784006",
        ben_bic="FIRNZAJJ", ben_branch="201209", ben_bank="First National Bank",
        ref="KORE-TXN-CE950A95-98A1",
        rem="KoreChain FNB settlement KORE-TXN-CE950A95-98A1",
    ),
    dict(
        kore_id="KORE-TXN-B2A693FC-B82E",
        uetr="c989f7cd-47d1-4b16-8f12-dbcd26a23aa1",
        amount=500000.00, rail=BankingRailType.RTC, sender_bic="IVESZAJJ",
        sender_name="Investec Bank Limited", sender_account="50023258486",
        sender_branch="580105", sender_bank="Investec Bank Limited",
        ben_name="Bryan Wayne Maiden", ben_account="10277185279",
        ben_bic="SBZAZAJJ", ben_branch="051001",
        ben_bank="Standard Bank of South Africa Limited",
        ref="KORE-TXN-B2A693FC-B82E",
        rem="BW Maiden SBSA settlement KORE-TXN-B2A693FC-B82E",
    ),
    dict(
        kore_id="KORE-LIQ-CAPL-KC-20261215",
        uetr="321376a2-9aec-4f5f-82a4-dce4391760b5",
        amount=7777777.77, rail=BankingRailType.SAMOS_RTGS, sender_bic="IVESZAJJ",
        sender_name="Investec Bank Limited", sender_account="50023258486",
        sender_branch="580105", sender_bank="Investec Bank Limited",
        ben_name="Kore Collective Pty Ltd", ben_account="1053597150",
        ben_bic="CABLZAJJ", ben_branch="470010", ben_bank="Capitec Bank Limited",
        ref="KORE-LIQ-CAPL-KC-20261215",
        rem="Liquidity for Capitec Kore Collective",
    ),
]

for p in PAYMENTS:
    conn = get_connector(p["sender_bic"])
    req = PaymentRequest(
        kore_id=p["kore_id"], uetr=p["uetr"],
        sender_name=p["sender_name"], sender_account=p["sender_account"],
        sender_bic=p["sender_bic"], sender_branch=p["sender_branch"],
        sender_bank=p["sender_bank"],
        beneficiary_name=p["ben_name"], beneficiary_account=p["ben_account"],
        beneficiary_bic=p["ben_bic"], beneficiary_branch=p["ben_branch"],
        beneficiary_bank=p["ben_bank"],
        amount=p["amount"], currency="ZAR",
        payment_reference=p["ref"], remittance_info=p["rem"],
        rail_type=p["rail"],
        urgency="urgent" if p["rail"] == BankingRailType.SAMOS_RTGS else "normal",
        metadata={"reissue": "creditor-notification"},
    )
    now = datetime.now(timezone.utc).isoformat()
    event = {
        "bankId": conn._bank_key,
        "messageType": "PAYMENT_INSTRUCTION",
        "eventType": "PAYMENT_INSTRUCTION",
        "instructionId": p["kore_id"],
        "endToEndId": p["kore_id"],
        "uetr": p["uetr"],
        "koreId": p["kore_id"],
        "account": p["sender_account"],
        "direction": "DEBIT",
        "amount": f"{p['amount']:.2f}",
        "currency": "ZAR",
        "reference": p["uetr"],
        "valueDate": now[:10],
        "rail": p["rail"].value,
        "urgency": req.urgency,
        "paymentReference": p["ref"],
        "remittanceInfo": p["rem"],
        "debtor": {
            "name": p["sender_name"], "account": p["sender_account"],
            "bic": p["sender_bic"], "branch": p["sender_branch"],
            "bank": p["sender_bank"],
        },
        "creditor": {
            "name": p["ben_name"], "account": p["ben_account"],
            "bic": p["ben_bic"], "branch": p["ben_branch"],
            "bank": p["ben_bank"], "accountType": "Current Account",
        },
        "channel": "korenet-rail-dispatcher/agent-node",
        "observedAt": now,
        "reissue": "creditor-notification",
    }
    mesh = conn._mesh_forward_creditor(req, event)
    print(json.dumps({"kore_id": p["kore_id"], "creditor_bic": p["ben_bic"], "mesh": mesh}))
