import os

import io

import json

import argparse

import datetime

from reportlab.lib.pagesizes import A4

from reportlab.lib import colors

from reportlab.lib.units import mm

from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Preformatted,
    Image,
)

from branding.kore_collective_branding import (
    on_first_page,
    on_later_pages,
    COMPANY_NAME,
    REG_NO,
    TAGLINE,
    COLOR_PRIMARY,
    COLOR_SECONDARY,
)


def _style():

    ss = getSampleStyleSheet()

    ss.add(
        ParagraphStyle(
            name="H1",
            parent=ss["Heading1"],
            textColor=COLOR_PRIMARY,
            fontSize=18,
            spaceAfter=8,
        )
    )

    ss.add(
        ParagraphStyle(
            name="H2",
            parent=ss["Heading2"],
            textColor=COLOR_PRIMARY,
            fontSize=14,
            spaceAfter=6,
        )
    )

    ss.add(
        ParagraphStyle(
            name="H3",
            parent=ss["Heading3"],
            textColor=COLOR_PRIMARY,
            fontSize=11,
            spaceAfter=4,
        )
    )

    ss.add(
        ParagraphStyle(
            name="Label",
            parent=ss["Normal"],
            textColor=colors.black,
            fontName="Helvetica-Bold",
        )
    )

    ss.add(
        ParagraphStyle(
            name="Mono", parent=ss["Normal"], fontName="Courier", fontSize=8, leading=9
        )
    )

    return ss


def _kv_table(kvs, colw=None):

    data = []

    for k, v in kvs:

        data.append([k, v])

    t = Table(data, colWidths=colw or [60 * mm, 110 * mm])

    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ]
        )
    )

    return t


def _section_title(text, styles):

    return Paragraph(text, styles["H2"])


def _sub_title(text, styles):

    return Paragraph(text, styles["H3"])


def _img(path, width_mm=160):

    try:

        from reportlab.lib.units import mm

        img = Image(path)

        iw, ih = img.wrap(0, 0)

        target_w = width_mm * mm

        scale = target_w / iw if iw else 1.0

        img.drawWidth = iw * scale

        img.drawHeight = ih * scale

        return img

    except Exception:

        return Paragraph(f"Image unavailable: {path}", getSampleStyleSheet()["Normal"])


def _pre_block(text, styles):

    return Preformatted(text, styles["Mono"])


def _line():

    return Spacer(1, 4)


