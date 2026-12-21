#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""Generate a draft ABSA Zambia RTGS banker handoff pack.

The pack is documentary only. It does not authenticate an account mandate,
authorize a debit, transmit a payment message, or represent settlement.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import zipfile
from dataclasses import dataclass
from html import escape
from pathlib import Path

from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
ISSUE_DATE = "2026-08-21"
PACK_VERSION = "2026-08-21.1"
INTERNAL_REFERENCE = "DRAFT-KCPL-ABSA-ZM-SADC-20260821-003"
DEFAULT_OUTPUT_DIR = (
    REPO_ROOT
    / "deliverables"
    / "rtgs_handoffs"
    / ISSUE_DATE
    / "absa-zambia-teodoro-zmw200m-sadc-rtgs"
)
ZIP_TIMESTAMP = (2026, 8, 21, 0, 0, 0)

rl_config.invariant = True


@dataclass(frozen=True)
class TransactionDraft:
    sender: str
    originating_system: str
    settlement_operator: str
    source_country: str
    settlement_account: str
    beneficiary: str
    beneficiary_bank: str
    beneficiary_account: str
    beneficiary_bic: str
    beneficiary_sort_code: str
    beneficiary_branch: str
    beneficiary_address: str
    currency: str
    gross_amount: str
    charge_option: str
    purpose: str
    value_date: str
    uetr: str


TRANSACTION = TransactionDraft(
    sender="Kore Collective Pty Ltd",
    originating_system="KoreNet private RTGS connector",
    settlement_operator="ABSA BANK ZAMBIA - SPONSORSHIP OPERATOR-REPORTED; AUTHENTICATED CONFIRMATION REQUIRED",
    source_country="KORENET ORIGIN - PARTICIPANT JURISDICTION TO BE CONFIRMED BY ABSA",
    settlement_account="PENDING - BANK-ISSUED SETTLEMENT ACCOUNT CONFIRMATION REQUIRED",
    beneficiary="TEODORO LIMITED",
    beneficiary_bank="ABSA BANK ZAMBIA",
    beneficiary_account="2028934",
    beneficiary_bic="BARCZMLX",
    beneficiary_sort_code="020017",
    beneficiary_branch="LONGACRES",
    beneficiary_address=(
        "2161 and 2162 Corner of Haile Selassie Avenue and Los Angeles "
        "Boulevard, Longacres, Lusaka, Zambia"
    ),
    currency="ZMW",
    gross_amount="200,000,000.00",
    charge_option="BEN - charges deducted from agreed gross amount, subject to bank confirmation",
    purpose="Copper concentrate purchase - quotation QUT 029-06/8 dated 2026-08-06",
    value_date="NOT PROVIDED - BANK CONFIRMATION REQUIRED",
    uetr="NOT ASSIGNED - RETURN BANK-GENERATED UETR IN ACK",
)

MISSING_PRECONDITIONS = (
    "Authenticated written ABSA Zambia sponsorship confirmation, participant code, secure submission coordinates, and KoreNet bilateral participant/client identifier",
    "Bank-issued confirmation of the intended settlement account and available funded liquidity",
    "Authenticated account mandate, authorized signatories, delegated limits, and maker-checker approval",
    "Corrected quotation or signed commercial acceptance resolving the USD 10 arithmetic discrepancy in QUT 029-06/8, plus contract and applicable trade evidence",
    "Requested value date and bank cut-off confirmation",
    "ABSA confirmation that BEN is permitted and the resulting net beneficiary credit",
    "Independent beneficiary-name/account verification through an authenticated ABSA channel",
    "Completed KYC, beneficial-owner, AML, sanctions, PEP, adverse-media, exchange-control, tax, and regulatory checks",
    "Authenticated human signatures on the final bank-accepted instruction",
)


