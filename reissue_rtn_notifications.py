"""Reissue RTN instruction + creditor notification for the 4 dispatched payments.

Calls AgentNodeConnector.initiate_payment directly (bypasses dispatcher
idempotency — intentional reissue of the SAME instruction identity:
same kore_id / uetr / instructionId). Each call re-POSTs the e2e
envelope to the debtor bank's agent node (RTN INSTRUCTION) and
mesh-forwards the creditor notification to the creditor bank's node.
"""
import json
import sys

sys.path.insert(0, "/app")
from korenet_infrastructure.banking_rails.agent_node_connector import (
    AgentNodeConnector,
    agent_node_url_for,
)
from korenet_infrastructure.banking_rails.base import (
    BankingRailType,
    PaymentRequest,
)

NODE = {
    "IVESZAJJ": agent_node_url_for("investec"),
    "CABLZAJJ": agent_node_url_for("capitec"),
}

CONNECTORS = {}


def get_connector(bic):
    if bic not in CONNECTORS:
        c = AgentNodeConnector(
            bank_name=bic,
            bic=bic,
            rail_type=BankingRailType.RTC,
            agent_node_url=NODE[bic],
        )
        ok = c.connect({})
        CONNECTORS[bic] = (c, ok)
    return CONNECTORS[bic]


PAYMENTS = [
    # 1. Pilot — Capitec sender -> BW Maiden SBSA
    dict(
        kore_id="OMEGA777-ZAR50000-CAP-SBZ-LEG2",
        uetr="4e9a8597-1358-435f-aa42-4e517d2dc5c0",
        amount=50000.00,
        rail=BankingRailType.RTC,
        sender_bic="CABLZAJJ",
        sender_name="CAPITEUS HOLDINGS (PTY) LTD",
        sender_account="1055662995",
        sender_branch="450105",
        sender_bank="Capitec Bank Limited",
        ben_name="Bryan Wayne Maiden",
        ben_account="10277185279",
        ben_bic="SBZAZAJJ",
        ben_branch="051001",
        ben_bank="Standard Bank of South Africa Limited",
        ref="OMEGA777-ZAR50000-CAP-SBZ-LEG2",
        rem="Omega777 rail dispatch leg2 R50000",
    ),
    # 2. Resend — Investec nostro -> KoreChain FNB
    dict(
        kore_id="KORE-TXN-CE950A95-98A1",
        uetr="d26aa64b-ddc6-43ee-a8e1-eac3a6536c04",
        amount=4000000.00,
        rail=BankingRailType.RTC,
        sender_bic="IVESZAJJ",
        sender_name="Investec Bank Limited",
        sender_account="50023258486",
        sender_branch="580105",
        sender_bank="Investec Bank Limited",
        ben_name="Kore Chain (Pty) Ltd",
        ben_account="63193784006",
        ben_bic="FIRNZAJJ",
        ben_branch="201209",
        ben_bank="First National Bank",
        ref="KORE-TXN-CE950A95-98A1",
        rem="KoreChain FNB settlement KORE-TXN-CE950A95-98A1",
    ),
    # 3. Resend — Investec nostro -> BW Maiden SBSA
    dict(
        kore_id="KORE-TXN-B2A693FC-B82E",
        uetr="c989f7cd-47d1-4b16-8f12-dbcd26a23aa1",
        amount=500000.00,
        rail=BankingRailType.RTC,
        sender_bic="IVESZAJJ",
        sender_name="Investec Bank Limited",
        sender_account="50023258486",
        sender_branch="580105",
        sender_bank="Investec Bank Limited",
        ben_name="Bryan Wayne Maiden",
        ben_account="10277185279",
        ben_bic="SBZAZAJJ",
        ben_branch="051001",
        ben_bank="Standard Bank of South Africa Limited",
        ref="KORE-TXN-B2A693FC-B82E",
        rem="BW Maiden SBSA settlement KORE-TXN-B2A693FC-B82E",
    ),
    # 4. New liquidity — Investec nostro -> Kore Collective Capitec
    dict(
        kore_id="KORE-LIQ-CAPL-KC-20261215",
        uetr="321376a2-9aec-4f5f-82a4-dce4391760b5",
        amount=7777777.77,
        rail=BankingRailType.SAMOS_RTGS,
        sender_bic="IVESZAJJ",
        sender_name="Investec Bank Limited",
        sender_account="50023258486",
        sender_branch="580105",
        sender_bank="Investec Bank Limited",
        ben_name="Kore Collective Pty Ltd",
        ben_account="1053597150",
        ben_bic="CABLZAJJ",
        ben_branch="470010",
        ben_bank="Capitec Bank Limited",
        ref="KORE-LIQ-CAPL-KC-20261215",
        rem="Liquidity for Capitec Kore Collective",
    ),
]

for p in PAYMENTS:
    conn, ok = get_connector(p["sender_bic"])
    print(f"\n=== {p['kore_id']} connector={p['sender_bic']} connected={ok}")
    if not ok:
        continue
    req = PaymentRequest(
        kore_id=p["kore_id"],
        uetr=p["uetr"],
        sender_name=p["sender_name"],
        sender_account=p["sender_account"],
        sender_bic=p["sender_bic"],
        sender_branch=p["sender_branch"],
        sender_bank=p["sender_bank"],
        beneficiary_name=p["ben_name"],
        beneficiary_account=p["ben_account"],
        beneficiary_bic=p["ben_bic"],
        beneficiary_branch=p["ben_branch"],
        beneficiary_bank=p["ben_bank"],
        amount=p["amount"],
        currency="ZAR",
        payment_reference=p["ref"],
        remittance_info=p["rem"],
        rail_type=p["rail"],
        urgency="urgent" if p["rail"] == BankingRailType.SAMOS_RTGS else "normal",
        metadata={"reissue": "rtn-and-notification", "reissued_at": "2026-12-16"},
    )
    resp = conn.initiate_payment(req)
    print(json.dumps({
        "kore_id": resp.kore_id,
        "status": resp.status.value if hasattr(resp.status, "value") else str(resp.status),
        "rail_status": resp.rail_status,
        "rail_payment_id": resp.rail_payment_id,
        "status_message": resp.status_message,
        "mesh": (resp.raw_response or {}).get("meshForward"),
        "error": resp.error_code,
    }, indent=1))
