#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""Generate evidence-safe KoreNation vault certificates from the GBC tenant contract."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


TENANT_PATH = Path("config/tenants/global-bank-of-commerce-antigua.yaml")
DEFAULT_OUTPUT = Path("deliverables/vault-certificates/global-bank-of-commerce-antigua")
SOURCE_REF = "origin/main"
EXPECTED_PURPOSES = {
    "cards",
    "payroll",
    "institutional",
    "reserve",
    "insurance",
    "bonds",
    "perpetual-sovereign",
}
CURRENCIES = ("USD", "ZAR", "EUR", "GBP")
PROPOSED_SOURCE_VAULT_ID = "KORENET-MASTER-VAULT-001"
PROPOSED_SOURCE_STATUS = "UNVERIFIED_SOURCE_PENDING_BALANCE_EVIDENCE"
BRAND_GREEN = colors.HexColor("#075E54")
BRAND_GOLD = colors.HexColor("#C9A227")
INK = colors.HexColor("#17211D")
MUTED = colors.HexColor("#53615B")
PALE = colors.HexColor("#F4F7F4")
WARNING = colors.HexColor("#9B3D2A")


def load_source(path: Path, source_ref: str) -> tuple[dict[str, Any], bytes, str]:
    if path.exists():
        raw = path.read_bytes()
        source = str(path).replace("\\", "/")
    else:
        result = subprocess.run(
            ["git", "show", f"{source_ref}:{path.as_posix()}"],
            check=True,
            capture_output=True,
        )
        raw = result.stdout
        source = f"{source_ref}:{path.as_posix()}"
    data = yaml.safe_load(raw)
    if not isinstance(data, dict):
        raise ValueError("Tenant contract must be a YAML object")
    return data, raw, source


def validate_tenant(tenant: dict[str, Any]) -> None:
    if tenant.get("bic") != "GBCLAGAG":
        raise ValueError("Unexpected BIC in tenant contract")
    vaults = tenant.get("vaults")
    if not isinstance(vaults, list) or len(vaults) != 7:
        raise ValueError("Tenant contract must contain exactly seven vaults")
    if {vault.get("purpose") for vault in vaults} != EXPECTED_PURPOSES:
        raise ValueError("Tenant vault purpose set is incomplete")
    for vault in vaults:
        if vault.get("bookedBalances") != {currency: 0 for currency in CURRENCIES}:
            raise ValueError(f"{vault.get('vaultId')} has a non-zero or incomplete booked balance")
        if vault.get("fundingEvidence") != "ABSENT":
            raise ValueError(f"{vault.get('vaultId')} unexpectedly asserts funding evidence")
        if vault.get("state") != "PENDING_APPROVAL":
            raise ValueError(f"{vault.get('vaultId')} is not pending approval")


def money(value: Any, currency: str) -> str:
    amount = Decimal(str(value))
    return f"{currency} {amount:,.2f}"


