#!/usr/bin/env python3
"""Generate redacted bank credential-handoff welcome packs.

The output is deliberately portal-independent and contains no credentials,
private keys, bearer tokens, or PFX files. Bank-issued values must be delivered
through an approved secure exchange and imported by an authorized operator
through a governed runbook.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import zipfile
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Any, Iterable

import yaml
from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

REPO_ROOT = Path(__file__).resolve().parent.parent
ISSUE_DATE = "2026-08-19"
PACK_VERSION = "2026-08-19.1"
DEFAULT_OUTPUT_DIR = (
    REPO_ROOT / "deliverables" / "welcome_packs" / "reissued" / ISSUE_DATE
)
DEFAULT_DASHBOARD_DATA_PATH = (
    REPO_ROOT / "AdminPortal" / "src" / "data" / "onboardingBundleStatus.json"
)
ZIP_TIMESTAMP = (2026, 8, 19, 0, 0, 0)

rl_config.invariant = True


@dataclass(frozen=True)
class BankSpec:
    slug: str
    name: str
    bic: str
    branch_code: str | None
    profile_path: str | None
    connector_path: str | None
    connector_api_default: str | None
    connector_auth_default: str | None
    channels: tuple[str, ...]
    key_vault_mapping: dict[str, dict[str, str]]
    portal_observations: tuple[dict[str, str | int], ...]
    requested_capabilities: tuple[str, ...] = ()
    source_paths: tuple[str, ...] = ()
    include_payroll_request: bool = False


BANKS: dict[str, BankSpec] = {
    "access-bank-south-africa": BankSpec(
        slug="access-bank-south-africa",
        name="Access Bank South Africa Limited",
        bic="BATHZAJJ",
        branch_code=None,
        profile_path=None,
        connector_path=None,
        connector_api_default=None,
        connector_auth_default=None,
        channels=(
            "PrimusPlus",
            "Host-to-Host",
            "Managed File Transfer",
            "API",
            "Bank Portal",
        ),
        key_vault_mapping={},
        portal_observations=(),
        requested_capabilities=(
            "Corporate transactional banking and statement reporting",
            "Alliance Banking collections, payments and remittance reporting",
            "Foreign exchange and cross-border payments",
            "Host-to-host, managed file transfer, API, callback or bank-portal connectivity",
            "Payroll processing and a supervised non-value sandbox/UAT payroll run",
        ),
        source_paths=(
            "docs/partners/access-bank-south-africa/ENGAGEMENT_LETTER_ACCESS_BANK_SA_2026-08-11.md",
        ),
        include_payroll_request=True,
    ),
    "fnb": BankSpec(
        slug="fnb",
        name="First National Bank Limited",
        bic="FIRNZAJJ",
        branch_code="250655",
        profile_path="config/banks/fnb.yaml",
        connector_path="korenet_infrastructure/banking_rails/fnb_connector.py",
        connector_api_default="https://api.fnb.co.za/payments/v1",
        connector_auth_default="https://api.fnb.co.za/oauth2/token",
        channels=("Enterprise API", "Host-to-Host", "FNB Online Banking Enterprise"),
        key_vault_mapping={
            "client_id": {
                "secret_name": "FNB-CLIENT-ID",
                "runtime_name": "FNB_CLIENT_ID",
            },
            "client_secret": {
                "secret_name": "FNB-CLIENT-SECRET",
                "runtime_name": "FNB_CLIENT_SECRET",
            },
        },
        portal_observations=(
            {
                "url": "https://fnb.korenet.cloud/",
                "method": "GET",
                "result": "HTTP 302",
                "detail": "Redirected to /login.",
            },
            {
                "url": "https://fnb.korenet.cloud/intake",
                "method": "GET",
                "result": "HTTP 404",
                "detail": "Credential intake was unavailable.",
            },
            {
                "url": "https://sandbox.fnb.korenet.cloud/",
                "method": "GET",
                "result": "TLS_UNAVAILABLE",
                "detail": "TLS connection could not be established.",
            },
        ),
        include_payroll_request=True,
    ),
    "absa": BankSpec(
        slug="absa",
        name="Absa Bank Limited",
        bic="ABSAZAJJ",
        branch_code=None,
        profile_path="config/banks/absa.yaml",
        connector_path=None,
        connector_api_default=None,
        connector_auth_default=None,
        channels=("API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        key_vault_mapping={},
        portal_observations=(),
        include_payroll_request=True,
    ),
    "standard-bank": BankSpec(
        slug="standard-bank",
        name="Standard Bank of South Africa Limited",
        bic="SBZAZAJJ",
        branch_code=None,
        profile_path="config/banks/standard-bank.yaml",
        connector_path=None,
        connector_api_default=None,
        connector_auth_default=None,
        channels=("API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        key_vault_mapping={},
        portal_observations=(),
        include_payroll_request=True,
    ),
    "nedbank": BankSpec(
        slug="nedbank",
        name="Nedbank Limited",
        bic="NEDSZAJJ",
        branch_code="198765",
        profile_path="config/banks/nedbank.yaml",
        connector_path="korenet_infrastructure/banking_rails/nedbank_connector.py",
        connector_api_default="https://api.nedbank.co.za/apimarket/v3",
        connector_auth_default="https://api.nedbank.co.za/oauth2/token",
        channels=("API Marketplace", "Business Hub", "Host-to-Host"),
        key_vault_mapping={},
        portal_observations=(
            {
                "url": "https://nedbank.korenet.cloud/",
                "method": "GET",
                "result": "HTTP 200",
                "detail": "Portal returned HTML.",
            },
            {
                "url": "https://nedbank.korenet.cloud/intake",
                "method": "GET",
                "result": "HTTP 200",
                "detail": "Intake page returned HTML; do not submit secrets until approved.",
            },
            {
                "url": "https://sandbox.nedbank.korenet.cloud/",
                "method": "GET",
                "result": "DNS_UNAVAILABLE",
                "detail": "Hostname did not resolve.",
            },
        ),
        include_payroll_request=True,
    ),
    "capitec": BankSpec(
        slug="capitec",
        name="Capitec Bank Limited",
        bic="CABLZAJJ",
        branch_code=None,
        profile_path="config/banks/capitec.yaml",
        connector_path=None,
        connector_api_default=None,
        connector_auth_default=None,
        channels=("API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        key_vault_mapping={},
        portal_observations=(),
        include_payroll_request=True,
    ),
    "capitec-business": BankSpec(
        slug="capitec-business",
        name="Capitec Business Bank",
        bic="CABLZAJJ",
        branch_code=None,
        profile_path=None,
        connector_path=None,
        connector_api_default=None,
        connector_auth_default=None,
        channels=("API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        key_vault_mapping={},
        portal_observations=(),
        requested_capabilities=(
            "Corporate transactional banking and statement reporting",
            "Payroll and bulk-payment service onboarding",
            "Sandbox/UAT technical connectivity and certification",
        ),
        source_paths=("korenet_infrastructure/sovereign/sa_bank_registry.py",),
        include_payroll_request=True,
    ),
    "investec": BankSpec(
        slug="investec",
        name="Investec Bank Limited",
        bic="IVESZAJJ",
        branch_code=None,
        profile_path="config/banks/investec.yaml",
        connector_path=None,
        connector_api_default=None,
        connector_auth_default=None,
        channels=("API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        key_vault_mapping={},
        portal_observations=(),
        include_payroll_request=True,
    ),
    "rmb": BankSpec(
        slug="rmb",
        name="Rand Merchant Bank",
        bic="FIRNZAJJ",
        branch_code=None,
        profile_path=None,
        connector_path=None,
        connector_api_default=None,
        connector_auth_default=None,
        channels=("API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        key_vault_mapping={},
        portal_observations=(),
        requested_capabilities=(
            "Corporate and institutional transaction banking",
            "Treasury, foreign-exchange and cross-border services",
            "Sandbox/UAT technical connectivity and certification",
        ),
        source_paths=("korenet_infrastructure/sovereign/sa_bank_registry.py",),
        include_payroll_request=True,
    ),
    "tyme-bank": BankSpec(
        slug="tyme-bank",
        name="TymeBank Limited",
        bic="CBZAZAJJ",
        branch_code=None,
        profile_path="config/banks/tyme-bank.yaml",
        connector_path=None,
        connector_api_default=None,
        connector_auth_default=None,
        channels=("API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        key_vault_mapping={},
        portal_observations=(),
        include_payroll_request=True,
    ),
}


def _read_profile(spec: BankSpec) -> dict[str, Any]:
    if spec.profile_path is None:
        return {}
    path = REPO_ROOT / spec.profile_path
    with path.open("r", encoding="utf-8") as handle:
        profile = yaml.safe_load(handle)
    if not isinstance(profile, dict):
        raise ValueError(f"Invalid bank profile: {spec.profile_path}")
    return profile


def _credential_requirements(spec: BankSpec) -> dict[str, Any]:
    fields = [
        ("client_id", "CONFIDENTIAL", "Bank-issued sandbox OAuth client identifier"),
        ("client_secret", "SECRET", "Bank-issued sandbox OAuth client secret"),
        ("token_url", "CONFIGURATION", "Official sandbox OAuth token endpoint"),
        ("api_base_url", "CONFIGURATION", "Official sandbox API base URL"),
        ("oauth_scopes", "CONFIGURATION", "Approved scopes for the sandbox client"),
        ("channel", "CONFIGURATION", "Selected API, portal, or host-to-host channel"),
        ("mtls_policy", "CONFIGURATION", "Bank confirmation whether mTLS is required"),
        (
            "bank_signed_client_certificate",
            "CONFIDENTIAL",
            "Bank-signed client certificate if mTLS is required; never include its private key",
        ),
        ("bank_ca_chain", "CONFIGURATION", "Bank trust chain if mTLS is required"),
        (
            "sandbox_test_account_identifier",
            "CONFIDENTIAL",
            "Non-production account or participant identifier for read-only validation",
        ),
        (
            "source_ip_allowlist_requirements",
            "CONFIGURATION",
            "Bank-side source IP allowlist requirements",
        ),
        (
            "callback_requirements",
            "CONFIGURATION",
            "Bank-confirmed callback URLs, paths, signing, and allowlist requirements",
        ),
        (
            "support_escalation_reference",
            "CONFIGURATION",
            "Bank onboarding case or technical support reference",
        ),
    ]
    return {
        "schema": "korenet.bank-credential-handoff/v1",
        "bank": spec.name,
        "bank_slug": spec.slug,
        "environment": "SANDBOX_UAT",
        "credential_values_in_pack": False,
        "status": "AWAITING_BANK_SECURE_HANDOFF",
        "accepted_channels_to_confirm": list(spec.channels),
        "connector_defaults": {
            "status": (
                "UNVERIFIED_DEFAULTS_REQUIRING_BANK_CONFIRMATION"
                if spec.connector_path
                else "NO_CONNECTOR_OR_BANK_ENDPOINTS_RECORDED"
            ),
            "api_base_url": spec.connector_api_default,
            "token_url": spec.connector_auth_default,
            "source": spec.connector_path,
        },
        "fields": [
            {
                "name": name,
                "classification": classification,
                "description": description,
                "value": "NOT_PROVIDED",
            }
            for name, classification, description in fields
        ],
        "key_vault_mapping": spec.key_vault_mapping,
        "mapping_note": (
            "Repository-defined mapping included."
            if spec.key_vault_mapping
            else f"No approved {spec.name} Key Vault/runtime mapping is recorded; define it before import."
        ),
    }


def _account_opening_requirements(spec: BankSpec) -> dict[str, Any]:
    accounts = [
        {
            "account_type": "PRIMARY_ZAR_CORPORATE_TRANSACTIONAL",
            "priority": "REQUIRED",
            "purpose": (
                "KCPL operating receipts and payments, bank charges, statements, "
                "reconciliation and approved electronic-banking access"
            ),
            "separate_account_required": True,
        },
        {
            "account_type": "ZAR_PAYROLL_AND_BULK_DISBURSEMENT",
            "priority": "REQUIRED_IF_SEPARATE_BANK_CONTROL",
            "purpose": (
                "Fund and release approved payroll or bulk-payment batches with "
                "maker-checker controls and separate reconciliation"
            ),
            "separate_account_required": "BANK_TO_CONFIRM",
        },
        {
            "account_type": "ZAR_COLLECTIONS_AND_RECONCILIATION",
            "priority": "REQUIRED_IF_SEPARATE_BANK_CONTROL",
            "purpose": (
                "Receive customer or counterparty collections with references, "
                "virtual-account allocation where offered, and statement evidence"
            ),
            "separate_account_required": "BANK_TO_CONFIRM",
        },
        {
            "account_type": "ZAR_TREASURY_LIQUIDITY",
            "priority": "CONDITIONAL",
            "purpose": (
                "Call, notice or fixed-deposit placement of surplus KCPL operating "
                "cash, linked to the primary transactional relationship"
            ),
            "separate_account_required": "BANK_AND_KCPL_TO_CONFIRM",
        },
        {
            "account_type": "FOREIGN_CURRENCY_TRANSACTIONAL",
            "priority": "CONDITIONAL",
            "purpose": (
                "Approved cross-border receipts and payments in bank-supported "
                "currencies, subject to exchange-control and bank requirements"
            ),
            "separate_account_required": "PER_APPROVED_CURRENCY",
        },
        {
            "account_type": "KOREONE_CARD_PROGRAM_FUNDING_AND_SETTLEMENT",
            "priority": "CONDITIONAL_LEGAL_AND_BANK_APPROVAL",
            "purpose": (
                "Dedicated funding, scheme settlement, fees, chargebacks and reserve "
                "structure for a bank-approved KoreOne issuing or sponsorship program"
            ),
            "separate_account_required": "BANK_SCHEME_AND_LEGAL_TO_CONFIRM",
        },
        {
            "account_type": "SETTLEMENT_OR_SPONSORSHIP",
            "priority": "CONDITIONAL_LEGAL_AND_BANK_APPROVAL",
            "purpose": (
                "Any bank-sponsored settlement, clearing or scheme-participation "
                "structure that the bank determines KCPL is eligible to use"
            ),
            "separate_account_required": "NOT_DETERMINED",
        },
        {
            "account_type": "ESCROW_SAFEGUARDING_OR_TRUST",
            "priority": "CONDITIONAL_LEGAL_AND_BANK_APPROVAL",
            "purpose": (
                "Segregated third-party or safeguarded funds only if a defined use "
                "case, governing agreement and applicable legal approvals require it"
            ),
            "separate_account_required": "NOT_DETERMINED",
        },
    ]
    return {
        "schema": "korenet.bank-account-opening-requirements/v1",
        "bank": spec.name,
        "bic": spec.bic,
        "applicant": "Kore Collective Pty Ltd",
        "status": "REQUEST_FOR_BANK_CONFIRMATION",
        "account_opening_authorized": False,
        "minimum_initial_request": [
            "PRIMARY_ZAR_CORPORATE_TRANSACTIONAL",
            "ZAR_PAYROLL_AND_BULK_DISBURSEMENT",
            "ZAR_COLLECTIONS_AND_RECONCILIATION",
        ],
        "accounts": accounts,
        "bank_response_fields": {
            "available_product_name": "NOT_PROVIDED",
            "separate_account_or_subaccount": "NOT_PROVIDED",
            "eligibility": "NOT_PROVIDED",
            "fees_and_minimum_balance": "NOT_PROVIDED",
            "mandate_and_signatory_requirements": "NOT_PROVIDED",
            "onboarding_reference": "NOT_PROVIDED",
        },
        "limitation": (
            "Generic account categories are requested for discussion. Product names, "
            "availability, eligibility and the need for separate accounts must be "
            "confirmed by the bank; this pack does not open or authorize an account."
        ),
    }


def _account_opening_pdf_lines(spec: BankSpec) -> list[str]:
    requirements = _account_opening_requirements(spec)
    return [
        f"{account['priority']}: {account['account_type']} - {account['purpose']}. "
        f"Separate account: {account['separate_account_required']}."
        for account in requirements["accounts"]
    ]


def _koreone_card_capability(spec: BankSpec) -> dict[str, Any]:
    capabilities = (
        ("issuer_or_sponsor_role", "Bank issuer, BIN sponsor or program-manager role"),
        (
            "schemes_and_products",
            "Supported schemes and physical, contactless and virtual products",
        ),
        (
            "bin_iin_sponsorship",
            "BIN/IIN ownership, range allocation and scheme registration",
        ),
        (
            "processor_and_authorization",
            "Processor, ISO 8583 or API authorization interface and controls",
        ),
        (
            "emv_and_personalization",
            "EMV profiles, card bureau, SCP03 and HSM key-ceremony responsibilities",
        ),
        (
            "network_tokenization",
            "Network token service and supported mobile-wallet provisioning",
        ),
        (
            "three_d_secure",
            "3-D Secure enrollment, ACS ownership and authentication evidence",
        ),
        (
            "clearing_and_presentment",
            "Clearing, presentment, reversals, advice and reconciliation files",
        ),
        (
            "funding_and_settlement",
            "Funding, settlement, fees, chargebacks and reserve account structure",
        ),
        (
            "fraud_and_controls",
            "Fraud monitoring, velocity controls, MCC/country controls and escalation",
        ),
        (
            "disputes_and_chargebacks",
            "Dispute intake, evidence, chargeback and representment workflow",
        ),
        (
            "pci_responsibility",
            "PCI DSS responsibility matrix, PAN boundary and tokenization obligations",
        ),
        (
            "card_lifecycle",
            "Issue, activate, freeze, replace, renew, revoke and close responsibilities",
        ),
        (
            "uat_certification",
            "Bank and scheme non-value test cases and named certification approver",
        ),
        (
            "production_promotion",
            "Separate production approval, rollback, support and incident process",
        ),
    )
    return {
        "schema": "korenet.koreone-card-capability-request/v1",
        "bank": spec.name,
        "program": "KoreOne",
        "status": "AWAITING_BANK_CONFIRMATION",
        "bank_card_program_approved": False,
        "bin_or_iin_allocated": False,
        "scheme_certified": False,
        "production_authorized": False,
        "payment_instruction": False,
        "koreone_boundary": {
            "chip_payment_data": "NETWORK_TOKEN_BIN_LAST4_AND_HSM_KEY_REFERENCES_ONLY",
            "clear_pan_on_chip": False,
            "raw_pii_on_chip": False,
            "authorization_behavior": "DECISION_AND_HOLD_ONLY_NO_VALUE_MOVEMENT",
            "capture_clearing_refund": "SEPARATELY_GOVERNED",
        },
        "capabilities": [
            {"name": name, "description": description, "bank_response": "NOT_PROVIDED"}
            for name, description in capabilities
        ],
        "required_account_type": "KOREONE_CARD_PROGRAM_FUNDING_AND_SETTLEMENT",
        "limitation": (
            "This is a capability and certification request only. It does not establish "
            "a card program, bank sponsorship, BIN/IIN allocation, scheme approval, "
            "credential, account, settlement arrangement or production authority."
        ),
        "sources": [
            "services/koreone-chip/README.md",
            "services/koreone-chip/schema/koreone-chip.schema.json",
            "services/korecard-issuing/app.py",
            "services/korecard-issuing/k8s.yaml",
        ],
    }


def _koreone_card_pdf_lines(spec: BankSpec) -> list[str]:
    request = _koreone_card_capability(spec)
    lines = [
        f"KOREONE_CARD_CAPABILITY - {item['name']}: {item['description']}. "
        "Bank response: NOT_PROVIDED."
        for item in request["capabilities"]
    ]
    lines.append(
        "KoreOne boundary: chip stores network token, BIN, last four and HSM key "
        "references only; no clear PAN or raw PII is stored on-chip. Authorization is "
        "decision-and-hold only; capture, clearing and refunds are separately governed."
    )
    return lines


def _launch_data_collection(spec: BankSpec) -> dict[str, Any]:
    fields = (
        ("bank_onboarding_case_reference", "Bank-issued onboarding reference"),
        (
            "relationship_manager",
            "Named bank relationship owner and approved contact channel",
        ),
        ("environment", "SANDBOX_UAT or PRODUCTION; collect separately"),
        (
            "approved_channels",
            "Bank-approved API, H2H, MFT, portal or statement channels",
        ),
        ("account_identifiers", "Masked non-production identifiers only in this pack"),
        ("endpoint_inventory", "Bank-confirmed hosts, paths and environment ownership"),
        ("source_ip_rules", "Bank-confirmed allowlist and egress requirements"),
        ("callback_contract", "Callback URLs, signing, mTLS and event vocabulary"),
        (
            "statement_contract",
            "Formats, schedule, time zone and reconciliation identifiers",
        ),
        ("cutoff_calendar", "Bank-confirmed cut-offs, holidays and value-date rules"),
        ("uat_cases", "Bank-approved positive and negative certification cases"),
        (
            "acceptance_evidence",
            "Named bank approver, timestamp and certification reference",
        ),
        (
            "koreone_card_certification",
            "Bank and scheme KoreOne non-value certification evidence",
        ),
        (
            "production_promotion_reference",
            "Separate approval reference; never inferred from UAT",
        ),
        ("rollback_and_support", "Disable path, incident contacts and escalation SLA"),
    )
    return {
        "schema": "korenet.bank-launch-data-collection/v1",
        "bank": spec.name,
        "bic": spec.bic,
        "status": "AWAITING_BANK_AND_OPERATOR_INPUT",
        "launch_authorized": False,
        "payment_instruction": False,
        "values": [
            {"name": name, "description": description, "value": "NOT_PROVIDED"}
            for name, description in fields
        ],
        "acceptance_rule": (
            "No launch-readiness claim until every required value is source-linked, "
            "independently validated, and approved through the applicable human process."
        ),
    }


def _credential_ingestion_plan(spec: BankSpec) -> dict[str, Any]:
    return {
        "schema": "korenet.bank-credential-ingestion-plan/v1",
        "bank": spec.name,
        "status": "COLLECTION_ONLY_NOT_EXECUTED",
        "contains_secret_material": False,
        "stages": [
            "Bank nominates a mutually authenticated secure exchange",
            "Authorized human verifies issuer, environment, scope and expiry metadata",
            "Secret values are imported directly to Key Vault and never enter this pack",
            "Workload Identity receives least-privilege access to approved secret names",
            "Connector authentication is validated without logging tokens or secret values",
            "Read-only sandbox probes and failure-path tests produce correlated evidence",
            "Production promotion is separately reviewed and is not granted by ingestion",
        ],
        "required_evidence": [
            "secure exchange reference",
            "bank issuer and environment",
            "Key Vault secret name and version only",
            "credential expiry and rotation owner",
            "correlation ID and validation timestamp",
            "redacted authentication result",
        ],
    }


def _pdf_bytes(
    title: str, subtitle: str, sections: list[tuple[str, list[str]]]
) -> bytes:
    stream = io.BytesIO()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "PackTitle",
        parent=styles["Title"],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#17324d"),
        spaceAfter=8,
    )
    heading_style = ParagraphStyle(
        "PackHeading",
        parent=styles["Heading2"],
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#17324d"),
        spaceBefore=10,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "PackBody",
        parent=styles["BodyText"],
        fontSize=9.2,
        leading=13,
        spaceAfter=5,
    )
    notice = Table(
        [
            [
                Paragraph("COLLECTION ONLY", body_style),
                Paragraph(
                    "No credentials, payment instruction or production authority.",
                    body_style,
                ),
            ]
        ],
        colWidths=[4 * cm, 12 * cm],
    )
    notice.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eef3f7")),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#7890a3")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story = [
        Paragraph(escape(title), title_style),
        Paragraph(escape(subtitle), body_style),
        Spacer(1, 6),
        notice,
        Spacer(1, 8),
    ]
    for heading, paragraphs in sections:
        story.append(Paragraph(escape(heading), heading_style))
        for paragraph in paragraphs:
            story.append(Paragraph(escape(paragraph), body_style))
    document = SimpleDocTemplate(
        stream,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.7 * cm,
        bottomMargin=1.7 * cm,
        title=title,
        author="Kore Collective Pty Ltd",
    )
    document.build(story)
    return stream.getvalue()


def _engagement_letter_pdf(spec: BankSpec) -> bytes:
    return _pdf_bytes(
        f"Engagement Letter - {spec.name}",
        f"Kore Collective Pty Ltd | Issued {ISSUE_DATE} | SWIFT/BIC {spec.bic}",
        [
            (
                "Purpose",
                [
                    "Kore Collective Pty Ltd requests an introductory corporate-banking and technical-onboarding discussion with the appropriate relationship, payments, treasury, payroll and integration owners.",
                    "This is a first-contact onboarding and evidence request. It does not assert an existing relationship, account, mandate, facility, credential, endpoint or approval.",
                ],
            ),
            (
                "Accounts Requested for Opening",
                _account_opening_pdf_lines(spec),
            ),
            (
                "KoreOne Card Capability Request",
                _koreone_card_pdf_lines(spec),
            ),
            (
                "Requested Discussion",
                [
                    "Please confirm available corporate accounts, statement services, treasury and foreign-exchange services, payroll capabilities, secure integration channels, sandbox certification, production-promotion requirements and responsible contacts.",
                    "Please nominate the bank-approved secure exchange for KYC documents, credentials, certificates and technical evidence. Secrets and private keys must not be sent by ordinary email or chat.",
                ],
            ),
            (
                "Controls",
                [
                    "No payment, payroll file, beneficiary data, amount, value date or release authority accompanies this letter. Any later value-bearing instruction requires the bank's accepted mandate and authenticated human approval process.",
                ],
            ),
            (
                "Requested Next Step",
                [
                    "Acknowledge receipt, nominate a relationship owner and secure exchange, provide the bank's onboarding checklist, and schedule a preliminary meeting.",
                ],
            ),
            (
                "Signatory",
                [
                    "For Kore Collective Pty Ltd: Bryan Wayne Maiden, CEO. Signature: ____________________  Date: ____________",
                ],
            ),
        ],
    )


def _onboarding_pack_pdf(spec: BankSpec) -> bytes:
    return _pdf_bytes(
        f"Onboarding Pack - {spec.name}",
        f"Preparation checklist for Kore Collective Pty Ltd | Issued {ISSUE_DATE}",
        [
            (
                "Entity and KYC Collection",
                [
                    "Collect current CIPC records, memorandum of incorporation, certified director identification and address evidence, UBO declaration, board resolution, SARS evidence, business-address evidence and the bank's own forms. All remain operator-supplied or bank-confirmed until attached and verified.",
                ],
            ),
            (
                "Account Opening Schedule",
                _account_opening_pdf_lines(spec),
            ),
            (
                "KoreOne Card Program Onboarding",
                _koreone_card_pdf_lines(spec),
            ),
            (
                "Mandate and Service Design",
                [
                    "Collect accounts and currencies in scope, preparer/releaser roles, segregation of duties, transaction limits, cut-offs, status evidence, statement formats, support ownership and contractual references.",
                ],
            ),
            (
                "Technical Onboarding",
                [
                    "Collect bank-confirmed UAT and production endpoints separately, authentication scopes, mTLS profile, source-IP rules, callback verification, file formats, idempotency rules, retry behavior, certification cases and named approvers.",
                ],
            ),
            (
                "Acceptance",
                [
                    "UAT success does not imply production approval. Launch status remains NOT READY until all required evidence is source-linked and independently validated.",
                ],
            ),
        ],
    )


def _credential_ingestion_pdf(spec: BankSpec) -> bytes:
    plan = _credential_ingestion_plan(spec)
    return _pdf_bytes(
        f"Credential Collection and Ingestion - {spec.name}",
        f"Redacted operating procedure | Issued {ISSUE_DATE}",
        [
            (
                "Required Credential Metadata",
                [
                    "Collect client identifier, secret or certificate reference, token and API endpoints, scopes, environment, expiry, rotation owner, mTLS and CA-chain requirements, source-IP rules, callback requirements and bank support reference. Values are NOT PROVIDED in this pack.",
                ],
            ),
            ("Ingestion Stages", plan["stages"]),
            ("Evidence", plan["required_evidence"]),
            (
                "Prohibition",
                [
                    "Never place a secret value, bearer token, private key, PFX, passphrase or one-time code in this PDF, ZIP, repository, ticket, log, email or chat.",
                ],
            ),
        ],
    )


def _launch_collection_pdf(spec: BankSpec) -> bytes:
    launch = _launch_data_collection(spec)
    return _pdf_bytes(
        f"Launch Data Collection - {spec.name}",
        f"Evidence questionnaire | Issued {ISSUE_DATE} | Initial status: NOT READY",
        [
            ("Data to Collect", [item["description"] for item in launch["values"]]),
            ("Readiness Rule", [launch["acceptance_rule"]]),
            (
                "Independent Validation",
                [
                    "Validate endpoint ownership, certificate chain and expiry, identity scope, negative authentication behavior, read-only sandbox responses, callback signatures, reconciliation identifiers, incident contacts and rollback/disable controls. Record source, timestamp, correlation ID and reviewer for each result.",
                ],
            ),
        ],
    )


def _rail_catalog(spec: BankSpec, profile: dict[str, Any]) -> dict[str, Any]:
    rails = []
    for rail in profile.get("paymentRails", []):
        rails.append(
            {
                "rail": rail.get("type"),
                "configured_enabled": bool(rail.get("enabled")),
                "priority": rail.get("priority"),
                "configured_max_amount": rail.get("maxAmount"),
                "currency": profile.get("ledgerModel", {}).get("baseCurrency"),
                "live_verification": "PENDING_BANK_SANDBOX_VALIDATION",
            }
        )
    return {
        "schema": "korenet.bank-rail-catalog/v1",
        "bank": spec.name,
        "bic": spec.bic,
        "branch_code": spec.branch_code,
        "status": (
            "CONFIGURED_TARGET_NOT_LIVE_EVIDENCE"
            if spec.profile_path
            else "REQUESTED_CAPABILITIES_NOT_BANK_CONFIRMED"
        ),
        "requested_capabilities": list(spec.requested_capabilities),
        "supported_currencies_configured": profile.get("ledgerModel", {}).get(
            "supportedCurrencies", []
        ),
        "rails": rails,
        "settlement_windows_configured": profile.get("postingSLA", {}).get(
            "settlementWindows", []
        ),
        "source": spec.profile_path or spec.source_paths[0],
    }


def _portal_observations(spec: BankSpec) -> dict[str, Any]:
    return {
        "schema": "korenet.portal-observation/v1",
        "observed_on": ISSUE_DATE,
        "bank": spec.name,
        "observations": list(spec.portal_observations),
        "pack_delivery_dependency": False,
        "sandbox_status": (
            "PENDING_BANK_CONFIGURATION"
            if spec.portal_observations
            else "PENDING_BANK_CHANNEL_NOMINATION"
        ),
        "limitation": (
            "Point-in-time unauthenticated HTTP/DNS/TLS observations only."
            if spec.portal_observations
            else "No bank-approved KoreNet portal or sandbox endpoint is recorded."
        ),
    }


def _korenet_access_requirements(spec: BankSpec) -> dict[str, Any]:
    return {
        "schema": "korenet.partner-access-requirements/v1",
        "bank": spec.name,
        "environment": "SANDBOX_UAT",
        "jwt": {
            "status": "NOT_ISSUED",
            "purpose": "Authenticate approved bank users and workloads to KoreNet APIs",
            "delivery": "Separate approved secure exchange after identity and scope approval",
            "value_in_pack": False,
        },
        "lick": {
            "status": "NOT_ISSUED",
            "purpose": "Sign approved KoreNet requests with timestamp and nonce anti-replay controls",
            "delivery": "Key Vault-backed issuance after identity and scope approval",
            "value_in_pack": False,
        },
        "required_headers": [
            "Authorization: Bearer <JWT>",
            "X-Kore-LICK-Signature",
            "X-Kore-LICK-Timestamp",
            "X-Kore-LICK-Nonce",
        ],
        "production_authority_granted": False,
    }


def _payroll_request(spec: BankSpec) -> dict[str, Any]:
    return {
        "schema": "korenet.bank-payroll-service-request/v1",
        "bank": spec.name,
        "request_status": "AWAITING_BANK_RESPONSE",
        "request_type": "PAYROLL_SERVICE_ONBOARDING_AND_NON_VALUE_UAT",
        "requested_bank_action": (
            "Confirm payroll service capability and schedule a supervised non-value "
            "sandbox/UAT payroll run using synthetic beneficiaries"
        ),
        "payment_instruction": False,
        "production_execution_authorized": False,
        "contains_employee_or_beneficiary_data": False,
        "contains_amount_or_value_date": False,
        "synthetic_data_only": True,
        "input_file": f"payroll/{spec.slug}-synthetic-nonvalue-payroll-uat.csv",
        "input_format_status": "INTERNAL_CSV_SCHEDULE_AWAITING_BANK_CONVERSION",
        "native_bank_format": False,
        "production_run_request": (
            "After successful UAT, provide the bank mandate, file/API, approval, "
            "cut-off, release, evidence and support requirements for a separately "
            "authorized KCPL production payroll run"
        ),
        "prerequisites": [
            "Access Bank account opened for KCPL",
            "KYC/FICA and bank due diligence completed",
            "Payroll mandate and authorized human signatories accepted by Access Bank",
            "Secure channel and payroll file/API format approved",
            "Synthetic UAT test plan approved by Access Bank",
            "Separate governed human authorization for any value-bearing payroll",
        ],
        "evidence_requested": [
            "Bank file or API receipt",
            "Validation and beneficiary-check result",
            "Per-item accepted or rejected status and reason codes",
            "Bank system-of-record execution reference and timestamp",
            "Return, reversal and reconciliation report where applicable",
        ],
        "source": (
            spec.source_paths[0]
            if spec.source_paths
            else "Scripts/build_standard_bank_payroll_packs.py"
        ),
    }


def _payroll_uat_csv(spec: BankSpec) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        [
            "BeneficiaryName",
            "AccountNumber",
            "BranchCode",
            "BankName",
            "Amount",
            "Currency",
            "Reference",
            "EmployeeId",
        ]
    )
    writer.writerows(
        [
            [
                "SYNTHETIC BENEFICIARY ONE",
                "SANDBOX-ACCOUNT-001",
                "SANDBOX",
                spec.name,
                "0.00",
                "ZAR",
                "NONVALUE UAT 001",
                "SYNTHETIC-001",
            ],
            [
                "SYNTHETIC BENEFICIARY TWO",
                "SANDBOX-ACCOUNT-002",
                "SANDBOX",
                spec.name,
                "0.00",
                "ZAR",
                "NONVALUE UAT 002",
                "SYNTHETIC-002",
            ],
        ]
    )
    return stream.getvalue().encode("ascii")


def _payroll_format_notice(spec: BankSpec) -> str:
    return f"""# Payroll UAT File Notice - {spec.name}

