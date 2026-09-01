from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import yaml
from pypdf import PdfReader, PdfWriter
from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

GENERATED_AT = "2026-09-01T00:00:00Z"
COMPANY = "Kore Collective Pty Ltd"
CLASSIFICATION = "CONFIDENTIAL - BANK ONBOARDING"

rl_config.invariant = 1


def _styles(bank_code: str) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    accent = colors.HexColor("#00664f" if bank_code == "EIB" else "#003366")
    return {
        "title": ParagraphStyle(
            "Title",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=29,
            textColor=accent,
            alignment=TA_LEFT,
            spaceAfter=12,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=11,
            leading=16,
            textColor=colors.HexColor("#3f4a44"),
            spaceAfter=14,
        ),
        "h1": ParagraphStyle(
            "Heading1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=16,
            leading=20,
            textColor=accent,
            spaceBefore=12,
            spaceAfter=7,
        ),
        "h2": ParagraphStyle(
            "Heading2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#202a25"),
            spaceBefore=8,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=9.2,
            leading=13.2,
            textColor=colors.HexColor("#202a25"),
            spaceAfter=6,
        ),
        "bullet": ParagraphStyle(
            "Bullet",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            leftIndent=12,
            firstLineIndent=-7,
            bulletIndent=3,
            spaceAfter=4,
        ),
        "small": ParagraphStyle(
            "Small",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=7.5,
            leading=10,
            textColor=colors.HexColor("#59645e"),
        ),
        "center": ParagraphStyle(
            "Center",
            parent=base["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=9,
            alignment=TA_CENTER,
        ),
    }


def _safe(value: Any) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _footer(canvas, document, *, bank: dict[str, Any], title: str) -> None:
    canvas.saveState()
    width, _height = A4
    canvas.setStrokeColor(colors.HexColor("#bd8d28"))
    canvas.setLineWidth(0.8)
    canvas.line(18 * mm, 14 * mm, width - 18 * mm, 14 * mm)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#59645e"))
    canvas.drawString(18 * mm, 9 * mm, f"{CLASSIFICATION} | {bank['bankCode']} | {title}")
    canvas.drawRightString(width - 18 * mm, 9 * mm, f"Page {document.page}")
    canvas.restoreState()


def _table(rows: list[list[Any]], styles: dict[str, ParagraphStyle], widths=None) -> Table:
    rendered = [
        [Paragraph(_safe(cell), styles["body"]) for cell in row]
        for row in rows
    ]
    table = Table(rendered, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e7ece7")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#15221c")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#b9c2ba")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def _bullets(items: Iterable[str], styles: dict[str, ParagraphStyle]):
    return [Paragraph(f"- {_safe(item)}", styles["bullet"]) for item in items]


def _front(bank: dict[str, Any], title: str, purpose: str, styles) -> list[Any]:
    return [
        Spacer(1, 14 * mm),
        Paragraph(_safe(bank["legalName"]), styles["title"]),
        Paragraph(_safe(title), styles["h1"]),
        Paragraph(_safe(purpose), styles["subtitle"]),
        _table(
            [
                ["Bank code", "BIC", "Portal", "Activation state"],
                [
                    bank["bankCode"],
                    f"{bank['bic']} (pending bank confirmation)",
                    bank["host"],
                    "PENDING_BANK_INPUT / productionEnabled=false",
                ],
            ],
            styles,
            [28 * mm, 43 * mm, 49 * mm, 50 * mm],
        ),
        Spacer(1, 7 * mm),
        Paragraph(
            "No account number, balance, credential, vault identifier, bank acceptance, or production activation is asserted by this document.",
            styles["body"],
        ),
    ]


