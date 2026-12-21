#!/usr/bin/env python3
"""Generate ABN AMRO mTLS client-certificate request and handoff instructions."""

import hashlib
from datetime import datetime, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUTPUT = Path("docs/abn_amro/KoreNet_ABN_AMRO_mTLS_Certificate_Request.pdf")
CSR_PATH = Path("artifacts/abnamro/korenet-abnamro-client.csr")
NAVY = colors.HexColor("#17324D")
YELLOW = colors.HexColor("#FFD200")
LIGHT = colors.HexColor("#F3F6F8")
GREY = colors.HexColor("#5A6672")


def styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("title", parent=base["Title"], fontName="Helvetica-Bold", fontSize=19, leading=23, textColor=NAVY),
        "sub": ParagraphStyle("sub", parent=base["Normal"], fontSize=10, leading=14, textColor=GREY, spaceAfter=10),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=12.5, leading=16, textColor=NAVY, spaceBefore=12, spaceAfter=5),
        "body": ParagraphStyle("body", parent=base["Normal"], fontSize=9.7, leading=14, spaceAfter=6),
        "mono": ParagraphStyle("mono", parent=base["Normal"], fontName="Courier", fontSize=7.7, leading=10.3, textColor=NAVY),
        "note": ParagraphStyle("note", parent=base["Normal"], fontName="Helvetica-Oblique", fontSize=8.8, leading=12, textColor=GREY),
    }


def p(text, s):
    return Paragraph(text, s["body"])


def bullets(items, s):
    return ListFlowable([ListItem(p(item, s), leftIndent=12) for item in items], bulletType="bullet", start="•", leftIndent=14)


def grid(rows, widths):
    result = Table(rows, colWidths=widths, repeatRows=1)
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CAD4DD")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    return result


def code(text, s):
    escaped = "<br/>".join(
        line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace(" ", "&nbsp;")
        for line in text.strip("\n").split("\n")
    )
    result = Table([[Paragraph(escaped, s["mono"])]], colWidths=[162 * mm])
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CAD4DD")),
        ("PADDING", (0, 0), (-1, -1), 8),
    ]))
    return result


def _colon_hex(digest: bytes) -> str:
    return ":".join(f"{b:02X}" for b in digest)


def csr_facts(path: Path = CSR_PATH) -> dict[str, str]:
    """Public facts from the exported Key Vault CSR; raises if the file is absent or empty."""
    pem = path.read_bytes()
    if not pem.strip():
        raise ValueError(f"{path} is empty; export the pending Key Vault CSR first")
    csr = x509.load_pem_x509_csr(pem)
    if not csr.is_signature_valid:
        raise ValueError(f"{path} has an invalid self-signature")
    key = csr.public_key()
    if isinstance(key, ec.EllipticCurvePublicKey):
        algorithm = f"ECDSA {key.curve.name} / {csr.signature_hash_algorithm.name.upper()}"
    elif isinstance(key, rsa.RSAPublicKey):
        algorithm = f"RSA {key.key_size} / {csr.signature_hash_algorithm.name.upper()}"
    else:
        algorithm = type(key).__name__
    spki = key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    try:
        eku = ", ".join(u._name for u in csr.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value)
    except x509.ExtensionNotFound:
        eku = "(none)"
    return {
        "subject": csr.subject.rfc4514_string(),
        "algorithm": algorithm,
        "eku": eku,
        "csr_sha256": _colon_hex(hashlib.sha256(csr.public_bytes(serialization.Encoding.DER)).digest()),
        "key_sha256": _colon_hex(hashlib.sha256(spki).digest()),
    }