The accompanying CSV is a KoreNet internal payroll review schedule. The
repository contains no {spec.name}-approved proprietary payroll layout and
explicitly records that this schema is not a certified native bank, ACB or
BankservAfrica file.

The file is intentionally non-executable:

- all beneficiaries and employee IDs are synthetic;
- account and branch fields are explicit sandbox labels, not bank accounts;
- every amount is `0.00`;
- no value date, debit account, mandate or release authority is present.

Requested bank action: confirm the accepted payroll format, convert or map this
schedule under bank supervision, and execute only a non-posting sandbox/UAT
validation run. Do not submit it to production or debit any account. A later
value-bearing payroll requires a separate bank-approved native file, verified
employee data, funding evidence, accepted mandate and authorized human release.
"""


def _readme(spec: BankSpec) -> str:
    return f"""# {spec.name} - Rails, Credentials and Sandbox Welcome Pack

Issued: {ISSUE_DATE}
Version: {PACK_VERSION}
Classification: CONFIDENTIAL - NO SECRET MATERIAL

This portal-independent reissue records the configured KoreNet rail target,
the exact sandbox credential fields still required from {spec.name}, and the
validation gates that must pass before activation.

## Current State

- Bank credentials in this ZIP: **none**
- Credential handoff: **AWAITING_BANK_SECURE_HANDOFF**
- Sandbox: **PENDING_BANK_CONFIGURATION**
- Production payment or settlement authority: **none**
- KoreNet JWT and LICK key: **NOT ISSUED - delivered separately after approval**
- Configured or requested capabilities are not evidence of live bank connectivity.

