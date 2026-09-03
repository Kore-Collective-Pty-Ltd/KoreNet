#!/usr/bin/env python3
"""Generate detailed, proposal-only institution grant packs from the registry."""

from __future__ import annotations

import argparse
import importlib.util
import json
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[1]
COUNTRY_GENERATOR_PATH = (
    REPO_ROOT / "Scripts" / "generate_country_grant_proposal_packs.py"
)


def load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BASE = load_module("country_grant_proposal_generator", COUNTRY_GENERATOR_PATH)
PROPOSAL_STATUS = BASE.PROPOSAL_STATUS
REGISTRY_PATH = BASE.REGISTRY_PATH
DOCUMENTS = (
    "00_Cover_Letter.pdf",
    "01_Executive_Institution_Proposal.pdf",
    "02_Institution_and_Funding_Profile.pdf",
    "03_Technical_Integration_Overview.pdf",
    "04_Governance_Due_Diligence_and_Controls.pdf",
    "05_Implementation_and_Engagement_Plan.pdf",
)


def load_institutions() -> list[dict[str, Any]]:
    registry = load_module("institution_registry", REGISTRY_PATH)
    institutions = registry.KEY_INSTITUTIONS
    if not isinstance(institutions, list) or not institutions:
        raise RuntimeError("Institution registry returned no records")
    return institutions


def validate_institution(institution: dict[str, Any]) -> dict[str, Any]:
    required = ("name", "abbr", "hq", "type", "grant_usd", "currency", "fx_rate")
    missing = [field for field in required if institution.get(field) in (None, "")]
    if missing:
        raise ValueError(
            f"{institution.get('name', 'Unknown institution')} missing: {', '.join(missing)}"
        )

    grant_usd = BASE.decimal_value(institution["grant_usd"], "grant_usd")
    fx_rate = BASE.decimal_value(institution["fx_rate"], "fx_rate")
    local_equivalent = grant_usd * fx_rate
    return {
        **institution,
        "grant_usd_decimal": grant_usd,
        "fx_rate_decimal": fx_rate,
        "local_equivalent_decimal": local_equivalent,
    }


def institution_facts(
    institution: dict[str, Any], registry_sha256: str
) -> list[tuple[str, str]]:
    return [
        ("Institution", institution["name"]),
        ("Abbreviation", institution["abbr"]),
        ("Registry classification", institution["type"]),
        ("Registry headquarters", institution["hq"]),
        ("Proposal currency", institution["currency"]),
        (
            "Configured FX rate",
            f"1 USD = {institution['fx_rate_decimal']} {institution['currency']}",
        ),
        (
            "Proposed USD amount",
            BASE.money(institution["grant_usd_decimal"], "USD"),
        ),
        (
            "Calculated currency equivalent",
            BASE.money(
                institution["local_equivalent_decimal"], institution["currency"]
            ),
        ),
        ("Calculation", "Proposed USD amount x configured registry FX rate"),
        ("Registry SHA-256", registry_sha256),
        ("Legal status", PROPOSAL_STATUS),
    ]


