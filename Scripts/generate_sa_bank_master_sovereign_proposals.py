#!/usr/bin/env python3
"""Generate bank-specific KoreNation master-sovereign proposal atlases."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import generate_uganda_grant_docs_korenation_branding as branding
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
ISSUE_DATE = "2026-08-27"
OUTPUT_DIR = REPO_ROOT / "deliverables" / "sa-bank-master-sovereign-proposals" / ISSUE_DATE


def issue_compact(issue_date: str) -> str:
    return issue_date.replace("-", "")


def issue_prepared(issue_date: str) -> str:
    from datetime import date

    prepared = date.fromisoformat(issue_date).strftime("%d %B %Y")
    return prepared.lstrip("0")
ACCOUNT_SOURCE = (
    REPO_ROOT
    / "deliverables"
    / "nostro-vostro"
    / "2026-08-26"
    / "korenet-nostro-vostro-accounts-20260826.csv"
)
CREST_SOURCE = REPO_ROOT / "assets" / "branding" / "korenation" / "korenation-crest-alpha.png"

SHARED_EGRESS = (
    "48.216.145.180",
    "48.216.137.226",
    "13.92.69.153",
    "135.237.67.215",
    "4.156.232.176",
    "128.203.68.11",
)


@dataclass(frozen=True)
class BankEdition:
    slug: str
    legal_name: str
    display_name: str
    bic: str
    branch: str
    account_aliases: tuple[str, ...]
    channels: tuple[str, ...]
    gateway: str | None
    dedicated_ip: str | None
    namespace: str | None
    connector: str | None
    api_base: str | None
    auth_url: str | None
    credential_refs: tuple[str, ...]
    specific_request: str
    master_sovereign: bool = False
    relationship_label: str = "Institutional Banking"
    primary_currency: str = "ZAR"
    investment_section: str = ""
    cover_tag: str | None = None
    extra_formal_requests: tuple[str, ...] = ()
    extra_response_items: tuple[str, ...] = ()


BANKS: dict[str, BankEdition] = {
    "investec-private-bank": BankEdition(
        slug="investec-private-bank",
        legal_name="Investec Bank Limited",
        display_name="Investec Private Bank",
        bic="IVESZAJJ",
        branch="580105",
        account_aliases=("Investec Bank", "Investec Bank Limited"),
        channels=("Open API", "Host-to-Host", "Managed File Transfer", "Private Bank Portal"),
        gateway="investec.edge.korenet.cloud",
        dedicated_ip="40.123.249.25",
        namespace="bank-iveszajj",
        connector="korenet_infrastructure/banking_rails/investec_connector.py",
        api_base="https://openapi.investec.com/za/pb/v1",
        auth_url="https://openapi.investec.com/identity/v2/oauth2/token",
        credential_refs=("Bank-issued client ID", "Bank-issued client secret", "mTLS certificate", "Account/consent identifier"),
        specific_request="Private-banking and institutional-treasury relationship spanning individual, company, settlement, card, liquidity, managed-file and common-account vault-subledger services.",
        master_sovereign=True,
        relationship_label="Private Bank & Institutional Treasury",
    ),
    "absa": BankEdition(
        "absa", "Absa Bank Limited", "Absa", "ABSAZAJJ", "632005",
        ("ABSA Bank", "Absa Bank Limited"),
        ("API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        "absa.edge.korenet.cloud", "102.133.227.11", "bank-absazajj", None, None, None,
        ("Bank-issued OAuth/API credentials", "mTLS certificate", "SFTP/PGP keys"),
        "Corporate transaction banking, domestic and cross-border settlement, treasury liquidity, cards, payroll and statement-led reconciliation.",
    ),
    "standard-bank": BankEdition(
        "standard-bank", "The Standard Bank of South Africa Limited", "Standard Bank", "SBZAZAJJ", "051001",
        ("Standard Bank", "Standard Bank of South Africa Limited"),
        ("API", "Host-to-Host", "Managed File Transfer", "Business Online"),
        "standardbank.edge.korenet.cloud", "20.164.209.200", "bank-sbzazajj", None, None, None,
        ("STANDARD-BANK client ID", "STANDARD-BANK client secret", "API/channel ID", "mTLS/SSH/PGP material"),
        "Common-account and multi-currency treasury relationship, H2H/SFTP payments, SAMOS/RTGS, cards, payroll and Bank-originated evidence.",
    ),
    "fnb": BankEdition(
        "fnb", "First National Bank Limited", "First National Bank", "FIRNZAJJ", "250655",
        ("First National Bank",),
        ("Enterprise API", "Host-to-Host", "FNB Online Banking Enterprise"),
        "fnb.edge.korenet.cloud", "20.87.27.19", "bank-firnzajj",
        "korenet_infrastructure/banking_rails/fnb_connector.py",
        "https://api.fnb.co.za/payments/v1", "https://api.fnb.co.za/oauth2/token",
        ("FNB-CLIENT-ID", "FNB-CLIENT-SECRET", "mTLS certificate", "Bank channel ID"),
        "Corporate and enterprise banking, liquidity, EFT/RTGS, payroll, cards, correspondent services and exact statement reconciliation.",
    ),
    "rmb": BankEdition(
        "rmb", "FirstRand Bank Limited", "Rand Merchant Bank", "FIRNZAJJ", "250655",
        ("Rand Merchant Bank",),
        ("Institutional API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        None, None, None, None, None, None,
        ("RMB-issued institutional credentials", "mTLS certificate", "SFTP/PGP keys"),
        "Corporate and institutional transaction banking, treasury, foreign exchange, cross-border services and a dedicated logical corridor despite the shared FIRNZAJJ BIC.",
    ),
    "nedbank": BankEdition(
        "nedbank", "Nedbank Limited", "Nedbank", "NEDSZAJJ", "198765",
        ("Nedbank", "Nedbank Limited"),
        ("API Marketplace", "Business Hub", "Host-to-Host"),
        "nedbank.edge.korenet.cloud", "102.133.161.247", "bank-nedszajj",
        "korenet_infrastructure/banking_rails/nedbank_connector.py",
        "https://api.nedbank.co.za/apimarket/v3", "https://api.nedbank.co.za/oauth2/token",
        ("Nedbank-issued OAuth credentials", "mTLS certificate", "API application ID"),
        "Corporate banking, API Marketplace connectivity, liquidity, payments, payroll, cards and statement-led reconciliation.",
    ),
    "capitec": BankEdition(
        "capitec", "Capitec Bank Limited", "Capitec Bank", "CABLZAJJ", "470010",
        ("Capitec Bank Limited",),
        ("API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        "capitec.edge.korenet.cloud", None, "bank-cablzajj", None, None, None,
        ("Capitec-issued credentials", "mTLS certificate", "SFTP/PGP keys"),
        "Corporate or eligible retail-linked transaction banking, payments, cards, payroll and certified statement integration.",
    ),
    "capitec-business": BankEdition(
        "capitec-business", "Capitec Bank Limited", "Capitec Business Bank", "CABLZAJJ", "470010",
        ("Capitec Bank Limited",),
        ("Business API", "Host-to-Host", "Managed File Transfer", "Business Portal"),
        "capitec.edge.korenet.cloud", None, "bank-cablzajj", None, None, None,
        ("Capitec Business-issued credentials", "mTLS certificate", "File-channel keys"),
        "Business transaction banking, payroll and bulk payments, collections, cards, treasury and a separately defined logical product scope under shared CABLZAJJ.",
        relationship_label="Business Banking",
    ),
    "bidvest": BankEdition(
        "bidvest", "Bidvest Bank Limited", "Bidvest Bank", "BIDBZAJJ", "462005",
        ("Bidvest Bank Limited",),
        ("API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        "bidvest.edge.korenet.cloud", None, "bank-bidbzajj", None, None, None,
        ("Bidvest-issued credentials", "mTLS certificate", "SFTP/PGP keys"),
        "Corporate transaction banking, payments, foreign exchange, card and statement services under the canonical seven-bank edge topology.",
    ),
    "access-bank-sa": BankEdition(
        "access-bank-sa", "Access Bank South Africa Limited", "Access Bank South Africa", "BATHZAJJ", "410506",
        ("Access Bank South Africa Limited",),
        ("PrimusPlus", "Host-to-Host", "Managed File Transfer", "API", "Bank Portal"),
        None, None, None, None, None, None,
        ("Access Bank-issued credentials", "mTLS certificate", "SFTP/PGP keys"),
        "Corporate banking, Alliance Banking collections and payments, remittance reporting, FX, cross-border services and non-value payroll UAT.",
    ),
    "tymebank": BankEdition(
        "tymebank", "TymeBank Limited", "TymeBank", "CBZAZAJJ", "PENDING",
        ("TymeBank Limited",),
        ("API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        None, None, None, None, None, None,
        ("TymeBank-issued credentials", "mTLS certificate", "API/channel ID"),
        "Digital-bank account, payment, card, collections and statement services with a bank-confirmed business-product and eligibility path.",
        relationship_label="Digital Banking",
    ),
    "sbs-eswatini": BankEdition(
        slug="sbs-eswatini",
        legal_name="SBS Bank Eswatini (formerly Swaziland Building Society)",
        display_name="SBS Bank Eswatini",
        bic="SBSWSZMB",
        branch="PENDING",
        account_aliases=("SBS Bank Eswatini", "SBS Bank", "Swaziland Building Society"),
        channels=("API", "Host-to-Host", "Managed File Transfer", "Bank Portal"),
        gateway="sbs.edge.korenet.cloud",
        dedicated_ip=None,
        namespace="bank-sbswszmb",
        connector=None,
        api_base=None,
        auth_url=None,
        credential_refs=("SBS Bank-issued credentials", "mTLS certificate", "SFTP/PGP keys"),
        specific_request=(
            "Strategic investment participation in SBS Bank Eswatini alongside a controlled, "
            "prefunded institutional relationship covering SZL and ZAR transaction banking, "
            "payments, bond-call cover, statements and exact reconciliation."
        ),
        master_sovereign=True,
        relationship_label="Investment & Institutional Banking",
        primary_currency="SZL",
        cover_tag="INVESTMENT PARTNER",
        investment_section="""### Proposed investment in the Bank

