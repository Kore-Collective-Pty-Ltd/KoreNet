#!/usr/bin/env python3

import json
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.platypus import Image as RLImage
import qrcode
from io import BytesIO
from PIL import Image


def generate_kip_report(json_path: str, output_path: str):
    with open(json_path, "r") as f:
        data = json.load(f)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc = SimpleDocTemplate(output_path, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    title = Paragraph("KIP Report Pack - 1B Dixon Attorneys", styles["Title"])
    story.append(title)
    story.append(Spacer(1, 12))

    meta = data.get("transaction_id", "UNKNOWN")
    story.append(Paragraph(f"Transaction ID: {meta}", styles["Normal"]))
    story.append(Spacer(1, 6))

    story.append(Paragraph(f"Timestamp: {data.get('timestamp')}", styles["Normal"]))
    story.append(Spacer(1, 12))

    # Beneficiary table
    beneficiary = data.get("beneficiary", {})
    b_table_data = [
        ["Beneficiary Name", beneficiary.get("name")],
        ["Account Number", beneficiary.get("account_number")],
        ["Branch Code", beneficiary.get("branch_code")],
        ["Bank", beneficiary.get("bank_name")],
        ["Jurisdiction", beneficiary.get("jurisdiction")],
    ]

    t = Table(b_table_data, hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ]
        )
    )

    story.append(Paragraph("Beneficiary Details", styles["Heading2"]))
    story.append(t)
    story.append(Spacer(1, 12))

    # Amount and vault
    story.append(
        Paragraph(
            f"Amount: {data.get('amount')} {data.get('currency')}", styles["Normal"]
        )
    )
    story.append(
        Paragraph(
            f"Source Vault: {data.get('source_vault', {}).get('vault_id')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 12))

    # LICK workflow
    lick = data.get("lick_rerun_release_workflow", {})
    story.append(Paragraph("LICK Rerun Release Workflow", styles["Heading2"]))
    story.append(Paragraph(f"Action: {lick.get('action')}", styles["Normal"]))
    story.append(
        Paragraph(f"Initiated By: {lick.get('initiated_by')}", styles["Normal"])
    )
    story.append(Paragraph(f"Status: {lick.get('status')}", styles["Normal"]))
    story.append(Spacer(1, 12))

    # LICK Signatures (proofs)
    lick_sigs = data.get("lick_signatures", {})
    story.append(Paragraph("LICK Signatures", styles["Heading2"]))
    primary = lick_sigs.get("primary_signature")
    if primary:
        story.append(Paragraph(f"Primary Signature: {primary}", styles["Normal"]))
    co_signers = lick_sigs.get("co_signers", [])
    if co_signers:
        sig_table_data = [["Signer", "Signature", "Timestamp", "Level"]]
        for s in co_signers:
            sig_table_data.append(
                [
                    s.get("signer", ""),
                    s.get("signature", ""),
                    s.get("timestamp", ""),
                    s.get("authorization_level", ""),
                ]
            )
        sig_table = Table(sig_table_data, hAlign="LEFT")
        sig_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(sig_table)
        story.append(Spacer(1, 12))

    # Authorization trail
    auth = data.get("authorization_trail", {})
    story.append(Paragraph("Authorization Trail", styles["Heading2"]))
    story.append(
        Paragraph(
            f"Authorization Level: {auth.get('authorization_level')}", styles["Normal"]
        )
    )
    story.append(
        Paragraph(
            f"Multi-sig Provided: {', '.join(auth.get('multi_sig_provided', []))}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 12))

    # Reconciliation
    recon = data.get("reconciliation", {})
    story.append(Paragraph("Reconciliation", styles["Heading2"]))
    story.append(
        Paragraph(f"Reconciliation ID: {recon.get('recon_id')}", styles["Normal"])
    )
    story.append(Paragraph(f"Status: {recon.get('recon_status')}", styles["Normal"]))
    story.append(
        Paragraph(
            f"Signed By: {', '.join(recon.get('recon_signed_by', []))}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 12))

    # Mirror ledger
    ml = data.get("mirror_ledger", {})
    story.append(Paragraph("Mirror Ledger", styles["Heading2"]))
    story.append(
        Paragraph(f"Ledger Status: {ml.get('ledger_status')}", styles["Normal"])
    )
    ledger_hash = ml.get("ledger_hash")
    if ledger_hash:
        story.append(Paragraph(f"Ledger Hash: {ledger_hash}", styles["Normal"]))
    # Blockchain anchor link if present
    anchor = ml.get("blockchain_anchor", {})
    anchor_url = anchor.get("verification_url") or ""
    if anchor_url:
        story.append(Paragraph(f"Blockchain Anchor: {anchor_url}", styles["Normal"]))
        # Generate a QR code and embed in the PDF
        try:
            qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M)
            qr.add_data(anchor_url)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buf = BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)
            # ReportLab Image expects a filename or file-like object
            rl_img = RLImage(buf, width=120, height=120)
            story.append(Paragraph("Scan to verify on-chain:", styles["Normal"]))
            story.append(rl_img)
            story.append(Spacer(1, 12))
        except Exception as e:
            story.append(Paragraph(f"QR generation failed: {e}", styles["Normal"]))
    story.append(Spacer(1, 12))

    # Footer
    story.append(Paragraph("End of KIP Report Pack", styles["Normal"]))

    doc.build(story)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Usage: generate_kip_report.py <transaction_json> <output_pdf>")
        sys.exit(1)

    generate_kip_report(sys.argv[1], sys.argv[2])
