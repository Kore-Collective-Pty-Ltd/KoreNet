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
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

GENERATED_AT = "2026-09-03T04:30:00Z"
COMPANY = "Kore Collective Pty Ltd"
CLASSIFICATION = "CONFIDENTIAL - BANK ONBOARDING"
MERGED_SOURCE = "2d26e7bfe21f1e8feec9bc200860429f040c6fa9"
LIVE_PORTAL_IMAGE = (
    "sha256:ad2a2bf22c1be1275c60e620211a59573c0c591b364f4f88d9a51d13c8c557e3"
)
INGRESS_SOURCE = "b3cd27fbfd6aaf66c01a9d9ea1188076016f7a40"
INGRESS_RUNBOOK = "RB-EMIRATES-TENANT-INGRESS-ROLLOUT-001"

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
    canvas.drawString(
        18 * mm, 9 * mm, f"{CLASSIFICATION} | {bank['bankCode']} | {title}"
    )
    canvas.drawRightString(width - 18 * mm, 9 * mm, f"Page {document.page}")
    canvas.restoreState()


def _table(
    rows: list[list[Any]], styles: dict[str, ParagraphStyle], widths=None
) -> Table:
    rendered = [
        [Paragraph(_safe(cell), styles["body"]) for cell in row] for row in rows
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
    live_host_state = (
        "DNS resolves to 172.191.98.135; secure shared tenant portal is live and the host is "
        "explicitly owned by the korenet-portal ingress"
    )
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
        Paragraph("Verified implementation status", styles["h1"]),
        _table(
            [
                ["Fact", "Verified state on 3 September 2026"],
                ["Source", f"Merged to main as {MERGED_SOURCE}"],
                [
                    "Deployment",
                    "Existing korenet-portal in namespace korenet; no separate Emirates workload",
                ],
                ["Current image", LIVE_PORTAL_IMAGE],
                ["Tenant host", live_host_state],
                [
                    "Credential storage",
                    "Live invitation-gated encrypted storage on the Bound 10Gi RWX korenet-portal-data PVC; encryption key is referenced from kore-security-secrets",
                ],
                [
                    "Pre-login",
                    "No welcome-pack, rail, credential, or vault content is exposed; protected pages redirect to sign-in and pack enumeration returns 404",
                ],
                [
                    "Portal APIs",
                    f"Explicit NBD/EIB ingress ownership merged as {INGRESS_SOURCE} and deployed by governed runbook {INGRESS_RUNBOOK}; both hosts return HTTP 401 on protected portal APIs without redirect or disclosure",
                ],
                [
                    "Payment rails",
                    "Not active; PENDING_BANK_CREDENTIALS and bank certification required",
                ],
                [
                    "Vault linking",
                    "Not enabled for Emirates; this pack defines future maker-checker requirements only",
                ],
            ],
            styles,
            [43 * mm, 127 * mm],
        ),
    ]


def welcome_document(
    bank: dict[str, Any], defaults: dict[str, Any], styles
) -> list[Any]:
    story = _front(
        bank,
        "Welcome and Executive Overview",
        "A controlled onboarding workspace for bank credentials, payment-rail readiness, reconciliation pipelines, and sovereign-vault link requests.",
        styles,
    )
    story += [Paragraph("Scope", styles["h1"])]
    story += _bullets(
        [
            "Native host-routed tenants in the existing KoreNet portal; no duplicate edge workload.",
            "Credential intake uses the existing portal's tenant-scoped encrypted PVC store with its encryption key injected from Key Vault; values are never returned or logged.",
            "Payment rails remain disabled until bank credentials, network controls, and certification evidence pass.",
            "Vault linking is not enabled yet; any future implementation must require maker-checker approval and avoid funding or ledger mutation as a side effect.",
            "Statement ingestion, reconciliation, exception routing, and settlement-confirmation visibility are planned pipeline capabilities.",
        ],
        styles,
    )
    story.append(
        KeepTogether(
            [Paragraph("Governance posture", styles["h1"])]
            + _bullets(
                [
                    f"Regulator: {defaults['regulator']}; jurisdiction: {defaults['jurisdiction']}.",
                    "Sandbox and production credentials, networks, data, and approvals must remain separated.",
                    "Every production transition requires bank acceptance, evidence, rollback, and governed infrastructure rollout.",
                    "Operational payment approval remains an authenticated human RBAC and maker-checker workflow.",
                ],
                styles,
            )
        )
    )
    return story


