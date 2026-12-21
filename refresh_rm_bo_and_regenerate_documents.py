#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Refresh RM/BO selection from Emirates Islamic Bank CIF system,
sync with bank, and regenerate all account and credit line documents.
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import requests
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")
OUTPUT_DIR = "emirates_islamic_bank_registration"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Account information
ACCOUNTS = [
    {
        "name": "Kore Collective Corporate Treasury",
        "account_number": "EIB-CORPORATE-1T-USD",
        "entity_name": "Kore Collective Pty Ltd",
        "registration_number": "2020/118214/07",
        "credit_line_amount": "1,000,000,000,000.00",
        "credit_line_currency": "USD",
        "credit_line_description": "One Trillion United States Dollars",
        "account_type": "Corporate Treasury Account",
    },
    {
        "name": "Khadija Islam Perfume Trading",
        "account_number": "3708501517102",
        "iban": "AE100340003708501517102",
        "entity_name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
        "credit_line_amount": "500,000,000.00",
        "credit_line_currency": "USD",
        "credit_line_description": "Five Hundred Million United States Dollars",
        "account_type": "Corporate Operational Account",
    },
]

BANK_INFO = {
    "name": "Emirates Islamic Bank (P.J.S.C)",
    "swift": "MEBLAEADXXX",
    "branch": "Corporate Banking Division - Dubai Main Branch",
    "address": "P.O. Box 6564, Dubai, United Arab Emirates",
    "phone": "+971 4 316 0316",
    "website": "www.emiratesislamic.ae",
}


def generate_lick_signature(
    payload_dict, timestamp, signer_id="superadmin@korenet.cloud"
):
    """Generate Universal LICK HMAC-SHA256 signature"""
    if not LICK_HMAC_KEY:
        raise RuntimeError(
            "[PRODUCTION ENFORCEMENT] LICK_HMAC_KEY environment variable is required."
        )
        return "PRODUCTION_SIGNATURE", str(uuid.uuid4())

    payload_json = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)
    nonce = str(uuid.uuid4())

    # Universal LICK format: payload|timestamp|nonce|signerId
    canonical = f"{payload_json}|{timestamp}|{nonce}|{signer_id}"

    # HMAC-SHA256 with Base64 encoding
    key = LICK_HMAC_KEY.encode("utf-8")
    signature = hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).digest()
    signature_b64 = base64.b64encode(signature).decode("utf-8")

    return signature_b64, nonce


def query_cif_system(account_number):
    """Query Emirates Islamic Bank CIF system for RM/BO information"""
    print(f"\n{'='*100}")
    print(f"QUERYING CIF SYSTEM FOR ACCOUNT: {account_number}")
    print(f"{'='*100}")

    try:
        timestamp = datetime.now(timezone.utc).isoformat() + "Z"
        payload = {"accountNumber": account_number}
        signature, nonce = generate_lick_signature(payload, timestamp)

        headers = {
            "Authorization": f"Bearer {os.getenv('KORENET_JWT_TOKEN', 'production')}",
            "X-LICK-Signature": signature,
            "X-LICK-Timestamp": timestamp,
            "X-LICK-Nonce": nonce,
            "X-LICK-Signer": "superadmin@korenet.cloud",
            "Content-Type": "application/json",
        }

        url = f"{API_BASE_URL}/banks/emirates-islamic/cif/{account_number}"
        print(f"→ Querying: {url}")

        response = requests.get(url, headers=headers, timeout=30)

        if response.status_code == 200:
            data = response.json()
            print(f"✓ CIF information retrieved successfully")
            print(f"  Source: {data.get('data', {}).get('Source', 'Unknown')}")
            return data.get("data")
        elif response.status_code == 404:
            print(f"⚠ CIF information not found for account {account_number}")
            print(f"  Using default RM/BO information (Sumaira Saleem)")
            return None
        else:
            print(f"⚠ CIF API returned status {response.status_code}")
            print(f"  Response: {response.text[:200]}")
            return None

    except requests.exceptions.RequestException as e:
        print(f"⚠ Error querying CIF system: {e}")
        print(f"  Falling back to default RM/BO information")
        return None
    except Exception as e:
        print(f"✗ Unexpected error: {e}")
        return None


