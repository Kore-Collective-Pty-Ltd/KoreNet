from __future__ import annotations

import shutil
import zipfile
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "reports" / "sa-bank-edge-responsible-entity-pack-2026-08-09"
LETTERHEAD = ROOT / "assets" / "Kore_Collective_Template_Unprotected.docx"
PAYSLIP = (
    ROOT / "services" / "crm-portal" / "assets" / "templates" / "Payslip_Template.docx"
)
REPORT_DATE = "9 August 2026"
REPLY_DATE = "within 24 hours of receipt"
REGISTRATION = "2020/118214/07"

BANKS = {
    "Standard Bank": {
        "slug": "standard-bank",
        "bic": "SBZAZAJJ",
        "gateway": "standardbank.edge.korenet.cloud",
        "namespace": "bank-sbzazajj",
        "tls": "standardbank-edge-tls",
        "role": "edge-standard-bank-observer",
    },
    "ABSA": {
        "slug": "absa",
        "bic": "ABSAZAJJ",
        "gateway": "absa.edge.korenet.cloud",
        "namespace": "bank-absazajj",
        "tls": "absa-edge-tls",
        "role": "edge-absa-observer",
    },
    "First National Bank": {
        "slug": "fnb",
        "bic": "FIRNZAJJ",
        "gateway": "fnb.edge.korenet.cloud",
        "namespace": "bank-firnzajj",
        "tls": "fnb-edge-tls",
        "role": "edge-fnb-observer",
    },
    "Capitec Bank": {
        "slug": "capitec",
        "bic": "CABLZAJJ",
        "gateway": "capitec.edge.korenet.cloud",
        "namespace": "bank-cablzajj",
        "tls": "capitec-edge-tls",
        "role": "edge-capitec-observer",
    },
    "Investec Bank": {
        "slug": "investec",
        "bic": "IVESZAJJ",
        "gateway": "investec.edge.korenet.cloud",
        "namespace": "bank-iveszajj",
        "tls": "investec-edge-tls",
        "role": "edge-investec-observer",
    },
    "Nedbank": {
        "slug": "nedbank",
        "bic": "NEDSZAJJ",
        "gateway": "nedbank.edge.korenet.cloud",
        "namespace": "bank-nedszajj",
        "tls": "nedbank-edge-tls",
        "role": "edge-nedbank-observer",
    },
    "Bidvest Bank": {
        "slug": "bidvest",
        "bic": "BIDBZAJJ",
        "gateway": "bidvest.edge.korenet.cloud",
        "namespace": "bank-bidbzajj",
        "tls": "bidvest-edge-tls",
        "role": "edge-bidvest-observer",
    },
}

SOURCES = [
    "config/runbooks/RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml",
    "docs/bank-onboarding/STANDARD_BANK_OPS_REQUIREMENTS_FOR_PHEMELO_2026-08-08.md",
    "docs/bank-onboarding/STANDARD_BANK_SFTP_MODULE_CONFIGURATION_2026-08-08.md",
    "docs/banking-rails/standard-bank-settlement-provisioning.md",
]


def prepare(template: Path) -> Document:
    document = Document(template)
    for section in document.sections:
        section.top_margin = Inches(1.35)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)
    normal = document.styles["Normal"]
    normal.font.name = "Aptos"
    normal.font.size = Pt(9)
    normal.paragraph_format.space_after = Pt(5)
    return document


def title(document: Document, text: str, subtitle: str | None = None) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    run.bold = True
    run.font.size = Pt(17)
    if subtitle:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(subtitle)
        run.italic = True
        run.font.size = Pt(10)


def heading(document: Document, text: str) -> None:
    paragraph = document.add_paragraph()
    run = paragraph.add_run(text)
    run.bold = True
    run.font.size = Pt(11)