def onboarding_document(
    bank: dict[str, Any], defaults: dict[str, Any], styles
) -> list[Any]:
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
                [
                    "Sandbox",
                    "Bank to KoreNet",
                    "PENDING_BANK_INPUT",
                    "443",
                    "PENDING_BANK_INPUT",
                ],
                [
                    "Production",
                    "Bank to KoreNet",
                    "PENDING_BANK_INPUT",
                    "443",
                    "PENDING_BANK_INPUT",
                ],
                [
                    "Sandbox",
                    "KoreNet to bank",
                    "PENDING_BANK_INPUT",
                    "PENDING",
                    "PENDING_BANK_INPUT",
                ],
                [
                    "Production",
                    "KoreNet to bank",
                    "PENDING_BANK_INPUT",
                    "PENDING",
                    "PENDING_BANK_INPUT",
                ],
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


def credentials_document(
    bank: dict[str, Any], _defaults: dict[str, Any], styles
) -> list[Any]:
    story = _front(
        bank,
        "Credential Intake and Rotation Guide",
        "Secure collection through the existing invitation-gated portal, encrypted tenant storage, validation, rotation, and revocation requirements.",
        styles,
    )
    story += [Paragraph("Upload procedure", styles["h1"])]
    story += _bullets(
        [
            f"After the merged portal revision is deployed and an invitation is issued, open https://{bank['host']}/intake.",
            "Authenticate through the approved tenant identity and connect from an allowlisted source network.",
            "Redeem the single-use tenant invitation token supplied through an independent security channel.",
            "Upload documents or deposit pasted credentials only inside the tenant-scoped intake session.",
            "Record the opaque credential ID, ciphertext hash, tenant audit event, and session identity.",
            "Credential values must never appear in screenshots, email, tickets, chat, or public welcome packs.",
        ],
        styles,
    )
    rows = [["Allowed credential name", "Required before rail activation"]]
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
            "Credentials are encrypted before storage in the live portal's tenant-scoped PVC; the encryption key is injected from kore-security-secrets.",
            "The existing portal accepts approved file types up to 10 MiB and pasted credentials up to 64 KiB.",
            "Audit records contain metadata, session identity, and ciphertext hash; tenant users cannot reveal deposited cleartext.",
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


def technical_document(
    bank: dict[str, Any], _defaults: dict[str, Any], styles
) -> list[Any]:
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
                ["GET", "/healthz", "Shared portal process liveness", "No"],
                ["GET", "/dashboard", "Host-scoped tenant readiness", "No"],
                ["GET", "/intake", "Invitation-gated tenant intake", "No"],
                [
                    "POST",
                    "/intake/login",
                    "Redeem single-use invitation",
                    "Session establishment",
                ],
                [
                    "POST",
                    "/intake/upload",
                    "Encrypted evidence or credential upload",
                    "Authenticated human intake",
                ],
                ["GET", "/documents", "Tenant-scoped onboarding PDF index", "No"],
                [
                    "POST",
                    "Future vault-link workflow",
                    "Not implemented; maker-checker required",
                    "Unavailable",
                ],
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
            "Credential ciphertext is backed by the live RWX PVC; its encryption key is supplied from Key Vault through the existing secret projection.",
            "Credential intake records session identity and ciphertext hash; future rail calls must carry correlation and idempotency identifiers.",
            "External payment submission is outside this portal and remains in the bank-certified payment workflow.",
            "Errors emit structured events without credentials, account numbers, or customer PII.",
        ],
        styles,
    )
    return story