KCPL proposes to evaluate an investment in SBS Bank Eswatini — a newly licensed,
medium-sized commercial bank converted from the Swaziland Building Society — by way of
equity participation and/or a qualifying capital instrument, on terms to be set out in a
definitive subscription or investment agreement. Any investment remains subject to:

- Central Bank of Eswatini (CBE) approval of the shareholding, and beneficial-ownership and fit-and-proper requirements of the CBE and Financial Services Regulatory Authority (FSRA);
- KCPL board approval and the Bank's board and shareholder approvals;
- completion of KCPL due diligence on the Bank's licence conditions, capital adequacy, audited financials, conversion instruments and legacy building-society obligations; and
- executed subscription, shareholder and regulatory documentation.

This proposal requests information; it does not commit KCPL to subscribe, and it grants
the Bank no authority to allot shares or record an investment.

### Held funds against payment and bond-call obligations

KCPL proposes to hold dedicated funds at the Bank covering:

- approved payment obligations (the prefunded operational amount **F** above); and
- bond calls — calls under performance, guarantee, mortgage-bond or other bond-backed obligations issued or administered by the Bank — each evidenced by a Bank-authenticated call notice.

Held cover funds remain deposits on the Bank's core ledger, remain visible on
MT940/camt.053 statements, and may be released only against an authenticated call
document within the executed mandate and authenticated human maker-checker release. No
agent, adapter or automated process may release held funds. Unreleased cover remains
KCPL funds subject to the executed deposit, set-off and insolvency terms.