def welcome_document(bank: dict[str, Any], defaults: dict[str, Any], styles) -> list[Any]:
    story = _front(
        bank,
        "Welcome and Executive Overview",
        "A controlled onboarding workspace for bank credentials, payment-rail readiness, reconciliation pipelines, and sovereign-vault link requests.",
        styles,
    )
    story += [Paragraph("Scope", styles["h1"])]
    story += _bullets(
        [
            "Dedicated tenant portal and edge workload with strict tenant identity.",
            "Credential intake uses the existing portal's tenant-scoped encrypted PVC store with its encryption key injected from Key Vault; values are never returned or logged.",
            "Payment rails remain disabled until bank credentials, network controls, and certification evidence pass.",
            "Vault links are requests only and require maker-checker approval; no funding or ledger mutation is performed by the portal.",
            "Statement ingestion, reconciliation, exception routing, and settlement-confirmation visibility are planned pipeline capabilities.",
        ],
        styles,
    )
    story += [Paragraph("Governance posture", styles["h1"])]
    story += _bullets(
        [
            f"Regulator: {defaults['regulator']}; jurisdiction: {defaults['jurisdiction']}.",
            "Sandbox and production credentials, networks, data, and approvals must remain separated.",
            "Every production transition requires bank acceptance, evidence, rollback, and governed infrastructure rollout.",
            "Operational payment approval remains an authenticated human RBAC and maker-checker workflow.",
        ],
        styles,
    )
    return story


def onboarding_document(bank: dict[str, Any], defaults: dict[str, Any], styles) -> list[Any]:
    story = _front(
        bank,
        "Onboarding and Whitelisting Instructions",
        "Inputs and controls required from the bank and KoreNet before connectivity can be activated.",
        styles,
    )
    story += [Paragraph("Bank identity and service ownership", styles["h1"])]
    story += _bullets(bank["requiredBankInputs"], styles)
    story += [Paragraph("Inbound allowlisting", styles["h1"])]
    story += _bullets(
        [
            "Provide separate sandbox and production public NAT CIDRs for API, credential-upload, webhook, and SFTP traffic.",
            "KoreNet must enforce supplied CIDRs at the edge WAF/ingress before credential upload is enabled.",
            "Bank security must approve TLS 1.3, mTLS subjects/SANs, issuing CAs, revocation endpoints, and rotation overlap.",
            f"Permit the tenant host {bank['host']} and confirm DNS CAA/proxy requirements.",
        ],
        styles,
    )
    story += [Paragraph("Outbound allowlisting", styles["h1"])]
    story += _bullets(
        [
            "Bank supplies exact API, OAuth, OCSP/CRL, SFTP, webhook, and DNS FQDNs with ports and TLS SNI names.",
            "Bank allowlists KoreNet production and sandbox egress NAT CIDRs delivered through the approved security channel.",
            "SFTP requires pinned host-key fingerprints and approved algorithms; password-only access is rejected.",
            "Webhook contracts must include signing, replay prevention, retry limits, idempotency, and source CIDRs.",
        ],
        styles,
    )
    story += [Paragraph("Whitelisting intake sheet", styles["h1"])]
    story.append(
        _table(
            [
                ["Environment", "Direction", "CIDR/FQDN", "Port", "Owner / evidence"],
                ["Sandbox", "Bank to KoreNet", "PENDING_BANK_INPUT", "443", "PENDING_BANK_INPUT"],
                ["Production", "Bank to KoreNet", "PENDING_BANK_INPUT", "443", "PENDING_BANK_INPUT"],
                ["Sandbox", "KoreNet to bank", "PENDING_BANK_INPUT", "PENDING", "PENDING_BANK_INPUT"],
                ["Production", "KoreNet to bank", "PENDING_BANK_INPUT", "PENDING", "PENDING_BANK_INPUT"],
            ],
            styles,
            [25 * mm, 35 * mm, 48 * mm, 18 * mm, 48 * mm],
        )
    )
    story += [Paragraph("Completion gate", styles["h1"])]
    story += _bullets(
        [
            "No placeholder, wildcard CIDR, unverified endpoint, or shared credential may pass production preflight.",
            "The bank and KoreNet security owners independently approve the completed matrix.",
            "A connectivity test proves the observed source/egress addresses match the approved values.",
        ],
        styles,
    )
    return story


