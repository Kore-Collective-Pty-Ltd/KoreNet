from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "usettl" / "banks" / "mercantile"
INK = HexColor("#0d1117")
GOLD = HexColor("#c9a227")
NAVY = HexColor("#10233f")
GREY = HexColor("#55606e")
PALE = HexColor("#f4f6f9")

PAIRING_ID = "BAP-LISAZAJJ-KORE-ZA-001"
PARTY_NAME = "Mercantile Bank / Capitec Business"
BIC = "LISAZAJJ"


def header(c: canvas.Canvas, title: str, subtitle: str) -> None:
    c.setFillColor(NAVY)
    c.rect(0, 272 * mm, 210 * mm, 25 * mm, fill=1, stroke=0)
    c.setFillColor(GOLD)
    c.rect(0, 269 * mm, 210 * mm, 3 * mm, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(18 * mm, 285 * mm, "KORENATION")
    c.setFont("Helvetica", 8.5)
    c.drawString(18 * mm, 279 * mm, "Kore Collective (Pty) Ltd | Universal Settlement (USETTL)")
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 12.5)
    c.drawString(18 * mm, 258 * mm, title)
    c.setFillColor(GREY)
    c.setFont("Helvetica", 9)
    c.drawString(18 * mm, 252 * mm, subtitle)
    c.setFont("Helvetica", 7.5)
    c.drawString(18 * mm, 14 * mm, "CONFIDENTIAL - USETTL banking activation pack")


def text(c: canvas.Canvas, value: str, y: float, x: float = 18, size: int = 9.5) -> float:
    c.setFillColor(INK)
    c.setFont("Helvetica", size)
    words = value.split()
    lines = []
    line = ""
    for word in words:
        trial = f"{line} {word}".strip()
        if c.stringWidth(trial, "Helvetica", size) <= 174 * mm:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    for part in lines:
        c.drawString(x * mm, y * mm, part)
        y -= 5.2
    return y


def footer(c: canvas.Canvas) -> None:
    c.setFillColor(GREY)
    c.setFont("Helvetica", 7)
    c.drawRightString(192 * mm, 14 * mm, "Ref: USETTL-MERCANTILE-H2H-20261202")


def make_request_letter() -> Path:
    path = OUT / "00_REQUEST_LETTER.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    header(c, "Mercantile / Capitec Business - USETTL Activation Request",
           f"{PARTY_NAME} | {BIC} | {PAIRING_ID}")
    y = 244
    y = text(c, "Date: 2 December 2026", y)
    y = text(c, f"To: Authorized Signatory and Treasury / H2H Integration Team, {PARTY_NAME}", y)
    y -= 3
    y = text(c, "Mercantile Bank / Capitec Business and Kore Collective (Pty) Ltd request a controlled USETTL activation for BIC LISAZAJJ and vostro account reference 77777777. The requested source for KoreNet ZAR instructions is the Standard Bank nostro/vostro record 421058796, SBZAZAJJ, vault STANDBANK_ZAR_CORRIDOR.", y)
    y -= 2
    y = text(c, "The bank's authorized officer must countersign the enclosed pairing manifest. KoreNet will operate the H2H/API client and settlement integration on behalf of the paired KoreNet estate. KoreNet requires bank-issued credentials, endpoints and account coordinates; KoreNet will not generate or infer bank credentials.", y)
    y -= 4
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(NAVY)
    c.drawString(18 * mm, y * mm, "Bank-issued activation items")
    y -= 8
    items = [
        "Signed countersignature on the pairing manifest.",
        "H2H/API credential set issued to KoreNet, including only the transport, environment and scopes authorized for LISAZAJJ.",
        "Agreed base URL, token endpoint, API key or certificate, and Cloudflare Access values where applicable.",
        "Current settlement/nostro coordinates and issued BIC confirmation.",
        "Named technical conformance contact.",
        "Authorization for KoreNet to operate the H2H/API client under the bank-issued access model.",
    ]
    for item in items:
        c.setFillColor(GOLD)
        c.circle(20 * mm, y * mm + 1.5, 1.2, fill=1, stroke=0)
        y = text(c, item, y, x=24)
        y -= 1
    y -= 3
    y = text(c, "Credential storage: bank-issued secrets must be placed only in Azure Key Vault and referenced through the KoreNet workload identity. Secrets must not be embedded in source control, manifests, PDFs or chat.", y)
    y -= 3
    y = text(c, "Activation is incomplete until the bank countersignature, credential receipt, endpoint verification and conformance evidence are independently verified.", y)
    y -= 8
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(18 * mm, y * mm, "Bryan Wayne Maiden")
    y -= 5
    c.setFont("Helvetica", 9)
    c.drawString(18 * mm, y * mm, "Owner and Signatory, Kore Collective (Pty) Ltd")
    footer(c)
    c.showPage()
    c.save()
    return path