### Information and permissions required — investment and held funds

| Item | Required from / approval |
| --- | --- |
| Licence conditions, conversion certificate and public-company registration | Bank / CBE / FSRA |
| Audited financials, capital adequacy, share register and shareholder approvals | Bank |
| Shareholding limits, beneficial-ownership and fit-and-proper criteria | CBE / FSRA |
| Subscription/investment process, instrument terms and allotment timetable | Bank / counsel |
| Bond and guarantee call standards, call-notice format and authentication | Bank |
| Deposit, set-off, lien, insolvency and depositor-protection terms | Bank / counsel |
| Hold-and-release mandate: authorised signatories, maker-checker, limits, call verification | Bank / KCPL |
| KCPL board resolution authorising the investment and funding | KCPL |

No investment entry, allotment or hold-release is effective until executed by authorised
humans and evidenced on Bank-issued records.
""",
        extra_formal_requests=(
            "Confirm licence status and conditions with the Central Bank of Eswatini and FSRA, including the building-society conversion.",
            "Provide the investment/subscription process, share register, shareholding limits and required regulatory approvals.",
            "Define the bond-call/guarantee-call process, call-notice format, authentication and held-funds mandate.",
        ),
        extra_response_items=(
            "Licence/conversion status and regulator approvals",
            "Investment/subscription terms and process",
            "Bond-call and held-funds mandate terms",
        ),
    ),
}


def _money(value: Decimal) -> str:
    return f"{value:,.0f}"


def _mask(identifier: str) -> str:
    if identifier.isdigit():
        return "x" * max(0, len(identifier) - 4) + identifier[-4:]
    return identifier


def _source_hash() -> str:
    return hashlib.sha256(ACCOUNT_SOURCE.read_bytes()).hexdigest().upper()


def _account_rows(bank: BankEdition) -> list[dict[str, str]]:
    with ACCOUNT_SOURCE.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    return [
        row
        for row in rows
        if any(row["bank_name"].casefold() == alias.casefold() for alias in bank.account_aliases)
    ]


def _prepared_crest(destination: Path) -> None:
    with Image.open(CREST_SOURCE).convert("RGBA") as crest:
        if crest.size != (640, 640):
            crest = crest.crop((20, 145, 490, 715))
            pixels = [
                (red, green, blue, 0)
                if red > 248 and green > 248 and blue > 248
                else (red, green, blue, alpha)
                for red, green, blue, alpha in crest.get_flattened_data()
            ]
            crest.putdata(pixels)
        square = Image.new("RGBA", (640, 640), (0, 0, 0, 0))
        crest.thumbnail((580, 580), Image.Resampling.LANCZOS)
        square.alpha_composite(crest, ((640 - crest.width) // 2, (640 - crest.height) // 2))
        square.save(destination)


def _account_section(bank: BankEdition, rows: list[dict[str, str]]) -> str:
    if not rows:
        return (
            "No bank-matching row was found in the 26 August internal nostro/vostro "
            "export. A Bank-confirmed account and balance register is required.\n"
        )
    lines = [
        "| Currency | Safe identifier | Internal recorded balance | Duplicate count | Internal flags | Last update |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    totals: dict[str, Decimal] = {}
    for row in rows:
        value = Decimal(row["current_balance"])
        totals[row["currency"]] = totals.get(row["currency"], Decimal("0")) + value
        lines.append(
            f'| {row["currency"]} | `{_mask(row["account_number"])}` | '
            f'{_money(value)} | {row["duplicate_count"]} | active={row["any_active"]}; '
            f'reconciled={row["all_reconciled"]} | {row["latest_updated_at"]} |'
        )
    lines.extend(("", "Internal currency totals:"))
    lines.extend(f"- {currency}: {_money(total)}" for currency, total in sorted(totals.items()))
    lines.extend(
        (
            "",
            "These are exact sums from the supplied KoreNet export, not estimates and not "
            "Bank-confirmed balances. The internal `reconciled` flag does not prove reconciliation "
            "against a Bank-originated statement.",
        )
    )
    return "\n".join(lines) + "\n"


def _network_section(bank: BankEdition) -> str:
    dedicated = (
        f"`{bank.dedicated_ip}` — verified Azure static public-IP resource; attachment and "
        "Bank allowlisting remain to be independently confirmed."
        if bank.dedicated_ip
        else "Pending a verified dedicated public-IP resource and Bank allowlist reference."
    )
    gateway = f"`{bank.gateway}`" if bank.gateway else "Pending a bank-specific approved host"
    namespace = f"`{bank.namespace}`" if bank.namespace else "Not declared in the seven-bank edge rollout"
    return f"""