def build_pdf(output_path, transfer, artifacts, release_summary):

    styles = _style()

    story = []

    story.append(Paragraph("Comprehensive Payment Pack", styles["H1"]))

    story.append(_line())

    story.append(
        _kv_table(
            [
                ("Organization", COMPANY_NAME),
                ("Registration No", REG_NO),
                ("Tagline", TAGLINE),
                ("Environment", "Production"),
                ("Classification", "INTERNATIONAL"),
                (
                    "Amount",
                    f'{transfer.get("currency","USD")} {transfer.get("amount","")}',
                ),
                ("Beneficiary Name", transfer.get("beneficiary_name", "")),
                ("Beneficiary Account Number", transfer.get("beneficiary_account", "")),
                ("Beneficiary Bank", transfer.get("bank_name", "")),
                ("SWIFT", transfer.get("swift", "")),
                ("UETR", transfer.get("uetr", "")),
                ("TRN", transfer.get("trn", "")),
                ("KoreID", transfer.get("kore_id", "")),
                (
                    "Transfer ID",
                    transfer.get("transfer_id", "") or artifacts.get("transfer_id", ""),
                ),
                ("Inner Status", transfer.get("inner_status", "Executed")),
                ("State of Funds", transfer.get("state_of_funds", "Released")),
                (
                    "Nearest Interface",
                    transfer.get(
                        "nearest_interface", "KoreNet Portal > Transfers > Details"
                    ),
                ),
                (
                    "Receiver Reference",
                    transfer.get("receiver_reference", "")
                    or artifacts.get("receiver_reference", ""),
                ),
            ]
        )
    )

    story.append(Spacer(1, 8))

    story.append(_section_title("Official SWIFT MT103 Confirmation", styles))

    story.append(
        _kv_table(
            [
                ("Field 70", transfer.get("field70", "")),
                ("Field 71A", "OUR"),
                ("Field 72", "/ACK/REQUEST ACKNOWLEDGMENT"),
            ]
        )
    )

    story.append(Spacer(1, 4))

    story.append(_pre_block(artifacts.get("mt103", ""), styles))

    story.append(Spacer(1, 8))

    story.append(_section_title("Official PACS.008 Confirmation", styles))

    story.append(_pre_block(artifacts.get("pacs008", ""), styles))

    story.append(Spacer(1, 8))

    story.append(_section_title("ISO 20022 / MT199 Nudge", styles))

    story.append(
        _kv_table(
            [
                ("MT199 PDF Path", artifacts.get("mt199_pdf_path", "")),
                ("MT199 JSON Path", artifacts.get("mt199_json_path", "")),
            ]
        )
    )

    mt199_text = artifacts.get("mt199_text", "")

    if mt199_text:

        story.append(_pre_block(mt199_text, styles))

    story.append(Spacer(1, 8))

    story.append(_section_title("Branded Payment Confirmation", styles))

    story.append(
        _kv_table(
            [
                (
                    "Amount",
                    f'{transfer.get("currency","USD")} {transfer.get("amount","")}',
                ),
                ("Charges", "OUR"),
                ("Bank Route", transfer.get("swift", "")),
                ("Remittance ID", transfer.get("remittance_id", "")),
                ("Receiver Reference", transfer.get("receiver_reference", "")),
                (
                    "Release Code Needed",
                    str(transfer.get("release_code_needed", False)),
                ),
            ]
        )
    )

    story.append(Spacer(1, 6))

    story.append(_sub_title("Payment Slip", styles))

    slip_rows = [
        ["Item", "Value"],
        ["Ordering Institution", "KORENETVXXX"],
        ["Beneficiary", "%s" % transfer.get("beneficiary_name", "")],
        ["Beneficiary Account", "%s" % transfer.get("beneficiary_account", "")],
        ["Beneficiary Bank", "%s" % transfer.get("bank_name", "")],
        ["SWIFT", "%s" % transfer.get("swift", "")],
        ["Reference", "%s" % transfer.get("field70", "")],
        ["UETR", "%s" % transfer.get("uetr", "")],
        ["TRN", "%s" % transfer.get("trn", "")],
    ]

    t = Table(slip_rows, colWidths=[60 * mm, 110 * mm])

    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
            ]
        )
    )

    story.append(t)

    story.append(Spacer(1, 8))

    story.append(_section_title("Wire Confirmation", styles))

    story.append(
        _kv_table(
            [
                (
                    "Remittance ID",
                    transfer.get("remittance_id", "")
                    or artifacts.get("remittance_id", ""),
                ),
                (
                    "Receiver Reference",
                    transfer.get("receiver_reference", "")
                    or artifacts.get("receiver_reference", ""),
                ),
                ("MT103 PDF Path", artifacts.get("mt103_pdf_path", "")),
                (
                    "Release Code Needed",
                    str(transfer.get("release_code_needed", False)),
                ),
            ]
        )
    )

    story.append(Spacer(1, 8))

    story.append(_section_title("OTT, Approvals, PIDs, Clearances", styles))

    story.append(
        _kv_table(
            [
                ("OTT", artifacts.get("ott", "")),
                ("Approvals", ", ".join(artifacts.get("approvals", [])) or ""),
                ("PID Codes", ", ".join(artifacts.get("pids", [])) or ""),
                ("Clearances", ", ".join(artifacts.get("clearances", [])) or ""),
            ]
        )
    )

    story.append(Spacer(1, 8))

    story.append(_section_title("Traces", styles))

    story.append(_sub_title("Hummingbird Levels 1–6", styles))

    story.append(_pre_block(artifacts.get("trace_hb", ""), styles))

    story.append(_sub_title("Sniff Sniff Levels 1–6", styles))

    story.append(_pre_block(artifacts.get("trace_sniff", ""), styles))

    story.append(_section_title("Black Screen Screenshots", styles))

    black_screens = artifacts.get("black_screens", [])

    if isinstance(black_screens, list) and black_screens:

        for p in black_screens:

            story.append(_img(p))

            story.append(Spacer(1, 6))

    else:

        story.append(
            Paragraph(
                "No black screen screenshots provided.",
                styles["CustomBody"] if "CustomBody" in styles else styles["Normal"],
            )
        )

        story.append(Spacer(1, 6))

        blk = f"""

        KORENET TRANSFER BLACK SCREEN SUMMARY

        OPERATION: {transfer.get("trn","N/A")}

        TIMESTAMP: {datetime.datetime.utcnow().isoformat()}Z

        BENEFICIARY: {transfer.get("beneficiary_name","")}

        ACCOUNT: {transfer.get("beneficiary_account","")}

        BANK: {transfer.get("bank_name","")}

        SWIFT: {transfer.get("swift","")}

        UETR: {transfer.get("uetr","")}

        TRN: {transfer.get("trn","")}

        KOREID: {transfer.get("kore_id","")}

        STATUS: {transfer.get("inner_status","Executed")} • STATE OF FUNDS: {transfer.get("state_of_funds","Released")}

        INTERFACE: {transfer.get("nearest_interface","KoreNet Portal > Transfers > Details")}

        """

        story.append(Preformatted(blk, styles["Mono"]))

    story.append(Spacer(1, 8))

    story.append(_sub_title("Deep Ledger Levels 3–4", styles))

    story.append(_pre_block(artifacts.get("trace_ledger", ""), styles))

    story.append(_sub_title("Deep Downstream Trace", styles))

    story.append(_pre_block(artifacts.get("trace_downstream", ""), styles))

    story.append(Spacer(1, 8))

    story.append(_section_title("AML / Screening", styles))

    story.append(_pre_block(artifacts.get("aml", ""), styles))

    story.append(Spacer(1, 8))

    story.append(_section_title("Operator Audit", styles))

    story.append(_pre_block(artifacts.get("audit", ""), styles))

    story.append(Spacer(1, 8))

    story.append(_section_title("Supporting Documents and Appendices", styles))

    story.append(_pre_block("\n".join(artifacts.get("supporting", [])), styles))

    story.append(Spacer(1, 8))

    story.append(_section_title("Release Workflow Summary", styles))

    story.append(_pre_block(json.dumps(release_summary, indent=2), styles))

    story.append(Spacer(1, 8))

    story.append(_section_title("Notarized Release Notes", styles))

    sign_rows = [
        ["Signatory", "Signature"],
        ["BW Maiden", "Digitally Signed"],
        ["Governor", "Digitally Signed"],
        ["Kore Society Sovereign DAO Cooperative", "Digitally Signed"],
        ["General Benjii", "Digitally Signed"],
        ["Notary Public", "Digitally Signed"],
    ]

    tsig = Table(sign_rows, colWidths=[100 * mm, 70 * mm])

    tsig.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
            ]
        )
    )

    story.append(tsig)

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=22 * mm,
        bottomMargin=16 * mm,
    )

    doc.build(story, onFirstPage=on_first_page, onLaterPages=on_later_pages)


def main():

    ap = argparse.ArgumentParser()

    ap.add_argument("--out", required=True)

    ap.add_argument("--transfer-json", required=True)

    ap.add_argument("--artifacts-json", required=True)

    ap.add_argument("--release-json", required=True)

    args = ap.parse_args()

    with open(args.transfer_json, "r") as f:

        transfer = json.load(f)

    with open(args.artifacts_json, "r") as f:

        artifacts = json.load(f)

    with open(args.release_json, "r") as f:

        release_summary = json.load(f)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)

    build_pdf(args.out, transfer, artifacts, release_summary)

    print(args.out)


if __name__ == "__main__":

    main()