def make_manifest() -> Path:
    path = OUT / "01_PAIRING_MANIFEST.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    header(c, "USETTL Pairing Manifest - Mercantile / Capitec Business",
           f"{PARTY_NAME} | {BIC} | {PAIRING_ID}")
    y = 244
    y = text(c, "This manifest is for authorized countersignature. It does not itself activate a bank channel or create bank settlement authority.", y)
    y -= 4
    fields = [
        ("pairingId", PAIRING_ID),
        ("bankNodeId", "mercantile"),
        ("edgeNodeId", "agent-mercantile"),
        ("bankTenantId", "LISAZAJJ-TENANT"),
        ("koreTenantId", "KORE-COLLECTIVE-PTY-LTD"),
        ("trustAnchorId", "TA-BAP-LISAZAJJ-KORE-ZA-001"),
        ("mandateId", "MANDATE-BAP-LISAZAJJ-KORE-ZA-001"),
        ("delegationId", "DEL-BAP-LISAZAJJ-KORE-ZA-001"),
        ("pairingCertificate", "KSSCP-CERT-BAP-LISAZAJJ-KORE-ZA-001"),
        ("jurisdiction", "ZA"),
        ("vostroAccountRef", "77777777"),
        ("h2hOperator", "KoreNet - bank-issued credentials required"),
        ("sourceBank", "Standard Bank of South Africa"),
        ("sourceBic", "SBZAZAJJ"),
        ("sourceAccountRef", "421058796"),
        ("sourceAccountId", "SOV-SBZAZAJJ-NOSTRO-ZAR"),
        ("sourceVaultId", "STANDBANK_ZAR_CORRIDOR"),
    ]
    c.setFillColor(PALE)
    c.roundRect(18 * mm, 178 * mm, 174 * mm, 92 * mm, 3 * mm, fill=1, stroke=0)
    yy = 258
    for key, value in fields:
        c.setFillColor(GREY)
        c.setFont("Helvetica-Bold", 8)
        c.drawString(24 * mm, yy * mm, key)
        c.setFillColor(INK)
        c.setFont("Courier-Bold", 8)
        c.drawString(74 * mm, yy * mm, value)
        yy -= 7
    y = 170
    y = text(c, "Allowed operations: PAYMENT_INSTRUCTION, DELIVERY_STATUS, GPI_TRACK, LEDGER_SYNC, RECONCILIATION, SETTLEMENT_CONFIRM, INSTRUCTION_INGEST", y)
    y = text(c, "Allowed ledger scopes: settlement, reconciliation, nostro, vostro", y)
    y = text(c, "Allowed settlement scopes: swift-mx, pacs008, rtn, gpi", y)
    y -= 8
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(18 * mm, y * mm, "SIGNATURES")
    y -= 12
    sides = [
        f"For and on behalf of {PARTY_NAME}, authorized officer:",
        "For and on behalf of Kore Collective (Pty) Ltd:",
    ]
    for side in sides:
        c.setFillColor(INK)
        c.setFont("Helvetica", 9)
        c.drawString(18 * mm, y * mm, side)
        y -= 14
        c.setStrokeColor(GREY)
        c.line(18 * mm, y * mm, 105 * mm, y * mm)
        c.line(115 * mm, y * mm, 192 * mm, y * mm)
        c.setFont("Helvetica", 7.5)
        c.drawString(18 * mm, (y - 4) * mm, "Signature / name / title")
        c.drawString(115 * mm, (y - 4) * mm, "Date")
        y -= 16
    footer(c)
    c.showPage()
    c.save()
    return path


def make_instructions() -> Path:
    path = OUT / "02_H2H_API_INSTRUCTIONS.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    header(c, "H2H / API Activation Instructions",
           f"{PARTY_NAME} | KoreNet-operated transport")
    y = 244
    steps = [
        ("1. Countersign", "The bank authorized officer signs the pairing manifest. KoreNet's authorization is recorded separately."),
        ("2. Issue credentials", "The bank issues the H2H/API credential set and explicitly identifies the institution, environment, endpoint, scope and validity period."),
        ("3. Project credentials", "KoreNet stores the credential set in Azure Key Vault and supplies it to the workload through Key Vault CSI or DefaultAzureCredential. No secret is written into Git or a PDF."),
        ("4. Verify endpoints", "The bank and KoreNet verify the base URL and token endpoint, mutual TLS or signed transport requirements, Cloudflare Access requirements and source-IP allowlisting if used."),
        ("5. Conformance test", "Run read-only connectivity and a bank-approved pain.001/pacs.008 non-production or controlled test where available, followed by pain.002/pacs.002 evidence validation."),
        ("6. Production gate", "Enable production posting only after signed manifest evidence, credential verification, PNR Armed state, kill-switch clear, reservation controls and dual approval are all present."),
    ]
    for title, body in steps:
        c.setFillColor(NAVY)
        c.setFont("Helvetica-Bold", 10)
        c.drawString(18 * mm, y * mm, title)
        y -= 5.5
        y = text(c, body, y, x=20)
        y -= 3
    y -= 3
    y = text(c, "Explicitly excluded: public-key or API substitution by KoreNet, synthetic bank references, inferred settlement credit, automatic retry after ambiguity, or activation of live posting without bank-issued evidence.", y)
    y -= 4
    y = text(c, "Current repository status: channel credentials outstanding; live channel enrolment pending; settlement/nostro coordinates bank confirmation outstanding.", y)
    footer(c)
    c.showPage()
    c.save()
    return path