| Coordinate | Current evidence |
| --- | --- |
| Proposed gateway | {gateway} |
| Dedicated production IPv4 | {dedicated} |
| Target namespace | {namespace} |
| Shared UAT egress candidates | {', '.join(f'`{ip}`' for ip in SHARED_EGRESS)} |
| Entra tenant | `c44685be-fd01-4433-a3b6-c46d3e11b82c` |
| Target region | South Africa North |

Shared IPs may be used only when expressly approved for temporary UAT. Production should
use a dedicated egress, mTLS, immutable image digest, transactionally published DNS and a
Bank-issued allowlist reference.
"""


def build_markdown(bank: BankEdition, compact: str, prepared: str) -> str:
    rows = _account_rows(bank)
    edition = "MASTER SOVEREIGN EDITION" if bank.master_sovereign else "MASTER INSTITUTIONAL EDITION"
    connector = f"`{bank.connector}`" if bank.connector else "No approved connector path recorded"
    api = f"`{bank.api_base}`" if bank.api_base else "Bank-confirmed endpoint required"
    auth = f"`{bank.auth_url}`" if bank.auth_url else "Bank-confirmed endpoint required"
    credentials = "\n".join(f"- {item}" for item in bank.credential_refs)
    formal_requests = "\n".join(f"- {item}" for item in bank.extra_formal_requests)
    response_items = "".join(f"| {item} | |\n" for item in bank.extra_response_items)
    return f"""# KoreNation {bank.display_name} Master-Sovereign Proposal & Integration Atlas

