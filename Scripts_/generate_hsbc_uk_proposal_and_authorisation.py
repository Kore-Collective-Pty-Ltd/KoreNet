#!/usr/bin/env python3
"""Generate the HSBC UK proposal and GBP 250m gateway authorization PDFs."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import generate_sa_bank_master_sovereign_proposals as bank_generator
import generate_uganda_grant_docs_korenation_branding as branding

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = REPO_ROOT / "deliverables" / "hsbc-uk" / "2026-08-28"
AUTH_SOURCE = OUTPUT_DIR / "SAMPLE_HSBC_UK_LEDGER_GATEWAY_AUTHORISATION_GBP250M_20260828.md"

HSBC = bank_generator.BankEdition(
    slug="hsbc-uk",
    legal_name="HSBC UK Bank plc / HSBC to confirm contracting entity",
    display_name="HSBC UK",
    bic="HBUKGB4B / HSBC to confirm applicable BIC",
    branch="PENDING HSBC CONFIRMATION",
    account_aliases=("HSBC UK Bank PLC",),
    channels=("Open Banking API", "Host-to-Host", "Managed File Transfer", "HSBCnet", "CHAPS", "SWIFT"),
    gateway="edge-hsbc-uk-westeurope",
    dedicated_ip=None,
    namespace=None,
    connector=None,
    api_base="https://api.hsbc.com/open-banking/v3.1",
    auth_url=None,
    credential_refs=(
        "HSBC-issued OAuth 2.0 client ID",
        "HSBC-issued client secret or approved private-key authentication",
        "HSBC-approved mTLS client certificate",
        "HSBC channel/application identifier",
        "Account consent and entitlement identifiers",
        "SSH and PGP public-key registrations where applicable",
    ),
    specific_request=(
        "UK corporate and institutional transaction banking, GBP CHAPS/SWIFT settlement, "
        "multi-currency treasury, account and statement reporting, cards, a controlled "
        "ledger gateway capped at GBP 250 million, and common-account vault-subledger review."
    ),
    master_sovereign=True,
    relationship_label="UK Corporate, Treasury & Ledger Gateway",
)


def _render_authorization(output: Path) -> None:
    blocks = branding.parse_markdown(AUTH_SOURCE)
    if not blocks or blocks[0].kind != "h":
        raise ValueError("Authorization source must begin with a title")
    with tempfile.TemporaryDirectory(prefix="hsbc-authorization-crest-") as temp_dir:
        crest = Path(temp_dir) / "crest.png"
        bank_generator._prepared_crest(crest)
        branding.CREST_PATH = crest
        branding.CREST_SIZE_MM = 46
        branding.CONFIDENTIAL_NOTE = (
            "CONFIDENTIAL — Sample HSBC UK authorization — No authority until signed."
        )
        branding.render_pdf(
            blocks[1:],
            output,
            blocks[0].text,
            "HSBC UK Ledger Gateway Authorization",
            cover_kind="SAMPLE AUTHORISATION • GBP 250 MILLION HARD CAP",
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    markdown, proposal_pdf = bank_generator.render_bank(HSBC, args.output_dir)
    dated_markdown = args.output_dir / "KORENATION_HSBC_UK_MASTER_SOVEREIGN_PROPOSAL_20260828.md"
    dated_pdf = dated_markdown.with_suffix(".pdf")
    if markdown != dated_markdown:
        markdown.replace(dated_markdown)
        proposal_pdf.unlink(missing_ok=True)
        markdown = dated_markdown
        proposal_pdf = dated_pdf
    corrected = markdown.read_text(encoding="utf-8")
    corrected = corrected.replace("27 August 2026", "28 August 2026")
    corrected = corrected.replace("20260827", "20260828")
    corrected = corrected.replace(
        "### Optional Bank drawdown",
        "### Proposed GBP 250 million ledger gateway\n\n"
        "KCPL requests a controlled HSBC ledger gateway with a hard GBP 250,000,000 "
        "aggregate gross outstanding exposure cap. Read/evidence access is requested; "
        "payment submission remains separately selectable, mandate-controlled and inactive "
        "until HSBC signs the companion authorization. The cap grants no overdraft, credit, "
        "funding commitment or balance representation.\n\n"
        "### Optional Bank drawdown",
    )
    corrected = corrected.replace(
        "## 14. KoreNet evidence-assessment certificate",
        "## 14. Companion authorization request\n\n"
        "The separate `SAMPLE_HSBC_UK_LEDGER_GATEWAY_AUTHORISATION_GBP250M_20260828.pdf` "
        "defines the requested functions, hard-cap computation, no-netting rule, GBP-only "
        "default, no-overdraft boundary, maker-checker, ACK/finality, reconciliation, UAT, "
        "suspension and signature schedule. It is a sample until HSBC and KCPL execute it.\n\n"
        "## 15. KoreNet evidence-assessment certificate",
    )
    corrected = corrected.replace("## 15. Evidence sources and conclusion", "## 16. Evidence sources and conclusion")
    markdown.write_text(corrected, encoding="utf-8")

    blocks = branding.parse_markdown(markdown)
    with tempfile.TemporaryDirectory(prefix="hsbc-proposal-crest-") as temp_dir:
        crest = Path(temp_dir) / "crest.png"
        bank_generator._prepared_crest(crest)
        branding.CREST_PATH = crest
        branding.CREST_SIZE_MM = 46
        branding.CONFIDENTIAL_NOTE = "CONFIDENTIAL — HSBC UK proposal — No authority conferred."
        branding.render_pdf(
            blocks[1:],
            proposal_pdf,
            blocks[0].text,
            "HSBC UK",
            cover_kind="MASTER SOVEREIGN • HSBC UK • PROPOSAL & INTEGRATION ATLAS",
        )

    authorization_pdf = args.output_dir / "SAMPLE_HSBC_UK_LEDGER_GATEWAY_AUTHORISATION_GBP250M_20260828.pdf"
    _render_authorization(authorization_pdf)
    print(f"proposal: {proposal_pdf}")
    print(f"authorization: {authorization_pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())