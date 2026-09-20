"""get_payment_status must report the bank's verdict, never infer one."""

import pytest

from korenet_infrastructure.banking_rails.base import (
    BankingRailType,
    PaymentRequest,
    PaymentStatus,
)
from korenet_infrastructure.banking_rails.csob_sk_connector import (
    CsobSkConnector,
    CsobSkH2HConfig,
)

ORIGINATOR_IBAN = "SK3112000000198742637541"
BENEFICIARY_IBAN = "SK8975000000000012345671"
NS = "urn:iso:std:iso:20022:tech:xsd:pain.002.001.10"


def _config() -> CsobSkH2HConfig:
    return CsobSkH2HConfig(
        sftp_host="h2h.example.invalid",
        sftp_port=22,
        sftp_username="svc",
        host_key_sha256="SHA256:" + "A" * 43,
        outbound_dir="/Out",
        inbound_dir="/In",
        ack_dir="/In",
        originator_iban=ORIGINATOR_IBAN,
        originator_name="Kore Collective Pty Ltd",
        private_key_present=True,
        enabled=True,
    )


def _prepared(connector):
    return connector.build_payment_file(
        PaymentRequest(
            kore_id="KORE-TXN-1",
            uetr="0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0",
            beneficiary_name="Beneficiary s.r.o.",
            beneficiary_account=BENEFICIARY_IBAN,
            beneficiary_bic="TATRSKBX",
            amount=100.00,
            currency="EUR",
            payment_reference="INV-7",
            rail_type=BankingRailType.SEPA_SCT,
        )
    )


def _report(original_msg_id, group_status, tx_status=None, e2e="INV-7", reason=None):
    tx = ""
    if tx_status:
        rsn = (
            f"<StsRsnInf><Rsn><Cd>{reason}</Cd></Rsn>"
            f"<AddtlInf>bank said {reason}</AddtlInf></StsRsnInf>"
            if reason
            else ""
        )
        tx = f"""<OrgnlPmtInfAndSts><OrgnlPmtInfId>PMT1</OrgnlPmtInfId>
        <TxInfAndSts><OrgnlEndToEndId>{e2e}</OrgnlEndToEndId>
        <TxSts>{tx_status}</TxSts>{rsn}</TxInfAndSts></OrgnlPmtInfAndSts>"""
    return f"""<?xml version="1.0"?><Document xmlns="{NS}"><CstmrPmtStsRpt>
      <GrpHdr><MsgId>STS-1</MsgId></GrpHdr>
      <OrgnlGrpInfAndSts><OrgnlMsgId>{original_msg_id}</OrgnlMsgId>
      <GrpSts>{group_status}</GrpSts></OrgnlGrpInfAndSts>{tx}
    </CstmrPmtStsRpt></Document>"""


def test_status_is_unknown_until_a_report_is_ingested():
    connector = CsobSkConnector(config=_config())
    prepared = _prepared(connector)
    status = connector.get_payment_status(prepared.message_id)
    assert status.rail_status == "NO_BANK_STATUS_REPORT"
    assert status.status is PaymentStatus.CREATED


def test_accepted_report_is_reported_as_acknowledged():
    connector = CsobSkConnector(config=_config())
    prepared = _prepared(connector)
    connector.ingest_status_report(_report(prepared.message_id, "ACCP"))
    status = connector.get_payment_status(prepared.message_id)
    assert status.status is PaymentStatus.ACKNOWLEDGED
    assert status.uetr == prepared.uetr


def test_settled_report_is_reported_as_settled():
    connector = CsobSkConnector(config=_config())
    prepared = _prepared(connector)
    connector.ingest_status_report(_report(prepared.message_id, "ACSC"))
    assert (
        connector.get_payment_status(prepared.message_id).status
        is PaymentStatus.SETTLED
    )


def test_rejection_carries_the_bank_reason_code():
    connector = CsobSkConnector(config=_config())
    prepared = _prepared(connector)
    connector.ingest_status_report(
        _report(prepared.message_id, "RJCT", tx_status="RJCT", reason="AC01")
    )
    status = connector.get_payment_status(prepared.message_id)
    assert status.status is PaymentStatus.REJECTED
    assert status.error_code == "AC01"
    assert "AC01" in status.status_message


def test_a_rejected_instruction_is_not_masked_by_an_accepted_group():
    # PART at group level with one RJCT instruction must not read as success.
    connector = CsobSkConnector(config=_config())
    prepared = _prepared(connector)
    connector.ingest_status_report(
        _report(prepared.message_id, "PART", tx_status="RJCT", reason="AC04")
    )
    status = connector.get_payment_status(prepared.message_id)
    assert status.status is PaymentStatus.REJECTED
    assert status.error_code == "AC04"


def test_a_report_for_another_message_does_not_answer_for_this_one():
    connector = CsobSkConnector(config=_config())
    prepared = _prepared(connector)
    connector.ingest_status_report(_report("SOME-OTHER-MSG", "ACSC"))
    status = connector.get_payment_status(prepared.message_id)
    assert status.rail_status == "NO_BANK_STATUS_REPORT"
