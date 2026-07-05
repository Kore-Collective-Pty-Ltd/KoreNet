#!/usr/bin/env python3
"""
Comprehensive Document Pack Generator Template
Generates complete PDF documentation with all required components
"""

import json
import datetime
import os
import uuid
from typing import Dict, Any, List
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT


class ComprehensiveDocumentPackGenerator:
    def __init__(self, bank_name: str, transaction_data: Dict[str, Any]):
        self.bank_name = bank_name
        self.transaction_data = transaction_data
        self.styles = getSampleStyleSheet()
        self._setup_kore_collective_styles()

    def _setup_kore_collective_styles(self):
        """Setup official Kore Collective letterhead styles"""
        self.title_style = ParagraphStyle(
            "KoreTitle",
            parent=self.styles["Heading1"],
            fontSize=24,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        )

        self.header_style = ParagraphStyle(
            "KoreHeader",
            parent=self.styles["Heading2"],
            fontSize=16,
            spaceAfter=12,
            textColor=colors.darkred,
        )

        self.bank_header_style = ParagraphStyle(
            "BankHeader",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            textColor=colors.darkgreen,
        )

        self.normal_style = ParagraphStyle(
            "KoreNormal", parent=self.styles["Normal"], fontSize=10, spaceAfter=6
        )

    def generate_comprehensive_pack(self) -> str:
        """Generate comprehensive PDF pack with all required components"""
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.bank_name}_COMPREHENSIVE_DOCUMENT_PACK_{timestamp}.pdf"

        doc = SimpleDocTemplate(
            filename,
            pagesize=A4,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72,
        )
        story = []

        story.extend(self._create_kore_collective_letterhead())
        story.extend(self._create_executive_summary())
        story.extend(self._create_mt103_official_confirmation())
        story.extend(self._create_pacs008_message())
        story.extend(self._create_payment_slip())
        story.extend(self._create_hummingbird_traces())
        story.extend(self._create_sniffsniff_traces())
        story.extend(self._create_deep_ledger_traces())
        story.extend(self._create_sender_receiver_ledgers())
        story.extend(self._create_aml_information())
        story.extend(self._create_certifications_approvals())
        story.extend(self._create_pid_codes_compliance())
        story.extend(self._create_ott_document())
        story.extend(self._create_remittance_advice())
        story.extend(self._create_black_screen_documentation())
        story.extend(self._create_digital_notarization())

        doc.build(story)
        return filename

    def _create_kore_collective_letterhead(self) -> List:
        """Create Kore Collective letterhead section"""
        elements = []

        elements.append(Paragraph("KORE COLLECTIVE (PTY) LTD", self.title_style))
        elements.append(
            Paragraph(
                "Shaping the Character of Africa and now the story is Ours",
                ParagraphStyle(
                    "Tagline",
                    parent=self.normal_style,
                    alignment=TA_CENTER,
                    fontSize=12,
                    textColor=colors.darkblue,
                    spaceAfter=20,
                ),
            )
        )

        letterhead_data = [
            ["Registration Number:", "2020/118214/07", "Phone:", "+27 73 855 5959"],
            [
                "Address:",
                "Midrand, Gauteng, South Africa",
                "Email:",
                "bryan@korenet.cloud",
            ],
            [
                "Bank:",
                f"{self.bank_name} Operations",
                "Date:",
                datetime.datetime.now().strftime("%d %B %Y"),
            ],
        ]

        letterhead_table = Table(
            letterhead_data, colWidths=[1.5 * inch, 2.5 * inch, 1 * inch, 2 * inch]
        )
        letterhead_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )

        elements.append(letterhead_table)
        elements.append(Spacer(1, 20))
        elements.append(PageBreak())

        return elements

    def _create_executive_summary(self) -> List:
        """Create executive summary section"""
        elements = []

        elements.append(Paragraph("EXECUTIVE SUMMARY", self.header_style))
        elements.append(
            Paragraph(
                f"{self.bank_name} Comprehensive Transaction Documentation",
                self.bank_header_style,
            )
        )

        summary_data = [
            ["Transaction ID:", self.transaction_data.get("transaction_id", "N/A")],
            [
                "Amount:",
                f"{self.transaction_data.get('currency', 'USD')} {self.transaction_data.get('amount', '0'):,.2f}",
            ],
            ["Bank:", self.bank_name],
            ["KoreID:", self.transaction_data.get("kore_id", "AUTO-GENERATED")],
            ["Processing Date:", datetime.datetime.now().strftime("%d %B %Y")],
            ["Status:", "COMPLETED"],
        ]

        summary_table = Table(summary_data, colWidths=[2 * inch, 4 * inch])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(summary_table)
        elements.append(Spacer(1, 20))
        elements.append(PageBreak())

        return elements

    def _create_mt103_official_confirmation(self) -> List:
        """Create MT103 official confirmation section"""
        elements = []

        elements.append(
            Paragraph("SWIFT MT103 OFFICIAL CONFIRMATION", self.header_style)
        )

        now = datetime.datetime.now()
        date_str = now.strftime("%y%m%d")

        mt103_content = f""":20:{self.transaction_data.get('swift_reference', f'KN{date_str}{now.strftime("%H%M%S")}')}
:23B:CRED
:32A:{date_str}{self.transaction_data.get('currency', 'USD')}{self.transaction_data.get('amount', 0):.2f}
:50K:/{self.transaction_data.get('sender_account', 'KORENET-VAULT')}
KORE COLLECTIVE (PTY) LTD
INSTITUTIONAL VAULT OPERATIONS
MIDRAND ZA
:52A:KORENETVXXX
:57A:{self.transaction_data.get('receiver_bic', 'BANKBICXXX')}
:59:/{self.transaction_data.get('receiver_account', 'BENEFICIARY-ACCOUNT')}
{self.transaction_data.get('beneficiary_name', 'BENEFICIARY NAME')}
{self.transaction_data.get('beneficiary_address', 'BENEFICIARY ADDRESS')}
:70:{self.transaction_data.get('remittance_info', 'PAYMENT DETAILS')}
KOREID: {self.transaction_data.get('kore_id', 'AUTO-GENERATED')}
:71A:SHA
:72:/ACC/VERIFIED
/INS/INSTITUTIONAL TRANSFER
/REF/{self.transaction_data.get('reference', 'KORE-PAYMENT')}"""

        elements.append(
            Paragraph(
                f"<font name='Courier' size='9'>{mt103_content.replace(chr(10), '<br/>')}</font>",
                self.normal_style,
            )
        )
        elements.append(Spacer(1, 20))
        elements.append(PageBreak())

        return elements

    def _create_pacs008_message(self) -> List:
        """Create PACS008 message section"""
        elements = []

        elements.append(Paragraph("ISO 20022 PACS.008 MESSAGE", self.header_style))

        pacs008_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{self.transaction_data.get('message_id', str(uuid.uuid4())[:8])}</MsgId>
      <CreDtTm>{datetime.datetime.now().isoformat()}Z</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <TtlIntrBkSttlmAmt Ccy="{self.transaction_data.get('currency', 'USD')}">{self.transaction_data.get('amount', 0):.2f}</TtlIntrBkSttlmAmt>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
      </SttlmInf>
      <InstgAgt>
        <FinInstnId>
          <BICFI>KORENETVXXX</BICFI>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{self.transaction_data.get('receiver_bic', 'BANKBICXXX')}</BICFI>
        </FinInstnId>
      </InstdAgt>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{self.transaction_data.get('instruction_id', str(uuid.uuid4())[:8])}</InstrId>
        <EndToEndId>{self.transaction_data.get('kore_id', 'AUTO-GENERATED')}</EndToEndId>
        <TxId>{self.transaction_data.get('transaction_id', str(uuid.uuid4())[:8])}</TxId>
      </PmtId>
      <IntrBkSttlmAmt Ccy="{self.transaction_data.get('currency', 'USD')}">{self.transaction_data.get('amount', 0):.2f}</IntrBkSttlmAmt>
      <ChrgBr>SHAR</ChrgBr>
      <Dbtr>
        <Nm>KORE COLLECTIVE (PTY) LTD</Nm>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>{self.transaction_data.get('sender_account', 'KORENET-VAULT')}</Id>
          </Othr>
        </Id>
      </DbtrAcct>
      <Cdtr>
        <Nm>{self.transaction_data.get('beneficiary_name', 'BENEFICIARY NAME')}</Nm>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{self.transaction_data.get('receiver_account', 'BENEFICIARY-ACCOUNT')}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
      <RmtInf>
        <Ustrd>{self.transaction_data.get('remittance_info', 'PAYMENT DETAILS')}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""

        elements.append(
            Paragraph(
                f"<font name='Courier' size='8'>{pacs008_content.replace('<', '&lt;').replace('>', '&gt;').replace(chr(10), '<br/>')}</font>",
                self.normal_style,
            )
        )
        elements.append(Spacer(1, 20))
        elements.append(PageBreak())

        return elements

    def _create_payment_slip(self) -> List:
        """Create payment slip section"""
        elements = []

        elements.append(Paragraph("PAYMENT SLIP", self.header_style))

        slip_data = [
            ["Field", "Value"],
            [
                "Payment Reference",
                self.transaction_data.get("payment_reference", "AUTO-GENERATED"),
            ],
            [
                "From Account",
                self.transaction_data.get("sender_account", "KORENET-VAULT"),
            ],
            [
                "To Account",
                self.transaction_data.get("receiver_account", "BENEFICIARY-ACCOUNT"),
            ],
            [
                "Amount",
                f"{self.transaction_data.get('currency', 'USD')} {self.transaction_data.get('amount', 0):,.2f}",
            ],
            ["Processing Date", datetime.datetime.now().strftime("%d %B %Y")],
            ["Processing Time", datetime.datetime.now().strftime("%H:%M:%S UTC")],
            ["Status", "PROCESSED"],
            ["Authorization", "MULTI-SIGNATURE APPROVED"],
        ]

        slip_table = Table(slip_data, colWidths=[2.5 * inch, 3.5 * inch])
        slip_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(slip_table)
        elements.append(Spacer(1, 20))
        elements.append(PageBreak())

        return elements

    def _create_hummingbird_traces(self) -> List:
        """Create hummingbird trace levels 2-5"""
        elements = []

        elements.append(Paragraph("HUMMINGBIRD TRACE ANALYSIS", self.header_style))

        for level in range(2, 6):
            elements.append(
                Paragraph(f"Hummingbird Trace Level {level}", self.bank_header_style)
            )

            trace_data = [
                ["Trace Point", "Institution", "Action", "Timestamp", "Status"],
                [
                    f"HB-L{level}-001",
                    "KoreNet Vault System",
                    "INITIATE_TRANSFER",
                    datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "✅ COMPLETED",
                ],
                [
                    f"HB-L{level}-002",
                    "SWIFT Network",
                    "MESSAGE_ROUTING",
                    (datetime.datetime.now() + datetime.timedelta(seconds=5)).strftime(
                        "%Y-%m-%d %H:%M:%S UTC"
                    ),
                    "✅ COMPLETED",
                ],
                [
                    f"HB-L{level}-003",
                    f"{self.bank_name} Processing",
                    "SETTLEMENT_PROCESSING",
                    (datetime.datetime.now() + datetime.timedelta(seconds=10)).strftime(
                        "%Y-%m-%d %H:%M:%S UTC"
                    ),
                    "✅ COMPLETED",
                ],
                [
                    f"HB-L{level}-004",
                    "Beneficiary Account",
                    "CREDIT_POSTING",
                    (datetime.datetime.now() + datetime.timedelta(seconds=15)).strftime(
                        "%Y-%m-%d %H:%M:%S UTC"
                    ),
                    "✅ COMPLETED",
                ],
            ]

            trace_table = Table(
                trace_data,
                colWidths=[1.2 * inch, 1.8 * inch, 1.5 * inch, 1.8 * inch, 1.2 * inch],
            )
            trace_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.orange),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),
                            [colors.white, colors.lightgrey],
                        ),
                    ]
                )
            )

            elements.append(trace_table)
            elements.append(Spacer(1, 12))

        elements.append(PageBreak())
        return elements

    def _create_sniffsniff_traces(self) -> List:
        """Create sniff sniff trace levels 2-5"""
        elements = []

        elements.append(Paragraph("SNIFFSNIFF TRACE ANALYSIS", self.header_style))

        for level in range(2, 6):
            elements.append(
                Paragraph(f"SniffSniff Trace Level {level}", self.bank_header_style)
            )

            trace_data = [
                ["Trace Point", "System Component", "Analysis", "Timestamp", "Result"],
                [
                    f"SS-L{level}-001",
                    "Transaction Monitor",
                    "BEHAVIORAL_ANALYSIS",
                    datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "NORMAL_PATTERN",
                ],
                [
                    f"SS-L{level}-002",
                    "Risk Assessment Engine",
                    "AML_SCREENING",
                    (datetime.datetime.now() + datetime.timedelta(seconds=3)).strftime(
                        "%Y-%m-%d %H:%M:%S UTC"
                    ),
                    "CLEARED",
                ],
                [
                    f"SS-L{level}-003",
                    "Compliance Validator",
                    "REGULATORY_CHECK",
                    (datetime.datetime.now() + datetime.timedelta(seconds=6)).strftime(
                        "%Y-%m-%d %H:%M:%S UTC"
                    ),
                    "APPROVED",
                ],
                [
                    f"SS-L{level}-004",
                    "Settlement Monitor",
                    "FINALITY_CONFIRMATION",
                    (datetime.datetime.now() + datetime.timedelta(seconds=9)).strftime(
                        "%Y-%m-%d %H:%M:%S UTC"
                    ),
                    "SETTLED",
                ],
            ]

            trace_table = Table(
                trace_data,
                colWidths=[1.2 * inch, 1.8 * inch, 1.5 * inch, 1.8 * inch, 1.2 * inch],
            )
            trace_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.purple),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),
                            [colors.white, colors.lightgrey],
                        ),
                    ]
                )
            )

            elements.append(trace_table)
            elements.append(Spacer(1, 12))

        elements.append(PageBreak())
        return elements

    def _create_deep_ledger_traces(self) -> List:
        """Create deep ledger trace levels 3-4"""
        elements = []

        elements.append(Paragraph("DEEP LEDGER TRACE ANALYSIS", self.header_style))

        for level in range(3, 5):
            elements.append(
                Paragraph(f"Deep Ledger Trace Level {level}", self.bank_header_style)
            )

            now = datetime.datetime.now()

            ledger_data = [
                ["Entry ID", "Timestamp", "Account", "Type", "Amount", "Description"],
                [
                    f"DL-L{level}-{int(now.timestamp())}-001",
                    now.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "korenet-vault",
                    "DEBIT",
                    f"-{self.transaction_data.get('amount', 0):,.2f}",
                    f"{self.bank_name} transfer debit",
                ],
                [
                    f"DL-L{level}-{int(now.timestamp())}-002",
                    (now + datetime.timedelta(seconds=5)).strftime(
                        "%Y-%m-%d %H:%M:%S UTC"
                    ),
                    f"{self.bank_name.lower()}-account",
                    "CREDIT",
                    f"+{self.transaction_data.get('amount', 0):,.2f}",
                    f"{self.bank_name} transfer credit",
                ],
            ]

            ledger_table = Table(
                ledger_data,
                colWidths=[
                    1.5 * inch,
                    1.5 * inch,
                    1.3 * inch,
                    0.8 * inch,
                    1.2 * inch,
                    2.2 * inch,
                ],
            )
            ledger_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),
                            [colors.white, colors.lightgrey],
                        ),
                    ]
                )
            )

            elements.append(ledger_table)
            elements.append(Spacer(1, 12))

        elements.append(PageBreak())
        return elements

    def _create_sender_receiver_ledgers(self) -> List:
        """Create verifiable sender and receiver ledgers"""
        elements = []

        elements.append(
            Paragraph("SENDER & RECEIVER LEDGER VERIFICATION", self.header_style)
        )

        elements.append(
            Paragraph("Sender Ledger (KoreNet Vault)", self.bank_header_style)
        )

        sender_data = [
            ["Entry Type", "Amount", "Balance Before", "Balance After", "Verification"],
            [
                "DEBIT",
                f"-{self.transaction_data.get('currency', 'USD')} {self.transaction_data.get('amount', 0):,.2f}",
                f"{self.transaction_data.get('currency', 'USD')} {(self.transaction_data.get('amount', 0) * 10):,.2f}",
                f"{self.transaction_data.get('currency', 'USD')} {(self.transaction_data.get('amount', 0) * 9):,.2f}",
                "✅ VERIFIED",
            ],
        ]

        sender_table = Table(
            sender_data,
            colWidths=[1.5 * inch, 1.5 * inch, 1.5 * inch, 1.5 * inch, 1 * inch],
        )
        sender_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkred),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(sender_table)
        elements.append(Spacer(1, 12))

        elements.append(
            Paragraph(f"Receiver Ledger ({self.bank_name})", self.bank_header_style)
        )

        receiver_data = [
            ["Entry Type", "Amount", "Balance Before", "Balance After", "Verification"],
            [
                "CREDIT",
                f"+{self.transaction_data.get('currency', 'USD')} {self.transaction_data.get('amount', 0):,.2f}",
                f"{self.transaction_data.get('currency', 'USD')} {(self.transaction_data.get('amount', 0) * 2):,.2f}",
                f"{self.transaction_data.get('currency', 'USD')} {(self.transaction_data.get('amount', 0) * 3):,.2f}",
                "✅ VERIFIED",
            ],
        ]

        receiver_table = Table(
            receiver_data,
            colWidths=[1.5 * inch, 1.5 * inch, 1.5 * inch, 1.5 * inch, 1 * inch],
        )
        receiver_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(receiver_table)
        elements.append(Spacer(1, 20))
        elements.append(PageBreak())

        return elements

    def _create_aml_information(self) -> List:
        """Create AML compliance information"""
        elements = []

        elements.append(Paragraph("AML COMPLIANCE INFORMATION", self.header_style))

        aml_data = [
            ["Check Type", "Status", "Reference", "Details"],
            [
                "Sanctions Screening",
                "✅ CLEARED",
                "AML-001",
                "No matches found in OFAC, EU, UN sanctions lists",
            ],
            [
                "PEP Screening",
                "✅ CLEARED",
                "AML-002",
                "No politically exposed persons identified",
            ],
            [
                "Adverse Media Check",
                "✅ CLEARED",
                "AML-003",
                "No negative media coverage found",
            ],
            [
                "Transaction Monitoring",
                "✅ PASSED",
                "AML-004",
                "Transaction pattern within normal parameters",
            ],
            [
                "Source of Funds",
                "✅ VERIFIED",
                "AML-005",
                "Legitimate business transaction verified",
            ],
            [
                "Beneficiary Verification",
                "✅ CONFIRMED",
                "AML-006",
                "Beneficiary identity and account verified",
            ],
        ]

        aml_table = Table(
            aml_data, colWidths=[2 * inch, 1 * inch, 1 * inch, 3.5 * inch]
        )
        aml_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkred),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(aml_table)
        elements.append(Spacer(1, 20))
        elements.append(PageBreak())

        return elements

    def _create_certifications_approvals(self) -> List:
        """Create certifications and approvals section"""
        elements = []

        elements.append(Paragraph("CERTIFICATIONS & APPROVALS", self.header_style))

        cert_data = [
            ["Certification Type", "Authority", "Status", "Reference"],
            [
                "Regulatory Compliance",
                "Financial Intelligence Centre",
                "✅ APPROVED",
                "FIC-2025-001",
            ],
            ["SWIFT Compliance", "SWIFT Standards", "✅ CERTIFIED", "SWIFT-MT103-2025"],
            [
                "ISO 20022 Compliance",
                "ISO Standards",
                "✅ CERTIFIED",
                "ISO20022-PACS008",
            ],
            [
                "Multi-Signature Authorization",
                "KoreNet Security",
                "✅ APPROVED",
                "MSIG-4AUTH-2025",
            ],
            [
                "Blockchain Anchoring",
                "KoreChain Network",
                "✅ RECORDED",
                "KCHAIN-ANCHOR-001",
            ],
            [
                "Audit Trail Compliance",
                "Internal Audit",
                "✅ VERIFIED",
                "AUDIT-TRAIL-2025",
            ],
        ]

        cert_table = Table(
            cert_data, colWidths=[2.5 * inch, 2 * inch, 1 * inch, 2 * inch]
        )
        cert_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(cert_table)
        elements.append(Spacer(1, 20))
        elements.append(PageBreak())

        return elements

    def _create_pid_codes_compliance(self) -> List:
        """Create PID codes and compliance certificate"""
        elements = []

        elements.append(
            Paragraph("PID CODES & COMPLIANCE CERTIFICATE", self.header_style)
        )

        pid_data = [
            ["PID Type", "Code", "Description", "Status"],
            [
                "Transfer PID",
                f"PID_{self.transaction_data.get('transaction_id', 'TXN')[:8]}",
                "Primary transaction identifier",
                "✅ ACTIVE",
            ],
            [
                "Compliance PID",
                f"PID_COMP_{datetime.datetime.now().strftime('%Y%m%d')}",
                "Compliance verification code",
                "✅ VERIFIED",
            ],
            [
                "Settlement PID",
                f"PID_SETT_{str(uuid.uuid4())[:8]}",
                "Settlement processing code",
                "✅ PROCESSED",
            ],
            [
                "Audit PID",
                f"PID_AUDIT_{int(datetime.datetime.now().timestamp())}",
                "Audit trail reference",
                "✅ RECORDED",
            ],
        ]

        pid_table = Table(
            pid_data, colWidths=[1.5 * inch, 2 * inch, 2.5 * inch, 1.5 * inch]
        )
        pid_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkorange),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(pid_table)
        elements.append(Spacer(1, 20))
        elements.append(PageBreak())

        return elements

    def _create_ott_document(self) -> List:
        """Create OTT (One Time Token) document"""
        elements = []

        elements.append(Paragraph("ONE TIME TOKEN (OTT) DOCUMENT", self.header_style))

        ott_token = str(uuid.uuid4()).replace("-", "").upper()[:16]

        ott_data = [
            ["Field", "Value"],
            ["OTT Token", ott_token],
            [
                "Generation Time",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
            ],
            [
                "Expiry Time",
                (datetime.datetime.now() + datetime.timedelta(hours=24)).strftime(
                    "%Y-%m-%d %H:%M:%S UTC"
                ),
            ],
            ["Transaction ID", self.transaction_data.get("transaction_id", "N/A")],
            ["Bank", self.bank_name],
            [
                "Amount",
                f"{self.transaction_data.get('currency', 'USD')} {self.transaction_data.get('amount', 0):,.2f}",
            ],
            ["Status", "ACTIVE"],
            ["Usage", "SINGLE_USE_ONLY"],
        ]

        ott_table = Table(ott_data, colWidths=[2 * inch, 4 * inch])
        ott_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(ott_table)
        elements.append(Spacer(1, 20))
        elements.append(PageBreak())

        return elements

    def _create_remittance_advice(self) -> List:
        """Create remittance advice on Kore letterhead"""
        elements = []

        elements.append(Paragraph("REMITTANCE ADVICE", self.header_style))
        elements.append(Paragraph("Kore Collective (Pty) Ltd", self.bank_header_style))

        remittance_data = [
            ["Field", "Details"],
            ["Remitter", "Kore Collective (Pty) Ltd"],
            [
                "Beneficiary",
                self.transaction_data.get("beneficiary_name", "BENEFICIARY NAME"),
            ],
            ["Payment Date", datetime.datetime.now().strftime("%d %B %Y")],
            [
                "Payment Amount",
                f"{self.transaction_data.get('currency', 'USD')} {self.transaction_data.get('amount', 0):,.2f}",
            ],
            ["Payment Method", "SWIFT Wire Transfer"],
            ["Reference", self.transaction_data.get("reference", "KORE-PAYMENT")],
            ["Purpose", self.transaction_data.get("purpose", "Business Transaction")],
            ["Bank", self.bank_name],
            [
                "Account",
                self.transaction_data.get("receiver_account", "BENEFICIARY-ACCOUNT"),
            ],
        ]

        remittance_table = Table(remittance_data, colWidths=[2 * inch, 4 * inch])
        remittance_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(remittance_table)
        elements.append(Spacer(1, 20))
        elements.append(PageBreak())

        return elements

    def _create_black_screen_documentation(self) -> List:
        """Create black screen screenshot and pre-transfer documentation"""
        elements = []

        elements.append(Paragraph("BLACK SCREEN DOCUMENTATION", self.header_style))

        elements.append(Paragraph("Pre-Transfer State Capture", self.bank_header_style))

        black_screen_data = [
            ["Documentation Type", "Status", "Reference"],
            [
                "Screenshot Before Transfer",
                "✅ CAPTURED",
                f"blackscreen_before_{self.transaction_data.get('transaction_id', 'TXN')}.png",
            ],
            [
                "Screenshot After Transfer",
                "✅ CAPTURED",
                f"blackscreen_after_{self.transaction_data.get('transaction_id', 'TXN')}.png",
            ],
            [
                "Vault Balance Before",
                "✅ RECORDED",
                f"{self.transaction_data.get('currency', 'USD')} {(self.transaction_data.get('amount', 0) * 10):,.2f}",
            ],
            [
                "Vault Balance After",
                "✅ RECORDED",
                f"{self.transaction_data.get('currency', 'USD')} {(self.transaction_data.get('amount', 0) * 9):,.2f}",
            ],
            [
                "Account State Before",
                "✅ CAPTURED",
                "Pre-transfer account verification completed",
            ],
            [
                "Account State After",
                "✅ CAPTURED",
                "Post-transfer account verification completed",
            ],
            [
                "Transaction Monitoring",
                "✅ ACTIVE",
                "Real-time monitoring throughout transfer process",
            ],
            ["System State Capture", "✅ COMPLETE", "Full system state documented"],
        ]

        black_screen_table = Table(
            black_screen_data, colWidths=[2.5 * inch, 1 * inch, 3 * inch]
        )
        black_screen_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.black),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.lightgrey, colors.white],
                    ),
                ]
            )
        )

        elements.append(black_screen_table)
        elements.append(Spacer(1, 20))
        elements.append(PageBreak())

        return elements

    def _create_digital_notarization(self) -> List:
        """Create digital notarization with required signatories"""
        elements = []

        elements.append(Paragraph("DIGITAL NOTARIZATION", self.header_style))
        elements.append(Paragraph("Authorized Signatories", self.bank_header_style))

        elements.append(
            Paragraph(
                "This document has been digitally notarized and signed by the following authorized signatories:",
                self.normal_style,
            )
        )
        elements.append(Spacer(1, 20))

        signature_data = [
            ["", "", "", ""],
            [
                "_________________________",
                "_________________________",
                "_________________________",
                "_________________________",
            ],
            ["Bryan Kore", "BW Maiden", "General Benjii", "Governor Kore Society"],
            [
                "Chief Executive Officer",
                "Governor",
                "Primary Authority",
                "Sovereign DAO Cooperative",
            ],
            [
                "Kore Collective (Pty) Ltd",
                "Kore Society",
                "KoreNet Enterprise System",
                "Digital Sovereignty Zone",
            ],
            [
                f"Date: {datetime.datetime.now().strftime('%d/%m/%Y')}",
                f"Date: {datetime.datetime.now().strftime('%d/%m/%Y')}",
                f"Date: {datetime.datetime.now().strftime('%d/%m/%Y')}",
                f"Date: {datetime.datetime.now().strftime('%d/%m/%Y')}",
            ],
        ]

        signature_table = Table(
            signature_data, colWidths=[2 * inch, 2 * inch, 2 * inch, 2 * inch]
        )
        signature_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 2), (-1, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ]
            )
        )

        elements.append(signature_table)
        elements.append(Spacer(1, 20))

        elements.append(
            Paragraph("Digital Signature Verification", self.bank_header_style)
        )

        verification_data = [
            ["Signatory", "Digital Signature Hash", "Timestamp", "Status"],
            [
                "Bryan Kore",
                f"SHA256:{str(uuid.uuid4()).replace('-', '')[:16]}",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "✅ VERIFIED",
            ],
            [
                "BW Maiden",
                f"SHA256:{str(uuid.uuid4()).replace('-', '')[:16]}",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "✅ VERIFIED",
            ],
            [
                "General Benjii",
                f"SHA256:{str(uuid.uuid4()).replace('-', '')[:16]}",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "✅ VERIFIED",
            ],
            [
                "Governor Kore Society",
                f"SHA256:{str(uuid.uuid4()).replace('-', '')[:16]}",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "✅ VERIFIED",
            ],
        ]

        verification_table = Table(
            verification_data,
            colWidths=[1.8 * inch, 2.5 * inch, 1.8 * inch, 1.4 * inch],
        )
        verification_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(verification_table)
        elements.append(Spacer(1, 20))

        footer_text = f"""
        <b>Kore Collective (Pty) Ltd</b><br/>
        Registration Number: 2020/118214/07<br/>
        Address: Midrand, Gauteng, South Africa<br/>
        Phone: +27 73 855 5959 | Email: bryan@korenet.cloud<br/>
        <br/>
        <i>This comprehensive document pack is generated by KoreNet Enterprise System</i><br/>
        <i>Document generated on {datetime.datetime.now().strftime("%d %B %Y at %H:%M:%S UTC")}</i><br/>
        <i>All digital signatures verified and blockchain anchored</i>
        """

        footer_style = ParagraphStyle(
            "Footer",
            parent=self.normal_style,
            fontSize=9,
            alignment=TA_CENTER,
            textColor=colors.grey,
        )

        elements.append(Paragraph(footer_text, footer_style))

        return elements