> A bespoke proposal for {bank.display_name}: commercial model, accounts, topology,
> credentials, ACKs, statements, operating controls, formal requests, sample vault
> permission and KoreNet evidence-assessment certificate in one review document.

**Edition:** {edition}  
**Document reference:** KRN-{bank.slug.upper()}-MS-PROPOSAL-{compact}-001  
**Prepared:** {prepared}  
**Proponent:** Kore Collective (Pty) Ltd, registration 2020/118214/07  
**Bank:** {bank.legal_name}  
**BIC:** `{bank.bic}`  
**Branch/reference:** `{bank.branch}`  
**Relationship:** {bank.relationship_label}  
**Status:** Confidential proposal; subject to Bank review and definitive agreements

This document is issued by Kore Collective/KoreNet, not by {bank.legal_name}. It does not
open an account, prove a balance, issue a credential, approve a card programme, establish
a subledger or authorize movement of value.

## 1. Executive proposal

KCPL proposes a controlled, prefunded relationship with {bank.display_name} covering:

- {bank.specific_request}
- Corporate and approved individual/account-holder services where eligible.
- Authenticated API, H2H, file, callback and portal channels.
- MT940/camt statements, transaction advice and exact reconciliation.
- Optional card issuer/BIN sponsor or programme-manager capability.
- Optional Bank drawdown and common-account vault-subledger structures under separate agreements.

### Commercial funding model

Let **F** be the operational amount required to remain available.

| Component | Formula | Proposed purpose |
| --- | --- | --- |
| Operational funding | F | Approved payments, cards, fees and authenticated KCPL obligations |
| Bank allocation | 15% × F | Proposed {bank.display_name} commercial allocation |
| Kore allocation | 15% × F | Proposed KCPL/Kore allocation |
| Total initial funding | 130% × F | Operational funding plus both allocations |

Each allocation is calculated on F unless the executed agreement states otherwise. No
benefit activates until the Bank issues authenticated MT940 or camt.053 evidence and the
position reconciles exactly.

### Optional Bank drawdown

{bank.display_name} may evaluate a separately documented drawdown facility. If a flat
15% cost is agreed on drawdown D, the illustrative repayment is 115% × D. The definitive
facility must state pricing basis, tenor, repayment, security, priority, set-off,
prudential, accounting and tax treatment. This proposal grants no drawdown authority.

{bank.investment_section}
## 2. Requested account and product structure

| Requested account/product | Purpose |
| --- | --- |
| Primary {bank.primary_currency} corporate transactional | Receipts, approved payments, fees and statements |
| Operational prefunding | Maintain F for approved use |
| Bank allocation | Separately identify the Bank's agreed allocation |
| Kore allocation | Separately identify Kore's allocation |
| Collections and reconciliation | Top-ups, refunds, reversals and references |
| Payroll and bulk disbursement | Maker-checker salary and bulk-payment processing |
| Treasury liquidity | Approved call, notice, fixed deposit, FX and reserve products |
| Foreign-currency transactional | Approved international currencies |
| Settlement/correspondent | RTGS, EFT, SWIFT and approved clearing/correspondent flows |
| Card funding, settlement and reserve | Scheme settlement, fees, refunds and chargebacks |
| Bank drawdown facility | Separately governed Bank self-use |
| Common-account vault subledger | Administrative vault attribution and reconciliation |
| Escrow/safeguarding/trust | Protected-purpose funds where legally approved |