## Contents

- `RAILS.json`: source-linked configured rail inventory.
- `CREDENTIAL_REQUIREMENTS.json`: required fields, all set to `NOT_PROVIDED`.
- `ACCOUNT_OPENING_REQUIREMENTS.json`: required and conditional account categories.
- `KOREONE_CARD_CAPABILITY.json`: card sponsorship, processing and certification request.
- `SECURE_CREDENTIAL_HANDOFF.md`: safe transfer and governed import procedure.
- `SANDBOX_READINESS.md`: fail-closed validation and acceptance criteria.
- `PORTAL_OBSERVATIONS.json`: point-in-time portal and sandbox observations.
- `KORENET_ACCESS_REQUIREMENTS.json`: JWT and LICK issuance requirements; no values.
- `CREDENTIAL_INGESTION_PLAN.json`: redacted collection and ingestion stages.
- `LAUNCH_DATA_COLLECTION.json`: launch questionnaire, all values `NOT_PROVIDED`.
- `pdf/`: engagement, onboarding, credential-ingestion and launch-data PDFs.
- `PAYROLL_SERVICE_REQUEST.json`: bank service and supervised UAT request, where included.
- `payroll/`: synthetic zero-value review schedule and format notice, where included.
- `SOURCES.md`: repository evidence used to issue this pack.
- `MANIFEST.json`: SHA-256 integrity manifest.