def canonical_vault_payload(tenant: dict[str, Any], vault: dict[str, Any]) -> bytes:
    payload = {
        "tenantId": tenant["tenantId"],
        "legalName": tenant["legalName"],
        "bic": tenant["bic"],
        "status": tenant["status"],
        "relationship": tenant["relationship"],
        "vault": vault,
        "security": tenant["security"],
        "invariants": tenant["invariants"],
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def draw_page(canvas: Any, doc: Any, certificate_id: str) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(BRAND_GREEN)
    canvas.rect(0, height - 20 * mm, width, 20 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 15)
    canvas.drawString(18 * mm, height - 13 * mm, "KoreNation")
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(width - 18 * mm, height - 13 * mm, "Sovereign Banking Infrastructure")
    canvas.setStrokeColor(BRAND_GOLD)
    canvas.setLineWidth(1.5)
    canvas.line(18 * mm, 16 * mm, width - 18 * mm, 16 * mm)
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 7)
    canvas.drawString(18 * mm, 10 * mm, certificate_id)
    canvas.drawRightString(width - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def section_title(text: str, styles: dict[str, ParagraphStyle]) -> Paragraph:
    return Paragraph(text, styles["Section"])


def facts_table(rows: list[tuple[str, str]], styles: dict[str, ParagraphStyle]) -> Table:
    data = [[Paragraph(label, styles["Label"]), Paragraph(value, styles["Body"])] for label, value in rows]
    table = Table(data, colWidths=[48 * mm, 116 * mm], repeatRows=0)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), PALE),
                ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD4CF")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def status_banner(text: str, styles: dict[str, ParagraphStyle]) -> Table:
    table = Table([[Paragraph(text, styles["Warning"])]], colWidths=[164 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF2EC")),
                ("BOX", (0, 0), (-1, -1), 1, WARNING),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return table


def currency_table(vault: dict[str, Any], styles: dict[str, ParagraphStyle]) -> Table:
    rows = [["Currency", "Requested allocation", "Booked balance", "Evidence state"]]
    for currency in CURRENCIES:
        rows.append(
            [
                currency,
                money(vault["requestedOpeningBalances"][currency], currency),
                money(vault["bookedBalances"][currency], currency),
                vault["fundingEvidence"],
            ]
        )
    table = Table(rows, colWidths=[24 * mm, 51 * mm, 45 * mm, 44 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BRAND_GREEN),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD4CF")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 1), (2, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return table


def proposal_table(vault: dict[str, Any]) -> Table:
    rows = [["Currency", "Current booked", "Proposed pull-down", "Projected after posting"]]
    for currency in CURRENCIES:
        booked = Decimal(str(vault["bookedBalances"][currency]))
        proposed = Decimal(str(vault["requestedOpeningBalances"][currency]))
        rows.append(
            [
                currency,
                money(booked, currency),
                money(proposed, currency),
                money(booked + proposed, currency),
            ]
        )
    table = Table(rows, colWidths=[24 * mm, 43 * mm, 47 * mm, 50 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BRAND_GREEN),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD4CF")),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return table


def build_pdf(
    output: Path,
    tenant: dict[str, Any],
    vault: dict[str, Any],
    source: str,
    source_sha256: str,
    generated_at: str,
) -> dict[str, Any]:
    vault_hash = hashlib.sha256(canonical_vault_payload(tenant, vault)).hexdigest()
    certificate_id = f"KN-GBC-AG-{vault['purpose'].upper()}-{vault_hash[:12].upper()}"
    styles_base = getSampleStyleSheet()
    styles = {
        "Title": ParagraphStyle(
            "Title", parent=styles_base["Title"], fontName="Helvetica-Bold", fontSize=22,
            leading=27, alignment=TA_CENTER, textColor=BRAND_GREEN, spaceAfter=7 * mm,
        ),
        "Subtitle": ParagraphStyle(
            "Subtitle", parent=styles_base["Normal"], fontSize=10, leading=14,
            alignment=TA_CENTER, textColor=MUTED, spaceAfter=6 * mm,
        ),
        "Section": ParagraphStyle(
            "Section", parent=styles_base["Heading2"], fontName="Helvetica-Bold",
            fontSize=13, leading=16, textColor=BRAND_GREEN, spaceBefore=5 * mm, spaceAfter=3 * mm,
        ),
        "Body": ParagraphStyle(
            "Body", parent=styles_base["BodyText"], fontSize=9, leading=13, textColor=INK,
        ),
        "Label": ParagraphStyle(
            "Label", parent=styles_base["BodyText"], fontName="Helvetica-Bold", fontSize=8.5,
            leading=12, textColor=BRAND_GREEN,
        ),
        "Warning": ParagraphStyle(
            "Warning", parent=styles_base["BodyText"], fontName="Helvetica-Bold", fontSize=9,
            leading=13, textColor=WARNING, alignment=TA_CENTER,
        ),
        "Small": ParagraphStyle(
            "Small", parent=styles_base["BodyText"], fontSize=7.5, leading=10, textColor=MUTED,
        ),
    }

    story: list[Any] = [
        Spacer(1, 5 * mm),
        Paragraph("KoreNation Vault Declaration Certificate", styles["Title"]),
        Paragraph(
            f"Global Bank of Commerce Antigua · {vault['purpose'].replace('-', ' ').title()} Vault",
            styles["Subtitle"],
        ),
        status_banner(
            "DECLARATIVE / UNFUNDED / PENDING APPROVAL — this document does not evidence bank acceptance or funds.",
            styles,
        ),
        section_title("Vault identity", styles),
        facts_table(
            [
                ("Certificate ID", certificate_id),
                ("Vault ID", vault["vaultId"]),
                ("Purpose", vault["purpose"]),
                ("Tenant", tenant["displayName"]),
                ("Legal name", tenant["legalName"]),
                ("BIC", tenant["bic"]),
                ("Jurisdiction", tenant["jurisdiction"]),
                ("Platform posture", tenant["posture"]),
                ("Vault state", vault["state"]),
            ],
            styles,
        ),
        section_title("Currency allocation status", styles),
        currency_table(vault, styles),
        Spacer(1, 4 * mm),
        Paragraph(
            "Requested allocations are planning values only. Booked balances are the sole values eligible for financial reporting; all booked balances are zero.",
            styles["Body"],
        ),
        PageBreak(),
        Spacer(1, 5 * mm),
        Paragraph("Proposed Master-Vault Funding", styles["Title"]),
        section_title("Proposed master-vault pull-down", styles),
        facts_table(
            [
                ("Proposed source vault", PROPOSED_SOURCE_VAULT_ID),
                ("Source verification", PROPOSED_SOURCE_STATUS),
                ("Transfer state", "PROPOSED — NOT SUBMITTED OR UNVERIFIED"),
            ],
            styles,
        ),
        Spacer(1, 3 * mm),
        proposal_table(vault),
        PageBreak(),
        Spacer(1, 5 * mm),
        Paragraph("Bank-Side Acknowledgement Status Certificate", styles["Title"]),
        Paragraph(
            "Global Bank of Commerce, Ltd. · BIC GBCLAGAG",
            styles["Subtitle"],
        ),
        status_banner("BANK ACKNOWLEDGEMENT NOT RECEIVED — NOT BANK-ISSUED OR BANK-SIGNED", styles),
        section_title("Bank-side evidence status", styles),
        facts_table(
            [
                ("Onboarding agreement", tenant["relationship"]["bankOnboardingAgreement"]),
                ("Bank credentials", tenant["relationship"]["bankCredentials"]),
                ("Settlement authority", tenant["relationship"]["settlementAuthority"]),
                ("Funding evidence", vault["fundingEvidence"]),
                ("Vault paired", str(vault["paired"]).upper()),
                ("Vault mirrored", str(vault["mirrored"]).upper()),
                ("Shared BIN agreement", tenant["relationship"]["sharedBinAgreement"]),
            ],
            styles,
        ),
        section_title("Required bank acknowledgement", styles),
        Paragraph(
            "A valid bank-side certificate must be issued or countersigned by an authorized Global Bank of Commerce representative and must identify the bank account or custody record, value date, currencies, opening-balance evidence, and bank reference. None of those records are present in the approved source contract.",
            styles["Body"],
        ),
        section_title("Activation controls", styles),
        facts_table(
            [
                ("Financial execution", "DISABLED"),
                ("Vault funding", "PENDING MAKER-CHECKER APPROVAL"),
                ("Rail/corridor activation", "DISABLED"),
                ("Autonomous minting", "DISABLED"),
                ("KoreOne issuing", "PENDING EXTERNAL PROGRAM APPROVAL"),
            ],
            styles,
        ),
        PageBreak(),
        Spacer(1, 5 * mm),
        Paragraph("Vault Summary & Verification Record", styles["Title"]),
        section_title("Operational summary", styles),
        facts_table(
            [
                ("Production host", tenant["hosts"]["production"]),
                ("Sandbox host", tenant["hosts"]["sandbox"]),
                ("Sandbox authority", "NON-SETTLING"),
                ("Bank orchestrator", tenant["workloads"]["bankOrchestrator"]["state"]),
                ("RunVault", tenant["workloads"]["runVault"]["state"]),
                ("Edge server", tenant["workloads"]["edgeServer"]["state"]),
                ("M0-M4 calculator", tenant["monetaryReporting"]["calculator"]),
            ],
            styles,
        ),
        section_title("Integrity and provenance", styles),
        facts_table(
            [
                ("Generated UTC", generated_at),
                ("Source", source),
                ("Source SHA-256", source_sha256),
                ("Vault evidence SHA-256", vault_hash),
                ("Cryptographic signature", "NOT PRESENT"),
                ("Bank countersignature", "NOT PRESENT"),
                ("Ledger anchor", "NOT PRESENT"),
            ],
            styles,
        ),
        Spacer(1, 5 * mm),
        Paragraph(
            "Verification rule: compare this certificate's sidecar SHA-256 with the generated manifest, then compare the source and vault evidence hashes with the approved tenant contract. A matching hash proves document integrity only; it does not prove bank acceptance or funding.",
            styles["Small"],
        ),
        PageBreak(),
        Spacer(1, 5 * mm),
        Paragraph("Owner Acceptance & Pull-Down Instruction", styles["Title"]),
        Paragraph(
            f"Proposal for {vault['vaultId']} from {PROPOSED_SOURCE_VAULT_ID}",
            styles["Subtitle"],
        ),
        status_banner(
            "OWNER SIGNATURE AUTHORIZES TREASURY REVIEW AND INSTRUCTION PREPARATION ONLY — IT DOES NOT MOVE FUNDS.",
            styles,
        ),
        section_title("Proposed instruction", styles),
        proposal_table(vault),
        Spacer(1, 4 * mm),
        facts_table(
            [
                ("Source vault", PROPOSED_SOURCE_VAULT_ID),
                ("Source status", PROPOSED_SOURCE_STATUS),
                ("Destination vault", vault["vaultId"]),
                ("Instruction status", "PENDING OWNER ACCEPTANCE"),
                ("Execution status", "NOT EXECUTED"),
                ("Funding evidence", "ABSENT"),
            ],
            styles,
        ),
        section_title("Owner declarations", styles),
        Paragraph(
            "By signing below, the owner confirms the requested currencies and amounts and asks an authorized treasury operator to verify the source vault, available balances, ownership mandate, AML/KYC/sanctions controls, currency pockets, approval envelope, PNR state and bank execution window. The owner understands that projected balances are not booked or spendable until reconciled bank and ledger receipts exist.",
            styles["Body"],
        ),
        PageBreak(),
        Spacer(1, 5 * mm),
        Paragraph("Owner Acceptance Record", styles["Title"]),
        Paragraph(
            f"Destination vault: {vault['vaultId']} · Proposed source: {PROPOSED_SOURCE_VAULT_ID}",
            styles["Subtitle"],
        ),
        Spacer(1, 5 * mm),
        facts_table(
            [
                ("Owner legal name", "____________________________________________"),
                ("Owner role / authority", "____________________________________________"),
                ("Owner identifier", "____________________________________________"),
                ("Signature", "____________________________________________"),
                ("Signed UTC", "____________________________________________"),
                ("Bank acceptance reference", "____________________________________________"),
                ("Treasury correlation ID", "____________________________________________"),
            ],
            styles,
        ),
        Spacer(1, 5 * mm),
        Paragraph(
            "After acceptance, submit this page with source-balance evidence and the bank acceptance reference to the governed treasury funding process. Do not manually alter booked balances.",
            styles["Small"],
        ),
    ]

    output.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=27 * mm, bottomMargin=22 * mm, title=f"KoreNation {vault['vaultId']} Certificate",
        author="KoreNation / KoreNet", subject="Declarative vault certificate and bank acknowledgement status",
    )
    doc.build(
        story,
        onFirstPage=lambda canvas, current_doc: draw_page(canvas, current_doc, certificate_id),
        onLaterPages=lambda canvas, current_doc: draw_page(canvas, current_doc, certificate_id),
    )
    pdf_hash = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".pdf.sha256").write_text(f"{pdf_hash}  {output.name}\n", encoding="ascii")
    return {
        "certificateId": certificate_id,
        "vaultId": vault["vaultId"],
        "purpose": vault["purpose"],
        "pdf": output.name,
        "pdfSha256": pdf_hash,
        "vaultEvidenceSha256": vault_hash,
        "bookedBalances": vault["bookedBalances"],
        "requestedOpeningBalances": vault["requestedOpeningBalances"],
        "proposedSourceVaultId": PROPOSED_SOURCE_VAULT_ID,
        "proposedSourceStatus": PROPOSED_SOURCE_STATUS,
        "projectedBalances": {
            currency: str(
                Decimal(str(vault["bookedBalances"][currency]))
                + Decimal(str(vault["requestedOpeningBalances"][currency]))
            )
            for currency in CURRENCIES
        },
        "ownerAcceptanceStatus": "PENDING_SIGNATURE",
        "pullDownExecuted": False,
        "bankAcknowledged": False,
        "funded": False,
    }


def verify_outputs(
    output: Path,
    manifest: dict[str, Any],
    manifest_path: Path,
    proposal_path: Path,
) -> None:
    from pypdf import PdfReader

    required_text = (
        "KoreNation Vault Declaration Certificate",
        "Bank-Side Acknowledgement Status",
        "Certificate",
        "Vault Summary & Verification Record",
        "Owner Acceptance & Pull-Down Instruction",
        "Owner Acceptance Record",
        PROPOSED_SOURCE_VAULT_ID,
        "Projected after posting",
        "PENDING OWNER ACCEPTANCE",
        "BANK ACKNOWLEDGEMENT NOT RECEIVED",
        "Booked balance",
    )
    pdf_paths = sorted(output.glob("*.pdf"))
    if len(pdf_paths) != 7 or manifest["certificateCount"] != 7:
        raise ValueError("Certificate pack must contain exactly seven PDFs")
    for pdf_path in pdf_paths:
        reader = PdfReader(str(pdf_path))
        if len(reader.pages) != 6:
            raise ValueError(f"{pdf_path.name} must contain exactly six pages")
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        missing = [phrase for phrase in required_text if phrase not in text]
        if missing:
            raise ValueError(f"{pdf_path.name} is missing required text: {missing}")
        expected_hash = pdf_path.with_suffix(".pdf.sha256").read_text().split()[0]
        actual_hash = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        if expected_hash != actual_hash:
            raise ValueError(f"{pdf_path.name} hash verification failed")
    expected_manifest_hash = manifest_path.with_suffix(".json.sha256").read_text().split()[0]
    actual_manifest_hash = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    if expected_manifest_hash != actual_manifest_hash:
        raise ValueError("Manifest hash verification failed")
    proposal = json.loads(proposal_path.read_text(encoding="utf-8"))
    if proposal["executionEnabled"] or proposal["pullDownExecuted"]:
        raise ValueError("Owner proposal must remain non-executable")
    expected_proposal_hash = proposal_path.with_suffix(".json.sha256").read_text().split()[0]
    actual_proposal_hash = hashlib.sha256(proposal_path.read_bytes()).hexdigest()
    if expected_proposal_hash != actual_proposal_hash:
        raise ValueError("Owner proposal hash verification failed")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tenant", type=Path, default=TENANT_PATH)
    parser.add_argument("--source-ref", default=SOURCE_REF)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    tenant, source_bytes, source = load_source(args.tenant, args.source_ref)
    validate_tenant(tenant)
    generated_at = datetime.now(timezone.utc).isoformat()
    source_sha256 = hashlib.sha256(source_bytes).hexdigest()
    records = []
    for vault in tenant["vaults"]:
        filename = f"KoreNation_{vault['vaultId']}_Vault_Certificate.pdf"
        records.append(
            build_pdf(args.output / filename, tenant, vault, source, source_sha256, generated_at)
        )

    manifest = {
        "documentType": "KORENATION_GBC_ANTIGUA_VAULT_CERTIFICATE_PACK",
        "generatedAtUtc": generated_at,
        "source": source,
        "sourceSha256": source_sha256,
        "tenantId": tenant["tenantId"],
        "bank": tenant["legalName"],
        "bic": tenant["bic"],
        "certificateCount": len(records),
        "financialMutationPerformed": False,
        "bankAcknowledgementReceived": False,
        "proposedSourceVaultId": PROPOSED_SOURCE_VAULT_ID,
        "proposedSourceStatus": PROPOSED_SOURCE_STATUS,
        "ownerAcceptanceRequired": True,
        "pullDownExecuted": False,
        "certificates": records,
    }
    manifest_path = args.output / "KoreNation_GBC_Antigua_Vault_Certificate_Manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    manifest_hash = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    manifest_path.with_suffix(".json.sha256").write_text(
        f"{manifest_hash}  {manifest_path.name}\n", encoding="ascii"
    )
    proposal = {
        "documentType": "KORENATION_GBC_ANTIGUA_OWNER_FUNDING_PROPOSAL",
        "generatedAtUtc": generated_at,
        "tenantId": tenant["tenantId"],
        "bank": tenant["legalName"],
        "bic": tenant["bic"],
        "status": "PENDING_OWNER_ACCEPTANCE_AND_SOURCE_VERIFICATION",
        "proposedSourceVaultId": PROPOSED_SOURCE_VAULT_ID,
        "proposedSourceStatus": PROPOSED_SOURCE_STATUS,
        "currencyTotals": {
            currency: str(
                sum(
                    Decimal(str(record["requestedOpeningBalances"][currency]))
                    for record in records
                )
            )
            for currency in CURRENCIES
        },
        "crossCurrencyTotal": None,
        "crossCurrencyTotalReason": "Currencies are not combined without an approved valuation source and timestamp.",
        "vaultProposals": [
            {
                "vaultId": record["vaultId"],
                "purpose": record["purpose"],
                "currentBookedBalances": record["bookedBalances"],
                "proposedPullDown": record["requestedOpeningBalances"],
                "projectedBalances": record["projectedBalances"],
                "certificate": record["pdf"],
                "certificateSha256": record["pdfSha256"],
            }
            for record in records
        ],
        "ownerAcceptance": {
            "ownerLegalName": None,
            "ownerRoleOrAuthority": None,
            "ownerIdentifier": None,
            "acceptedAtUtc": None,
            "signatureReference": None,
            "sourceVaultVerificationAcknowledged": False,
            "sourceOfFundsReference": None,
            "makerIdentity": None,
            "checkerIdentity": None,
            "bankAcceptanceReference": None,
            "treasuryCorrelationId": None,
        },
        "acceptanceEffect": "TREASURY_REVIEW_AND_INSTRUCTION_PREPARATION_ONLY",
        "executionEnabled": False,
        "pullDownExecuted": False,
        "financialMutationPerformed": False,
    }
    proposal_path = args.output / "KoreNation_GBC_Antigua_Owner_Funding_Proposal.json"
    proposal_path.write_text(json.dumps(proposal, indent=2) + "\n", encoding="utf-8")
    proposal_hash = hashlib.sha256(proposal_path.read_bytes()).hexdigest()
    proposal_path.with_suffix(".json.sha256").write_text(
        f"{proposal_hash}  {proposal_path.name}\n", encoding="ascii"
    )
    verify_outputs(args.output, manifest, manifest_path, proposal_path)
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())