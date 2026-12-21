"""Kore Collective (Pty) Ltd CIS / KYC pack for ACEUDO (Global Africa Bank) H2H onboarding.

Carries the sender identity GAB needs to provision KoreNet on the GFS API v1
host-to-host channel: entity particulars from the CIPC record
(Documentation/KYC/KoreCollective/README.md) plus the sender Ed25519 public
key and key ID produced by Scripts/ops/aceudo_gab_h2h_keygen.py.

The private key never appears here; it is held in Azure Key Vault. Anything
not verifiable from a source record is marked "to follow" or "to be agreed".

Output: deliverables/bank-onboarding/2026-11-01/
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import build_csrb_disbursement_letters as letters
import build_investec_jv_binder as inv
from build_csrb_disbursement_letters import LetterBinder
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

REPO = inv.REPO
OUT = REPO / "deliverables/bank-onboarding/2026-11-01"
NAVY, FOREST, INK = inv.NAVY, inv.FOREST, inv.INK
DOC_DATE = "01 NOV 2026"
DOC_REF = "CIS-KORECOL-GAB-H2H-20261101"
FOOTER = "CONFIDENTIAL / CIS / GAB H2H SENDER ONBOARDING"
TWO_LINE_TOP = 225

ENTITY = {
    "legal_name": "Kore Collective (Pty) Ltd",
    "registration": "2020/118214/07",
    "registration_date": "09/03/2020",
    "entity_type": "Private Company (Pty) Ltd",
    "status": "In Business",
    "financial_year_end": "February",
    "country": "South Africa",
    "registrar": "Companies and Intellectual Property Commission (CIPC)",
    "registered_address": "169 Trichardt Road, Parkrand, Gauteng, 1685",
    "contact": "bryan@korecollective.co.za",
}

DIRECTORS = [
    ["Bryan Wayne Maiden", "Sole Director", "South Africa", "09/03/2020"],
]

GAB = {
    "institution": "ACEUDO trading as Global Africa Bank (GAB)",
    "endpoint": "https://h2h.aceudo.co.za (port 443, HTTPS/TLS via Cloudflare Tunnel)",
    "integration": "HOST_TO_HOST",
    "api": "GFS API v1",
}

SENDER_KEY = {
    "keyId": "korenet-gab-b470063f9d6c6d17",
    "algorithm": "Ed25519",
    "signatureProfile": "RFC 9421 HTTP Message Signatures; RFC 9530 Content-Digest (sha-256)",
    "rawEd25519Sha256": "b470063f9d6c6d178a5f4c5c18098da1c26df507c4e3ea6640248aa07035fb71",
    "spkiDerSha256": "ef0c54292b961f86e167be8b97da5c5e29c7c2d9546b4fbb81299b1b577b4dac",
    "jwkX": "vHVaFDM34Y_yA1_Usk37_wkWflm19GH5QC3FM55acgM",
    "publicKeyPem": (
        "-----BEGIN PUBLIC KEY-----\n"
        "MCowBQYDK2VwAyEAvHVaFDM34Y/yA1/Usk37/wkWflm19GH5QC3FM55acgM=\n"
        "-----END PUBLIC KEY-----"
    ),
    "generatedAtUtc": "2026-11-01T09:17:25Z",
}


LINUX_FONTS = Path("/usr/share/fonts/truetype/liberation")
FONT_FALLBACKS = {
    "Georgia": "LiberationSerif-Regular.ttf",
    "Georgia-Bold": "LiberationSerif-Bold.ttf",
    "Arial": "LiberationSans-Regular.ttf",
    "Arial-Bold": "LiberationSans-Bold.ttf",
}


def register_fallback_fonts() -> None:
    """Map the Windows letterhead faces to metric-compatible Liberation fonts."""
    registered = set(pdfmetrics.getRegisteredFontNames())
    for name, filename in FONT_FALLBACKS.items():
        if name not in registered and (LINUX_FONTS / filename).exists():
            pdfmetrics.registerFont(TTFont(name, str(LINUX_FONTS / filename)))


def build_pdf() -> Path:
    letters.DOC_DATE = DOC_DATE
    path = OUT / "KORE_COLLECTIVE_CIS_GAB_H2H.pdf"
    doc = LetterBinder(path)
    doc.canvas.setTitle("Kore Collective | CIS | GAB H2H sender onboarding")
    doc.canvas.setAuthor("Kore Collective (Pty) Ltd")

    doc.start(
        "Kore Collective (Pty) Ltd\nCustomer Information Sheet",
        "KYC / GAB H2H sender onboarding",
        footer=FOOTER,
    )
    top = doc.text(
        "To the H2H Onboarding Team, ACEUDO trading as Global Africa Bank (GAB)",
        48,
        TWO_LINE_TOP,
        14,
        NAVY,
        "Georgia",
    )
    top = doc.text(
        "Kore Collective (Pty) Ltd submits this Customer Information Sheet to be provisioned "
        "as a sender on the GFS API v1 host-to-host channel. It contains our entity "
        "particulars, director, and the sender Ed25519 signing public key and key ID "
        "requested for onboarding. The private key is retained by Kore Collective in Azure "
        "Key Vault and is not shared.",
        48,
        top + 16,
        12.5,
    )
    top = doc.text(
        "Sender credentials should be exchanged separately through an agreed secure channel. "
        "Certified supporting documents (CIPC COR14.3, COR15.1A, COR21.1, director identity document, "
        "proof of address) will follow on request.",
        48,
        top + 14,
        12.5,
    )
    doc.text(f"Reference: {DOC_REF}", 48, top + 24, 11, FOREST, "Arial-Bold")

    doc.start("Entity identity", "CIS / corporate particulars", footer=FOOTER)
    top = doc.table(
        [
            ["Field", "Value"],
            ["Legal name", ENTITY["legal_name"]],
            ["Registration number", ENTITY["registration"]],
            ["Registration date", ENTITY["registration_date"]],
            ["Entity type", ENTITY["entity_type"]],
            ["Enterprise status (CIPC)", ENTITY["status"]],
            ["Country of incorporation", ENTITY["country"]],
            ["Registrar", ENTITY["registrar"]],
            ["Registered address", ENTITY["registered_address"]],
            ["Financial year end", ENTITY["financial_year_end"]],
            ["Tax / VAT reference", "To follow with certified documents"],
            ["Primary contact", ENTITY["contact"]],
        ],
        [220, 534],
        175,
        size=10,
    )
    doc.text(
        "Source: CIPC COR21.1 Certificate of Confirmation (13 Jul 2026); registered office "
        "changed to 169 Trichardt Road with effect from 11/07/2026.",
        48,
        top + 14,
        10,
        FOREST,
    )

    doc.start("Sole director and\nauthorised signatory", "CIS / persons", footer=FOOTER)
    top = doc.table(
        [["Name", "Title", "Citizenship", "Appointed"]] + DIRECTORS,
        [260, 170, 170, 154],
        TWO_LINE_TOP,
        size=10,
    )
    doc.text(
        "Authorised signatory and technical contact for the H2H sender: Bryan Wayne Maiden, "
        f"Sole Director ({ENTITY['contact']}). Identity numbers are withheld from this sheet and "
        "provided as certified copies through the secure document channel.",
        48,
        top + 16,
        12,
    )

    doc.start("H2H sender signing key", "CIS / GFS API v1 onboarding", footer=FOOTER)
    top = doc.table(
        [
            ["Field", "Value"],
            ["Counterparty", GAB["institution"]],
            ["Endpoint", GAB["endpoint"]],
            ["Integration / API", f"{GAB['integration']} / {GAB['api']}"],
            ["Sender", ENTITY["legal_name"]],
            ["Key ID", SENDER_KEY["keyId"]],
            ["Algorithm", SENDER_KEY["algorithm"]],
            ["Signature profile (proposed)", SENDER_KEY["signatureProfile"]],
            [
                "SHA-256 of raw 32-byte public key (key ID source)",
                SENDER_KEY["rawEd25519Sha256"],
            ],
            ["SHA-256 of SPKI DER (PEM below)", SENDER_KEY["spkiDerSha256"]],
            ["JWK (OKP / Ed25519) x", SENDER_KEY["jwkX"]],
            ["Generated (UTC)", SENDER_KEY["generatedAtUtc"]],
            [
                "Private key custody",
                "Azure Key Vault (Kore Collective); never transmitted",
            ],
        ],
        [220, 534],
        175,
        size=9.5,
    )
    top = doc.text("Public key (SPKI PEM)", 48, top + 12, 11, NAVY, "Arial-Bold")
    doc.text(SENDER_KEY["publicKeyPem"], 48, top + 4, 10, INK, "Courier")

    doc.start("Integration test\nand declaration", "CIS / to be agreed", footer=FOOTER)
    top = doc.table(
        [
            ["Controlled integration test", "Value"],
            ["Test currency", "To be agreed with GAB"],
            ["Test amount", "To be agreed with GAB"],
            ["Beneficiary", "To be agreed with GAB"],
            ["Reference", "To be agreed with GAB"],
        ],
        [260, 494],
        TWO_LINE_TOP,
        size=10,
    )
    top = doc.text(
        "Kore Collective acknowledges that an accepted API instruction does not by itself "
        "confirm receipt of funds; beneficiary credit is confirmed only after independent "
        "settlement verification and reconciliation.",
        48,
        top + 16,
        12,
    )
    top = doc.text(
        "Submitted for and on behalf of Kore Collective (Pty) Ltd",
        48,
        top + 26,
        12,
        NAVY,
    )
    top = doc.text(
        "Signature: ____________________________    Date: ______________",
        48,
        top + 22,
        12,
    )
    doc.text("Bryan Wayne Maiden, Sole Director", 48, top + 8, 12)

    doc.canvas.save()
    return path


def build() -> Path:
    import brand

    brand.register_fonts()
    register_fallback_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    pdf = build_pdf()
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    manifest = {
        "generated": "2026-11-01",
        "reference": DOC_REF,
        "document": pdf.name,
        "sha256": sha,
        "entity": ENTITY,
        "directors": [d[0] for d in DIRECTORS],
        "counterparty": GAB,
        "senderKey": SENDER_KEY,
    }
    (OUT / "CIS_GAB_H2H_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print("built:", pdf)
    print("sha256:", sha[:16])
    return pdf


if __name__ == "__main__":
    build()