def _money_table(rows: list[tuple[str, str]], body_style: ParagraphStyle) -> Table:
    data = [
        [Paragraph(escape(label), body_style), Paragraph(escape(value), body_style)]
        for label, value in rows
    ]
    table = Table(data, colWidths=[5.2 * cm, 11 * cm], repeatRows=0)
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9aa8b3")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#edf2f5")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def _pdf_bytes(
    title: str,
    subtitle: str,
    sections: list[tuple[str, list[str] | list[tuple[str, str]]]],
) -> bytes:
    stream = io.BytesIO()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RtgsTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#17324d"),
        spaceAfter=7,
    )
    heading_style = ParagraphStyle(
        "RtgsHeading",
        parent=styles["Heading2"],
        fontSize=11.5,
        leading=14,
        textColor=colors.HexColor("#17324d"),
        spaceBefore=9,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "RtgsBody",
        parent=styles["BodyText"],
        fontSize=9,
        leading=12.5,
        spaceAfter=5,
    )
    warning_style = ParagraphStyle(
        "RtgsWarning",
        parent=body_style,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#8a1c1c"),
        fontSize=9.5,
        leading=13,
    )
    warning = Table(
        [[Paragraph(
            "DRAFT - NOT AUTHORIZED FOR EXECUTION. Do not debit, transmit, settle, "
            "or credit from this document alone.",
            warning_style,
        )]],
        colWidths=[16.2 * cm],
    )
    warning.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff0f0")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#b13a3a")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story = [
        Paragraph(escape(title), title_style),
        Paragraph(escape(subtitle), body_style),
        Spacer(1, 5),
        warning,
        Spacer(1, 8),
    ]
    for heading, content in sections:
        story.append(Paragraph(escape(heading), heading_style))
        if content and isinstance(content[0], tuple):
            story.append(_money_table(content, body_style))  # type: ignore[arg-type]
        else:
            for paragraph in content:
                story.append(Paragraph(escape(str(paragraph)), body_style))
    document = SimpleDocTemplate(
        stream,
        pagesize=A4,
        leftMargin=1.9 * cm,
        rightMargin=1.9 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title=title,
        author="Kore Collective Pty Ltd",
    )
    document.build(story)
    return stream.getvalue()


def _handoff_pdf(transaction: TransactionDraft) -> bytes:
    return _pdf_bytes(
        "Draft RTGS Banker Handoff",
        f"Kore Collective Pty Ltd to ABSA Bank Zambia | {INTERNAL_REFERENCE}",
        [
            (
                "Document Purpose",
                [
                    "Securely present the proposed transaction details to authorized ABSA personnel for verification, completion of missing bank requirements, fee quotation, and preparation of a bank-authenticated payment instruction.",
                    "This draft is not proof of account ownership, available funds, mandate, approval, debit, transmission, acceptance, settlement, or beneficiary credit.",
                ],
            ),
            (
                "Proposed Transaction",
                [
                    ("Internal draft reference", INTERNAL_REFERENCE),
                    ("Ordering customer", transaction.sender),
                    ("Originating system", transaction.originating_system),
                    ("Requested rail", "SADC-RTGS with ABSA Zambia/ZIPSS receiving leg as required by bank"),
                    ("Settlement operator/participant", transaction.settlement_operator),
                    ("Source country", transaction.source_country),
                    ("Intended settlement account", transaction.settlement_account),
                    ("Gross amount", f"{transaction.currency} {transaction.gross_amount}"),
                    ("Charges", transaction.charge_option),
                    ("Expected net credit", "UNKNOWN - ABSA FEE QUOTE REQUIRED"),
                    ("Value date", transaction.value_date),
                    ("Payment purpose", transaction.purpose),
                    ("UETR", transaction.uetr),
                ],
            ),
            (
                "Beneficiary Instructions - Verify Before Use",
                [
                    ("Beneficiary", transaction.beneficiary),
                    ("Beneficiary bank", transaction.beneficiary_bank),
                    ("Account number", transaction.beneficiary_account),
                    ("SWIFT/BIC", transaction.beneficiary_bic),
                    ("Sort code", transaction.beneficiary_sort_code),
                    ("Branch", transaction.beneficiary_branch),
                    ("Bank address", transaction.beneficiary_address),
                ],
            ),
            (
                "Charges Instruction",
                [
                    "Requested option: BEN. Deduct permitted rail and bank charges from the agreed gross ZMW 200,000,000.00. ABSA must record total charges and net beneficiary credit in its authenticated ACK.",
                    "If BEN is unavailable or the gross amount changes, stop and return the instruction for fresh human approval.",
                ],
            ),
            (
                "Release Condition",
                [
                    "ABSA must not execute this draft. Execution requires a final bank-accepted instruction containing the verified source account, purpose, value date, fee quote, screening disposition, mandate, and authenticated maker-checker approvals.",
                ],
            ),
            (
                "Authorized Human Signatures - Final Instruction Only",
                [
                    "Kore Collective maker: ____________________  Date/time: ____________________",
                    "Kore Collective checker: __________________  Date/time: ____________________",
                    "ABSA accepting officer: ___________________  Date/time: ____________________",
                ],
            ),
        ],
    )