def credentials_document(bank: dict[str, Any], _defaults: dict[str, Any], styles) -> list[Any]:
    story = _front(
        bank,
        "Credential Intake and Rotation Guide",
        "Secure collection, Key Vault storage, validation, rotation, and revocation requirements.",
        styles,
    )
    story += [Paragraph("Upload procedure", styles["h1"])]
    story += _bullets(
        [
            f"Open https://{bank['host']} and select Credentials.",
            "Authenticate through the approved tenant identity and connect from an allowlisted source network.",
            "Obtain the one-time upload token through an independent security channel.",
            f"Enter exactly: CONFIRM {bank['bankCode']} CREDENTIAL UPLOAD.",
            "Upload one allowlisted credential at a time and record the returned correlation ID.",
            "Verify status shows configured by secret name only; values must never appear in screenshots, email, tickets, or chat.",
        ],
        styles,
    )
    rows = [["Allowed Key Vault secret name", "Required before rail activation"]]
    required_suffixes = {
        "CLIENT-ID",
        "CLIENT-SECRET",
        "API-KEY",
        "API-BASE-URL",
        "OAUTH-TOKEN-URL",
        "MTLS-CLIENT-CERT",
        "MTLS-CLIENT-KEY",
        "MTLS-CA-BUNDLE",
    }
    for name in bank["credentialAllowlist"]:
        suffix = name.removeprefix(f"{bank['bankCode']}-")
        rows.append([name, "Yes" if suffix in required_suffixes else "Conditional"])
    story.append(_table(rows, styles, [100 * mm, 70 * mm]))
    story += [Paragraph("Storage and access controls", styles["h1"])]
    story += _bullets(
        [
            "Secrets are encrypted before storage in the existing portal's tenant-scoped PVC; the encryption key is injected from Key Vault.",
            "Unknown names and values larger than 24 KiB are rejected.",
            "Logs and responses contain only secret names, operator hash, timestamp, and correlation ID.",
            "Tenant folder isolation, invitation sessions, and append-only audit metadata separate the two banks within the existing portal workload.",
            "Private keys are non-exportable where bank infrastructure supports managed certificate issuance.",
        ],
        styles,
    )
    story += [Paragraph("Rotation and revocation", styles["h1"])]
    story += _bullets(
        [
            "Rotate API/OAuth secrets at least every 90 days or at the bank's shorter interval.",
            "Rotate certificates before the bank-defined renewal threshold with an approved overlap window.",
            "Emergency revocation disables the affected rail, revokes the credential at source, rotates Key Vault, and records incident evidence.",
            "Production and sandbox credentials must never be interchangeable.",
        ],
        styles,
    )
    return story


def technical_document(bank: dict[str, Any], _defaults: dict[str, Any], styles) -> list[Any]:
    story = _front(
        bank,
        "Technical Integration Specification",
        "Tenant architecture, API surface, payment rails, pipelines, transport security, and observability contract.",
        styles,
    )
    story += [Paragraph("Portal API", styles["h1"])]
    story.append(
        _table(
            [
                ["Method", "Path", "Purpose", "State-changing"],
                ["GET", "/health", "Process liveness", "No"],
                ["GET", "/readyz", "Credential-intake and rail readiness", "No"],
                ["GET", "/api/v1/integration", "Tenant, rail, and pipeline contract", "No"],
                ["GET", "/api/v1/credentials/status", "Secret-name status only", "No"],
                ["POST", "/api/v1/credentials", "Allowlisted Key Vault write", "Yes - authenticated human intake"],
                ["POST", "/api/v1/vault-links", "Maker-checker link request", "Proposal only"],
            ],
            styles,
            [19 * mm, 48 * mm, 63 * mm, 42 * mm],
        )
    )
    story += [Paragraph("Payment rails", styles["h1"])]
    story.append(
        _table(
            [["Rail", "Current state"]]
            + [[rail["name"], rail["state"]] for rail in bank["rails"]],
            styles,
            [85 * mm, 85 * mm],
        )
    )
    story += [Paragraph("Pipelines", styles["h1"])]
    story += _bullets(bank["pipelines"], styles)
    story += [Paragraph("Transport contract", styles["h1"])]
    story += _bullets(
        [
            "TLS 1.3; bank API traffic requires mTLS and certificate revocation validation.",
            "OAuth client credentials and bank API keys remain Key Vault-backed.",
            "All requests carry correlation and idempotency identifiers; retries must not duplicate financial instructions.",
            "External payment submission is outside this portal and remains in the bank-certified payment workflow.",
            "Errors emit structured events without credentials, account numbers, or customer PII.",
        ],
        styles,
    )
    return story