The Bank must determine product names, eligibility, ownership, segregation, account
identifiers, mandates, limits, fees, set-off and insolvency treatment.

## 3. Current internal account evidence

Primary source SHA-256: `{_source_hash()}`

{_account_section(bank, rows)}

No estimate is added where the source does not provide a value. Bank-confirmed balances
cannot be determined until authenticated Bank statements or API responses are supplied.

## 4. Connectivity and topology

{_network_section(bank)}

### Proposed per-Bank topology

`Bank channel → dedicated allowlisted mTLS edge → read-only Bank adapter → KoreNation policy → rail router → settlement/ledger → vault/subledger → ACK ingestor → reconciliation → audit`

Target design for edge-rollout banks: edge observer, read-only BIC-scoped Bank server and
mTLS gateway, minimum two replicas each, EndpointSlice readiness, immutable ACR digests,
PostgreSQL Entra principal, TLS/client-CA bindings and scoped API-token reference.

## 5. Channels, connector and endpoints

| Field | Current proposal/evidence |
| --- | --- |
| Channels | {', '.join(bank.channels)} |
| Connector | {connector} |
| API base | {api} |
| OAuth/auth URL | {auth} |
| BIC scope | `{bank.bic}` |

Configured endpoint values are integration defaults, not proof that the Bank issued or
approved them. The Bank must return authoritative UAT and production coordinates.

## 6. Credential and certificate requests

{credentials}

The Bank must also provide token audience/scopes, certificate profile, CA chain, SAN/EKU,
rotation, revocation, callback verification, SSH host-key and PGP fingerprints, and an
approved secure exchange channel. No secret or private-key value belongs in this PDF,
email or chat.

## 7. ACK, statement and reconciliation contract

| Evidence | Minimum interpretation |
| --- | --- |
| HTTP 2xx | HTTP transport receipt only |
| SFTP ACK/file presence | File transport receipt only |
| pain.002 / pacs.002 | Status represented by the Bank/scheme code |
| camt.054 / MT910 | Individual debit or credit advice |
| camt.052 | Intraday account report |
| camt.053 / MT940 | Account statement and resulting balance |

Required fields include masked account, legal owner, exact amount/currency, debit-credit
sign, booking/value timestamps and timezone, immutable Bank reference, statement-entry ID,
UETR/end-to-end ID, status/reason, restrictions, charges, reversals, sequence and integrity.

Missing or unreconciled statements keep allocations, operational use, cards, drawdowns,
treasury placements and vault-subledger benefits inactive.

## 8. Card issuing request

KCPL asks {bank.display_name} to confirm whether it can act as issuer, BIN/IIN sponsor or
programme manager and to provide supported schemes, products, processors, authorization
interfaces, EMV/personalization, HSM ceremonies, tokenization, 3-D Secure, PCI boundaries,
fraud, clearing, settlement, reserves, refunds, disputes and chargeback arrangements.

No live issuance is represented or authorized by this proposal.

## 9. Our formal requests to {bank.display_name}

### Business and legal

- Nominate relationship, product, legal, technical, security, operations and incident owners.
- Confirm contracting entity, branch, regulator and approved product structure.
- Supply KYC/FICA, beneficial ownership, board resolution and signatory requirements.
- Review the 130% funding waterfall, optional drawdown and subledger permission.
- Provide pricing, limits, cut-offs, value dates, mandates, set-off, custody and insolvency terms.
{formal_requests}

### Technical and security

- Supply UAT/production API, OAuth, SFTP, callback and DR endpoints.
- Provide Bank source CIDRs and requirements for allowlisting the selected KoreNet egress.
- Issue allowlist and mTLS onboarding references.
- Supply OpenAPI, ISO 20022/file schemas, test data and certification cases.
- Issue separate UAT and production credentials through the secure channel.

### Statements and operations

- Provide MT940/camt.053 for all in-scope funds plus camt.052/camt.054 where supported.
- Define status/reason codes, duplicate, correction, return, reversal and timeout rules.
- Certify non-value UAT and exact statement reconciliation.
- Name the UAT and production approvers and incident escalation contacts.

## 10. Delivery and UAT roadmap