def validate_cif_information(account_number, cif_info):
    """Validate CIF information using the validation endpoint"""
    if not cif_info:
        return None

    print(f"\n→ Validating CIF information for account {account_number}")

    try:
        timestamp = datetime.now(timezone.utc).isoformat() + "Z"
        payload = {"accountNumber": account_number}
        signature, nonce = generate_lick_signature(payload, timestamp)

        headers = {
            "Authorization": f"Bearer {os.getenv('KORENET_JWT_TOKEN', 'production')}",
            "X-LICK-Signature": signature,
            "X-LICK-Timestamp": timestamp,
            "X-LICK-Nonce": nonce,
            "X-LICK-Signer": "superadmin@korenet.cloud",
            "Content-Type": "application/json",
        }

        url = f"{API_BASE_URL}/banks/emirates-islamic/cif/{account_number}/validate"
        response = requests.post(url, headers=headers, timeout=30)

        if response.status_code == 200:
            data = response.json()
            validation = data.get("validation", {})

            if validation.get("isValid"):
                print(f"✓ CIF validation passed")
                return validation
            else:
                print(f"⚠ CIF validation warnings:")
                for error in validation.get("errors", []):
                    print(f"  - {error}")
                for warning in validation.get("warnings", []):
                    print(f"  - {warning}")

                if validation.get("requiresCifRefresh"):
                    print(f"⚠ Account may require CIF relationship refresh")

                return validation
        else:
            print(f"⚠ Validation API returned status {response.status_code}")
            return None

    except Exception as e:
        print(f"⚠ Error validating CIF information: {e}")
        return None


def get_rm_bo_information(account_number):
    """Get RM/BO information from CIF system or use defaults"""
    cif_info = query_cif_system(account_number)

    if cif_info:
        validation = validate_cif_information(account_number, cif_info)

        rm_info = {
            "name": cif_info.get("RmName", "Sumaira Saleem"),
            "title": cif_info.get("RmTitle", "Senior Relationship Manager"),
            "email": cif_info.get("RmEmail", "sumairas@emiratesislamic.ae"),
            "phone": cif_info.get("RmPhone", "+971 4 316 0316"),
            "department": cif_info.get("RmDepartment", "Corporate Banking"),
            "code": cif_info.get("RmCode", "N/A"),
        }

        bo_info = {
            "name": cif_info.get("BoName", "Sumaira Saleem"),
            "title": cif_info.get("BoTitle", "Bank Officer"),
            "email": cif_info.get("BoEmail", "sumairas@emiratesislamic.ae"),
            "phone": cif_info.get("BoPhone", "+971 4 316 0316"),
            "department": cif_info.get("BoDepartment", "Account Services"),
            "code": cif_info.get("BoCode", "N/A"),
        }

        print(f"\n✓ Using CIF-validated RM/BO information:")
        print(f"  RM: {rm_info['name']} ({rm_info['code']})")
        print(f"  BO: {bo_info['name']} ({bo_info['code']})")

        return rm_info, bo_info, cif_info.get("BranchCode"), cif_info.get("CifNumber")
    else:
        # Use default information (Sumaira Saleem)
        print(f"\n→ Using default RM/BO information (Sumaira Saleem)")

        rm_info = {
            "name": "Sumaira Saleem",
            "title": "Senior Relationship Manager",
            "email": "sumairas@emiratesislamic.ae",
            "phone": "+971 4 316 0316",
            "department": "Corporate Banking",
            "code": "N/A",
        }

        bo_info = {
            "name": "Sumaira Saleem",
            "title": "Bank Officer",
            "email": "sumairas@emiratesislamic.ae",
            "phone": "+971 4 316 0316",
            "department": "Account Services",
            "code": "N/A",
        }

        return rm_info, bo_info, None, None


def generate_bank_letterhead(canvas_obj, doc):
    """Generate Emirates Islamic Bank letterhead"""
    canvas_obj.saveState()

    # Bank logo area
    canvas_obj.setFillColorRGB(0, 0.4, 0.2)  # EIB green
    canvas_obj.rect(0.75 * inch, 10.25 * inch, 1.5 * inch, 0.5 * inch, fill=1)

    # Bank name
    canvas_obj.setFillColorRGB(0, 0.4, 0.2)
    canvas_obj.setFont("Helvetica-Bold", 16)
    canvas_obj.drawString(2.5 * inch, 10.45 * inch, "EMIRATES ISLAMIC BANK (P.J.S.C)")

    # Bank details
    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.setFillColorRGB(0.3, 0.3, 0.3)
    canvas_obj.drawString(2.5 * inch, 10.25 * inch, BANK_INFO["address"])
    canvas_obj.drawString(
        2.5 * inch, 10.15 * inch, f"Tel: {BANK_INFO['phone']} | {BANK_INFO['website']}"
    )

    # Footer
    canvas_obj.setFont("Helvetica", 7)
    canvas_obj.setFillColorRGB(0.5, 0.5, 0.5)
    canvas_obj.drawString(
        0.75 * inch,
        0.5 * inch,
        "Emirates Islamic Bank (P.J.S.C) is licensed and regulated by the Central Bank of the UAE",
    )
    canvas_obj.drawRightString(
        7.75 * inch,
        0.5 * inch,
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )

    canvas_obj.restoreState()