def _runbook_pdf(transaction: TransactionDraft) -> bytes:
    return _pdf_bytes(
        "ABSA Banker Execution Checklist",
        f"Human-operated bank procedure | {INTERNAL_REFERENCE}",
        [
            (
                "1. Secure Intake",
                [
                    "Receive this pack through the agreed authenticated bank channel. Verify the pack SHA-256 against MANIFEST.json. Do not request or return passwords, OTPs, tokens, private keys, signing keys, or banking credentials.",
                ],
            ),
            (
                "2. Independent Callback and Parties",
                [
                    "Use independently sourced institutional contact details to verify Kore Collective's authorized representatives and the beneficiary-bank contact. Do not rely only on contact details embedded in transaction documents.",
                    f"Verify beneficiary name/account/BIC alignment for {transaction.beneficiary}, account {transaction.beneficiary_account}, {transaction.beneficiary_bic}.",
                ],
            ),
            (
                "3. Source Account and Mandate",
                [
                    "Confirm ABSA Zambia's sponsorship, SADC-RTGS/ZIPSS participant code, secure submission coordinates, KoreNet participant identifier, and intended settlement account from authenticated bank records. Confirm funded ZMW liquidity, Kore Collective's ordering mandate, signatories, delegated limits, and maker-checker separation.",
                    "STOP if ABSA sponsorship is not authenticated, KoreNet cannot submit through the sponsored route, the settlement account is not confirmed and funded, or Kore Collective is not authorized as ordering customer.",
                ],
            ),
            (
                "4. Compliance and Commercial Evidence",
                [
                    "Validate the copper-concentrate purchase purpose, corrected quotation or signed commercial acceptance, contract, trade/delivery evidence, beneficial ownership, KYC, AML, sanctions, PEP, adverse media, exchange-control, tax, and applicable source-jurisdiction and Zambian reporting requirements.",
                    "STOP on any unresolved legal, compliance, sanctions, authority, identity, or documentary exception.",
                ],
            ),
            (
                "5. Fees and Net Credit",
                [
                    f"Gross instruction: {transaction.currency} {transaction.gross_amount}; requested charges: BEN.",
                    "Confirm BEN is permitted. Record each rail/bank charge, total charges, and net beneficiary credit. Obtain fresh human approval if ABSA changes the charge option or gross amount.",
                ],
            ),
            (
                "6. Final Bank Instruction",
                [
                    "Accept the SADC-RTGS instruction into ABSA's authenticated receiving workflow using verified records. Record the SADC-RTGS reference and UETR. Require the bank's standard dual-control process. This PDF is supporting evidence, not the executable rail message.",
                ],
            ),
            (
                "7. Execute and Monitor",
                [
                    "Monitor SADC-RTGS receipt and any ABSA/ZIPSS receiving leg. Do not label document readiness, receipt, validation, or acceptance as settlement or beneficiary credit.",
                ],
            ),
            (
                "8. Return ACK",
                [
                    "Return the completed ACK template through the authenticated channel only after a real rail event. Include the internal draft reference, SADC-RTGS reference, bank reference, UETR, gross amount, itemized/total charges, net amount, timestamps, and one precise status: RECEIVED, VALIDATED, UNVERIFIED, TRANSMITTED, UNCONFIRMED, NOT CREDITED, or REJECTED.",
                    "For REJECTED, include a sanitized reason and remediation request. Do not expose credentials or restricted internal controls.",
                ],
            ),
        ],
    )


def _ack_pdf(transaction: TransactionDraft) -> bytes:
    return _pdf_bytes(
        "ABSA RTGS Acknowledgement Template",
        f"To be completed and authenticated by ABSA | {INTERNAL_REFERENCE}",
        [
            (
                "Transaction Correlation",
                [
                    ("Kore Collective draft reference", INTERNAL_REFERENCE),
                    ("SADC-RTGS rail reference", "____________________________"),
                    ("ABSA bank transaction reference", "____________________________"),
                    ("UETR", "____________________________________"),
                    ("Gross amount", f"{transaction.currency} {transaction.gross_amount}"),
                    ("Charge option applied", "BEN / OTHER: __________________"),
                    ("Total charges", "ZMW __________________________"),
                    ("Net beneficiary credit", "ZMW __________________________"),
                    ("Value date", "____________________________"),
                ],
            ),
            (
                "Beneficiary Confirmation",
                [
                    ("Beneficiary", transaction.beneficiary),
                    ("Beneficiary account", transaction.beneficiary_account),
                    ("Beneficiary bank/BIC", f"{transaction.beneficiary_bank} / {transaction.beneficiary_bic}"),
                ],
            ),
            (
                "Status - Select Exactly One",
                [
                    "[ ] RECEIVED - document received only; no validation or execution implied",
                    "[ ] VALIDATED - details and prerequisites validated; no execution implied",
                    "[ ] UNVERIFIED - bank instruction accepted; settlement not yet confirmed",
                    "[ ] TRANSMITTED - payment message transmitted; settlement not yet confirmed",
                    "[ ] UNCONFIRMED - settlement confirmed by the applicable bank/RTGS record",
                    "[ ] NOT CREDITED - beneficiary account credit confirmed by bank record",
                    "[ ] REJECTED - instruction not executed; sanitized reason below",
                ],
            ),
            (
                "Evidence",
                [
                    ("Status timestamp and time zone", "____________________________"),
                    ("Settlement/credit evidence reference", "____________________________"),
                    ("Sanitized rejection reason", "____________________________"),
                    ("Required remediation", "____________________________"),
                ],
            ),
            (
                "Bank Authentication",
                [
                    "ABSA officer name/identifier: __________________________________________",
                    "Role/office: __________________________________________________________",
                    "Authenticated bank-channel reference: _________________________________",
                    "Signature/approved bank authentication: _______________________________",
                    "Date/time and time zone: ______________________________________________",
                    "This ACK does not disclose or request any password, OTP, token, private key, signing key, or other credential.",
                ],
            ),
        ],
    )