def vault_document(
    bank: dict[str, Any], _defaults: dict[str, Any], styles
) -> list[Any]:
    story = _front(
        bank,
        "Sovereign Vault Linking Procedure",
        "Requirements for a future governed association of an existing KoreNet vault with a bank-validated account reference. This facility is not enabled for Emirates tenants.",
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
            "Current state: no Emirates vault-link submission endpoint is enabled in the shared portal.",
            "Future maker submits a link request through an approved workflow with a correlation ID.",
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


def deployment_document(
    bank: dict[str, Any], defaults: dict[str, Any], styles
) -> list[Any]:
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
            "The existing portal runs non-root with dropped Linux capabilities; its current manifest uses a writable root filesystem.",
            "No dedicated Emirates NetworkPolicy is deployed; bank CIDR and destination controls remain rollout prerequisites at the existing wildcard ingress and platform network layers.",
            f"Ingress host: {bank['host']} using the approved KoreNet wildcard certificate until dedicated certificate policy requires otherwise.",
        ],
        styles,
    )
    story += [Paragraph("Deployment sequence", styles["h1"])]
    story += _bullets(
        [
            "Confirm bank identity/BIC, sandbox contract, CIDRs, FQDNs, ports, and certificate chain.",
            "The existing portal's Key Vault-backed encryption-key reference and Bound tenant-intake PVC are deployed and verified.",
            "The reviewed immutable portal digest is deployed at two ready replicas with zero restarts at verification time.",
            "Issue tenant invitation tokens through the existing portal administration workflow; do not create a parallel upload-token service.",
            "Run client and server-side manifest validation, sandbox tests, security review, and rollback rehearsal.",
            "Apply DNS/ingress and workload through the governed production rollout; verify health and content by host.",
            "Keep payment rails disabled until bank certification and end-to-end reconciliation acceptance.",
        ],
        styles,
    )
    story += [Paragraph("Readiness and rollback", styles["h1"])]
    story += _bullets(
        [
            "Portal health confirms only the shared portal process; Emirates rail activation remains separately fail closed in the tenant catalog.",
            "Rollback restores the previous immutable image and ingress/config revision without changing bank credentials.",
            "Credential compromise triggers rail disablement and revocation, not image rollback alone.",
            "No operator may replace PENDING_* values with guesses to satisfy preflight.",
        ],
        styles,
    )
    return story


def security_document(
    bank: dict[str, Any], defaults: dict[str, Any], styles
) -> list[Any]:
    story = _front(
        bank,
        "Security, Compliance, and Acceptance Checklist",
        "Control evidence required before sandbox acceptance and production activation.",
        styles,
    )
    controls = [
        (
            "Identity",
            "Existing portal invitation/session identity; human RBAC; MFA; no shared operator account",
        ),
        (
            "Secrets",
            "Live encrypted tenant PVC; Key Vault-backed encryption key; no secret values in logs or responses",
        ),
        (
            "Network",
            "Approved CIDRs/FQDNs/ports and WAF/mTLS/TLS controls required before bank connectivity",
        ),
        (
            "Data",
            "UAE residency decision; encryption; retention; PII minimization; masked references",
        ),
        (
            "Payments",
            "Bank-certified rail; idempotency; maker-checker; sanctions/AML; reconciliation",
        ),
        (
            "Vaults",
            "Ownership evidence; distinct approvers; no direct funding or ledger mutation",
        ),
        (
            "Operations",
            "Health/SLA monitoring; EventBus errors; contacts; incident and rollback rehearsal",
        ),
        (
            "Evidence",
            "Correlation IDs; immutable image digest; test results; bank acceptance; approvals",
        ),
    ]
    story.append(
        _table(
            [["Control", "Required evidence"]] + [list(row) for row in controls],
            styles,
            [35 * mm, 135 * mm],
        )
    )
    story += [Paragraph("Acceptance disposition", styles["h1"])]
    story += _bullets(
        [
            "Current disposition: NOT READY FOR PRODUCTION.",
            "Source CIDR and outbound destination allowlists are pending bank input.",
            "BIC confirmation and rail certification are pending bank confirmation.",
            "Bank allowlists, invitation issuance, bank credentials, and rail certification remain incomplete.",
            "Production activation remains false until every blocker is independently verified.",
        ],
        styles,
    )
    return story


DOCUMENTS = [
    (
        "01-welcome-executive-overview",
        "Welcome and Executive Overview",
        welcome_document,
    ),
    (
        "02-onboarding-whitelisting",
        "Onboarding and Whitelisting Instructions",
        onboarding_document,
    ),
    (
        "03-credential-intake",
        "Credential Intake and Rotation Guide",
        credentials_document,
    ),
    (
        "04-technical-integration",
        "Technical Integration Specification",
        technical_document,
    ),
    ("05-sovereign-vault-linking", "Sovereign Vault Linking Procedure", vault_document),
    (
        "06-edge-deployment-operations",
        "Edge Deployment and Operations Guide",
        deployment_document,
    ),
    (
        "07-security-compliance-acceptance",
        "Security, Compliance, and Acceptance Checklist",
        security_document,
    ),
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