| Phase | Deliverable | Exit evidence |
| --- | --- | --- |
| Business/legal | KYC, term sheet, product/account design | Named owners and review mandate |
| Technical design | IPs, endpoints, credentials, schemas, DR | Approved design |
| UAT | Positive/negative transport, ACK and statement tests | Bank-signed UAT certificate |
| Production prep | Dedicated edge, production credentials, monitoring | Bank/KCPL approvals |
| Controlled pilot | Statements first, limited non-value/value scope as authorized | Exact reconciliation |
| Scale | Additional currencies, cards, subledger, drawdown | Separate approvals |

## 11. Runbooks and operational boundary

Applicable repository controls include the ACTIVE shadow-only
`RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001`, database infrastructure/bootstrap runbooks,
mTLS rotation, credential identity provisioning where available, statement/reconciliation
procedures and Bank-specific H2H validation where registered.

Runbook presence grants no execution authority. Live state changes require the registered
executor, exact human confirmation, PNR preflight, clear kill switch, signed approval
envelope, audit and rollback. Financial actions additionally require the Bank mandate and
authenticated human maker-checker controls.

## 12. Sample permission: vault under common account

Subject to definitive account, custody, data and operating agreements, {bank.legal_name}
permits vault **[vault ID]** to be represented as a segregated memorandum subledger under
common account **[Bank-issued masked identifier]** solely for attribution,
reconciliation, reporting, custody administration and audit.

The parties agree:

- The Bank core ledger and Bank-issued statements remain authoritative.
- The subledger cannot create or alter a deposit, balance, availability or proof of funds.
- It is not a separate account unless the Bank expressly confirms otherwise.
- Legal/beneficial owners, KCPL capacity, custody, restrictions and risk bearer are recorded.
- Administrative segregation is not represented as legal segregation without counsel approval.
- No amount is double counted across account, vault, treasury, collateral or settlement.
- No debit, payment, beneficiary, settlement or standing-instruction authority is granted.
- MT940/camt.053 controls end-of-day reconciliation; unresolved entries are quarantined.
- Set-off, lien, insolvency, depositor protection and termination require executed schedules.

### Permission information and signatures

| Field | Bank/KCPL response |
| --- | --- |
| Common-account holder and masked identifier | |
| Vault ID, purpose, currency and beneficial owner | |
| KCPL legal capacity and custody responsibility | |
| Set-off/lien and insolvency treatment | |
| Statement format and reconciliation SLA | |
| Governing law and termination | |
| Bank authorized signatory/title/date | |
| KCPL authorized signatory/title/date | |
| Bank and KCPL counsel review | |

This sample grants no authority until finalized and signed by required authorized humans.

## 13. Requested Bank response pack

| Response item | Bank response/reference |
| --- | --- |
| Relationship and product owners | |
| Legal entity, branch and regulator | |
| Secure onboarding channel | |
| Account/product structure | |
| Commercial model comments | |
| Network/allowlist coordinates | |
| Credential/certificate process | |
| ACK/statement specifications | |
| Card capability | |
| Subledger review | |
{response_items}| UAT and production approvers | |

## 14. KoreNet evidence-assessment certificate

**Certificate:** `KRN-{bank.slug.upper()}-INTEGRATION-ASSESSMENT-{compact}-001`  
**Issuer:** Kore Collective (Pty) Ltd / KoreNet  
**Subject:** {bank.display_name} proposal and integration evidence surface  
**Classification:** KoreNet evidence assessment; not Bank-issued

KoreNet certifies only that the examined repository contains this proposal, the stated
bank identity/BIC configuration, the disclosed internal account rows (if any), the
declared channels/topology and the relevant onboarding/runbook contracts. It does not
certify Bank account ownership, balance, funds availability, connectivity, settlement,
licensing, card approval, custody or authority to transact.

| Reviewer | Name/title | Signature | Date |
| --- | --- | --- | --- |
| KCPL authorized reviewer | | | |
| Independent evidence reviewer | | | |
| Bank representative, if independently confirming | | | |

## 15. Evidence sources and conclusion

- `Scripts/generate_sa_bank_handoff_packs.py`
- `config/runbooks/RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml`
- `deliverables/nostro-vostro/2026-08-26/korenet-nostro-vostro-accounts-20260826.csv`
- Applicable `config/banks/*.yaml` profile or registry declaration
- Bank-specific connector and onboarding documents where listed