def vault_document(bank: dict[str, Any], _defaults: dict[str, Any], styles) -> list[Any]:
    story = _front(
        bank,
        "Sovereign Vault Linking Procedure",
        "Governed association of an existing KoreNet vault with a bank-validated account reference.",
        styles,
    )
    story += [Paragraph("Required evidence", styles["h1"])]
    story += _bullets(
        [
            "Existing vault ID and owner KoreID; this workflow does not create a vault.",
            "Masked bank account reference and currency; never place full account credentials in the evidence field.",
            "Bank account ownership and signing-authority evidence reference.",
            "Maker and checker identities belonging to two distinct authorized people.",
            "Bank confirmation of account status and permitted settlement purpose.",
        ],
        styles,
    )
    story += [Paragraph("Workflow", styles["h1"])]
    story += _bullets(
        [
            "Maker submits the link request from the tenant portal with a correlation ID.",
            "Platform validates tenant, bank code, currency, vault ownership, and duplicate/idempotency state.",
            "Checker independently reviews evidence and accepts or rejects the request.",
            "A successful link becomes visible for reconciliation; no balance or ledger entry is created by linking.",
            "Funding and payment instructions remain separate authenticated workflows with their own delegated authority.",
        ],
        styles,
    )
    story += [Paragraph("Prohibited behavior", styles["h1"])]
    story += _bullets(
        [
            "No self-approval, shared approver identity, fabricated vault ID, or unverified account ownership.",
            "No direct funding, balance creation, ledger mutation, payment replay, or settlement claim.",
            "No production link while the tenant activation gate or bank rail certification is incomplete.",
        ],
        styles,
    )
    return story


def deployment_document(bank: dict[str, Any], defaults: dict[str, Any], styles) -> list[Any]:
    story = _front(
        bank,
        "Edge Deployment and Operations Guide",
        "AKS workload topology, health, scaling, network policy, monitoring, rollback, and activation sequence.",
        styles,
    )
    story += [Paragraph("Workload topology", styles["h1"])]
    story += _bullets(
        [
            f"Existing service: {bank['serviceName']} in namespace korenet; no duplicate bank deployment is created.",
            "The existing two-replica portal deployment remains the shared host-based tenant runtime.",
            "Non-root process, read-only root filesystem, dropped Linux capabilities, RuntimeDefault seccomp.",
            "Default-deny NetworkPolicy with ingress-controller access, DNS, and TCP/443 egress only.",
            f"Ingress host: {bank['host']} using the approved KoreNet wildcard certificate until dedicated certificate policy requires otherwise.",
        ],
        styles,
    )
    story += [Paragraph("Deployment sequence", styles["h1"])]
    story += _bullets(
        [
            "Confirm bank identity/BIC, sandbox contract, CIDRs, FQDNs, ports, and certificate chain.",
            "Verify the existing portal's Key Vault-backed encryption key and tenant-intake PVC before rollout.",
            "Build an immutable image from a reviewed main-branch commit; record the digest.",
            "Resolve the maker-checker vault workflow endpoint and bootstrap upload token through independent channels.",
            "Run client and server-side manifest validation, sandbox tests, security review, and rollback rehearsal.",
            "Apply DNS/ingress and workload through the governed production rollout; verify health and content by host.",
            "Keep payment rails disabled until bank certification and end-to-end reconciliation acceptance.",
        ],
        styles,
    )
    story += [Paragraph("Readiness and rollback", styles["h1"])]
    story += _bullets(
        [
            "Portal readiness confirms credential intake is available; bankRailsReady is a separate fail-closed signal.",
            "Rollback restores the previous immutable image and ingress/config revision without changing bank credentials.",
            "Credential compromise triggers rail disablement and revocation, not image rollback alone.",
            "No operator may replace PENDING_* values with guesses to satisfy preflight.",
        ],
        styles,
    )
    return story