def bullet(document: Document, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.left_indent = Inches(0.2)
    paragraph.paragraph_format.first_line_indent = Inches(-0.15)
    paragraph.add_run(f"• {text}")


def numbered(document: Document, text: str) -> None:
    count = getattr(document, "_kore_number", 0) + 1
    setattr(document, "_kore_number", count)
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.left_indent = Inches(0.25)
    paragraph.paragraph_format.first_line_indent = Inches(-0.2)
    paragraph.add_run(f"{count}. {text}")


def add_metadata(document: Document, recipient: str, subject: str) -> None:
    table = document.add_table(rows=4, cols=2)
    table.style = "Table Grid"
    values = [
        ("Date", REPORT_DATE),
        ("From", f"Kore Collective Pty Ltd (Registration {REGISTRATION})"),
        ("To", recipient),
        ("Subject", subject),
    ]
    for row, (key, value) in zip(table.rows, values):
        row.cells[0].text = key
        row.cells[1].text = value


def add_ingestion_notice(document: Document, gateway: str | None = None) -> None:
    heading(document, "Secure ingestion and correspondence address")
    document.add_paragraph(
        "No mutually approved live credential/document ingestion URL is recorded in the approved evidence. "
        "Please nominate your authorized secure exchange channel and named owner in writing. KoreNet will "
        "return its endpoint, certificate/public-key information and source-IP details only through the mutually "
        "authenticated onboarding process. Do not transmit passwords, API secrets, private keys, token seeds, "
        "PGP private keys or complete private certificates by ordinary email, chat, or as attachments to this letter."
    )
    if gateway:
        document.add_paragraph(
            f"Planned operational gateway hostname: {gateway}. This hostname is not an approved credential "
            "ingestion address and must not be used to transmit onboarding secrets."
        )


def add_funds_ack(document: Document) -> None:
    heading(document, "Acknowledgement of funds and bank-held positions")
    document.add_paragraph(
        "Where the bank identifies funds, credits, debits, holds, blocked balances, pending entries or returned "
        "items relevant to Kore Collective or an in-scope account, please provide a bank-originated system-of-record "
        "acknowledgement. This request is for evidence and reconciliation only; it is not an instruction to move, "
        "release, transfer, settle, reverse or earmark funds."
    )
    for item in [
        "Masked account identifier and legal account owner.",
        "Exact amount, currency, debit/credit indicator and balance/status type.",
        "Booking date/time, value date/time and source time zone.",
        "Immutable external bank reference, statement-entry identifier and, where applicable, UETR/end-to-end ID.",
        "Current state using the bank's defined vocabulary: received, validated, accepted, processing, posted, rejected, returned, reversed or cancelled.",
        "Any hold, restriction, compliance review, charge, return reason or release condition.",
        "Authorized bank official name, role, system-of-record ticket/reference and timestamp.",
    ]:
        bullet(document, item)
    document.add_paragraph(
        "HTTP 2xx, file presence, a KoreNet-generated receipt, a UETR alone or a synthetic/local ledger row is not "
        "bank acknowledgement. Settlement evidence requires a genuine external settlement reference and bank-originated "
        "confirmation such as MT910, camt.054 or pacs.002 ACSC, as applicable."
    )


def add_response(document: Document) -> None:
    heading(document, "Response and escalation window")
    document.add_paragraph(
        f"Please acknowledge receipt and nominate the responsible business, technical, security and operations owners "
        f"{REPLY_DATE}. This is KoreNet's urgent coordination window, not a statutory deadline. "
        "Provide the available remedy or resolution within 24–48 hours of acknowledgement. If complete resolution "
        "is not possible in that period, provide a dated remediation plan, dependencies and target delivery dates."
    )


def add_salary_non_retaliation(document: Document) -> None:
    heading(document, "Salary, employee and non-retaliation boundary")
    document.add_paragraph(
        "A bank's delay, missing credential, missing acknowledgement, onboarding failure or failure to meet this "
        "response window is not authority for KoreNet, an agent, a bank integration or any technical operator to "
        "revoke, withhold, delay, redirect, offset or condition a person's salary or other entitlement. This notice "
        "does not change employment obligations and does not create a payment hold. Any salary decision requires "
        "the lawful employer and authorized human process; any bank execution requires the bank's authorized channel "
        "and bank-originated evidence. KoreNet reports evidence and remains fail-closed on unsupported payment claims; "
        "it does not impose punitive consequences on employees for a bank-side integration failure."
    )


def add_signature_controls(document: Document) -> None:
    for section in document.sections:
        footer = section.footer
        paragraph = (
            footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        )
        paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        paragraph.text = "Initials: ____________________"
        paragraph.runs[0].font.size = Pt(8)

    heading(document, "Authorized human signature")
    document.add_paragraph(
        "This signature acknowledges and submits this correspondence only. It does not itself authorize a payment, "
        "settlement, credential transmission, bank mandate, account change or production activation."
    )
    table = document.add_table(rows=6, cols=2)
    table.style = "Table Grid"
    values = [
        ("Signature", "\n\n____________________________________________"),
        ("Full name", "Bryan Wayne Maiden"),
        ("Capacity", "____________________________________________"),
        ("Date signed", "____________________________________________"),
        ("Place signed", "____________________________________________"),
        ("Recipient / reference", "____________________________________________"),
    ]
    for row, (label, value) in zip(table.rows, values):
        row.cells[0].text = label
        row.cells[1].text = value


def bank_letter(name: str, data: dict[str, str]) -> Document:
    document = prepare(LETTERHEAD)
    title(
        document,
        "BANK-EDGE ONBOARDING AND EVIDENCE REQUEST",
        "Fail-closed production-readiness notice",
    )
    add_metadata(
        document,
        f"Authorized owner, {name}",
        f"KoreNet read-only bank-edge onboarding — {data['bic']}",
    )
    document.add_paragraph(
        f"KoreNet has completed the private Azure SQL and immutable-image foundation for {name}, but has not "
        "deployed the bank-edge workloads. The route remains fail-closed until the bank and KoreNet complete the "
        "evidence, credential, certificate and UAT requirements below. No payment or bank instruction is created by this letter."
    )
    heading(document, "Current verified state")
    for item in [
        f"Entra observer role {data['role']} exists with SELECT/INSERT-only access to an append-only observation table.",
        "Immutable observer, read-only bank MCP and mTLS gateway images exist in ACR.",
        f"Namespace {data['namespace']} contains no deployed workloads and no runtime Secrets.",
        "No bank connectivity, public gateway, mTLS trust or production sign-off has been claimed.",
    ]:
        bullet(document, item)
    add_ingestion_notice(document, data["gateway"])
    heading(document, "Information and secure materials required")
    for item in [
        "Verified SARB/Prudential Authority, payment-system or participation reference applicable to the bank and service; identify issuer, scope, issue date and bank approver.",
        "A scoped read-only API token for the bank MCP, delivered to Key Vault/CSI; identify owner, environment, expiry, rotation and revocation process.",
        f"A server TLS certificate/private-key pair covering {data['gateway']}; intended Kubernetes Secret name: {data['tls']}.",
        "The approved mTLS client-CA certificate defining trusted client identities; intended Secret must contain ca.crt.",
        "UAT and production endpoints, source-IP allowlists, status/reason-code catalogue, retry/idempotency rules and incident contacts.",
        "Bank-observed non-value UAT evidence for authentication, readiness, rejection, duplicate handling, statement lineage, failover and rollback.",
    ]:
        numbered(document, item)
    add_funds_ack(document)
    heading(document, "Effect of response or non-response")
    document.add_paragraph(
        "If complete, verified materials are supplied through approved channels, KoreNet can preflight the Secret/key "
        "contracts and seek separate governed authorization for deployment and bank-observed UAT. Compliance makes "
        "deployment possible; it does not authorize payments. If the bank does not respond or the evidence is incomplete, "
        "the route remains undeployed and KoreNet must not claim bank connectivity, funds acknowledgement, salary acceptance, settlement or regulatory readiness."
    )
    add_salary_non_retaliation(document)
    add_response(document)
    return document


def standard_bank_annex() -> Document:
    document = prepare(PAYSLIP)
    title(
        document,
        "STANDARD BANK H2H, SFTP AND SALARY OPERATIONS ANNEX",
        "Non-value onboarding instructions — not a payment instruction",
    )
    add_metadata(
        document,
        "Standard Bank authorized business, H2H, payroll and technical onboarding owners",
        "Required H2H/SFTP, funds-ACK and salary channel information",
    )
    heading(document, "Critical status")
    document.add_paragraph(
        "The Standard Bank route is software-prepared but not bank-authorized. Production OAuth/API credentials, an "
        "approved H2H channel, mTLS enrolment, account whitelisting and bank-observed certification are not evidenced. "
        "Any salary file, payroll proposal or account entry remains non-executable and must not be described as submitted, accepted, funded or paid."
    )
    add_ingestion_notice(document, BANKS["Standard Bank"]["gateway"])
    heading(document, "API and H2H information Standard Bank must provide")
    for item in [
        "Authoritative UAT and production API/OAuth base URLs, token endpoint, grant, scopes, audience, lifetime and clock-skew rules. Repository defaults are not bank confirmation.",
        "Issuance procedure for client ID, client secret, x-api-key and channel/application ID via Standard Bank's secure channel.",
        "Approved channel: Business Online, Host-to-Host or API Gateway; account/channel enrolment and whitelisting reference.",
        "mTLS certificate profile, accepted issuing CA and chain, SAN/subject rules, key algorithm/size, renewal and revocation procedures.",
        "Required headers, correlation IDs, request IDs, idempotency keys, timeout/retry/rate-limit and ambiguous-outcome rules.",
        "OpenAPI and ISO 20022 usage guides for pain.001/pain.002, pacs.008/pacs.002, camt.052/.053/.054, plus status/reason codes.",
        "Status-query endpoints, immutable bank reference fields, source-IP allowlisting and bank approval reference.",
    ]:
        numbered(document, item)
    heading(document, "SFTP/managed-file-transfer information")
    for item in [
        "UAT/production hostname, port, service identity, authentication method and source-IP allowlist.",
        "SSH host-key algorithm and SHA-256 fingerprint supplied through an authenticated channel.",
        "Outbound, inbound, archive, rejected, duplicate and quarantine paths; permissions and atomic-delivery rule.",
        "Bank-certified file schema, naming/sequence rules, encoding, limits, windows, retention and checksum contract.",
        "PGP public encryption key/fingerprint, KoreNet signing-key registration, algorithms, expiry and revocation process.",
        "Receipt and processing ACK mechanisms: remote presence, control file, ACK/rejection file, callback or portal state.",
        "Unknown-outcome and no-resend rules, DR endpoint and reconciliation process.",
    ]:
        numbered(document, item)
    heading(
        document, "Salary and bulk-payroll instructions required from Standard Bank"
    )
    for item in [
        "Confirm the legal entity, customer/CIF and exact debit account enrolled for payroll; provide only masked account identifiers in ordinary correspondence.",
        "Confirm bulk-payroll product/channel entitlement, preparer/releaser roles, dual or multi-authorization and bank-side limits.",
        "Provide payroll file/API schema, beneficiary validation requirements, uniqueness/idempotency keys and bank certification cases.",
        "Provide cut-off times, value-date rules, holiday calendar, funding deadline and definition of available/cleared funds.",
        "Provide transport receipt, processing ACK/rejection/duplicate formats and immutable batch/payment reference fields.",
        "Provide status-query and reconciliation channels, including pain.002/pacs.002 and camt.054/MT910 where applicable.",
        "Confirm the bank's funding acknowledgement: amount/currency, value date, available/cleared status, external bank reference, restrictions and authorized official.",
        "Confirm that no employee salary is considered paid until Standard Bank produces bank-originated acceptance/posting evidence and beneficiary-side reconciliation succeeds.",
        "Provide returns, reversals, rejects, partial-batch and insufficient-funds procedures, including employee/operations communication ownership.",
        "Provide payroll operations desk, severity/ACK targets, escalation tree, maintenance windows and incident bridge procedure.",
    ]:
        numbered(document, item)
    add_funds_ack(document)
    heading(document, "Acknowledgement requested")
    document.add_paragraph(
        "Standard Bank is requested to acknowledge whether any relevant funds are held, available, blocked, pending, "
        "returned or under review, using the evidence fields above. This is not authority to debit or move funds. "
        "Please also confirm the secure inbound/callback ingestion channel and the bank-owned H2H/SFTP locations for ACK, rejection and statement delivery."
    )
    add_salary_non_retaliation(document)
    add_response(document)
    return document


def regulator_letter() -> Document:
    document = prepare(LETTERHEAD)
    title(document, "REGULATORY EVIDENCE AND SCOPE CLARIFICATION REQUEST")
    add_metadata(
        document,
        "Authorized SARB / Prudential Authority liaison",
        "Seven-bank read-only observer and mTLS gateway evidence requirements",
    )
    document.add_paragraph(
        "KoreNet requests written clarification of the applicable regulatory/participation references for a read-only "
        "observability estate serving seven South African banks. No payment, settlement or bank instruction is authorized by this request."
    )
    heading(document, "Requested clarification")
    for item in [
        "Identify whether a SARB, Prudential Authority, NPS or payment-system reference is applicable to each bank/service and who is authorized to attest it.",
        "Confirm required wording, scope, expiry, evidence retention, audit access and incident notification obligations.",
        "Confirm whether read-only monitoring, bank MCP access and mTLS gateways require separate approvals or bank-owned certifications.",
        "Confirm acceptable evidence for bank-held funds acknowledgement and the distinction between transport receipt, bank acceptance, posting and settlement.",
        "Nominate the secure regulatory correspondence/ingestion channel; no approved live ingestion URL is currently recorded.",
    ]:
        numbered(document, item)
    heading(document, "Current limitation")
    document.add_paragraph(
        "Until verified references and secure materials are supplied, KoreNet remains fail-closed and cannot claim regulatory sign-off, bank connectivity or production readiness. This condition is a KoreNet deployment hold, not evidence of a national banking-system failure."
    )
    add_salary_non_retaliation(document)
    add_response(document)
    return document


def internal_letter() -> Document:
    document = prepare(LETTERHEAD)
    title(document, "KORENET INTERNAL OPERATIONS ACTION NOTICE")
    add_metadata(
        document,
        "KoreNet Security, PKI, Bank Onboarding, Compliance and Operations",
        "Credential provisioning and rollout hold",
    )
    heading(document, "Verified completed foundation")
    for item in [
        "Three immutable runtime images built and digest-verified.",
        "Private Azure SQL connectivity, seven Entra principals and append-only schemas verified.",
        "All seven roles have SELECT/INSERT only; UPDATE/DELETE denied and mutation trigger present.",
        "No bank workloads deployed and no rollout confirmation consumed.",
    ]:
        bullet(document, item)
    heading(document, "Internal actions")
    for item in [
        "Assign an authorized owner for each bank's API token, TLS certificate and mTLS client-CA onboarding.",
        "Create Key Vault/CSI mappings only after bank and security approval; never inline or copy secrets through chat/email.",
        "Record verified SARB/participation references and approving authority per bank.",
        "Return KoreNet egress IPs, callback hostnames and CSRs/public keys through the mutually approved secure exchange.",
        "Run non-value UAT and preserve bank-originated ACK/rejection/statement evidence.",
        "Seek a fresh rollout confirmation only after all 21 Secret/key contracts pass preflight.",
    ]:
        numbered(document, item)
    add_salary_non_retaliation(document)
    add_response(document)
    return document


def master_report() -> Document:
    document = prepare(LETTERHEAD)
    title(document, "SA BANK-EDGE FAIL-CLOSED STATUS AND RESPONSIBLE-ENTITY REPORT")
    add_metadata(
        document,
        "Government, regulators, participating banks and KoreNet accountable owners",
        "Current limitations, implications, evidence requests and response window",
    )
    heading(document, "Current status")
    document.add_paragraph(
        "The engineering, immutable image, private network and database foundation is complete. Seven Entra principals "
        "and append-only schemas are independently verified. The 21 workloads are not deployed because the seven bank "
        "namespaces contain none of the required runtime Secrets, and no verified per-bank SARB/participation references are recorded."
    )
    heading(document, "Implications")
    for item in [
        "Government/regulators: the undeployed estate cannot be relied on for oversight evidence; this does not establish a failure of South Africa's banking system.",
        "Banks: no KoreNet observer, read-only MCP or mTLS gateway is operational; bank connectivity and funds acknowledgement cannot be claimed.",
        "People/employees: KoreNet cannot represent salaries as submitted, accepted, funded or paid from this estate without bank-originated evidence.",
        "KoreNet: production, regulatory, H2H and operational sign-off remain prohibited; the system correctly stays fail-closed.",
        "Other jurisdictions: direct impact on Uganda, Netherlands, wider Europe, UK, USA or Canada cannot be determined from the approved evidence for this South African estate.",
    ]:
        bullet(document, item)
    heading(document, "If responsible parties comply")
    document.add_paragraph(
        "Verified materials allow preflight, non-value UAT and a separately authorized rollout. Compliance enables "
        "technical deployment but does not authorize payments, salary release or settlement."
    )
    heading(document, "If responsible parties do not comply")
    document.add_paragraph(
        "The estate remains undeployed indefinitely. KoreNet must not claim bank connectivity, regulatory readiness, "
        "funds acknowledgement, salary acceptance, payment posting or settlement. Existing external banking arrangements are not shown to be interrupted."
    )
    add_ingestion_notice(document)
    add_funds_ack(document)
    add_salary_non_retaliation(document)
    add_response(document)
    heading(document, "Source records")
    for source in SOURCES:
        bullet(document, source)
    return document


def save(document: Document, name: str) -> Path:
    add_signature_controls(document)
    path = OUTPUT / name
    document.save(path)
    return path


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    files = [save(master_report(), "00_Master_Status_and_Implications_Report.docx")]
    files.append(
        save(standard_bank_annex(), "01_Standard_Bank_H2H_SFTP_and_Salary_Annex.docx")
    )
    for index, (name, data) in enumerate(BANKS.items(), start=2):
        filename = f"{index:02d}_{data['slug'].replace('-', '_')}_responsible_entity_letter.docx"
        files.append(save(bank_letter(name, data), filename))
    files.append(save(regulator_letter(), "09_SARB_Prudential_Authority_letter.docx"))
    files.append(save(internal_letter(), "10_KoreNet_Internal_Operations_letter.docx"))
    manifest = OUTPUT / "MANIFEST.txt"
    manifest.write_text(
        "KoreNet SA bank-edge responsible-entity correspondence pack\n"
        f"Generated: {REPORT_DATE}\nRequested reply: {REPLY_DATE}\n\n"
        + "\n".join(path.name for path in files)
        + "\n\nImportant: No document in this pack authorizes a payment, settlement, salary release or credential transmission by email.\n",
        encoding="utf-8",
    )
    archive = OUTPUT / "KoreNet_SA_Bank_Edge_Responsible_Entity_Pack_2026-08-09.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in [*files, manifest]:
            bundle.write(path, path.name)
    print(f"Generated {len(files)} DOCX files and {archive.name}")


if __name__ == "__main__":
    main()
