#!/usr/bin/env python3
"""Generate the Fidelity Institutional US all-in-one proposal and delivery pack."""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
import zipfile
from pathlib import Path

import generate_sa_bank_master_sovereign_proposals as bank_generator
import generate_uganda_grant_docs_korenation_branding as branding

REPO_ROOT = Path(__file__).resolve().parent.parent
ISSUE_DATE = "2026-09-02"
ISSUE_DATE_COMPACT = "20260902"
OUTPUT_DIR = REPO_ROOT / "deliverables" / "fidelity-us" / ISSUE_DATE

FIDELITY = bank_generator.BankEdition(
    slug="fidelity-us",
    legal_name="Fidelity Investments / Fidelity Institutional contracting entity to be confirmed",
    display_name="Fidelity Institutional",
    bic="PENDING FIDELITY AND SETTLEMENT-BANK CONFIRMATION",
    branch="Repository reference FIDEUS33 is unverified; confirmation required",
    account_aliases=("Fidelity Investments", "Fidelity Institutional", "Fidelity USA"),
    channels=(
        "Fidelity institutional portal",
        "API or managed file transfer where approved",
        "ACH",
        "Fedwire",
        "SWIFT through confirmed settlement bank",
        "DTC/NSCC custody and securities processing where eligible",
    ),
    gateway="fidelity.bank.korenet.cloud",
    dedicated_ip=None,
    namespace=None,
    connector=None,
    api_base=None,
    auth_url=None,
    credential_refs=(
        "Fidelity-issued institutional client and organization identifiers",
        "Approved API, file-transfer or portal credentials",
        "mTLS certificate and OAuth/private-key authentication profile where supported",
        "Account, custody, entitlement and settlement-bank identifiers",
        "SSH and PGP registrations where managed file transfer is approved",
    ),
    specific_request=(
        "US institutional brokerage and custody, corporate cash management, USD treasury, "
        "securities settlement, ACH/Fedwire disbursement through confirmed banking partners, "
        "multi-currency services, cards where eligible, and statement-led reconciliation."
    ),
    master_sovereign=True,
    relationship_label="US Institutional Brokerage, Custody & Treasury",
)