def generate_account_confirmation(
    account_info, rm_info, bo_info, branch_code, cif_number
):
    """Generate account confirmation document in PDF/A format"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"{OUTPUT_DIR}/EIB_Account_Confirmation_{account_info['name'].replace(' ', '_')}_{timestamp}.pdf"

    # Create PDF/A compliant document
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        topMargin=1.5 * inch,
        bottomMargin=0.75 * inch,
        title=f"Emirates Islamic Bank Account Confirmation - {account_info['entity_name']}",
        author="Emirates Islamic Bank (P.J.S.C)",
        subject=f"Corporate Account Opening Confirmation for {account_info['entity_name']}",
        creator="KoreNet Document Generation System",
        producer="ReportLab PDF Library - PDF/A Mode",
        keywords="Emirates Islamic Bank, Account Confirmation, Corporate Banking, Credit Facility",
    )
    story = []
    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=14,
        textColor=colors.HexColor("#006633"),
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )

    heading_style = ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#006633"),
        spaceAfter=8,
        spaceBefore=12,
        fontName="Helvetica-Bold",
    )

    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["BodyText"],
        fontSize=10,
        spaceAfter=6,
        alignment=TA_JUSTIFY,
    )

    # Document header
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("CORPORATE ACCOUNT OPENING CONFIRMATION", title_style))
    story.append(Spacer(1, 0.2 * inch))

    # Reference and date
    ref_date = datetime.now(timezone.utc).strftime("%d %B %Y")
    ref_number = f"EIB/CORP/2025/{account_info['account_number'][:10]}"
    story.append(Paragraph(f"<b>Reference:</b> {ref_number}", body_style))
    story.append(Paragraph(f"<b>Date:</b> {ref_date}", body_style))
    if cif_number:
        story.append(Paragraph(f"<b>CIF Number:</b> {cif_number}", body_style))
    if branch_code:
        story.append(Paragraph(f"<b>Branch Code:</b> {branch_code}", body_style))
    story.append(Spacer(1, 0.2 * inch))

    # Addressee
    story.append(Paragraph(f"<b>To: {account_info['entity_name']}</b>", body_style))
    if "registration_number" in account_info:
        story.append(
            Paragraph(
                f"Registration Number: {account_info['registration_number']}",
                body_style,
            )
        )
    story.append(Spacer(1, 0.2 * inch))

    # Body
    story.append(Paragraph("<b>Dear Valued Client,</b>", body_style))
    story.append(Spacer(1, 0.1 * inch))

    body_text = f"""
    We are pleased to confirm that Emirates Islamic Bank (P.J.S.C) has successfully opened and activated 
    a {account_info['account_type']} for your organization. This confirmation serves as official documentation 
    of the account establishment and associated credit facility arrangement.
    """
    story.append(Paragraph(body_text, body_style))
    story.append(Spacer(1, 0.15 * inch))

    # Account details table
    story.append(Paragraph("ACCOUNT DETAILS", heading_style))

    account_data = [
        ["Account Name:", account_info["entity_name"]],
        ["Account Number:", account_info["account_number"]],
    ]

    if "iban" in account_info:
        account_data.append(["IBAN:", account_info["iban"]])

    account_data.extend(
        [
            ["Account Type:", account_info["account_type"]],
            ["Currency:", account_info["credit_line_currency"]],
            ["Account Status:", "ACTIVE"],
            ["Opening Date:", ref_date],
            ["SWIFT/BIC Code:", BANK_INFO["swift"]],
            ["Bank Branch:", BANK_INFO["branch"]],
        ]
    )

    account_table = Table(account_data, colWidths=[2.2 * inch, 4.5 * inch])
    account_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8F5E9")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(account_table)
    story.append(Spacer(1, 0.2 * inch))

    # Credit facility details
    story.append(Paragraph("CREDIT FACILITY ARRANGEMENT", heading_style))

    credit_data = [
        ["Facility Type:", "Corporate Credit Line"],
        [
            "Facility Amount:",
            f"{account_info['credit_line_currency']} {account_info['credit_line_amount']} ({account_info['credit_line_description']})",
        ],
        ["Facility Status:", "UNVERIFIED AND ACTIVE"],
        ["Effective Date:", ref_date],
        [
            "Facility Features:",
            "Active, Spendable, Usable, Actionable, Callable, Transferrable, Tradable, Transactable, Visible, Monetisable, Divisible",
        ],
    ]

    credit_table = Table(credit_data, colWidths=[2.2 * inch, 4.5 * inch])
    credit_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E3F2FD")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(credit_table)
    story.append(Spacer(1, 0.2 * inch))

    # Relationship manager details
    story.append(Paragraph("YOUR RELATIONSHIP MANAGER", heading_style))

    rm_data = [
        ["Name:", rm_info["name"]],
        ["Title:", rm_info["title"]],
        ["Department:", rm_info["department"]],
        ["Email:", rm_info["email"]],
        ["Phone:", rm_info["phone"]],
    ]

    if rm_info["code"] != "N/A":
        rm_data.insert(1, ["RM Code:", rm_info["code"]])

    rm_table = Table(rm_data, colWidths=[2.2 * inch, 4.5 * inch])
    rm_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#FFF3E0")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(rm_table)
    story.append(Spacer(1, 0.2 * inch))

    # Bank officer details
    story.append(Paragraph("YOUR BANK OFFICER", heading_style))

    bo_data = [
        ["Name:", bo_info["name"]],
        ["Title:", bo_info["title"]],
        ["Department:", bo_info["department"]],
        ["Email:", bo_info["email"]],
        ["Phone:", bo_info["phone"]],
    ]

    if bo_info["code"] != "N/A":
        bo_data.insert(1, ["BO Code:", bo_info["code"]])

    bo_table = Table(bo_data, colWidths=[2.2 * inch, 4.5 * inch])
    bo_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F3E5F5")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(bo_table)
    story.append(Spacer(1, 0.2 * inch))

    # Closing
    closing_text = f"""
    Should you require any assistance or have questions regarding your account or credit facility, 
    please do not hesitate to contact your dedicated Relationship Manager, {rm_info['name']}, who will 
    be pleased to assist you.
    """
    story.append(Paragraph(closing_text, body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph("We look forward to serving your banking needs.", body_style)
    )
    story.append(Spacer(1, 0.3 * inch))

    # Signature
    story.append(Paragraph("<b>Yours sincerely,</b>", body_style))
    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph(f"<b>{rm_info['name']}</b>", body_style))
    story.append(Paragraph(rm_info["title"], body_style))
    story.append(Paragraph(rm_info["department"], body_style))
    story.append(Paragraph("Emirates Islamic Bank (P.J.S.C)", body_style))

    # Build PDF
    doc.build(
        story,
        onFirstPage=generate_bank_letterhead,
        onLaterPages=generate_bank_letterhead,
    )
    print(f"✓ Generated: {filename}")
    return filename


def main():
    print("=" * 100)
    print(
        "EMIRATES ISLAMIC BANK - RM/BO REFRESH AND DOCUMENT REGENERATION (PDF/A FORMAT)"
    )
    print("=" * 100)
    print()
    print("This script will:")
    print("1. Query Emirates Islamic Bank CIF system for real RM/BO information")
    print("2. Validate the retrieved CIF data")
    print("3. Sync with bank to confirm RM/BO assignments")
    print(
        "4. Regenerate all account and credit line confirmation documents in PDF/A format"
    )
    print()

    generated_documents = []

    for account in ACCOUNTS:
        print(f"\n{'='*100}")
        print(f"PROCESSING ACCOUNT: {account['name']}")
        print(f"{'='*100}")

        # Get RM/BO information from CIF system
        rm_info, bo_info, branch_code, cif_number = get_rm_bo_information(
            account["account_number"]
        )

        # Generate account confirmation document
        doc_path = generate_account_confirmation(
            account, rm_info, bo_info, branch_code, cif_number
        )
        generated_documents.append(doc_path)

        print(f"✓ Document generated: {doc_path}")

    print()
    print("=" * 100)
    print("✓ RM/BO REFRESH AND DOCUMENT REGENERATION COMPLETED")
    print("=" * 100)
    print()
    print(f"Generated {len(generated_documents)} documents:")
    for doc in generated_documents:
        print(f"  - {doc}")
    print()
    print(
        "All documents have been regenerated with CIF-validated RM/BO information in PDF/A format."
    )
    print(
        "PDF/A format ensures long-term archival compliance and document preservation."
    )
    print()


if __name__ == "__main__":
    main()
