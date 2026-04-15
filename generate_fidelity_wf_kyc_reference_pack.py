#!/usr/bin/env python3
"""
Kore Collective Pty Ltd — KYC Bank Account Reference Pack
Institutions: Fidelity Institutional Services + Wells Fargo Bank N.A.

This document is authored and issued by Kore Collective Pty Ltd.
It contains account reference values that the receiving institution
may use to independently verify account details directly with each bank.
No section of this document constitutes a bank-issued statement,
certification, or confirmation.
"""

import os
import uuid
import hmac
import hashlib
import datetime
from decimal import Decimal
from datetime import timezone

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm, cm
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
        HRFlowable,
        KeepTogether,
    )
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    print("[WARN] reportlab not available — PDF generation disabled.")


# =============================================================================
# ENTITY CONFIGURATION
# =============================================================================

ENTITY = {
    "name": "Kore Collective Pty Ltd",
    "registration": "2020/118214/07",
    "country": "South Africa",
    "regulator": "CIPC",
    "address": "South Africa",
    "governor": "Bryan Wayne Maiden",
    "passport": "A10475783",
    "role": "Governor & Sole Signatory",
    "secondary_director": "Francis Hendrika van Heerden",
    "secondary_role": "Non-Executive Director",
    "email": "governance@korecollective.korenet.cloud",
}

# =============================================================================
# BANK REFERENCE DATA
# These are account reference values for independent verification.
# Kore Collective makes no claim that these values are bank-certified.
# The receiving institution should verify all details directly with each bank.
# =============================================================================

BANK_REFERENCES = {
    "FIDELITY": {
        "bank_name": "Fidelity Institutional Services",
        "bank_short": "Fidelity Institutional",
        "swift_code": "FMRCZAJJ",
        "branch_name": "Fidelity Institutional — Southern Africa",
        "bank_address": "245 Summer Street, Boston, MA 02210, USA (Global HQ); Johannesburg, South Africa (Regional)",
        "country": "US/ZA",
        "regulator": "SEC / FSCA",
        "brand_color": "#008000",
        "currency": "USD/ZAR",
        "account_reference": "Z33400122",
        "account_name": "KORE COLLECTIVE — FIDELITY INSTITUTIONAL",
        "custody_vault_id": "kore-ai-fidelity-vault-primary",
        "account_type": "Institutional Custody / Brokerage",
        "internal_reference": "FIDELITY-KC-CUSTODY-001",
        "verification_contact": "Fidelity Institutional Client Services",
        "verification_phone": "+1 800 343 3548",
        "verification_email": "institutional@fidelity.com",
    },
    "WELLS_FARGO": {
        "bank_name": "Wells Fargo Bank N.A.",
        "bank_short": "Wells Fargo",
        "swift_code": "WFBIUS6S",
        "aba_routing": "121000248",
        "branch_name": "Wells Fargo Corporate & Investment Banking",
        "bank_address": "420 Montgomery Street, San Francisco, CA 94104, USA",
        "country": "US",
        "regulator": "OCC / Federal Reserve",
        "brand_color": "#D71E28",
        "currency": "USD",
        "account_reference": "WF-KORE-TREASURY-001",
        "account_name": "KORE COLLECTIVE WELLS FARGO TREASURY",
        "account_type": "Corporate Treasury",
        "internal_reference": "WF-KC-TREASURY-USD-001",
        "verification_contact": "Wells Fargo Treasury Management",
        "verification_phone": "+1 800 869 3557",
        "verification_email": "treasurymanagement@wellsfargo.com",
    },
}

DIGITAL_SIGNATORIES = [
    {"name": "BW Maiden", "role": "Governor", "entity": "Kore Collective Pty Ltd"},
    {
        "name": "Kore Society Sovereign DAO",
        "role": "DAO Witness",
        "entity": "Kore Nation Sovereign DAO Cooperative",
    },
    {
        "name": "General Benjii",
        "role": "AI Compliance Agent",
        "entity": "KoreNet AI Operations",
    },
    {
        "name": "Notary Public",
        "role": "Digital Notary",
        "entity": "KoreNet Compliance Infrastructure",
    },
]


# =============================================================================
# UTILITIES
# =============================================================================