def build():
    s = styles()
    facts = csr_facts()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUTPUT), pagesize=A4, leftMargin=24 * mm, rightMargin=24 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title="KoreNet ABN AMRO mTLS Certificate Request", author="KoreNet")
    flow = []
    flow.append(Paragraph("ABN AMRO &mdash; mTLS Client Certificate Request", s["title"]))
    flow.append(Paragraph(
        f"KoreNet client-authentication onboarding &nbsp;|&nbsp; {datetime.now(timezone.utc):%d %B %Y %H:%M UTC}",
        s["sub"]))
    flow.append(HRFlowable(width="100%", thickness=1.2, color=YELLOW, spaceAfter=10))

    flow.append(Paragraph("1. Request", s["h2"]))
    flow.append(p(
        "KoreNet requests confirmation of the accepted client-certificate profile for its ABN AMRO "
        "Client Credentials integration. KoreNet will use a <b>dedicated ABN AMRO client identity</b>; "
        "no KoreNet administrator, fleet-agent or general-purpose certificate will be used.", s))
    flow.append(grid([
        [p("<b>Attribute</b>", s), p("<b>Proposed value</b>", s)],
        [p("Client identity", s), p("korenet-abnamro-client", s)],
        [p("Organization", s), p("Kore Collective Pty Ltd", s)],
        [p("Organizational unit", s), p("KoreNet Bank Integrations", s)],
        [p("Country", s), p("ZA", s)],
        [p("Extended key usage", s), p("TLS Web Client Authentication (clientAuth)", s)],
        [p("Key algorithm", s), p("ECDSA P-256/SHA-256 preferred; RSA 3072/SHA-256 if required by ABN AMRO", s)],
        [p("Private-key custody", s), p("Non-exportable / retained by KoreNet in Azure Key Vault", s)],
        [p("Requested environments", s), p("Sandbox/developer first; production issued separately", s)],
    ], [50 * mm, 112 * mm]))

    flow.append(Paragraph("2. ABN AMRO official requirements", s["h2"]))
    flow.append(bullets([
        "An ABN AMRO Developer Portal account and registered application are required.",
        "The client certificate must chain to an ABN AMRO-approved certificate authority.",
        "The live trust endpoint advertises RSA, DSA and ECDSA client certificate types.",
        "ABN AMRO validates the certificate, private key and CA chain against its mTLS discovery endpoint.",
    ], s))
    flow.append(p(
        "Reference: https://developer.abnamro.com/api-products/client-credentials/reference-documentation"
        "#section/Approved-certificate-authorities/Check-if-your-CA-is-approved", s))

    flow.append(Paragraph("3. Approved CA evidence observed", s["h2"]))
    flow.append(p(
        "On 30 July 2026, <font face='Courier'>auth-mtls-trustedcerts.abnamro.com:443</font> advertised "
        "acceptable client issuers including the following families. The endpoint remains the source of "
        "truth and should be checked again immediately before issuance.", s))
    flow.append(bullets([
        "Digidentity BV PKIoverheid Private Services CA - G1",
        "DigiCert Global G3 TLS ECC SHA384 2020 CA1 / DigiCert Global Root G3",
        "DigiCert QuoVadis PKIoverheid Private Services CA - 2023",
        "ABN AMRO Bank ECA Root/Sub G3 (PR and ET)",
        "X9 Financial PKI RSA 4096 issuers/root",
        "Sectigo Public Server Authentication DV/OV/EV E36/R36 and Root E46",
        "Trust Provider B.V., Pay.UK, HARICA, Gandi, ANF, EuroCert and COPE SZAFIR issuers",
    ], s))

    flow.append(PageBreak())
    flow.append(Paragraph("3a. Certificate signing request (generated)", s["h2"]))
    flow.append(p(
        "The CSR below was generated inside Azure Key Vault (<font face='Courier'>koreconfigsa</font>, "
        "certificate <font face='Courier'>korenet-abnamro-client</font>); the private key is non-exportable and "
        "never left the vault. Values are read from the exported CSR, not typed by hand.", s))
    flow.append(grid([
        [p("<b>Field</b>", s), p("<b>Value</b>", s)],
        [p("Subject", s), p(facts["subject"], s)],
        [p("Key / signature", s), p(facts["algorithm"], s)],
        [p("Extended key usage", s), p(facts["eku"], s)],
        [p("CSR SHA-256", s), Paragraph(facts["csr_sha256"], s["mono"])],
        [p("Public key SHA-256", s), Paragraph(facts["key_sha256"], s["mono"])],
    ], [42 * mm, 120 * mm]))

    flow.append(Paragraph("4. Deliverables to ABN AMRO", s["h2"]))
    flow.append(bullets([
        "Public client certificate in PEM/CRT format.",
        "Intermediate and root CA certificate chain in PEM format.",
        "Public key and SHA-256 certificate fingerprint.",
        "Certificate subject, serial number, validity period, EKU and SAN values.",
        "ABN Developer Portal application/client identifier supplied separately through the approved secure channel.",
    ], s))
    flow.append(Paragraph("Private-key boundary", s["h2"]))
    flow.append(p(
        "<b>The private key is not a deliverable.</b> It remains under KoreNet custody in Azure Key Vault "
        "and is used only by the authorised client during mTLS. It must never be emailed, included in a "
        "PDF/ZIP, pasted into the ABN Developer Portal, or disclosed to ABN AMRO.", s))

    flow.append(Paragraph("5. ABN AMRO acceptance test", s["h2"]))
    flow.append(code("""
curl -X GET \\
  https://auth-mtls.abnamro.com/.well-known/openid-configuration \\
  --cert ./korenet-abnamro-client.crt \\
  --key ./korenet-abnamro-client.key \\
  --cacert ./korenet-abnamro-ca-chain.pem
""", s))
    flow.append(p(
        "Expected result: HTTP 200. ABN AMRO states that this confirms successful mutual authentication "
        "and acceptance of the certificate issuer. This test is run by KoreNet in a secured environment; "
        "the private key is not sent as a file to ABN AMRO.", s))

    flow.append(Paragraph("6. Confirmation requested from ABN AMRO", s["h2"]))
    flow.append(bullets([
        "Confirm the preferred approved CA and whether ABN AMRO ECA issuance is available for this application.",
        "Confirm ECDSA P-256 acceptance or require RSA 3072/4096.",
        "Confirm required subject DN and SAN values.",
        "Confirm certificate validity/rotation window and whether separate sandbox/production certificates are mandatory.",
        "Confirm whether the public certificate/chain is uploaded in the Developer Portal or exchanged through another secure onboarding channel.",
    ], s))

    flow.append(Spacer(1, 8))
    flow.append(HRFlowable(width="100%", thickness=0.7, color=YELLOW, spaceAfter=8))
    flow.append(Paragraph(
        "Prepared by KoreNet. This request contains no private key, client secret, API key or upload token.",
        s["note"]))
    doc.build(flow)
    return OUTPUT


if __name__ == "__main__":
    output = build()
    print(f"written: {output.resolve()} ({output.stat().st_size:,} bytes)")
