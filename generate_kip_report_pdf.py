#!/usr/bin/env python3

import json
import os
from datetime import datetime
from reportlab.lib.pagesizes import letter, A4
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
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


class KIPReportPDFGenerator:
    def __init__(self, json_file_path):
        self.json_file_path = json_file_path
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()

    def setup_custom_styles(self):
        self.styles.add(
            ParagraphStyle(
                name="KoreTitle",
                parent=self.styles["Title"],
                fontSize=24,
                spaceAfter=30,
                textColor=colors.HexColor("#0563C1"),
                alignment=TA_CENTER,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreHeading1",
                parent=self.styles["Heading1"],
                fontSize=16,
                spaceAfter=12,
                textColor=colors.HexColor("#0563C1"),
                borderWidth=1,
                borderColor=colors.HexColor("#0563C1"),
                borderPadding=5,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreHeading2",
                parent=self.styles["Heading2"],
                fontSize=14,
                spaceAfter=10,
                textColor=colors.HexColor("#0563C1"),
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreBody", parent=self.styles["Normal"], fontSize=10, spaceAfter=6
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreFooter",
                parent=self.styles["Normal"],
                fontSize=8,
                textColor=colors.grey,
                alignment=TA_CENTER,
            )
        )

    def load_kip_data(self):
        with open(self.json_file_path, "r") as f:
            return json.load(f)

    def create_letterhead(self, story):
        letterhead_data = [
            ["KORE COLLECTIVE (PTY) LTD", ""],
            ["Registration: 2020/118214/07", ""],
            ['"Shaping the Character of Africa and now the story is Ours"', ""],
            ["", ""],
            ["Phone: +27 73 855 5959", "Email: bryan@korecollective.co.za"],
            [
                "Address: Midrand, Gauteng, South Africa",
                "Web: www.korecollective.co.za",
            ],
        ]

        letterhead_table = Table(letterhead_data, colWidths=[4 * inch, 3 * inch])
        letterhead_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (0, 0), 16),
                    ("FONTSIZE", (0, 1), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (0, 0), "LEFT"),
                    ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )

        story.append(letterhead_table)
        story.append(Spacer(1, 20))

    def create_title_section(self, story, kip_data):
        story.append(Paragraph("KIP TRANSACTION REPORT PACK", self.styles["KoreTitle"]))
        story.append(Spacer(1, 10))

        title_info = [
            ["Report ID:", kip_data["kip_report_id"]],
            ["Workflow ID:", kip_data["workflow_id"]],
            ["Generation Date:", kip_data["generation_timestamp"]],
            ["Document Type:", "Comprehensive Settlement Documentation"],
        ]

        title_table = Table(title_info, colWidths=[2 * inch, 4 * inch])
        title_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(title_table)
        story.append(Spacer(1, 20))

    def create_transaction_core_section(self, story, transaction_core):
        story.append(Paragraph("1. TRANSACTION CORE", self.styles["KoreHeading1"]))

        summary = transaction_core["summary"]
        ssi = transaction_core["ssi_details"]

        core_data = [
            ["Transaction ID:", summary["transaction_id"]],
            ["Amount:", f"${summary['amount']:,.2f} {summary['currency']}"],
            ["Transaction Type:", summary["transaction_type"]],
            ["Status:", summary["status"]],
            ["Completion:", summary["completion_timestamp"]],
            ["", ""],
            ["Source:", ssi["source"]],
            ["Destination:", ssi["destination"]],
            ["SWIFT Code:", ssi["swift_code"]],
            ["Routing Number:", ssi["routing_number"]],
        ]

        core_table = Table(core_data, colWidths=[2 * inch, 4 * inch])
        core_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(core_table)
        story.append(Spacer(1, 15))

    def create_messaging_evidence_section(self, story, messaging_evidence):
        story.append(Paragraph("2. MESSAGING EVIDENCE", self.styles["KoreHeading1"]))

        messaging_data = [
            ["MT103 Reference:", messaging_evidence["mt103_reference"]],
            ["PACS008 Reference:", messaging_evidence["pacs008_reference"]],
            ["PACS002 Reference:", messaging_evidence["pacs002_reference"]],
            ["MT910 Reference:", messaging_evidence["mt910_reference"]],
        ]

        messaging_table = Table(messaging_data, colWidths=[2 * inch, 4 * inch])
        messaging_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(messaging_table)
        story.append(Spacer(1, 15))

    def create_vault_evidence_section(self, story, vault_evidence):
        story.append(Paragraph("3. VAULT EVIDENCE", self.styles["KoreHeading1"]))

        story.append(Paragraph("Vault Certificates:", self.styles["KoreHeading2"]))
        for cert in vault_evidence["vault_certificates"]:
            cert_data = [
                ["Certificate ID:", cert["certificate_id"]],
                ["Vault ID:", cert["vault_id"]],
                ["Certificate Type:", cert["certificate_type"]],
                ["Issued:", cert["issued_timestamp"]],
            ]

            cert_table = Table(cert_data, colWidths=[2 * inch, 4 * inch])
            cert_table.setStyle(
                TableStyle(
                    [
                        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )

            story.append(cert_table)
            story.append(Spacer(1, 10))

        story.append(Paragraph("Local IDs:", self.styles["KoreHeading2"]))
        local_ids = vault_evidence["local_ids"]
        local_data = [
            ["Vault Local ID:", local_ids["vault_local_id"]],
            ["Bank Local ID:", local_ids["bank_local_id"]],
        ]

        local_table = Table(local_data, colWidths=[2 * inch, 4 * inch])
        local_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(local_table)
        story.append(Spacer(1, 15))

    def create_compliance_section(self, story, compliance_approvals):
        story.append(
            Paragraph("4. COMPLIANCE & APPROVALS", self.styles["KoreHeading1"])
        )

        story.append(Paragraph("AML/KYC Results:", self.styles["KoreHeading2"]))
        aml_kyc = compliance_approvals["aml_kyc_results"]
        aml_data = [
            ["AML Status:", aml_kyc["aml_status"]],
            ["KYC Status:", aml_kyc["kyc_status"]],
            ["Sanctions Check:", aml_kyc["sanctions_check"]],
            ["Compliance Score:", str(aml_kyc["compliance_score"])],
        ]

        aml_table = Table(aml_data, colWidths=[2 * inch, 4 * inch])
        aml_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(aml_table)
        story.append(Spacer(1, 10))

        story.append(Paragraph("Certificates:", self.styles["KoreHeading2"]))
        for cert in compliance_approvals["certificates"]:
            cert_data = [
                ["Certificate Type:", cert["certificate_type"]],
                ["Certificate Number:", cert["certificate_number"]],
                ["Issued By:", cert["issued_by"]],
                ["Valid Until:", cert["valid_until"]],
            ]

            cert_table = Table(cert_data, colWidths=[2 * inch, 4 * inch])
            cert_table.setStyle(
                TableStyle(
                    [
                        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )

            story.append(cert_table)
            story.append(Spacer(1, 8))

        story.append(Paragraph("Approvals Log:", self.styles["KoreHeading2"]))
        for approval in compliance_approvals["approvals_log"]:
            approval_data = [
                ["Approval ID:", approval["approval_id"]],
                ["Approver:", approval["approver"]],
                ["Approval Type:", approval["approval_type"]],
                ["Timestamp:", approval["timestamp"]],
            ]

            approval_table = Table(approval_data, colWidths=[2 * inch, 4 * inch])
            approval_table.setStyle(
                TableStyle(
                    [
                        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )

            story.append(approval_table)
            story.append(Spacer(1, 8))

        story.append(Spacer(1, 15))

    def create_ledger_notifications_section(self, story, ledger_notifications):
        story.append(
            Paragraph("5. LEDGER & NOTIFICATIONS", self.styles["KoreHeading1"])
        )

        story.append(
            Paragraph("Originator General Ledger:", self.styles["KoreHeading2"])
        )
        orig_gl = ledger_notifications["originator_gl"]
        orig_data = [
            ["Account:", orig_gl["account"]],
            ["Debit Amount:", f"${orig_gl['debit_amount']:,.2f}"],
            ["Balance After:", f"${orig_gl['balance_after']:,.2f}"],
            ["Timestamp:", orig_gl["timestamp"]],
        ]

        orig_table = Table(orig_data, colWidths=[2 * inch, 4 * inch])
        orig_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(orig_table)
        story.append(Spacer(1, 10))

        story.append(Paragraph("Receiver General Ledger:", self.styles["KoreHeading2"]))
        recv_gl = ledger_notifications["receiver_gl"]
        recv_data = [
            ["Account:", recv_gl["account"]],
            ["Credit Amount:", f"${recv_gl['credit_amount']:,.2f}"],
            ["Balance After:", f"${recv_gl['balance_after']:,.2f}"],
            ["Timestamp:", recv_gl["timestamp"]],
        ]

        recv_table = Table(recv_data, colWidths=[2 * inch, 4 * inch])
        recv_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(recv_table)
        story.append(Spacer(1, 10))

        story.append(Paragraph("System Notifications:", self.styles["KoreHeading2"]))
        for notification in ledger_notifications["system_notifications"]:
            notif_data = [
                ["Notification ID:", notification["notification_id"]],
                ["System:", notification["system"]],
                ["Message:", notification["message"]],
                ["Timestamp:", notification["timestamp"]],
            ]

            notif_table = Table(notif_data, colWidths=[2 * inch, 4 * inch])
            notif_table.setStyle(
                TableStyle(
                    [
                        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )

            story.append(notif_table)
            story.append(Spacer(1, 8))

        story.append(Paragraph("Release Codes:", self.styles["KoreHeading2"]))
        release_codes = ledger_notifications["release_codes"]

        release_data = [
            ["Certificate Hash:", release_codes["certificate_hash"]],
            ["Settlement Transaction ID:", release_codes["settlement_transaction_id"]],
            ["Release ID:", release_codes["release_id"]],
            [
                "Compliance Certificate Number:",
                release_codes["compliance_certificate_number"],
            ],
            ["Primary PID Code:", release_codes["pid_codes"]["primary"]],
            ["Secondary PID Code:", release_codes["pid_codes"]["secondary"]],
            ["Verification Hash:", release_codes["verification_hash"]],
            ["Notarization Hash:", release_codes["notarization_hash"]],
            ["Digital Seal Code:", release_codes["digital_seal_code"]],
            ["Notary Certificate Number:", release_codes["notary_certificate_number"]],
            [
                "Blockchain Transaction Hash:",
                release_codes["blockchain_transaction_hash"],
            ],
        ]

        release_table = Table(release_data, colWidths=[2.5 * inch, 3.5 * inch])
        release_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )

        story.append(release_table)
        story.append(Spacer(1, 15))

    def create_traces_section(self, story, traces):
        story.append(Paragraph("6. TRACES", self.styles["KoreHeading1"]))

        story.append(Paragraph("Ledger Traces:", self.styles["KoreHeading2"]))
        ledger_traces = traces["ledger_traces"]
        ledger_data = [
            ["Level 3:", ledger_traces["level_3"]],
            ["Level 4:", ledger_traces["level_4"]],
            ["Level 5:", ledger_traces["level_5"]],
            ["Downstream:", ledger_traces["downstream"]],
        ]

        ledger_table = Table(ledger_data, colWidths=[2 * inch, 4 * inch])
        ledger_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(ledger_table)
        story.append(Spacer(1, 10))

        story.append(Paragraph("Hummingbird Traces:", self.styles["KoreHeading2"]))
        hb_traces = traces["hummingbird_traces"]
        hb_data = [
            ["Level 1:", hb_traces["level_1"]],
            ["Level 2:", hb_traces["level_2"]],
            ["Level 3:", hb_traces["level_3"]],
            ["Level 4:", hb_traces["level_4"]],
            ["Level 5:", hb_traces["level_5"]],
            ["Level 6:", hb_traces["level_6"]],
        ]

        hb_table = Table(hb_data, colWidths=[2 * inch, 4 * inch])
        hb_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(hb_table)
        story.append(Spacer(1, 10))

        story.append(Paragraph("SniffSniff Traces:", self.styles["KoreHeading2"]))
        ss_traces = traces["sniffsniff_traces"]
        ss_data = [
            ["Level 1:", ss_traces["level_1"]],
            ["Level 2:", ss_traces["level_2"]],
            ["Level 3:", ss_traces["level_3"]],
            ["Level 4:", ss_traces["level_4"]],
            ["Level 5:", ss_traces["level_5"]],
            ["Level 6:", ss_traces["level_6"]],
        ]

        ss_table = Table(ss_data, colWidths=[2 * inch, 4 * inch])
        ss_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(ss_table)
        story.append(Spacer(1, 10))

        story.append(
            Paragraph("User Entity Interaction Log:", self.styles["KoreHeading2"])
        )
        for interaction in traces["user_entity_interaction_log"]:
            interaction_data = [
                ["Interaction ID:", interaction["interaction_id"]],
                ["User:", interaction["user"]],
                ["Action:", interaction["action"]],
                ["Timestamp:", interaction["timestamp"]],
            ]

            interaction_table = Table(interaction_data, colWidths=[2 * inch, 4 * inch])
            interaction_table.setStyle(
                TableStyle(
                    [
                        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )

            story.append(interaction_table)
            story.append(Spacer(1, 8))

        story.append(Spacer(1, 15))

    def create_confirmations_section(self, story, confirmations):
        story.append(Paragraph("7. CONFIRMATIONS", self.styles["KoreHeading1"]))

        conf_data = [
            ["Deposit Slip:", confirmations["deposit_slip"]],
            ["Payment Slip:", confirmations["payment_slip"]],
            ["Branded Confirmation:", confirmations["branded_confirmation"]],
        ]

        conf_table = Table(conf_data, colWidths=[2 * inch, 4 * inch])
        conf_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(conf_table)
        story.append(Spacer(1, 15))

    def create_assurance_anchors_section(self, story, assurance_anchors):
        story.append(Paragraph("8. ASSURANCE & ANCHORS", self.styles["KoreHeading1"]))

        story.append(Paragraph("LICK Notarisation:", self.styles["KoreHeading2"]))
        lick_notarisation = assurance_anchors["lick_notarisation"]
        lick_data = [
            ["LICK Signature:", lick_notarisation["lick_signature"][:50] + "..."],
            ["Benjii Confirmation:", str(lick_notarisation["benjii_confirmation"])],
            ["Notarisation Timestamp:", lick_notarisation["notarisation_timestamp"]],
        ]

        lick_table = Table(lick_data, colWidths=[2 * inch, 4 * inch])
        lick_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(lick_table)
        story.append(Spacer(1, 10))

        story.append(Paragraph("Lloyd's Wrap Reference:", self.styles["KoreHeading2"]))
        story.append(
            Paragraph(
                assurance_anchors["lloyds_wrap_reference"], self.styles["KoreBody"]
            )
        )
        story.append(Spacer(1, 10))

        story.append(Paragraph("Blockchain Anchor:", self.styles["KoreHeading2"]))
        blockchain_anchor = assurance_anchors["blockchain_anchor"]
        blockchain_data = [
            ["Blockchain:", blockchain_anchor["blockchain"]],
            ["Transaction Hash:", blockchain_anchor["transaction_hash"]],
            ["Block Number:", blockchain_anchor["block_number"]],
        ]

        blockchain_table = Table(blockchain_data, colWidths=[2 * inch, 4 * inch])
        blockchain_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(blockchain_table)
        story.append(Spacer(1, 10))

        story.append(Paragraph("ULL Anchor:", self.styles["KoreHeading2"]))
        ull_anchor = assurance_anchors["ull_anchor"]
        ull_data = [
            ["ULL Reference:", ull_anchor["ull_reference"]],
            ["Anchor Timestamp:", ull_anchor["anchor_timestamp"]],
        ]

        ull_table = Table(ull_data, colWidths=[2 * inch, 4 * inch])
        ull_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(ull_table)
        story.append(Spacer(1, 10))

        story.append(Paragraph("QR Verification:", self.styles["KoreHeading2"]))
        qr_verification = assurance_anchors["qr_verification"]
        qr_data = [
            ["QR Code:", qr_verification["qr_code"]],
            ["Verification URL:", qr_verification["verification_url"]],
        ]

        qr_table = Table(qr_data, colWidths=[2 * inch, 4 * inch])
        qr_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#0563C1")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )

        story.append(qr_table)
        story.append(Spacer(1, 15))

    def create_footer(self, story):
        footer_text = """
        This document contains confidential and proprietary information of Kore Collective (Pty) Ltd.
        Any unauthorized reproduction or distribution is strictly prohibited.
        Generated by KoreNet Settlement System - All rights reserved.
        """

        story.append(Spacer(1, 20))
        story.append(Paragraph(footer_text, self.styles["KoreFooter"]))

    def generate_pdf(self, output_path):
        kip_data = self.load_kip_data()

        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72,
        )

        story = []

        self.create_letterhead(story)
        self.create_title_section(story, kip_data)

        report_sections = kip_data["report_sections"]

        self.create_transaction_core_section(story, report_sections["transaction_core"])
        story.append(PageBreak())

        self.create_messaging_evidence_section(
            story, report_sections["messaging_evidence"]
        )
        self.create_vault_evidence_section(story, report_sections["vault_evidence"])
        story.append(PageBreak())

        self.create_compliance_section(story, report_sections["compliance_approvals"])
        story.append(PageBreak())

        self.create_ledger_notifications_section(
            story, report_sections["ledger_notifications"]
        )
        story.append(PageBreak())

        self.create_traces_section(story, report_sections["traces"])
        story.append(PageBreak())

        self.create_confirmations_section(story, report_sections["confirmations"])
        self.create_assurance_anchors_section(
            story, report_sections["assurance_anchors"]
        )

        self.create_footer(story)

        doc.build(story)
        print(f"KIP Report PDF generated successfully: {output_path}")


def main():
    json_file = (
        "/home/ubuntu/repos/KoreNet/KIP_TRANSACTION_REPORT_PACK_20250916_062837.json"
    )
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"/tmp/KIP_TRANSACTION_REPORT_PACK_PDF_{timestamp}.pdf"

    if not os.path.exists(json_file):
        print(f"Error: KIP report JSON file not found: {json_file}")
        return

    generator = KIPReportPDFGenerator(json_file)
    generator.generate_pdf(output_file)

    print(f"KIP Report PDF generated: {output_file}")


if __name__ == "__main__":
    main()