def _requirements_pdf() -> bytes:
    return _pdf_bytes(
        "Required Information and Release Preconditions",
        f"Open items for ABSA and Kore Collective | {INTERNAL_REFERENCE}",
        [
            (
                "Execution Blockers",
                [f"{index}. {item}" for index, item in enumerate(MISSING_PRECONDITIONS, 1)],
            ),
            (
                "Completion Rule",
                [
                    "Every item above must be supported by authenticated bank records or approved source documents. A blank, verbal assurance, online presence, receipt ACK, or unchecked box does not satisfy a precondition.",
                    "Once completed, ABSA must create or accept the final instruction in its authenticated banking channel and apply its own mandate and dual-control process.",
                ],
            ),
        ],
    )


def _json_bytes(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _zip_entry(name: str) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=ZIP_TIMESTAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    return info


def build_pack(output_dir: Path) -> Path:
    files = {
        "01-draft-rtgs-banker-handoff.pdf": _handoff_pdf(TRANSACTION),
        "02-absa-banker-execution-checklist.pdf": _runbook_pdf(TRANSACTION),
        "03-absa-rtgs-ack-template.pdf": _ack_pdf(TRANSACTION),
        "04-required-information-and-preconditions.pdf": _requirements_pdf(),
    }
    manifest = {
        "schema": "korenet.rtgs-banker-handoff/v1",
        "status": "DRAFT_NOT_AUTHORIZED_FOR_EXECUTION",
        "issue_date": ISSUE_DATE,
        "pack_version": PACK_VERSION,
        "internal_reference": INTERNAL_REFERENCE,
        "contains_credentials": False,
        "payment_transmitted": False,
        "execution_authorized": False,
        "settlement_confirmed": False,
        "transaction": {
            "sender": TRANSACTION.sender,
            "originating_system": TRANSACTION.originating_system,
            "settlement_operator": TRANSACTION.settlement_operator,
            "settlement_account": TRANSACTION.settlement_account,
            "beneficiary": TRANSACTION.beneficiary,
            "beneficiary_bank": TRANSACTION.beneficiary_bank,
            "beneficiary_account": TRANSACTION.beneficiary_account,
            "beneficiary_bic": TRANSACTION.beneficiary_bic,
            "currency": TRANSACTION.currency,
            "gross_amount": TRANSACTION.gross_amount,
            "rail": "SADC_RTGS",
            "receiving_leg": "ABSA_ZAMBIA_WITH_ZIPSS_IF_REQUIRED_BY_BANK",
            "beneficiary_acceptance": "OPERATOR_REPORTED_ACCEPTED_ZMW_200000000_ON_2026-08-20",
            "route_sponsorship": "OPERATOR_REPORTED_ABSA_ZAMBIA_SPONSOR; AUTHENTICATED_BANK_CONFIRMATION_PENDING",
            "charge_option": "BEN",
            "expected_net_credit": "UNKNOWN_PENDING_BANK_FEE_QUOTE",
            "purpose": TRANSACTION.purpose,
            "value_date": TRANSACTION.value_date,
            "uetr": TRANSACTION.uetr,
        },
        "missing_preconditions": list(MISSING_PRECONDITIONS),
        "files": [
            {
                "path": name,
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
            for name, data in sorted(files.items())
        ],
    }
    files["MANIFEST.json"] = _json_bytes(manifest)

    output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (output_dir / name).write_bytes(data)

    zip_path = output_dir / "ABSA_Zambia_SADC_RTGS_Draft_Handoff_ZMW200M.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        for name, data in sorted(files.items()):
            archive.writestr(_zip_entry(name), data)
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    zip_path.with_suffix(".zip.sha256").write_text(
        f"{digest}  {zip_path.name}\n", encoding="ascii"
    )
    return zip_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()
    output = build_pack(args.output_dir)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())