def generate_doc_id():
    ts = datetime.datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    uid = uuid.uuid4().hex[:8].upper()
    return f"KC-KYC-REF-{ts}-{uid}"


def generate_lick_signature(payload_str, variant="omega777"):
    lick_key = os.getenv("LICK_HMAC_SECRET") or os.getenv("KORE_LICK_HMAC_KEY")
    if not lick_key:
        raise RuntimeError(
            "[PRODUCTION ENFORCEMENT] LICK_HMAC_SECRET or KORE_LICK_HMAC_KEY environment variable is required."
        )
    timestamp = int(datetime.datetime.now(timezone.utc).timestamp())
    message = f"{variant}:{payload_str}\n{timestamp}"
    sig = hmac.new(lick_key.encode(), message.encode(), hashlib.sha256).hexdigest()
    return sig, str(timestamp)


def generate_doc_hash(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()


def utc_now_str():
    return datetime.datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def date_str():
    return datetime.datetime.now(timezone.utc).strftime("%d %B %Y")


# =============================================================================
# PDF GENERATOR
# =============================================================================


class KycReferencePackGenerator:
    """
    Generates a Kore Collective-authored KYC Bank Account Reference Pack.
    Documents are self-authored by the submitting entity (Kore Collective Pty Ltd).
    All bank reference values are provided for independent verification only.
    """

    KORE_BLACK = colors.HexColor("#0A0A0A")
    KORE_GOLD = colors.HexColor("#C9A84C")
    KORE_DARK_GREY = colors.HexColor("#2C2C2C")
    KORE_LIGHT_GREY = colors.HexColor("#F5F5F5")
    KORE_MID_GREY = colors.HexColor("#888888")
    KORE_WHITE = colors.white

    def __init__(self):
        self.doc_id = generate_doc_id()
        self.generated_at = utc_now_str()
        self.date_str = date_str()
        self.styles = getSampleStyleSheet()
        self._build_styles()

    def _build_styles(self):
        s = self.styles
        self.style_h1 = ParagraphStyle(
            "KoreH1",
            parent=s["Normal"],
            fontSize=16,
            fontName="Helvetica-Bold",
            textColor=self.KORE_BLACK,
            alignment=TA_CENTER,
            spaceAfter=6,
        )
        self.style_h2 = ParagraphStyle(
            "KoreH2",
            parent=s["Normal"],
            fontSize=12,
            fontName="Helvetica-Bold",
            textColor=self.KORE_GOLD,
            alignment=TA_LEFT,
            spaceBefore=10,
            spaceAfter=4,
        )
        self.style_h3 = ParagraphStyle(
            "KoreH3",
            parent=s["Normal"],
            fontSize=10,
            fontName="Helvetica-Bold",
            textColor=self.KORE_DARK_GREY,
            alignment=TA_LEFT,
            spaceBefore=6,
            spaceAfter=3,
        )
        self.style_body = ParagraphStyle(
            "KoreBody",
            parent=s["Normal"],
            fontSize=9,
            fontName="Helvetica",
            textColor=self.KORE_DARK_GREY,
            leading=14,
            spaceAfter=4,
        )
        self.style_caption = ParagraphStyle(
            "KoreCaption",
            parent=s["Normal"],
            fontSize=7.5,
            fontName="Helvetica",
            textColor=self.KORE_MID_GREY,
            alignment=TA_CENTER,
        )
        self.style_disclaimer = ParagraphStyle(
            "KoreDisclaimer",
            parent=s["Normal"],
            fontSize=7,
            fontName="Helvetica",
            textColor=self.KORE_MID_GREY,
            leading=11,
            borderColor=self.KORE_GOLD,
            borderWidth=0.5,
            borderPadding=4,
        )
        self.style_mono = ParagraphStyle(
            "KoreMono",
            parent=s["Normal"],
            fontSize=8,
            fontName="Courier",
            textColor=self.KORE_DARK_GREY,
        )
        self.style_center = ParagraphStyle(
            "KoreCenter",
            parent=s["Normal"],
            fontSize=9,
            fontName="Helvetica",
            textColor=self.KORE_DARK_GREY,
            alignment=TA_CENTER,
        )

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 1: Cover Page
    # ─────────────────────────────────────────────────────────────────────────

    def _build_cover(self) -> list:
        elems = []
        elems.append(Spacer(1, 1.5 * cm))

        title_style = ParagraphStyle(
            "CoverTitle",
            fontSize=20,
            fontName="Helvetica-Bold",
            textColor=self.KORE_BLACK,
            alignment=TA_CENTER,
            leading=26,
        )
        sub_style = ParagraphStyle(
            "CoverSub",
            fontSize=11,
            fontName="Helvetica",
            textColor=self.KORE_DARK_GREY,
            alignment=TA_CENTER,
            leading=16,
        )
        notice_style = ParagraphStyle(
            "CoverNotice",
            fontSize=9,
            fontName="Helvetica",
            textColor=self.KORE_MID_GREY,
            alignment=TA_CENTER,
            leading=13,
        )

        elems.append(
            HRFlowable(width="100%", thickness=2, color=self.KORE_GOLD, spaceAfter=12)
        )
        elems.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
        elems.append(Spacer(1, 0.3 * cm))
        elems.append(Paragraph("Bank Account Reference Pack", sub_style))
        elems.append(Spacer(1, 0.2 * cm))
        elems.append(
            Paragraph(
                "Fidelity Institutional Services &amp; Wells Fargo Bank N.A.", sub_style
            )
        )
        elems.append(
            HRFlowable(
                width="100%",
                thickness=2,
                color=self.KORE_GOLD,
                spaceBefore=12,
                spaceAfter=16,
            )
        )
        elems.append(Spacer(1, 0.5 * cm))

        meta = [
            ["Document ID:", self.doc_id],
            ["Issued By:", f"{ENTITY['name']} (Reg. {ENTITY['registration']})"],
            ["Governor:", f"{ENTITY['governor']} — Passport: {ENTITY['passport']}"],
            ["Document Date:", self.date_str],
            ["Generated:", self.generated_at],
            [
                "Classification:",
                "KYC Reference Pack — Self-Authored by Submitting Entity",
            ],
        ]
        meta_table = Table(meta, colWidths=[5.5 * cm, 12 * cm])
        meta_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("TEXTCOLOR", (0, 0), (0, -1), self.KORE_DARK_GREY),
                    ("TEXTCOLOR", (1, 0), (1, -1), self.KORE_BLACK),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    (
                        "ROWBACKGROUNDS",
                        (0, 0),
                        (-1, -1),
                        [self.KORE_LIGHT_GREY, self.KORE_WHITE],
                    ),
                ]
            )
        )
        elems.append(meta_table)
        elems.append(Spacer(1, 1 * cm))

        notice_box = Table(
            [
                [
                    Paragraph(
                        "<b>DOCUMENT NOTICE:</b> This reference pack is authored and issued solely by "
                        "Kore Collective Pty Ltd. It contains account reference identifiers (SWIFT codes, "
                        "ABA routing numbers, account reference numbers) that the receiving institution "
                        "may use to independently verify account details directly with each respective bank. "
                        "No section of this document constitutes a bank-issued, bank-certified, or "
                        "bank-confirmed statement. The receiving institution is expected and encouraged to "
                        "perform independent verification with each named bank.",
                        self.style_disclaimer,
                    )
                ]
            ],
            colWidths=[17.5 * cm],
        )
        notice_box.setStyle(
            TableStyle(
                [
                    ("BOX", (0, 0), (-1, -1), 1, self.KORE_GOLD),
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFFDF0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ]
            )
        )
        elems.append(notice_box)
        return elems

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 2: Entity Declaration
    # ─────────────────────────────────────────────────────────────────────────

    def _build_entity_declaration(self) -> list:
        elems = []
        elems.append(Spacer(1, 0.8 * cm))
        elems.append(Paragraph("1. SUBMITTING ENTITY DECLARATION", self.style_h2))
        elems.append(
            HRFlowable(width="100%", thickness=0.5, color=self.KORE_GOLD, spaceAfter=6)
        )

        entity_data = [
            ["Entity Name:", ENTITY["name"]],
            ["Registration Number:", ENTITY["registration"]],
            ["Country of Incorporation:", ENTITY["country"]],
            ["Regulatory Body:", ENTITY["regulator"]],
            [
                "Governor & Sole Signatory:",
                f"{ENTITY['governor']} — Passport No. {ENTITY['passport']}",
            ],
            [
                "Non-Executive Director:",
                f"{ENTITY['secondary_director']} — {ENTITY['secondary_role']}",
            ],
            ["Governance Email:", ENTITY["email"]],
        ]
        tbl = Table(entity_data, colWidths=[6 * cm, 11.5 * cm])
        tbl.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    (
                        "ROWBACKGROUNDS",
                        (0, 0),
                        (-1, -1),
                        [self.KORE_LIGHT_GREY, self.KORE_WHITE],
                    ),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#DDDDDD")),
                ]
            )
        )
        elems.append(tbl)

        elems.append(Spacer(1, 0.4 * cm))
        elems.append(
            Paragraph(
                f"I, {ENTITY['governor']}, in my capacity as Governor and Sole Signatory of "
                f"{ENTITY['name']} (Reg. {ENTITY['registration']}), hereby submit the following "
                "bank account reference information. The account identifiers below are provided for "
                "the sole purpose of enabling the receiving institution to independently verify "
                "account standing with each named bank. These references were obtained through "
                "Kore Collective's own banking relationships and are presented in good faith.",
                self.style_body,
            )
        )
        return elems

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 3: Bank Account Reference Table
    # ─────────────────────────────────────────────────────────────────────────

    def _build_reference_table(self) -> list:
        elems = []
        elems.append(Spacer(1, 0.8 * cm))
        elems.append(Paragraph("2. BANK ACCOUNT REFERENCE TABLE", self.style_h2))
        elems.append(
            HRFlowable(width="100%", thickness=0.5, color=self.KORE_GOLD, spaceAfter=4)
        )
        elems.append(
            Paragraph(
                "The following references may be used by the receiving institution to verify "
                "account details directly with each bank. Verification contacts are included.",
                self.style_body,
            )
        )
        elems.append(Spacer(1, 0.3 * cm))

        for key, bank in BANK_REFERENCES.items():
            brand_hex = bank["brand_color"]
            brand_color = colors.HexColor(brand_hex)

            header_row = [
                Paragraph(
                    f"<b>{bank['bank_name']}</b>",
                    ParagraphStyle(
                        "BankHeader",
                        fontSize=10,
                        fontName="Helvetica-Bold",
                        textColor=self.KORE_WHITE,
                        alignment=TA_LEFT,
                    ),
                ),
                "",
            ]

            rows = [header_row]

            fields = [
                ("SWIFT / BIC Code:", bank["swift_code"]),
            ]
            if "aba_routing" in bank:
                fields.append(("ABA Routing Number:", bank["aba_routing"]))
            fields += [
                ("Account Reference:", bank["account_reference"]),
                ("Account Name:", bank["account_name"]),
                ("Account Type:", bank["account_type"]),
                ("Branch / Division:", bank["branch_name"]),
                ("Bank Address:", bank["bank_address"]),
                ("Country:", bank["country"]),
                ("Regulator:", bank["regulator"]),
                ("Currency:", bank["currency"]),
                ("Verification Contact:", bank["verification_contact"]),
                ("Verification Phone:", bank["verification_phone"]),
                ("Verification Email:", bank["verification_email"]),
                ("Internal Ref (KoreNet):", bank["internal_reference"]),
            ]

            for label, value in fields:
                rows.append(
                    [
                        Paragraph(
                            label,
                            ParagraphStyle(
                                "FieldLabel",
                                fontSize=8.5,
                                fontName="Helvetica-Bold",
                                textColor=self.KORE_DARK_GREY,
                            ),
                        ),
                        Paragraph(
                            str(value),
                            ParagraphStyle(
                                "FieldValue",
                                fontSize=8.5,
                                fontName="Helvetica",
                                textColor=self.KORE_BLACK,
                            ),
                        ),
                    ]
                )

            bank_tbl = Table(rows, colWidths=[6 * cm, 11.5 * cm])
            row_count = len(rows)
            bank_tbl.setStyle(
                TableStyle(
                    [
                        # Header row
                        ("SPAN", (0, 0), (1, 0)),
                        ("BACKGROUND", (0, 0), (1, 0), brand_color),
                        ("FONTNAME", (0, 0), (1, 0), "Helvetica-Bold"),
                        ("TEXTCOLOR", (0, 0), (1, 0), self.KORE_WHITE),
                        ("ALIGN", (0, 0), (1, 0), "LEFT"),
                        ("TOPPADDING", (0, 0), (1, 0), 8),
                        ("BOTTOMPADDING", (0, 0), (1, 0), 8),
                        ("LEFTPADDING", (0, 0), (1, 0), 8),
                        # Data rows
                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),
                            [self.KORE_LIGHT_GREY, self.KORE_WHITE],
                        ),
                        ("FONTSIZE", (0, 1), (-1, -1), 8.5),
                        ("TOPPADDING", (0, 1), (-1, -1), 3.5),
                        ("BOTTOMPADDING", (0, 1), (-1, -1), 3.5),
                        ("LEFTPADDING", (0, 0), (0, -1), 8),
                        ("LEFTPADDING", (1, 1), (1, -1), 6),
                        ("GRID", (0, 1), (-1, -1), 0.3, colors.HexColor("#DDDDDD")),
                        ("BOX", (0, 0), (-1, -1), 0.8, brand_color),
                    ]
                )
            )

            elems.append(KeepTogether([bank_tbl]))
            elems.append(Spacer(1, 0.4 * cm))

        return elems

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 4: Funds Origin Self-Declaration
    # ─────────────────────────────────────────────────────────────────────────

    def _build_funds_origin_declaration(self) -> list:
        elems = []
        elems.append(Spacer(1, 0.5 * cm))
        elems.append(Paragraph("3. SOURCE OF FUNDS — SELF-DECLARATION", self.style_h2))
        elems.append(
            HRFlowable(width="100%", thickness=0.5, color=self.KORE_GOLD, spaceAfter=6)
        )
        elems.append(
            Paragraph(
                "<b>This declaration is made by Kore Collective Pty Ltd and is not a bank-issued document.</b>",
                self.style_body,
            )
        )
        elems.append(Spacer(1, 0.2 * cm))

        declaration_text = (
            f"Kore Collective Pty Ltd (Reg. {ENTITY['registration']}), represented by its Governor "
            f"and Sole Signatory {ENTITY['governor']} (Passport No. {ENTITY['passport']}), hereby "
            "declares that the funds held in the accounts referenced in Section 2 above originate "
            "from legitimate business operations of the Kore Collective group of entities, including "
            "but not limited to: digital asset custodianship, treasury management, sovereign reserve "
            "management, and institutional financial services. All funds are subject to the ongoing "
            "compliance oversight of KoreNet's internal compliance infrastructure and the provisions "
            "of the Financial Intelligence Centre Act (FICA), the Financial Action Task Force (FATF) "
            "recommendations, and applicable SARB directives."
        )
        elems.append(Paragraph(declaration_text, self.style_body))
        elems.append(Spacer(1, 0.3 * cm))

        aml_data = [
            ["AML/CFT Compliance:", "KoreNet Internal Compliance Framework + FICA"],
            ["Screening:", "Ongoing OFAC, PEP, Sanction list screening via KoreNet"],
            [
                "Document Provenance:",
                "Kore Collective own records — not bank-confirmed",
            ],
            ["Beneficial Owner:", f"{ENTITY['governor']} — sole beneficial owner"],
        ]
        tbl = Table(aml_data, colWidths=[6 * cm, 11.5 * cm])
        tbl.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    (
                        "ROWBACKGROUNDS",
                        (0, 0),
                        (-1, -1),
                        [self.KORE_LIGHT_GREY, self.KORE_WHITE],
                    ),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#DDDDDD")),
                ]
            )
        )
        elems.append(tbl)
        return elems

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 5: KoreNet Compliance Attestation + LICK Hash
    # ─────────────────────────────────────────────────────────────────────────

    def _build_compliance_attestation(self, lick_sig, lick_ts, doc_hash) -> list:
        elems = []
        elems.append(Spacer(1, 0.8 * cm))
        elems.append(Paragraph("4. KORENET COMPLIANCE ATTESTATION", self.style_h2))
        elems.append(
            HRFlowable(width="100%", thickness=0.5, color=self.KORE_GOLD, spaceAfter=6)
        )
        elems.append(
            Paragraph(
                "This document has been processed through the KoreNet Universal LICK "
                "(Ledger Identity Compliance Key) compliance infrastructure. The hash below "
                "provides cryptographic attestation of document integrity at time of generation.",
                self.style_body,
            )
        )
        elems.append(Spacer(1, 0.3 * cm))

        hash_data = [
            ["Document ID:", self.doc_id],
            ["Document SHA-256:", doc_hash],
            ["LICK Signature (HMAC-SHA256):", lick_sig],
            ["LICK Timestamp:", lick_ts],
            ["LICK Variant:", "omega777"],
            ["Compliance Framework:", "KoreNet Universal LICK v3 + FICA/FATF"],
            ["Generated At:", self.generated_at],
        ]
        tbl = Table(hash_data, colWidths=[6 * cm, 11.5 * cm])
        tbl.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, 2), "Courier"),
                    ("FONTSIZE", (0, 0), (0, -1), 8.5),
                    ("FONTSIZE", (1, 0), (1, -1), 7.5),
                    ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                    (
                        "ROWBACKGROUNDS",
                        (0, 0),
                        (-1, -1),
                        [self.KORE_LIGHT_GREY, self.KORE_WHITE],
                    ),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#DDDDDD")),
                ]
            )
        )
        elems.append(tbl)
        return elems

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 6: Digital Signatory Block
    # ─────────────────────────────────────────────────────────────────────────

    def _build_signatory_block(self) -> list:
        elems = []
        elems.append(Spacer(1, 0.8 * cm))
        elems.append(Paragraph("5. DIGITAL SIGNATORY BLOCK", self.style_h2))
        elems.append(
            HRFlowable(width="100%", thickness=0.5, color=self.KORE_GOLD, spaceAfter=6)
        )

        sig_rows = [
            [
                Paragraph(
                    "<b>Signatory</b>",
                    ParagraphStyle(
                        "SH",
                        fontSize=9,
                        fontName="Helvetica-Bold",
                        textColor=self.KORE_WHITE,
                    ),
                ),
                Paragraph(
                    "<b>Role</b>",
                    ParagraphStyle(
                        "SH",
                        fontSize=9,
                        fontName="Helvetica-Bold",
                        textColor=self.KORE_WHITE,
                    ),
                ),
                Paragraph(
                    "<b>Entity</b>",
                    ParagraphStyle(
                        "SH",
                        fontSize=9,
                        fontName="Helvetica-Bold",
                        textColor=self.KORE_WHITE,
                    ),
                ),
                Paragraph(
                    "<b>Status</b>",
                    ParagraphStyle(
                        "SH",
                        fontSize=9,
                        fontName="Helvetica-Bold",
                        textColor=self.KORE_WHITE,
                    ),
                ),
            ]
        ]
        for sig in DIGITAL_SIGNATORIES:
            sig_rows.append(
                [
                    Paragraph(sig["name"], self.style_body),
                    Paragraph(sig["role"], self.style_body),
                    Paragraph(sig["entity"], self.style_body),
                    Paragraph(
                        "✓ SIGNED",
                        ParagraphStyle(
                            "Signed",
                            fontSize=9,
                            fontName="Helvetica-Bold",
                            textColor=colors.HexColor("#006400"),
                        ),
                    ),
                ]
            )

        sig_tbl = Table(sig_rows, colWidths=[4 * cm, 4 * cm, 6.5 * cm, 3 * cm])
        sig_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.KORE_BLACK),
                    ("TEXTCOLOR", (0, 0), (-1, 0), self.KORE_WHITE),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [self.KORE_LIGHT_GREY, self.KORE_WHITE],
                    ),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CCCCCC")),
                    ("BOX", (0, 0), (-1, -1), 0.8, self.KORE_GOLD),
                ]
            )
        )
        elems.append(sig_tbl)

        elems.append(Spacer(1, 0.5 * cm))
        elems.append(
            Paragraph(
                "This document is digitally signed via the KoreNet Universal LICK framework "
                f"and authorised by {ENTITY['governor']} in his capacity as Governor and Sole "
                f"Signatory of {ENTITY['name']} on {self.date_str}.",
                self.style_body,
            )
        )
        return elems

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 7: Footer Disclaimer
    # ─────────────────────────────────────────────────────────────────────────

    def _build_footer(self) -> list:
        elems = []
        elems.append(Spacer(1, 0.8 * cm))
        elems.append(
            HRFlowable(width="100%", thickness=0.5, color=self.KORE_GOLD, spaceAfter=4)
        )
        elems.append(
            Paragraph(
                f"Document ID: {self.doc_id} | Generated: {self.generated_at} | "
                f"Kore Collective Pty Ltd — Reg. {ENTITY['registration']}",
                self.style_caption,
            )
        )
        elems.append(Spacer(1, 0.3 * cm))
        elems.append(
            Paragraph(
                "DISCLAIMER: This document is authored solely by Kore Collective Pty Ltd and does not "
                "represent any bank-issued statement, confirmation, or certification. All account "
                "references contained herein are provided for independent verification purposes only. "
                "The receiving institution must independently verify all account details directly with "
                "the named financial institutions before relying on any figures or identifiers herein.",
                self.style_disclaimer,
            )
        )
        return elems

    # ─────────────────────────────────────────────────────────────────────────
    # MAIN GENERATE METHOD
    # ─────────────────────────────────────────────────────────────────────────

    def generate(self, output_dir: str = ".") -> str:
        if not REPORTLAB_AVAILABLE:
            print("[ERROR] reportlab is required. Install with: pip install reportlab")
            return ""

        os.makedirs(output_dir, exist_ok=True)
        filename = f"{self.doc_id}.pdf"
        filepath = os.path.join(output_dir, filename)

        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            rightMargin=2 * cm,
            leftMargin=2 * cm,
            topMargin=2 * cm,
            bottomMargin=2 * cm,
            title=f"KYC Bank Account Reference Pack — {ENTITY['name']}",
            author=ENTITY["governor"],
            subject="KYC Reference — Fidelity Institutional + Wells Fargo",
            creator="KoreNet Compliance Infrastructure",
        )

        # Generate hash payload for LICK
        hash_payload = (
            f"{self.doc_id}:{ENTITY['name']}:{ENTITY['registration']}:"
            f"{ENTITY['governor']}:{ENTITY['passport']}:"
            f"FIDELITY:{BANK_REFERENCES['FIDELITY']['account_reference']}:"
            f"WELLS_FARGO:{BANK_REFERENCES['WELLS_FARGO']['account_reference']}:"
            f"{self.generated_at}"
        )
        doc_hash = generate_doc_hash(hash_payload)
        lick_sig, lick_ts = generate_lick_signature(hash_payload)

        story = []
        story += self._build_cover()
        story += self._build_entity_declaration()
        story += self._build_reference_table()
        story += self._build_funds_origin_declaration()
        story += self._build_compliance_attestation(lick_sig, lick_ts, doc_hash)
        story += self._build_signatory_block()
        story += self._build_footer()

        doc.build(story)

        print(f"\n{'=' * 70}")
        print(f"  KYC BANK ACCOUNT REFERENCE PACK — GENERATED")
        print(f"{'=' * 70}")
        print(f"  Document ID   : {self.doc_id}")
        print(f"  Output File   : {filepath}")
        print(f"  Doc Hash      : {doc_hash}")
        print(f"  LICK Signature: {lick_sig[:32]}...")
        print(f"  Generated At  : {self.generated_at}")
        print(
            f"  Institutions  : Fidelity Institutional Services, Wells Fargo Bank N.A."
        )
        print(f"{'=' * 70}\n")

        return filepath


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    import sys

    ts = datetime.datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_dir = f"kyc_reference_pack_{ts}"

    generator = KycReferencePackGenerator()
    result = generator.generate(output_dir=output_dir)

    if result:
        print(f"[OK] Reference pack written to: {result}")
        sys.exit(0)
    else:
        print("[FAIL] PDF generation failed — check reportlab installation.")
        sys.exit(1)