Do not add credential values, private keys, bearer tokens, PFX files, or
passphrases to this ZIP. Do not send secrets through chat or ordinary email.
"""


def _secure_handoff(spec: BankSpec) -> str:
    mapping = (
        "The approved FNB client ID/secret Key Vault mapping is recorded in "
        "`CREDENTIAL_REQUIREMENTS.json`."
        if spec.key_vault_mapping
        else f"The {spec.name} Key Vault/runtime mapping is not yet recorded and must be approved before import."
    )
    return f"""# Secure Credential Handoff - {spec.name}

## Bank-Side Delivery

1. Confirm the official sandbox/UAT channel, API base URL, token URL, OAuth
   scopes, mTLS policy, source IP rules, and callback requirements.
2. Deliver confidential values only through a mutually approved bank secure
   exchange. The secure exchange reference is currently **NOT RECORDED**.
3. Transmit any decryption key or one-time access code through a separate
   approved channel.
4. Never send a client private key. If mTLS is required, KoreNet generates the
   private key under governed custody and sends a CSR for bank signing.

## KoreNet Operator Import

{mapping}

An authorized human operator must import the values into Azure Key Vault using
a registered credential-import runbook. The runbook ID, system-of-record secure
exchange reference, operator authorization, and PNR preflight evidence are
currently **NOT PROVIDED**. No import is authorized by this pack.