def make_sarb_attestation_request() -> Path:
    path = OUT / "03_SARB_ATTESTATION_REQUEST.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    header(c, "SARB Attestation / Validation Request",
           f"{PARTY_NAME} | LISAZAJJ | Pairing {PAIRING_ID}")
    y = 244
    y = text(c, "Purpose: obtain authoritative SARB / NPSD or sponsoring settlement-bank validation for the Mercantile/Capitec Business route, vostro authority, settlement participant status and SAMOS connectivity model.", y)
    y -= 4
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(18 * mm, y * mm, "Requested attestations")
    y -= 8
    attestations = [
        "Confirmation that LISAZAJJ and the current Mercantile/Capitec Business legal entity are the institutions and identifiers legally entitled to the referenced routing/nostro relationship.",
        "Confirmation of the approved BIC, SWIFT branch identifiers, settlement participant identifier and account/nostro coordinate format.",
        "Confirmation of whether KoreNet may operate as a direct SAMOS participant or must use a sponsoring licensed settlement bank.",
        "Confirmation of the sponsoring settlement bank, sponsorship agreement reference and settlement account reference if the sponsored route applies.",
        "Confirmation of permitted ZAR settlement message types and compliance with the SAMOS operating schedule and ISO 20022 implementation profile.",
        "Confirmation of production connectivity method, mutually authenticated transport, participant credentials and source-IP/ASN allowlisting.",
        "Attested final-settlement evidence format and reconciliation references for pain.002/pacs.002/pacs.009/camt.054 as applicable.",
        "Written return, rejection, duplicate, timeout and unknown-outcome handling obligations.",
    ]
    for item in attestations:
        c.setFillColor(GOLD)
        c.circle(20 * mm, y * mm + 1.5, 1.2, fill=1, stroke=0)
        y = text(c, item, y, x=24)
        y -= 1
    y -= 3
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(18 * mm, y * mm, "Required references")
    y -= 8
    references = [
        "SARB / NPSD correspondence or application reference.",
        "SAMOS participant or sponsored-path authority reference.",
        "Sponsoring settlement-bank agreement or mandate reference.",
        "Bank-confirmed nostro/vostro account coordinates.",
        "Bank-issued BIC/participant/branch identifiers.",
        "Conformance certificate or test completion reference.",
        "Production enrolment / go-live reference.",
        "Approved credential and endpoint register reference.",
    ]
    for item in references:
        c.setFillColor(GOLD)
        c.circle(20 * mm, y * mm + 1.5, 1.2, fill=1, stroke=0)
        y = text(c, item, y, x=24)
        y -= 1
    y -= 3
    y = text(c, "No attestation in this document is deemed issued by SARB, Mercantile/Capitec Business or any settlement bank. It is a request for authoritative evidence. KoreNet will not infer bank or regulatory approval from repository status, a corporate license, a PDF signature line or a payment receipt.", y)
    y -= 6
    y = text(c, "Submission record: Prepared by KoreNet for owner action. Recipient: SARB National Payment System Department and, where applicable, the sponsoring settlement bank.", y)
    y -= 8
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(18 * mm, y * mm, "Bryan Wayne Maiden")
    y -= 5
    c.setFont("Helvetica", 9)
    c.drawString(18 * mm, y * mm, "Owner and Signatory, Kore Collective (Pty) Ltd")
    footer(c)
    c.showPage()
    c.save()
    return path


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    files = [
        make_request_letter(),
        make_manifest(),
        make_instructions(),
        make_sarb_attestation_request(),
    ]
    zip_path = OUT / "mercantile-onboarding-pack.zip"
    with ZipFile(zip_path, "w", ZIP_DEFLATED) as archive:
        for file in files:
            archive.write(file, arcname=file.name)
    print(str(zip_path))


if __name__ == "__main__":
    main()
