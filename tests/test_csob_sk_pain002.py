"""pain.002 parser guards: unknown codes refused, rejection never masked,
absent verdict never assumed."""

import pytest

from korenet_infrastructure.banking_rails.base import PaymentStatus
from korenet_infrastructure.banking_rails.csob_sk_pain002 import (
    Pain002ParseError,
    parse_pain002,
)

NS = "urn:iso:std:iso:20022:tech:xsd:pain.002.001.10"


def _doc(group_status="ACCP", txs="", group_reason=""):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="{NS}">
  <CstmrPmtStsRpt>
    <GrpHdr><MsgId>STS-1</MsgId><CreDtTm>2026-09-20T10:00:00</CreDtTm></GrpHdr>
    <OrgnlGrpInfAndSts>
      <OrgnlMsgId>KORE0F1E2D3C</OrgnlMsgId>
      <OrgnlMsgNmId>pain.001.001.09</OrgnlMsgNmId>
      <GrpSts>{group_status}</GrpSts>
      {group_reason}
    </OrgnlGrpInfAndSts>
    {txs}
  </CstmrPmtStsRpt>
</Document>"""


def _tx(e2e, status, reason_code=None):
    reason = (
        f"<StsRsnInf><Rsn><Cd>{reason_code}</Cd></Rsn>"
        f"<AddtlInf>detail for {reason_code}</AddtlInf></StsRsnInf>"
        if reason_code
        else ""
    )
    return f"""<OrgnlPmtInfAndSts>
      <OrgnlPmtInfId>PMT1</OrgnlPmtInfId>
      <TxInfAndSts>
        <OrgnlEndToEndId>{e2e}</OrgnlEndToEndId>
        <TxSts>{status}</TxSts>
        {reason}
      </TxInfAndSts>
    </OrgnlPmtInfAndSts>"""


def test_accepted_group_maps_to_acknowledged():
    report = parse_pain002(_doc("ACCP"))
    assert report.group_status is PaymentStatus.ACKNOWLEDGED
    assert report.original_message_id == "KORE0F1E2D3C"
    assert report.rejected is False


def test_settled_status_is_distinct_from_accepted():
    assert parse_pain002(_doc("ACSC")).group_status is PaymentStatus.SETTLED
    assert parse_pain002(_doc("ACSP")).group_status is PaymentStatus.PROCESSING


def test_rejection_is_surfaced_with_its_reason():
    report = parse_pain002(
        _doc(
            "RJCT",
            group_reason="<StsRsnInf><Rsn><Cd>AC01</Cd></Rsn>"
            "<AddtlInf>Incorrect account number</AddtlInf></StsRsnInf>",
        )
    )
    assert report.group_status is PaymentStatus.REJECTED
    assert report.rejected is True
    assert report.reason_code == "AC01"
    assert report.reason_info == "Incorrect account number"


def test_a_rejected_transaction_rejects_the_report_even_if_group_is_accepted():
    # PART: the bank took some instructions and refused others.
    report = parse_pain002(
        _doc("PART", txs=_tx("E2E-1", "ACCP") + _tx("E2E-2", "RJCT", "AC04"))
    )
    assert report.rejected is True
    good = report.for_end_to_end_id("E2E-1")
    bad = report.for_end_to_end_id("E2E-2")
    assert good.accepted is True
    assert bad.accepted is False
    assert bad.reason_code == "AC04"
    assert "AC04" in bad.reason_info


def test_unknown_status_code_is_refused_not_assumed_good():
    with pytest.raises(Pain002ParseError, match="unrecognised status code"):
        parse_pain002(_doc("ZZZZ"))
    with pytest.raises(Pain002ParseError, match="unrecognised status code"):
        parse_pain002(_doc("ACCP", txs=_tx("E2E-1", "WEIRD")))


def test_missing_group_status_is_refused():
    with pytest.raises(Pain002ParseError, match="no GrpSts"):
        parse_pain002(_doc(""))


def test_malformed_xml_is_an_error():
    with pytest.raises(Pain002ParseError, match="well-formed"):
        parse_pain002("<Document><unclosed>")


def test_missing_report_element_is_refused():
    with pytest.raises(Pain002ParseError, match="CstmrPmtStsRpt"):
        parse_pain002(f'<?xml version="1.0"?><Document xmlns="{NS}"></Document>')


def test_transaction_without_its_own_status_inherits_the_group_verdict():
    report = parse_pain002(
        _doc(
            "RJCT",
            txs="""<OrgnlPmtInfAndSts><OrgnlPmtInfId>PMT1</OrgnlPmtInfId>
        <TxInfAndSts><OrgnlEndToEndId>E2E-9</OrgnlEndToEndId></TxInfAndSts>
        </OrgnlPmtInfAndSts>""",
        )
    )
    assert report.for_end_to_end_id("E2E-9").status is PaymentStatus.REJECTED


def test_entity_expansion_is_not_performed():
    bomb = f"""<?xml version="1.0"?>
    <!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;">]>
    <Document xmlns="{NS}"><CstmrPmtStsRpt><GrpHdr><MsgId>&lol2;</MsgId></GrpHdr>
    </CstmrPmtStsRpt></Document>"""
    with pytest.raises(Pain002ParseError):
        parse_pain002(bomb)