After import, record only secret names, version identifiers, timestamps, and
validation status. Never place secret values in logs, tickets, chat, email,
source control, manifests, or this ZIP.
"""


def _sandbox_readiness(spec: BankSpec) -> str:
    return f"""# Sandbox Readiness - {spec.name}

Status: **PENDING_BANK_CONFIGURATION**

The sandbox is not ready until all checks below pass with source-linked evidence:

1. Bank confirms official sandbox/UAT API and OAuth endpoints.
2. Bank confirms the selected integration channel and approved scopes.
3. Bank confirms mTLS, CA-chain, source-IP and callback requirements.
4. Authorized operator imports credentials through a registered runbook without
   exposing values in command output or logs.
5. Workload Identity/CSI projects the required secrets into the connector.
6. OAuth or channel authentication succeeds; evidence records status and token
   metadata only, never the token.
7. A read-only health/status or account-discovery probe succeeds with a
   correlation ID and no payment initiation.
8. Failure-path tests prove invalid credentials, bad certificates, and unknown
   callbacks fail closed and route structured errors.

Any payment, settlement, vault pairing, or production rollout is outside this
pack and remains subject to the exact runbook confirmation phrase, PNR preflight,
kill-switch, RBAC, human approval, and bank-side authorization controls.
"""


def _sources(spec: BankSpec) -> str:
    sources = [*spec.source_paths]
    if spec.profile_path:
        sources.append(spec.profile_path)
    if spec.connector_path:
        sources.append(spec.connector_path)
    sources.append("Scripts/generate_sa_bank_handoff_packs.py")
    sources.extend(
        [
            "services/koreone-chip/README.md",
            "services/koreone-chip/schema/koreone-chip.schema.json",
            "services/korecard-issuing/app.py",
            "services/korecard-issuing/k8s.yaml",
        ]
    )
    if spec.slug == "fnb":
        sources.extend(
            [
                "docs/bank-onboarding/fnb-enterprise-onboarding.md",
                "tools/load_bank_credentials.py",
            ]
        )
    return "# Sources\n\n" + "\n".join(f"- `{source}`" for source in sources) + "\n"


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _text_bytes(value: str) -> bytes:
    return value.replace("\r\n", "\n").encode("utf-8")


def _zip_entry(name: str, data: bytes) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=ZIP_TIMESTAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    return info


def build_pack(spec: BankSpec, output_dir: Path) -> Path:
    profile = _read_profile(spec)
    files = {
        "README.md": _text_bytes(_readme(spec)),
        "RAILS.json": _json_bytes(_rail_catalog(spec, profile)),
        "CREDENTIAL_REQUIREMENTS.json": _json_bytes(_credential_requirements(spec)),
        "ACCOUNT_OPENING_REQUIREMENTS.json": _json_bytes(
            _account_opening_requirements(spec)
        ),
        "KOREONE_CARD_CAPABILITY.json": _json_bytes(_koreone_card_capability(spec)),
        "SECURE_CREDENTIAL_HANDOFF.md": _text_bytes(_secure_handoff(spec)),
        "SANDBOX_READINESS.md": _text_bytes(_sandbox_readiness(spec)),
        "PORTAL_OBSERVATIONS.json": _json_bytes(_portal_observations(spec)),
        "KORENET_ACCESS_REQUIREMENTS.json": _json_bytes(
            _korenet_access_requirements(spec)
        ),
        "CREDENTIAL_INGESTION_PLAN.json": _json_bytes(_credential_ingestion_plan(spec)),
        "LAUNCH_DATA_COLLECTION.json": _json_bytes(_launch_data_collection(spec)),
        f"pdf/{spec.slug}-engagement-letter.pdf": _engagement_letter_pdf(spec),
        f"pdf/{spec.slug}-onboarding-pack.pdf": _onboarding_pack_pdf(spec),
        f"pdf/{spec.slug}-credential-collection-and-ingestion.pdf": (
            _credential_ingestion_pdf(spec)
        ),
        f"pdf/{spec.slug}-launch-data-collection.pdf": _launch_collection_pdf(spec),
        "SOURCES.md": _text_bytes(_sources(spec)),
    }
    for source_path in spec.source_paths:
        source = REPO_ROOT / source_path
        files[f"source/{source.name}"] = source.read_bytes()
    if spec.include_payroll_request:
        files["PAYROLL_SERVICE_REQUEST.json"] = _json_bytes(_payroll_request(spec))
        files[f"payroll/{spec.slug}-synthetic-nonvalue-payroll-uat.csv"] = (
            _payroll_uat_csv(spec)
        )
        files["payroll/FORMAT_CONFIRMATION_REQUIRED.md"] = _text_bytes(
            _payroll_format_notice(spec)
        )
    manifest = {
        "schema": "korenet.bank-welcome-pack-manifest/v1",
        "bank": spec.name,
        "bank_slug": spec.slug,
        "issue_date": ISSUE_DATE,
        "pack_version": PACK_VERSION,
        "contains_secret_material": False,
        "files": [
            {
                "path": name,
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
            for name, data in sorted(files.items())
        ],
    }
    files["MANIFEST.json"] = _json_bytes(manifest)

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / (
        f"{spec.slug}-welcome-pack-rails-credentials-sandbox-reissue-{ISSUE_DATE}.zip"
    )
    with zipfile.ZipFile(output_path, "w") as archive:
        for name, data in sorted(files.items()):
            archive.writestr(_zip_entry(name, data), data)

    digest = hashlib.sha256(output_path.read_bytes()).hexdigest()
    output_path.with_suffix(output_path.suffix + ".sha256").write_text(
        f"{digest}  {output_path.name}\n", encoding="ascii"
    )
    return output_path


def _dashboard_snapshot(pack_paths: list[Path]) -> dict[str, Any]:
    required_documents = {
        "ACCOUNT_OPENING_REQUIREMENTS.json",
        "CREDENTIAL_INGESTION_PLAN.json",
        "CREDENTIAL_REQUIREMENTS.json",
        "KOREONE_CARD_CAPABILITY.json",
        "LAUNCH_DATA_COLLECTION.json",
    }
    bundles = []
    for pack_path in sorted(pack_paths):
        with zipfile.ZipFile(pack_path) as archive:
            names = set(archive.namelist())
            manifest = json.loads(archive.read("MANIFEST.json"))
            credentials = json.loads(archive.read("CREDENTIAL_REQUIREMENTS.json"))
            accounts = json.loads(archive.read("ACCOUNT_OPENING_REQUIREMENTS.json"))
            card = json.loads(archive.read("KOREONE_CARD_CAPABILITY.json"))
            launch = json.loads(archive.read("LAUNCH_DATA_COLLECTION.json"))
            portal = json.loads(archive.read("PORTAL_OBSERVATIONS.json"))

        sidecar_path = pack_path.with_suffix(pack_path.suffix + ".sha256")
        expected_digest = sidecar_path.read_text(encoding="ascii").split()[0]
        actual_digest = hashlib.sha256(pack_path.read_bytes()).hexdigest()
        manifest_paths = {entry["path"] for entry in manifest["files"]}
        pdf_count = sum(name.endswith(".pdf") for name in names)
        statuses = {
            "bundleIntegrity": "PASS" if expected_digest == actual_digest else "FAIL",
            "documentSet": (
                "PASS"
                if required_documents.issubset(names)
                and required_documents.issubset(manifest_paths)
                and pdf_count == 4
                else "FAIL"
            ),
            "credentialHandoff": (
                "MISSING"
                if credentials["status"] == "AWAITING_BANK_SECURE_HANDOFF"
                else "UNKNOWN"
            ),
            "accountOpening": (
                "MISSING" if not accounts["account_opening_authorized"] else "UNKNOWN"
            ),
            "koreOneCard": (
                "MISSING"
                if not card["bank_card_program_approved"]
                or not card["bin_or_iin_allocated"]
                or not card["scheme_certified"]
                else "UNKNOWN"
            ),
            "sandboxCertification": (
                "MISSING"
                if portal["sandbox_status"]
                in {"PENDING_BANK_CONFIGURATION", "PENDING_BANK_CHANNEL_NOMINATION"}
                else "UNKNOWN"
            ),
            "productionLaunch": (
                "MISSING" if not launch["launch_authorized"] else "UNKNOWN"
            ),
        }
        overall_status = (
            "PASS"
            if all(status == "PASS" for status in statuses.values())
            else "MISSING"
        )
        bundles.append(
            {
                "bank": manifest["bank"],
                "bankSlug": manifest["bank_slug"],
                "bundleFile": pack_path.name,
                "issueDate": manifest["issue_date"],
                "version": manifest["pack_version"],
                "sha256": actual_digest,
                "sizeBytes": pack_path.stat().st_size,
                "pdfCount": pdf_count,
                "containsSecretMaterial": manifest["contains_secret_material"],
                "overallStatus": overall_status,
                "statuses": statuses,
                "nextAction": (
                    "Obtain bank acknowledgement, secure credential handoff, account "
                    "decision, KoreOne card-program response and non-value certification."
                ),
            }
        )

    status_counts = {
        status: sum(
            1
            for bundle in bundles
            for value in bundle["statuses"].values()
            if value == status
        )
        for status in ("PASS", "FAIL", "MISSING", "UNKNOWN")
    }
    return {
        "schema": "korenet.onboarding-bundle-dashboard/v1",
        "asOfDate": ISSUE_DATE,
        "source": f"deliverables/welcome_packs/reissued/{ISSUE_DATE}",
        "statusVocabulary": ["PASS", "FAIL", "MISSING", "UNKNOWN"],
        "summary": {
            "totalBundles": len(bundles),
            "integrityPassed": sum(
                bundle["statuses"]["bundleIntegrity"] == "PASS" for bundle in bundles
            ),
            "documentSetsPassed": sum(
                bundle["statuses"]["documentSet"] == "PASS" for bundle in bundles
            ),
            "onboardingComplete": sum(
                bundle["overallStatus"] == "PASS" for bundle in bundles
            ),
            "statusCounts": status_counts,
        },
        "bundles": bundles,
        "limitation": (
            "Dashboard statuses describe evidence contained in the generated bundles. "
            "They do not prove delivery to a bank or current external bank state."
        ),
    }


def write_dashboard_snapshot(pack_paths: list[Path], output_paths: list[Path]) -> None:
    payload = _json_bytes(_dashboard_snapshot(pack_paths))
    for output_path in output_paths:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(payload)


def _selected_banks(slugs: Iterable[str]) -> list[BankSpec]:
    selected = []
    for slug in slugs:
        if slug not in BANKS:
            raise ValueError(f"Unsupported bank: {slug}")
        selected.append(BANKS[slug])
    return selected


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bank", nargs="+", choices=sorted(BANKS), default=sorted(BANKS)
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    pack_paths = []
    for spec in _selected_banks(args.bank):
        output_path = build_pack(spec, args.output_dir)
        pack_paths.append(output_path)
        print(f"[ok] {output_path}")
    write_dashboard_snapshot(
        pack_paths,
        [
            args.output_dir / "onboarding-bundle-status.json",
            DEFAULT_DASHBOARD_DATA_PATH,
        ],
    )
    print(f"[ok] {DEFAULT_DASHBOARD_DATA_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