def cover_letter(institution: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    BASE.add_section(
        story,
        "Addressee",
        [
            f"To: The authorized governing and executive representatives of {institution['name']} ({institution['abbr']})",
            f"Registry headquarters: {institution['hq']}",
        ],
    )
    BASE.add_section(
        story,
        "Purpose",
        [
            "KoreNation presents this non-binding institutional development and infrastructure funding proposal for authorized review, due diligence, and structured engagement.",
            f"The configured proposal ceiling is {BASE.money(institution['grant_usd_decimal'], 'USD')}, with a registry-calculated equivalent of {BASE.money(institution['local_equivalent_decimal'], institution['currency'])} at {institution['fx_rate_decimal']} {institution['currency']} per USD.",
            "This document is not a payment instruction, funding commitment, account confirmation, proof of funds, or evidence of disbursement.",
        ],
    )
    BASE.add_section(
        story,
        "Requested next step",
        [
            "Nominate authorized legal, compliance, finance, programme, security, and technical representatives for controlled discovery and due diligence.",
            "No credentials, production access, financial instruction, or value movement is requested through this pack.",
        ],
    )
    BASE.add_facts(story, institution_facts(institution, registry_sha256))
    return story


def executive_proposal(institution: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    BASE.add_facts(story, institution_facts(institution, registry_sha256))
    BASE.add_section(
        story,
        "Proposal objective",
        [
            f"Establish a transparent framework through which eligible programmes involving {institution['name']} may be assessed, governed, monitored, and independently audited.",
            "Programme scope, counterparties, beneficiaries, milestones, procurement routes, drawdown conditions, and reporting obligations remain subject to authorized bilateral definition and executed agreements.",
        ],
    )
    BASE.add_section(
        story,
        "Conditions precedent",
        [
            "Verified authority and identity; governing-body approval where required; legal, regulatory, sanctions, AML, anti-bribery, procurement, tax, privacy, and cybersecurity review; verified banking arrangements; signed agreements; approved reporting; and independent human authorization.",
            "No AI agent may approve or activate this proposal. Any future state change remains gated by registered runbooks, exact human confirmation, RS256 approval, PNR preflight, kill-switch clearance, RBAC, Workload Identity, mTLS, and immutable audit evidence.",
        ],
    )
    BASE.add_section(
        story,
        "Explicit exclusions",
        [
            "No funds are reserved, committed, transferred, settled, or available for withdrawal by this pack.",
            "No vault, account, JWT, mTLS certificate, API key, UETR, payment message, ledger entry, receipt, or proof-of-funds artifact is created or represented.",
        ],
    )
    return story


def institution_profile(institution: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    BASE.add_section(
        story,
        "Registry-grounded institution profile",
        [
            "The values below are reproduced from the KoreNet key institutions registry. They are proposal configuration data and are not independently asserted as current institutional, legal, market, or financial records.",
        ],
    )
    BASE.add_facts(story, institution_facts(institution, registry_sha256))
    BASE.add_section(
        story,
        "Funding calculation",
        [
            f"{BASE.money(institution['grant_usd_decimal'], 'USD')} x {institution['fx_rate_decimal']} {institution['currency']} per USD = {BASE.money(institution['local_equivalent_decimal'], institution['currency'])}.",
            "The configured FX value is preserved exactly from the registry. Authorized parties must validate or replace it with an approved dated market source before any binding decision.",
        ],
    )
    BASE.add_section(
        story,
        "Details requiring institutional completion",
        [
            "Mandate fit, governing authority, eligible programmes, implementation partners, beneficiary criteria, procurement controls, milestones, reporting, audit, bank accounts, tax, governing law, dispute resolution, and financial terms must be completed from verified institution records.",
        ],
    )
    return story


def technical_overview(institution: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    BASE.add_facts(story, institution_facts(institution, registry_sha256)[:6])
    BASE.add_section(
        story,
        "Proposed technical posture",
        [
            "Initial engagement is read-only and shadow-mode: architecture discovery, standards mapping, synthetic testing, health checks, evidence capture, security review, and reconciliation design. It cannot initiate payments or move value.",
            "KoreNet Layer 3 supplies governed connectivity and messaging boundaries. Any Layer 4 settlement or ledger capability remains unavailable until separately authorized and production-ready.",
        ],
    )
    BASE.add_section(
        story,
        "Security and identity controls",
        [
            "Microsoft Entra Workload Identity, least-privilege RBAC, Azure Key Vault, TLS 1.3 mutual authentication, unified JWT validation, per-service LICK request signatures, nonce and replay controls, correlation IDs, and immutable audit events.",
            "Credentials must be supplied only through an approved secure handoff and stored in Key Vault. This pack contains no secrets, tokens, passwords, keys, certificates, account identifiers, or authenticated endpoints.",
        ],
    )
    BASE.add_section(
        story,
        "Integration design inputs",
        [
            f"Authorized representatives of {institution['name']} must provide approved interface standards, security requirements, data classifications, test environments, service levels, incident routes, and change-control requirements.",
            "Every future mutation requires a fixed-scope runbook, immutable artifacts, server-side validation, signed approval, PNR and kill-switch gates, health verification, and rollback.",
        ],
    )
    return story


def governance_controls(institution: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    BASE.add_facts(story, institution_facts(institution, registry_sha256)[-5:])
    BASE.add_section(
        story,
        "Decision authority",
        [
            f"Only verified authorized representatives of {institution['name']} and KoreNet governance may approve binding arrangements within their respective mandates.",
            "AI systems may prepare proposals, evidence, diagnostics, and analysis. They may not sign, approve, deny, release, redirect, or execute grants, payments, settlements, bank instructions, or deployments.",
        ],
    )
    BASE.add_section(
        story,
        "Due-diligence workstreams",
        [
            "Constitutive authority and mandate; authorized representatives; sanctions and AML/CFT; anti-bribery; procurement integrity; conflicts of interest; tax; privacy; cybersecurity; operational resilience; programme capacity; banking validation; and independent legal review.",
            "Every finding must identify its source, date, scope, limitations, and confidence. Missing or conflicting evidence must be reported, not inferred.",
        ],
    )
    BASE.add_section(
        story,
        "Audit, revocation, and fail-closed controls",
        [
            "Future actions must record actor, authority, parameters, approvals, correlation and causation identifiers, timestamps, results, errors, and rollback status.",
            "Access and authority remain revocable. PNR, kill-switch, compliance, security, or evidence failure closes the execution gate.",
        ],
    )
    return story


def implementation_plan(institution: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    BASE.add_facts(story, institution_facts(institution, registry_sha256)[:6])
    phases = (
        (
            "Phase 1 - Authorized discovery",
            "Confirm mandate, representatives, objectives, source records, legal perimeter, counterparties, and data-sharing boundaries.",
        ),
        (
            "Phase 2 - Due diligence",
            "Complete institutional, legal, regulatory, compliance, banking, procurement, security, privacy, and operational-capacity assessments.",
        ),
        (
            "Phase 3 - Programme and solution design",
            "Agree eligible programme scope, milestones, controls, reporting, audit, technical interfaces, and synthetic test plans.",
        ),
        (
            "Phase 4 - Sandbox rehearsal",
            "Use synthetic data only; validate identity, mTLS, JWT, LICK, event routing, reconciliation, incident handling, kill switch, and rollback.",
        ),
        (
            "Phase 5 - Human authorization",
            "Execute binding agreements and obtain all institutional, legal, compliance, banking, and KoreNet governance approvals.",
        ),
        (
            "Phase 6 - Controlled activation",
            "Only after every gate passes, use a registered runbook with immutable artifacts, exact confirmation, RS256 approval, PNR preflight, and post-action verification.",
        ),
    )
    for heading, paragraph in phases:
        BASE.add_section(story, heading, [paragraph])
    BASE.add_section(
        story,
        "Information required from authorized representatives",
        [
            "Official institution and representative identities; mandate and authority instruments; programme documents; legal and regulatory requirements; approved banking coordinates through secure channels; technical contacts; security requirements; data classifications; reporting; and escalation contacts.",
            "No secret or financial credential should be sent by email, chat, or included in this pack.",
        ],
    )
    BASE.add_section(
        story,
        "Completion criteria",
        [
            "Source records verified; mandate fit confirmed; due diligence accepted; agreements executed; programme, implementation, and audit plans approved; sandbox evidence passed; credentials securely provisioned where applicable; readiness confirmed; PNR armed; kill switch clear; and human approval obtained for the exact action.",
        ],
    )
    return story


StoryBuilder = Callable[[dict[str, Any], str], list[Any]]
BUILDERS: tuple[tuple[str, str, StoryBuilder], ...] = (
    (DOCUMENTS[0], "Institutional Development Proposal Cover Letter", cover_letter),
    (DOCUMENTS[1], "Executive Institution Grant Proposal", executive_proposal),
    (DOCUMENTS[2], "Institution and Funding Profile", institution_profile),
    (DOCUMENTS[3], "Technical Integration Overview", technical_overview),
    (DOCUMENTS[4], "Governance, Due Diligence and Controls", governance_controls),
    (DOCUMENTS[5], "Implementation and Engagement Plan", implementation_plan),
)


def generate_institution_pack(
    institution: dict[str, Any],
    output_root: Path,
    as_of_date: date,
    registry_sha256: str,
) -> dict[str, Any]:
    validated = validate_institution(institution)
    slug = BASE.slugify(validated["name"])
    institution_dir = output_root / "institutions" / slug
    archive_dir = output_root / "archives"
    archive_dir.mkdir(parents=True, exist_ok=True)

    documents = []
    for filename, title, builder in BUILDERS:
        path = institution_dir / filename
        BASE.build_pdf(
            path,
            title,
            validated,
            registry_sha256,
            as_of_date,
            builder,
        )
        documents.append(
            {
                "filename": filename,
                "title": title,
                "sha256": BASE.file_sha256(path),
                "sizeBytes": path.stat().st_size,
            }
        )

    manifest = {
        "schema": "korenet.institution-grant-proposal-pack/v1",
        "generatedDate": as_of_date.isoformat(),
        "proposalStatus": PROPOSAL_STATUS,
        "institution": validated["name"],
        "abbreviation": validated["abbr"],
        "registryType": validated["type"],
        "registryHeadquarters": validated["hq"],
        "currency": validated["currency"],
        "configuredFxRate": str(validated["fx_rate_decimal"]),
        "proposedGrantUsd": BASE.decimal_amount(validated["grant_usd_decimal"]),
        "calculatedCurrencyEquivalent": BASE.decimal_amount(
            validated["local_equivalent_decimal"]
        ),
        "registryPath": str(REGISTRY_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
        "registrySha256": registry_sha256,
        "fundsCommitted": False,
        "fundsDisbursed": False,
        "credentialsIssued": False,
        "bankInstructionCreated": False,
        "documents": documents,
    }
    manifest_path = institution_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    archive_path = archive_dir / (
        f"{slug}-institution-grant-proposal-pack-{as_of_date.isoformat()}.zip"
    )
    with zipfile.ZipFile(
        archive_path, "w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for filename in DOCUMENTS:
            archive.write(institution_dir / filename, arcname=filename)
        archive.write(manifest_path, arcname="manifest.json")
    archive_hash = BASE.file_sha256(archive_path)
    archive_path.with_suffix(archive_path.suffix + ".sha256").write_text(
        f"{archive_hash}  {archive_path.name}\n", encoding="ascii"
    )
    return {
        "institution": validated["name"],
        "abbreviation": validated["abbr"],
        "slug": slug,
        "proposedGrantUsd": BASE.decimal_amount(validated["grant_usd_decimal"]),
        "calculatedCurrencyEquivalent": BASE.decimal_amount(
            validated["local_equivalent_decimal"]
        ),
        "archive": str(archive_path.relative_to(output_root)).replace("\\", "/"),
        "archiveSha256": archive_hash,
        "documents": documents,
    }


def generate_all(output_root: Path, as_of_date: date) -> dict[str, Any]:
    registry_sha256 = BASE.file_sha256(REGISTRY_PATH)
    institutions = sorted(
        (validate_institution(record) for record in load_institutions()),
        key=lambda record: record["name"],
    )
    packs = [
        generate_institution_pack(record, output_root, as_of_date, registry_sha256)
        for record in institutions
    ]
    archive_name = f"all-institution-grant-proposal-packs-{as_of_date.isoformat()}.zip"
    collection = {
        "schema": "korenet.institution-grant-proposal-collection/v1",
        "generatedDate": as_of_date.isoformat(),
        "proposalStatus": PROPOSAL_STATUS,
        "registryPath": str(REGISTRY_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
        "registrySha256": registry_sha256,
        "institutionCount": len(packs),
        "completePackCount": len(packs),
        "documentsPerInstitution": len(DOCUMENTS),
        "totalProposedGrantUsd": BASE.decimal_amount(
            sum(Decimal(pack["proposedGrantUsd"]) for pack in packs)
        ),
        "fundsCommitted": False,
        "fundsDisbursed": False,
        "collectionArchive": archive_name,
        "packs": packs,
    }
    manifest_path = output_root / "collection-manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(collection, indent=2) + "\n", encoding="utf-8")

    collection_archive = output_root / archive_name
    with zipfile.ZipFile(
        collection_archive, "w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        archive.write(manifest_path, arcname="collection-manifest.json")
        for pack in packs:
            pack_archive = output_root / pack["archive"]
            sidecar = pack_archive.with_suffix(pack_archive.suffix + ".sha256")
            archive.write(pack_archive, arcname=pack["archive"])
            archive.write(
                sidecar,
                arcname=str(sidecar.relative_to(output_root)).replace("\\", "/"),
            )
    collection_hash = BASE.file_sha256(collection_archive)
    collection_archive.with_suffix(collection_archive.suffix + ".sha256").write_text(
        f"{collection_hash}  {collection_archive.name}\n", encoding="ascii"
    )
    collection["collectionArchiveSha256"] = collection_hash
    manifest_path.write_text(json.dumps(collection, indent=2) + "\n", encoding="utf-8")
    return collection


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT
        / "deliverables"
        / "institution_grant_proposals"
        / date.today().isoformat(),
    )
    parser.add_argument("--as-of-date", type=date.fromisoformat, default=date.today())
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = generate_all(args.output_dir.resolve(), args.as_of_date)
    print(
        json.dumps(
            {
                "outputDirectory": str(args.output_dir.resolve()),
                "institutionCount": result["institutionCount"],
                "completePackCount": result["completePackCount"],
                "documentsPerInstitution": result["documentsPerInstitution"],
                "totalProposedGrantUsd": result["totalProposedGrantUsd"],
                "collectionArchive": result["collectionArchive"],
                "collectionArchiveSha256": result["collectionArchiveSha256"],
                "proposalStatus": result["proposalStatus"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