def security_document(bank: dict[str, Any], defaults: dict[str, Any], styles) -> list[Any]:
    story = _front(
        bank,
        "Security, Compliance, and Acceptance Checklist",
        "Control evidence required before sandbox acceptance and production activation.",
        styles,
    )
    controls = [
        ("Identity", "Dedicated workload identity; human RBAC; MFA; no shared operator account"),
        ("Secrets", "Key Vault only; allowlisted names; no secret values in logs or responses"),
        ("Network", "Approved CIDRs/FQDNs/ports; WAF; default deny; mTLS; TLS 1.3"),
        ("Data", "UAE residency decision; encryption; retention; PII minimization; masked references"),
        ("Payments", "Bank-certified rail; idempotency; maker-checker; sanctions/AML; reconciliation"),
        ("Vaults", "Ownership evidence; distinct approvers; no direct funding or ledger mutation"),
        ("Operations", "Health/SLA monitoring; EventBus errors; contacts; incident and rollback rehearsal"),
        ("Evidence", "Correlation IDs; immutable image digest; test results; bank acceptance; approvals"),
    ]
    story.append(_table([["Control", "Required evidence"]] + [list(row) for row in controls], styles, [35 * mm, 135 * mm]))
    story += [Paragraph("Acceptance disposition", styles["h1"])]
    story += _bullets(
        [
            "Current disposition: NOT READY FOR PRODUCTION.",
            "Source CIDR and outbound destination allowlists are pending bank input.",
            "BIC confirmation and rail certification are pending bank confirmation.",
            "Workload identity IDs, immutable image tag, workflow endpoint, and bootstrap tokens are unresolved live inputs.",
            "Production activation remains false until every blocker is independently verified.",
        ],
        styles,
    )
    return story


DOCUMENTS = [
    ("01-welcome-executive-overview", "Welcome and Executive Overview", welcome_document),
    ("02-onboarding-whitelisting", "Onboarding and Whitelisting Instructions", onboarding_document),
    ("03-credential-intake", "Credential Intake and Rotation Guide", credentials_document),
    ("04-technical-integration", "Technical Integration Specification", technical_document),
    ("05-sovereign-vault-linking", "Sovereign Vault Linking Procedure", vault_document),
    ("06-edge-deployment-operations", "Edge Deployment and Operations Guide", deployment_document),
    ("07-security-compliance-acceptance", "Security, Compliance, and Acceptance Checklist", security_document),
]


def build_pdf(path: Path, bank: dict[str, Any], title: str, story: list[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=f"{bank['legalName']} - {title}",
        author=COMPANY,
        subject=CLASSIFICATION,
    )
    footer = lambda canvas, document: _footer(canvas, document, bank=bank, title=title)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def combine_pdfs(paths: list[Path], output: Path, bank: dict[str, Any]) -> None:
    writer = PdfWriter()
    for path in paths:
        reader = PdfReader(str(path))
        for page in reader.pages:
            writer.add_page(page)
    writer.add_metadata(
        {
            "/Title": f"{bank['legalName']} - Complete KoreNet Welcome Pack",
            "/Author": COMPANY,
            "/Subject": CLASSIFICATION,
            "/CreationDate": "D:20260901000000Z",
        }
    )
    with output.open("wb") as stream:
        writer.write(stream)


def generate(repo_root: Path) -> dict[str, Any]:
    catalog_path = repo_root / "config" / "banks" / "emirates-banks.yaml"
    catalog = yaml.safe_load(catalog_path.read_text(encoding="utf-8"))
    defaults = catalog["spec"]["defaults"]
    manifest: dict[str, Any] = {"generatedAt": GENERATED_AT, "banks": []}

    for bank in catalog["spec"]["tenants"]:
        styles = _styles(bank["bankCode"])
        output_dir = repo_root / "welcome-packs" / bank["tenantSlug"] / "pdf"
        generated: list[Path] = []
        for filename, title, factory in DOCUMENTS:
            output = output_dir / f"{filename}.pdf"
            build_pdf(output, bank, title, factory(bank, defaults, styles))
            generated.append(output)
        combined = output_dir / f"{bank['tenantSlug']}-complete-welcome-pack.pdf"
        combine_pdfs(generated, combined, bank)
        generated.append(combined)
        files = []
        for path in generated:
            payload = path.read_bytes()
            files.append(
                {
                    "path": path.relative_to(repo_root).as_posix(),
                    "sha256": hashlib.sha256(payload).hexdigest(),
                    "bytes": len(payload),
                    "pages": len(PdfReader(str(path)).pages),
                }
            )
        manifest["banks"].append({"bankCode": bank["bankCode"], "files": files})

    manifest_path = repo_root / "welcome-packs" / "emirates-pdf-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    manifest = generate(args.repo_root.resolve())
    total = sum(len(bank["files"]) for bank in manifest["banks"])
    print(f"Generated {total} PDFs for {len(manifest['banks'])} bank tenants")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())