def _build_markdown() -> str:
    text = bank_generator.build_markdown(FIDELITY)
    replacements = {
        "20260827": ISSUE_DATE_COMPACT,
        "27 August 2026": "2 September 2026",
        "Primary ZAR corporate transactional": "Primary USD corporate cash-management",
        "RTGS, EFT, SWIFT and approved clearing/correspondent flows": (
            "ACH, Fedwire, CHIPS, SWIFT and approved clearing/correspondent flows"
        ),
        "KYC/FICA, beneficial ownership": (
            "KYC/CIP, beneficial ownership, sanctions and tax-residency"
        ),
        "MT940/camt.053 evidence": (
            "authenticated custodian or settlement-bank statements, BAI2, MT940 or camt.053 evidence"
        ),
        "MT940/camt.053 for all in-scope funds plus camt.052/camt.054 where supported": (
            "custodian and settlement-bank statements for all in-scope assets and cash, "
            "including BAI2, MT940 or camt messages where supported"
        ),
        "MT940/camt.053 controls end-of-day reconciliation": (
            "authenticated custodian or settlement-bank reporting controls end-of-day reconciliation"
        ),
        "Bank core ledger and Bank-issued statements": (
            "Fidelity books and records plus custodian or settlement-bank statements"
        ),
        "Bank-confirmed account and balance register": (
            "Fidelity-confirmed custody, account and cash-balance register"
        ),
        "Bank-confirmed balances": "Fidelity- or settlement-bank-confirmed balances",
        "Bank statements or API responses": "Fidelity/custodian statements or authenticated API responses",
        "Target region | South Africa North": "Target region | United States region to be selected after data-residency and Fidelity review",
        "Target namespace | Not declared in the seven-bank edge rollout": (
            "Target namespace | Pending a Fidelity-specific reviewed deployment design"
        ),
        "Pending a verified dedicated public-IP resource and Bank allowlist reference.": (
            "Pending a verified dedicated public-IP resource and Fidelity/settlement-bank allowlist reference."
        ),
        "Bank channel →": "Fidelity or confirmed settlement-bank channel →",
        "Bank-issued allowlist reference": "Fidelity- or settlement-bank-issued allowlist reference",
        "Bank source CIDRs": "Fidelity and settlement-bank source CIDRs",
        "Bank-signed UAT certificate": "Fidelity/custodian-signed UAT certificate",
        "Bank/KCPL approvals": "Fidelity/custodian/KCPL approvals",
        "Bank-specific H2H validation": "counterparty-specific H2H validation",
        "ACTIVE shadow-only\n`RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001`": (
            "applicable shadow-only edge-observer rollout controls"
        ),
        "the stated\nbank identity/BIC configuration": (
            "the disclosed repository identity references and their unverified status"
        ),
        "Applicable `config/banks/*.yaml` profile or registry declaration": (
            "Legacy Fidelity onboarding and ingress declarations, treated as unverified integration inputs"
        ),
        "- `config/runbooks/RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml`": (
            "- Applicable edge-observer, identity, credential and deployment controls; "
            "no Fidelity production rollout runbook is asserted"
        ),
        "| Bank drawdown facility | Separately governed Bank self-use |": (
            "| Credit or liquidity facility | Separately underwritten and governed, if offered |"
        ),
        "| Common-account vault subledger | Administrative vault attribution and reconciliation |": (
            "| Custody-account memorandum subledger | Administrative attribution and reconciliation only |"
        ),
    }
    for old, new in replacements.items():
        text = text.replace(old, new)

    identity_section = """
## 1A. Counterparty identity and regulatory boundary

Fidelity Investments is a financial-services group, not a single depository bank. Before
contracting, Fidelity must identify the exact broker-dealer, custodian, clearing entity,
transfer agent and any FDIC-insured program or settlement bank relevant to each product.
The repository values `FIDEUS33`, `FMRCZAJJ` and `000000017` are not treated as verified
Fidelity banking coordinates and must not be used for value movement or allowlisting.

The definitive response must identify applicable SEC/FINRA registrations, SIPC coverage,
FDIC pass-through eligibility if any, customer-protection treatment, UCC Article 8 custody,
OFAC/BSA/AML obligations, data-residency terms and the authoritative ACH/Fedwire/SWIFT
routing instructions. Brokerage assets, bank deposits and memorandum subledgers must be
reported separately and must never be represented as interchangeable protections.
"""
    text = text.replace("### Commercial funding model", identity_section + "\n### Commercial funding model")
    text = text.replace(
        "Each allocation is calculated on F unless the executed agreement states otherwise.",
        "The 130% model is a commercial proposal only and is subject to Fidelity legal, "
        "regulatory, custody, capital, conflicts and product review. Each allocation is "
        "calculated on F unless the executed agreement states otherwise.",
    )
    text = text.replace(
        "No\nbenefit activates until the Bank issues authenticated MT940 or camt.053 evidence and the\n"
        "position reconciles exactly.",
        "No benefit activates until Fidelity and each relevant custodian or settlement bank issue "
        "authenticated statements and the position reconciles exactly.",
    )
    text = text.replace(
        "Optional card issuer/BIN sponsor or programme-manager capability.",
        "Optional card, cash-management or sponsor-bank capability where Fidelity and its "
        "identified banking partner confirm eligibility.",
    )
    text = text.replace(
        "Optional Bank drawdown and common-account vault-subledger structures under separate agreements.",
        "Optional separately documented credit facility and custody-account memorandum "
        "subledger structures under definitive agreements.",
    )
    text = text.replace("### Optional Bank drawdown", "### Optional separately underwritten credit facility")
    text = text.replace("This proposal grants no drawdown authority.", "This proposal grants no credit or drawdown authority.")
    return text


def _render_pdf(markdown: Path, pdf: Path) -> None:
    blocks = branding.parse_markdown(markdown)
    if not blocks or blocks[0].kind != "h":
        raise ValueError("Fidelity proposal must begin with a title")
    with tempfile.TemporaryDirectory(prefix="fidelity-us-proposal-crest-") as temp_dir:
        crest = Path(temp_dir) / "crest.png"
        bank_generator._prepared_crest(crest)
        branding.CREST_PATH = crest
        branding.CREST_SIZE_MM = 46
        branding.CONFIDENTIAL_NOTE = "CONFIDENTIAL - Fidelity US proposal - No authority conferred."
        branding.render_pdf(
            blocks[1:],
            pdf,
            blocks[0].text,
            "Fidelity Institutional",
            cover_kind="MASTER SOVEREIGN - US INSTITUTIONAL - ALL-IN-ONE PROPOSAL",
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    stem = f"KORENATION_FIDELITY_US_ALL_IN_ONE_MASTER_SOVEREIGN_PROPOSAL_{ISSUE_DATE_COMPACT}"
    markdown = args.output_dir / f"{stem}.md"
    pdf = args.output_dir / f"{stem}.pdf"
    markdown.write_text(_build_markdown(), encoding="utf-8")
    _render_pdf(markdown, pdf)

    documents = []
    for path in (markdown, pdf):
        documents.append(
            {
                "filename": path.name,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest().upper(),
                "sizeBytes": path.stat().st_size,
            }
        )
    manifest = args.output_dir / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "schema": "korenation.fidelity-us-proposal/v1",
                "issueDate": ISSUE_DATE,
                "counterparty": "Fidelity Institutional - exact legal entity pending confirmation",
                "status": "proposal-only",
                "documents": documents,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    archive = args.output_dir / f"{stem}.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in (markdown, pdf, manifest):
            bundle.write(path, path.name)
    print(f"markdown: {markdown}")
    print(f"pdf: {pdf}")
    print(f"manifest: {manifest}")
    print(f"zip: {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())