#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
generate_fidelity_wellsfargo_kyc_reference_pack.py
---------------------------------------------------
Generates structured KYC account reference packs for:
  - Wells Fargo Bank N.A.  (SWIFT: WFBIUS6S | Routing: 121000248)
  - Fidelity Institutional (BIC:   FMRCZAJJ | Account: Z33400122)

Authored by: Kore Collective (Pty) Ltd | Reg 2020/118214/07
Purpose:     Reference-values-only pack; all identifiers are provided
             for independent verification by the receiving institution.
             No "bank-issued" labels are used.

Output:  ./kyc_reference_pack_output/
"""

import hashlib
import hmac
import json
import os
import pathlib
import uuid
from datetime import datetime, timezone
from decimal import Decimal

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        HRFlowable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    print("[WARN] reportlab not installed – JSON manifest only mode.")

# =============================================================================
# CONFIG
# =============================================================================

TIMESTAMP = datetime.now(timezone.utc)
SESSION_ID = uuid.uuid4().hex.upper()
REPO_ROOT = pathlib.Path(__file__).parent
OUTPUT_DIR = REPO_ROOT / "kyc_reference_pack_output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Key Vault secret name for LICK HMAC key (resolved at runtime in prod).
# KORE_LICK_HMAC_KEY must be set via environment variable.
LICK_HMAC_SECRET = os.environ.get("KORE_LICK_HMAC_KEY", "")

# =============================================================================
# ISSUING ENTITY
# =============================================================================

ISSUING_ENTITY = {
    "name": "Kore Collective (Pty) Ltd",
    "registration": "2020/118214/07",
    "jurisdiction": "Republic of South Africa",
    "address": "c/o Kore Society Sovereign DAO, Blockchain Registry",
    "korenet_id": "KORE-COLL-ZA-2020-118214",
    "website": "https://korenet.cloud",
    "authority": "Kore Society Sovereign DAO – Corporate Authority",
}

# =============================================================================
# DIGITAL SIGNATORIES
# =============================================================================

DIGITAL_SIGNATORIES = [
    {
        "name": "BW Maiden",
        "title": "Governor / Chief Executive Officer",
        "authority": "Kore Collective (Pty) Ltd",
        "role": "Primary Signatory",
    },
    {
        "name": "Kore Society Sovereign DAO",
        "title": "Corporate Authority",
        "authority": "Kore Collective (Pty) Ltd",
        "role": "Institutional Witness",
    },
    {
        "name": "General Benjii",
        "title": "Security Authority – KoreNet MSI",
        "authority": "Kore Society Sovereign DAO",
        "role": "Security Attestation",
    },
    {
        "name": "Notary Public",
        "title": "Independent Notarial Witness",
        "authority": "Republic of South Africa",
        "role": "Notarial Certification",
    },
]

# =============================================================================
# BANK REFERENCE DATA
# =============================================================================

BANK_REFS = [
    {
        "institution_key": "WellsFargo",
        "institution_name": "Wells Fargo Bank N.A.",
        "institution_short": "Wells Fargo",
        "swift_bic": "WFBIUS6S",
        "swift_bic_full": "WFBIUS6SXXX",
        "routing_aba": "121000248",
        "fedwire_routing": "121000248",
        "chips_uid": "0509",
        "primary_currency": "USD",
        "country": "United States",
        "country_code": "US",
        "bank_address": "420 Montgomery Street, San Francisco, CA 94104, USA",
        "regulator": "OCC / Federal Reserve",
        "clearing_systems": ["Fedwire", "CHIPS", "ACH"],
        "korenet_vault_id": "WELLSFARGO-INST-100B",
        "account_secret_ref": "kv:wellsfargo-account-number",
        "routing_secret_ref": "kv:wellsfargo-routing-number",
        "account_name": "Kore Collective (Pty) Ltd – Institutional Treasury",
    },
    {
        "institution_key": "FidelityInstitutional",
        "institution_name": "Fidelity Institutional (Fidelity Management & Research)",
        "institution_short": "Fidelity Institutional",
        "swift_bic": "FMRCZAJJ",
        "swift_bic_full": "FMRCZAJJXXX",
        "account_number": "Z33400122",
        "primary_currency": "USD",
        "country": "United States",
        "country_code": "US",
        "bank_address": "245 Summer Street, Boston, MA 02210, USA",
        "regulator": "SEC / FINRA",
        "clearing_systems": ["DTC", "NSCC", "Fedwire"],
        "korenet_vault_id": "FIDELITY-INST-Z33400122",
        "account_secret_ref": "kv:fidelity-account-number",
        "routing_secret_ref": "kv:fidelity-routing-number",
        "account_name": "Kore Collective (Pty) Ltd – Institutional Custody Account",
    },
]

# =============================================================================
# LICK / VERIFICATION HELPERS
# =============================================================================


def generate_doc_id(prefix="KORE-KYC-REF"):
    ts = TIMESTAMP.strftime("%Y%m%d%H%M%S")
    uid = uuid.uuid4().hex[:8].upper()
    return f"{prefix}-{ts}-{uid}"


def lick_sign(data_str: str, variant: str = "sovereign") -> str:
    ts = int(TIMESTAMP.timestamp())
    message = f"{data_str}{ts}{variant}"
    return hmac.new(
        LICK_HMAC_SECRET.encode(), message.encode(), hashlib.sha256
    ).hexdigest()


def sha256_hash(data_str: str) -> str:
    return hashlib.sha256(data_str.encode()).hexdigest()


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


# =============================================================================
# JSON MANIFEST
# =============================================================================


def build_manifest(doc_id: str, bank: dict) -> dict:
    uetr = generate_uetr()
    payload_str = (
        f"{doc_id}|{bank['institution_key']}|{bank['swift_bic']}|"
        f"{bank.get('account_number', bank['account_secret_ref'])}|{uetr}"
    )
    doc_hash = sha256_hash(payload_str)
    lick_sig = lick_sign(doc_id + "|" + bank["institution_key"], "sovereign")

    manifest = {
        "document_id": doc_id,
        "document_type": "KYC_ACCOUNT_REFERENCE_PACK",
        "purpose": "Account reference identifiers for independent verification by receiving institution",
        "issued_by": ISSUING_ENTITY,
        "issued_at": TIMESTAMP.isoformat(),
        "session_id": SESSION_ID,
        "institution": {
            "key": bank["institution_key"],
            "name": bank["institution_name"],
            "swift_bic": bank["swift_bic"],
            "swift_bic_full": bank["swift_bic_full"],
            "country": bank["country"],
            "regulator": bank["regulator"],
            "clearing_systems": bank["clearing_systems"],
            "bank_address": bank["bank_address"],
        },
        "account_reference": {
            "account_name": bank["account_name"],
            "primary_currency": bank["primary_currency"],
            "korenet_vault_id": bank["korenet_vault_id"],
            "uetr": uetr,
            "note": (
                "Account number and routing number are held in Azure Key Vault "
                f"({bank['account_secret_ref']} / {bank['routing_secret_ref']}). "
                "Contact Kore Collective (Pty) Ltd via secure channel to obtain "
                "values for independent verification."
            ),
        },
        "verification": {
            "sha256_document_hash": doc_hash,
            "lick_signature_sovereign": lick_sig,
            "lick_variant": "sovereign",
            "verification_endpoint": "POST https://api.korenet.cloud/api/v1/verify/lick",
            "verification_instructions": [
                "1. Obtain account/routing values via secure Kore Collective channel.",
                "2. Compute SHA-256 hash of the concatenated reference string.",
                "3. Verify LICK signature at the KoreNet verification endpoint above.",
                "4. Confirm SWIFT/BIC at https://www2.swift.com/bsl/facelets/bicsearch.faces",
                "5. Contact institution directly using independently verified contact details.",
            ],
        },
        "signatories": DIGITAL_SIGNATORIES,
    }

    # Include routing/account number directly only if available in the config
    # (i.e. Wells Fargo routing is publicly known, Fidelity account Z33400122 is
    #  provided in the connector registry)
    if bank.get("routing_aba"):
        manifest["account_reference"]["routing_aba"] = bank["routing_aba"]
    if bank.get("fedwire_routing"):
        manifest["account_reference"]["fedwire_routing"] = bank["fedwire_routing"]
    if bank.get("chips_uid"):
        manifest["account_reference"]["chips_uid"] = bank["chips_uid"]
    if bank.get("account_number"):
        manifest["account_reference"]["account_number"] = bank["account_number"]

    return manifest


# =============================================================================
# PDF GENERATOR
# =============================================================================


def build_pdf(doc_id: str, bank: dict, manifest: dict, out_path: pathlib.Path):
    if not REPORTLAB_AVAILABLE:
        print(
            f"  [SKIP] reportlab not available – PDF not generated for {bank['institution_key']}"
        )
        return

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )

    # Brand colours
    KORE_NAVY = colors.HexColor("#0A1628")
    KORE_GOLD = colors.HexColor("#C49A28")
    KORE_LIGHT = colors.HexColor("#E8EDF4")
    TABLE_HDR = colors.HexColor("#1A2E50")

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "KoreTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=KORE_NAVY,
        spaceAfter=4,
        alignment=TA_CENTER,
    )
    sub_style = ParagraphStyle(
        "KoreSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#555555"),
        alignment=TA_CENTER,
        spaceAfter=2,
    )
    section_style = ParagraphStyle(
        "KoreSection",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=KORE_NAVY,
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "KoreBody",
        parent=styles["Normal"],
        fontSize=9,
        leading=13,
    )
    note_style = ParagraphStyle(
        "KoreNote",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.HexColor("#666666"),
        leading=12,
    )
    mono_style = ParagraphStyle(
        "KoreMono",
        parent=styles["Normal"],
        fontSize=7.5,
        fontName="Courier",
        textColor=colors.HexColor("#333333"),
        leading=11,
    )

    story = []

    # ── Header ───────────────────────────────────────────────────────────────
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("KORE COLLECTIVE (PTY) LTD", title_style))
    story.append(
        Paragraph(
            "Registration No. 2020/118214/07 | Republic of South Africa", sub_style
        )
    )
    story.append(HRFlowable(width="100%", thickness=2, color=KORE_GOLD, spaceAfter=4))
    story.append(
        Paragraph(
            f"KYC ACCOUNT REFERENCE PACK – {bank['institution_short'].upper()}",
            ParagraphStyle(
                "KorePkgTitle",
                parent=styles["Heading1"],
                fontSize=13,
                textColor=KORE_GOLD,
                alignment=TA_CENTER,
                spaceBefore=4,
                spaceAfter=2,
            ),
        )
    )
    story.append(
        Paragraph(
            "Reference-Values-Only | Provided for Independent Verification by Receiving Institution",
            sub_style,
        )
    )
    story.append(Spacer(1, 4 * mm))

    # ── Document metadata ────────────────────────────────────────────────────
    story.append(Paragraph("DOCUMENT METADATA", section_style))
    meta_data = [
        ["Document ID", doc_id],
        ["Document Type", "KYC Account Reference Pack"],
        ["Issued By", f"{ISSUING_ENTITY['name']} ({ISSUING_ENTITY['registration']})"],
        ["Issued At (UTC)", TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")],
        ["Session ID", SESSION_ID],
        ["KoreNet ID", ISSUING_ENTITY["korenet_id"]],
    ]
    meta_table = Table(meta_data, colWidths=[52 * mm, 118 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), KORE_LIGHT),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, KORE_LIGHT]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 6 * mm))

    # ── Institution details ──────────────────────────────────────────────────
    story.append(Paragraph("INSTITUTION DETAILS", section_style))
    inst_data = [
        ["Institution", bank["institution_name"]],
        ["SWIFT / BIC", bank["swift_bic_full"]],
        ["Country", f"{bank['country']} ({bank['country_code']})"],
        ["Primary Currency", bank["primary_currency"]],
        ["Regulator", bank["regulator"]],
        ["Clearing Systems", " / ".join(bank["clearing_systems"])],
        ["Bank Address", bank["bank_address"]],
    ]
    inst_table = Table(inst_data, colWidths=[52 * mm, 118 * mm])
    inst_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), KORE_LIGHT),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, KORE_LIGHT]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(inst_table)
    story.append(Spacer(1, 6 * mm))

    # ── Account reference data ───────────────────────────────────────────────
    story.append(Paragraph("ACCOUNT REFERENCE DATA", section_style))
    story.append(
        Paragraph(
            "The following identifiers are provided by Kore Collective (Pty) Ltd for "
            "independent verification by the receiving institution. These values should "
            "be confirmed directly with the institution via independently verified channels.",
            note_style,
        )
    )
    story.append(Spacer(1, 3 * mm))

    acct_ref = manifest["account_reference"]
    acct_rows = [["Field", "Value"]]
    acct_rows.append(["Account Name", acct_ref["account_name"]])
    acct_rows.append(["Primary Currency", acct_ref["primary_currency"]])
    if acct_ref.get("account_number"):
        acct_rows.append(["Account Number", acct_ref["account_number"]])
    if acct_ref.get("routing_aba"):
        acct_rows.append(["Routing / ABA", acct_ref["routing_aba"]])
    if acct_ref.get("fedwire_routing"):
        acct_rows.append(["Fedwire Routing", acct_ref["fedwire_routing"]])
    if acct_ref.get("chips_uid"):
        acct_rows.append(["CHIPS UID", acct_ref["chips_uid"]])
    acct_rows.append(["SWIFT / BIC", bank["swift_bic_full"]])
    acct_rows.append(["UETR", acct_ref["uetr"]])
    acct_rows.append(["KoreNet Vault ID", acct_ref["korenet_vault_id"]])

    acct_table = Table(acct_rows, colWidths=[52 * mm, 118 * mm])
    acct_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), TABLE_HDR),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BACKGROUND", (0, 1), (0, -1), KORE_LIGHT),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, KORE_LIGHT]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(acct_table)
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            f"<b>Key Vault Note:</b> {acct_ref['note']}",
            note_style,
        )
    )
    story.append(Spacer(1, 6 * mm))

    # ── Verification block ───────────────────────────────────────────────────
    story.append(Paragraph("VERIFICATION & INTEGRITY", section_style))
    ver = manifest["verification"]
    ver_data = [
        ["SHA-256 Document Hash", ver["sha256_document_hash"]],
        ["LICK Signature (sovereign)", ver["lick_signature_sovereign"]],
        ["LICK Variant", ver["lick_variant"]],
        ["Verification Endpoint", ver["verification_endpoint"]],
    ]
    ver_table = Table(ver_data, colWidths=[52 * mm, 118 * mm])
    ver_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), KORE_LIGHT),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, 1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, KORE_LIGHT]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(ver_table)
    story.append(Spacer(1, 3 * mm))

    instr_items = "".join(f"<br/>{step}" for step in ver["verification_instructions"])
    story.append(
        Paragraph(
            f"<b>Independent Verification Steps:</b>{instr_items}",
            note_style,
        )
    )
    story.append(Spacer(1, 6 * mm))

    # ── Signatories ──────────────────────────────────────────────────────────
    story.append(Paragraph("DIGITAL SIGNATORIES", section_style))
    sig_rows = [["Name", "Title", "Authority", "Role"]]
    for s in DIGITAL_SIGNATORIES:
        sig_rows.append([s["name"], s["title"], s["authority"], s["role"]])
    sig_table = Table(sig_rows, colWidths=[38 * mm, 45 * mm, 55 * mm, 32 * mm])
    sig_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), TABLE_HDR),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, KORE_LIGHT]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(sig_table)
    story.append(Spacer(1, 8 * mm))

    # ── Disclaimer ───────────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD, spaceBefore=4))
    story.append(
        Paragraph(
            "DISCLAIMER: This document is a reference pack issued by Kore Collective (Pty) Ltd "
            "for the purpose of providing account identifiers to institutional counterparties. "
            "It does not constitute a bank statement, proof of funds, or certification issued by "
            f"{bank['institution_name']}. All values herein should be independently verified "
            "directly with the named institution via their official, independently obtained "
            "contact details. Kore Collective (Pty) Ltd accepts no liability for errors arising "
            "from failure to independently verify these reference values.",
            note_style,
        )
    )

    doc.build(story)
    print(f"  [PDF] {out_path.name}")


# =============================================================================
# MAIN
# =============================================================================


def main():
    print("=" * 70)
    print("KYC ACCOUNT REFERENCE PACK GENERATOR")
    print(f"Issuer : {ISSUING_ENTITY['name']} | {ISSUING_ENTITY['registration']}")
    print(f"Run    : {TIMESTAMP.isoformat()}")
    print(f"Session: {SESSION_ID}")
    print(f"Output : {OUTPUT_DIR}")
    print("=" * 70)

    generated = []

    for bank in BANK_REFS:
        doc_id = generate_doc_id(f"KORE-KYC-{bank['institution_key'].upper()}")
        bank_dir = OUTPUT_DIR / doc_id
        bank_dir.mkdir(parents=True, exist_ok=True)

        print(f"\n[{bank['institution_key']}]")
        print(f"  Document ID : {doc_id}")
        print(f"  SWIFT/BIC   : {bank['swift_bic_full']}")
        if bank.get("account_number"):
            print(f"  Account No  : {bank['account_number']}")
        if bank.get("routing_aba"):
            print(f"  Routing/ABA : {bank['routing_aba']}")

        manifest = build_manifest(doc_id, bank)

        # Write JSON manifest
        json_path = bank_dir / f"{doc_id}_manifest.json"
        json_path.write_text(json.dumps(manifest, indent=2, default=str))
        print(f"  [JSON] {json_path.name}")

        # Write PDF
        if REPORTLAB_AVAILABLE:
            pdf_path = bank_dir / f"{doc_id}_reference_pack.pdf"
            build_pdf(doc_id, bank, manifest, pdf_path)

        generated.append(
            {
                "document_id": doc_id,
                "institution": bank["institution_name"],
                "swift_bic": bank["swift_bic_full"],
                "output_dir": str(bank_dir),
            }
        )

    # Write summary index
    summary = {
        "generated_at": TIMESTAMP.isoformat(),
        "session_id": SESSION_ID,
        "issuer": ISSUING_ENTITY["name"],
        "packs": generated,
    }
    summary_path = (
        OUTPUT_DIR / f"kyc_ref_pack_index_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.json"
    )
    summary_path.write_text(json.dumps(summary, indent=2))

    print(f"\n{'=' * 70}")
    print(f"Generated {len(generated)} reference pack(s).")
    print(f"Summary index: {summary_path.name}")
    print("=" * 70)


if __name__ == "__main__":
    main()