The proposal is ready for {bank.display_name} discovery and review. Production readiness
cannot be claimed until Bank-originated accounts, credentials, allowlisting, statements,
UAT certification, mandates and approvals are supplied and independently validated.
"""


def render_bank(bank: BankEdition, output_dir: Path, issue_date: str) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    compact = issue_compact(issue_date)
    markdown_path = output_dir / f"KORENATION_{bank.slug.upper()}_MASTER_SOVEREIGN_PROPOSAL_{compact}.md"
    pdf_path = markdown_path.with_suffix(".pdf")
    markdown_path.write_text(
        build_markdown(bank, compact, issue_prepared(issue_date)), encoding="utf-8"
    )
    blocks = branding.parse_markdown(markdown_path)
    if not blocks or blocks[0].kind != "h":
        raise ValueError(f"Missing title for {bank.slug}")
    with tempfile.TemporaryDirectory(prefix=f"{bank.slug}-crest-") as temp_dir:
        crest = Path(temp_dir) / "crest.png"
        _prepared_crest(crest)
        branding.CREST_PATH = crest
        branding.CREST_SIZE_MM = 46
        branding.CONFIDENTIAL_NOTE = (
            f"CONFIDENTIAL — {bank.display_name} proposal — No authority conferred."
        )
        tier = "MASTER SOVEREIGN" if bank.master_sovereign else "MASTER INSTITUTIONAL"
        tag = f" • {bank.cover_tag}" if bank.cover_tag else ""
        cover_kind = f"{tier}{tag} • PROPOSAL & INTEGRATION ATLAS"
        branding.render_pdf(
            blocks[1:],
            pdf_path,
            blocks[0].text,
            bank.display_name,
            cover_kind=cover_kind,
        )
    return markdown_path, pdf_path


def assemble_delivery_pack(
    rendered: list[tuple[BankEdition, Path]], issue_date: str
) -> tuple[Path, Path]:
    pack_dir = REPO_ROOT / "deliverables" / f"FINAL_SA_BANK_MASTER_SOVEREIGN_PACK_{issue_date}"
    if pack_dir.exists():
        shutil.rmtree(pack_dir)
    pack_dir.mkdir(parents=True)

    manifest = {
        "schema": "korenation.sa-bank-master-sovereign-pack/v1",
        "issueDate": issue_date,
        "publisher": "Kore Collective (Pty) Ltd",
        "accountSource": str(ACCOUNT_SOURCE.relative_to(REPO_ROOT)).replace("\\", "/"),
        "accountSourceSha256": _source_hash(),
        "documents": [],
    }
    for index, (bank, source_pdf) in enumerate(rendered, start=1):
        filename = f"{index:02d}_{bank.slug.upper()}_ALL_IN_ONE_MASTER_SOVEREIGN_PROPOSAL.pdf"
        destination = pack_dir / filename
        shutil.copy2(source_pdf, destination)
        manifest["documents"].append(
            {
                "bank": bank.display_name,
                "legalName": bank.legal_name,
                "bic": bank.bic,
                "filename": filename,
                "sha256": hashlib.sha256(destination.read_bytes()).hexdigest().upper(),
                "sizeBytes": destination.stat().st_size,
                "masterSovereign": bank.master_sovereign,
            }
        )

    manifest_path = pack_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    zip_path = pack_dir.with_suffix(".zip")
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for item in sorted(pack_dir.iterdir()):
            archive.write(item, item.name)
    return pack_dir, zip_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bank", choices=[*BANKS, "all"], default="all")
    parser.add_argument("--issue-date", default=ISSUE_DATE)
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    output_dir = args.output_dir or (
        REPO_ROOT / "deliverables" / "sa-bank-master-sovereign-proposals" / args.issue_date
    )
    selected = BANKS.values() if args.bank == "all" else (BANKS[args.bank],)
    rendered: list[tuple[BankEdition, Path]] = []
    for bank in selected:
        markdown, pdf = render_bank(bank, output_dir / bank.slug, args.issue_date)
        rendered.append((bank, pdf))
        print(f"{bank.slug}: {markdown} | {pdf}")
    if args.bank == "all":
        pack_dir, zip_path = assemble_delivery_pack(rendered, args.issue_date)
        print(f"delivery-pack: {pack_dir}")
        print(f"delivery-zip: {zip_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())