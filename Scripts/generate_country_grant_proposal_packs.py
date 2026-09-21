#!/usr/bin/env python3
"""Generate detailed, proposal-only country grant packs from the registry.

The output deliberately excludes credentials, vault identifiers, payment
messages, UETRs, ledger entries, signatures, and claims that funding has been
approved or disbursed. Values come only from global_nations_registry.py.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Iterable
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = (
    REPO_ROOT / "korenet_infrastructure" / "sovereign" / "global_nations_registry.py"
)
PROPOSAL_STATUS = "CONDITIONAL PROPOSAL - NO FUNDS COMMITTED OR DISBURSED"
DOCUMENTS = (
    "00_Cover_Letter.pdf",
    "01_Executive_Grant_Proposal.pdf",
    "02_Country_and_Funding_Profile.pdf",
    "03_Technical_and_Security_Overview.pdf",
    "04_Governance_Due_Diligence_and_Controls.pdf",
    "05_Implementation_and_Onboarding_Plan.pdf",
)

NAVY = colors.HexColor("#17324D")
GOLD = colors.HexColor("#C9A227")
PALE_GOLD = colors.HexColor("#FFF8E1")
PALE_BLUE = colors.HexColor("#EDF4F8")
INK = colors.HexColor("#111820")
MUTED = colors.HexColor("#52616B")


def load_registry() -> list[dict[str, Any]]:
    spec = importlib.util.spec_from_file_location(
        "global_nations_registry", REGISTRY_PATH
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load registry: {REGISTRY_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    nations = module.get_all_nations()
    if not isinstance(nations, list) or not nations:
        raise RuntimeError("Country registry returned no nations")
    return nations


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not slug:
        raise ValueError(f"Cannot create country slug from {value!r}")
    return slug


def decimal_value(value: object, field: str) -> Decimal:
    try:
        return Decimal(str(value))
    except Exception as exc:
        raise ValueError(f"Invalid {field}: {value!r}") from exc


def money(value: Decimal, currency: str) -> str:
    return f"{currency} {value:,.2f}"


def decimal_amount(value: Decimal) -> str:
    return f"{value:.2f}"


def validate_nation(nation: dict[str, Any]) -> dict[str, Any]:
    required = (
        "name",
        "iso2",
        "iso3",
        "currency",
        "central_bank",
        "capital",
        "region",
        "fx_rate",
        "grant_usd",
        "grant_local",
    )
    missing = [field for field in required if nation.get(field) in (None, "")]
    if missing:
        raise ValueError(
            f"{nation.get('name', 'Unknown country')} missing: {', '.join(missing)}"
        )

    grant_usd = decimal_value(nation["grant_usd"], "grant_usd")
    grant_local = decimal_value(nation["grant_local"], "grant_local")
    fx_rate = decimal_value(nation["fx_rate"], "fx_rate")
    expected_local = grant_usd * fx_rate
    if expected_local.quantize(Decimal("0.01")) != grant_local.quantize(
        Decimal("0.01")
    ):
        raise ValueError(
            f"{nation['name']} grant conversion mismatch: "
            f"{grant_usd} * {fx_rate} != {grant_local}"
        )
    return {
        **nation,
        "grant_usd_decimal": grant_usd,
        "grant_local_decimal": grant_local,
        "fx_rate_decimal": fx_rate,
    }


def styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "CountryGrantTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=21,
            leading=25,
            textColor=NAVY,
            alignment=TA_CENTER,
            spaceAfter=8,
        ),
        "subtitle": ParagraphStyle(
            "CountryGrantSubtitle",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=GOLD,
            alignment=TA_CENTER,
            spaceAfter=10,
        ),
        "status": ParagraphStyle(
            "CountryGrantStatus",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#7A1F1F"),
            alignment=TA_CENTER,
            borderColor=colors.HexColor("#B94747"),
            borderWidth=1,
            borderPadding=6,
            backColor=colors.HexColor("#FFF1F1"),
            spaceAfter=12,
        ),
        "heading": ParagraphStyle(
            "CountryGrantHeading",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=7,
        ),
        "body": ParagraphStyle(
            "CountryGrantBody",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=14,
            textColor=INK,
            alignment=TA_JUSTIFY,
            spaceAfter=7,
        ),
        "small": ParagraphStyle(
            "CountryGrantSmall",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=7.5,
            leading=10,
            textColor=MUTED,
            spaceAfter=4,
        ),
        "right": ParagraphStyle(
            "CountryGrantRight",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=9,
            textColor=MUTED,
            alignment=TA_RIGHT,
        ),
    }


def footer(canvas: Any, document: Any, country: str, as_of_date: date) -> None:
    canvas.saveState()
    canvas.setStrokeColor(GOLD)
    canvas.line(18 * mm, 14 * mm, 192 * mm, 14 * mm)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(MUTED)
    canvas.drawString(
        18 * mm, 9 * mm, f"{country} - proposal only - {as_of_date.isoformat()}"
    )
    canvas.drawRightString(192 * mm, 9 * mm, f"Page {document.page}")
    canvas.restoreState()


def header_story(title: str, nation: dict[str, Any], as_of_date: date) -> list[Any]:
    sheet = styles()
    return [
        Paragraph("KORENATION SOVEREIGN DEVELOPMENT PROGRAMME", sheet["subtitle"]),
        Paragraph(escape(title), sheet["title"]),
        Paragraph(escape(nation["name"]), sheet["subtitle"]),
        Paragraph(PROPOSAL_STATUS, sheet["status"]),
        Paragraph(f"Prepared: {as_of_date.strftime('%d %B %Y')}", sheet["right"]),
        HRFlowable(width="100%", thickness=2, color=GOLD, spaceAfter=10),
    ]


def add_section(story: list[Any], heading: str, paragraphs: Iterable[str]) -> None:
    sheet = styles()
    story.append(Paragraph(escape(heading), sheet["heading"]))
    for paragraph in paragraphs:
        story.append(Paragraph(escape(paragraph), sheet["body"]))


def add_facts(story: list[Any], rows: list[tuple[str, str]]) -> None:
    sheet = styles()
    data = [
        [
            Paragraph(f"<b>{escape(label)}</b>", sheet["small"]),
            Paragraph(escape(value), sheet["small"]),
        ]
        for label, value in rows
    ]
    table = Table(data, colWidths=[55 * mm, 115 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), PALE_BLUE),
                ("ROWBACKGROUNDS", (1, 0), (1, -1), [colors.white, PALE_GOLD]),
                ("BOX", (0, 0), (-1, -1), 0.8, GOLD),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#C9D2D8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.extend([table, Spacer(1, 8)])


def common_facts(nation: dict[str, Any], registry_sha256: str) -> list[tuple[str, str]]:
    return [
        ("Country", nation["name"]),
        ("ISO identifiers", f"{nation['iso2']} / {nation['iso3']}"),
        ("Region", nation["region"]),
        ("Capital", nation["capital"]),
        ("Central bank", nation["central_bank"]),
        ("Local currency", nation["currency"]),
        (
            "Configured FX rate",
            f"1 USD = {nation['fx_rate_decimal']} {nation['currency']}",
        ),
        ("Proposed USD amount", money(nation["grant_usd_decimal"], "USD")),
        (
            "Calculated local equivalent",
            money(nation["grant_local_decimal"], nation["currency"]),
        ),
        ("Calculation", "Proposed USD amount x configured registry FX rate"),
        ("Registry SHA-256", registry_sha256),
        ("Legal status", PROPOSAL_STATUS),
    ]


def cover_letter(nation: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    add_section(
        story,
        "Addressees",
        [
            f"To: The Head of State and Government of {nation['name']}",
            f"Cc: The Governor, {nation['central_bank']}",
            f"Location: {nation['capital']}, {nation['name']}",
        ],
    )
    add_section(
        story,
        "Purpose",
        [
            "KoreNation presents this non-binding sovereign development funding proposal for review, due diligence, and structured engagement.",
            f"The proposed ceiling is {money(nation['grant_usd_decimal'], 'USD')}, with a registry-calculated local equivalent of {money(nation['grant_local_decimal'], nation['currency'])} at the configured rate of {nation['fx_rate_decimal']} {nation['currency']} per USD.",
            "This document is not a payment instruction, bank instruction, funding commitment, account confirmation, proof of funds, or evidence of disbursement.",
        ],
    )
    add_section(
        story,
        "Requested next step",
        [
            "Nominate authorized government, central-bank, legal, compliance, and technical representatives for a controlled discovery and due-diligence process.",
            "No credentials, production access, financial instruction, or value movement is requested through this proposal pack.",
        ],
    )
    add_facts(story, common_facts(nation, registry_sha256))
    return story


def executive_proposal(nation: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    add_facts(story, common_facts(nation, registry_sha256))
    add_section(
        story,
        "Proposal objective",
        [
            "Establish a transparent framework through which eligible national development programmes may be assessed, governed, monitored, and independently audited.",
            "Programme categories, beneficiaries, milestones, procurement routes, and drawdown schedules remain to be agreed with authorized national institutions and documented in executed agreements.",
        ],
    )
    add_section(
        story,
        "Conditions precedent",
        [
            "Authorized-party identity and authority verification; legal and regulatory review; sanctions, AML, anti-bribery, procurement, tax, and data-protection due diligence; verified banking arrangements; signed programme and funding agreements; agreed reporting; and independent human approvals.",
            "The proposal cannot be activated by an AI agent. Any future operational action remains subject to registered runbooks, an exact human confirmation phrase, RS256 approval, PNR preflight, kill-switch clearance, RBAC, Workload Identity, mTLS, and complete audit evidence.",
        ],
    )
    add_section(
        story,
        "Explicit exclusions",
        [
            "No funds are reserved, committed, transferred, settled, or available for withdrawal by this pack.",
            "No vault, treasury account, JWT, mTLS certificate, API key, UETR, SWIFT message, ledger entry, bank receipt, or proof-of-funds artifact is created or represented.",
        ],
    )
    return story


def country_profile(nation: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    add_section(
        story,
        "Registry-grounded country profile",
        [
            "The following values are reproduced from the KoreNet global nations registry. They are configuration data for proposal generation and are not independently asserted as current market or government records.",
        ],
    )
    add_facts(story, common_facts(nation, registry_sha256))
    add_section(
        story,
        "Funding calculation",
        [
            f"{money(nation['grant_usd_decimal'], 'USD')} x {nation['fx_rate_decimal']} {nation['currency']} per USD = {money(nation['grant_local_decimal'], nation['currency'])}.",
            "The configured FX value is preserved exactly from the registry. Before any agreement or financial decision, authorized parties must replace or validate it using an approved dated market source and record the source, timestamp, units, and rounding policy.",
        ],
    )
    add_section(
        story,
        "Details requiring bilateral completion",
        [
            "Government programme owners, eligible projects, beneficiary criteria, implementation agencies, procurement controls, disbursement milestones, monitoring indicators, audit firms, authorized bank accounts, tax treatment, governing law, dispute resolution, and reporting frequency are intentionally left for verified bilateral agreement.",
        ],
    )
    return story


def technical_overview(nation: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    add_facts(story, common_facts(nation, registry_sha256)[:6])
    add_section(
        story,
        "Proposed platform posture",
        [
            "KoreNet Layer 3 provides governed connectivity, messaging, observability, and integration boundaries. S.A.T.O.S.H.I Layer 4 provides controlled settlement-state, ledger, and reconciliation capabilities only after separate authorization and production readiness.",
            "Initial engagement remains shadow-mode and read-only: architecture discovery, schema review, synthetic testing, health checks, evidence capture, and reconciliation design. It cannot initiate payments or move value.",
        ],
    )
    add_section(
        story,
        "Security controls",
        [
            "Microsoft Entra Workload Identity, least-privilege RBAC, Azure Key Vault, TLS 1.3 mutual authentication, unified JWT validation, per-service LICK request signatures, nonce and replay controls, structured correlation IDs, and immutable audit events.",
            "Credentials must be supplied only through an approved secure handoff and stored in Key Vault. This pack contains no secrets, tokens, passwords, private keys, certificates, account numbers, or live endpoints requiring authentication.",
        ],
    )
    add_section(
        story,
        "Resilience and control",
        [
            "All future state changes require a registered fixed-scope runbook, server-side validation, exact human confirmation, signed approval envelope, PNR armed-state, clear kill switch, health gates, and automatic rollback.",
            "Errors must be visible, correlated, logged, routed to the appropriate EventBus topic, and escalated for human review. Silent execution and silent suppression are prohibited.",
        ],
    )
    return story


def governance_controls(nation: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    add_facts(story, common_facts(nation, registry_sha256)[-4:])
    add_section(
        story,
        "Decision authority",
        [
            f"Only verified authorized representatives of {nation['name']}, {nation['central_bank']}, participating financial institutions, and KoreNet governance may approve binding arrangements within their respective mandates.",
            "AI systems may prepare analysis, evidence, proposals, and diagnostics. They may not sign, approve, deny, release, redirect, or execute grants, payments, settlements, bank instructions, or production deployments.",
        ],
    )
    add_section(
        story,
        "Due-diligence workstreams",
        [
            "Authority and beneficial-ownership verification; sanctions and politically exposed person screening; AML/CFT; anti-bribery and corruption; procurement integrity; environmental and social safeguards; data protection; cybersecurity; fiscal sustainability; programme capacity; banking and account validation; and independent legal review.",
            "Findings must identify their source, date, scope, limitations, and confidence. Missing or conflicting evidence must be reported rather than inferred.",
        ],
    )
    add_section(
        story,
        "Audit and revocation",
        [
            "Every future action must carry correlation and causation identifiers, actor evidence, approval evidence, parameters, timestamps, results, and rollback status.",
            "Access and authority must be revocable. Kill-switch, PNR, compliance, or evidence failures close the gate and prevent execution.",
        ],
    )
    return story


def implementation_plan(nation: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    add_facts(story, common_facts(nation, registry_sha256)[:6])
    phases = [
        (
            "Phase 1 - Authorized discovery",
            "Confirm parties, authority, objectives, source records, legal perimeter, programme owners, and data-sharing boundaries.",
        ),
        (
            "Phase 2 - Due diligence",
            "Complete legal, regulatory, compliance, banking, procurement, security, privacy, and implementation-capacity assessments.",
        ),
        (
            "Phase 3 - Solution design",
            "Agree programme scope, milestones, controls, reporting, audit model, technical interfaces, and non-production test plan.",
        ),
        (
            "Phase 4 - Sandbox rehearsal",
            "Use synthetic data only; validate identity, mTLS, JWT, LICK, event routing, reconciliation, failure handling, kill switch, and rollback.",
        ),
        (
            "Phase 5 - Human approval",
            "Execute binding agreements and obtain all government, central-bank, bank, legal, compliance, and KoreNet governance approvals.",
        ),
        (
            "Phase 6 - Controlled activation",
            "Only after every gate passes, use a registered runbook with immutable artifacts, exact confirmation, RS256 approval, PNR preflight, and post-action verification.",
        ),
    ]
    for heading, paragraph in phases:
        add_section(story, heading, [paragraph])
    story.append(PageBreak())
    add_section(
        story,
        "Information required from authorized counterparts",
        [
            "Official organization and representative identities; authority instruments; programme documentation; legal and regulatory requirements; approved banking coordinates through secure channels; technical contacts; security requirements; data classifications; reporting requirements; and escalation contacts.",
            "No secret or financial credential should be sent by email, chat, or included in this pack. Secure handoff instructions must be agreed before credential exchange.",
        ],
    )
    add_section(
        story,
        "Completion criteria",
        [
            "All source records verified; due diligence accepted; agreements executed; implementation and audit plans approved; sandbox evidence passed; credentials provisioned through approved controls; production readiness confirmed; PNR armed; kill switch clear; and a human-authorized runbook approved for the exact action.",
        ],
    )
    return story


StoryBuilder = Callable[[dict[str, Any], str], list[Any]]
BUILDERS: tuple[tuple[str, str, StoryBuilder], ...] = (
    (DOCUMENTS[0], "Sovereign Development Proposal Cover Letter", cover_letter),
    (DOCUMENTS[1], "Executive Grant Proposal", executive_proposal),
    (DOCUMENTS[2], "Country and Funding Profile", country_profile),
    (DOCUMENTS[3], "Technical and Security Overview", technical_overview),
    (DOCUMENTS[4], "Governance, Due Diligence and Controls", governance_controls),
    (DOCUMENTS[5], "Implementation and Onboarding Plan", implementation_plan),
)


def build_pdf(
    path: Path,
    title: str,
    nation: dict[str, Any],
    registry_sha256: str,
    as_of_date: date,
    builder: StoryBuilder,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=f"{nation['name']} - {title}",
        author="KoreNation / Kore Collective (Pty) Ltd",
        subject=PROPOSAL_STATUS,
    )
    story = header_story(title, nation, as_of_date)
    story.extend(builder(nation, registry_sha256))
    document.build(
        story,
        onFirstPage=lambda canvas, doc: footer(canvas, doc, nation["name"], as_of_date),
        onLaterPages=lambda canvas, doc: footer(
            canvas, doc, nation["name"], as_of_date
        ),
    )


def generate_country_pack(
    nation: dict[str, Any],
    output_root: Path,
    as_of_date: date,
    registry_sha256: str,
) -> dict[str, Any]:
    validated = validate_nation(nation)
    slug = slugify(validated["name"])
    country_dir = output_root / "countries" / slug
    archive_dir = output_root / "archives"
    archive_dir.mkdir(parents=True, exist_ok=True)

    document_entries = []
    for filename, title, builder in BUILDERS:
        path = country_dir / filename
        build_pdf(path, title, validated, registry_sha256, as_of_date, builder)
        document_entries.append(
            {
                "filename": filename,
                "title": title,
                "sha256": file_sha256(path),
                "sizeBytes": path.stat().st_size,
            }
        )

    manifest = {
        "schema": "korenet.country-grant-proposal-pack/v1",
        "generatedDate": as_of_date.isoformat(),
        "proposalStatus": PROPOSAL_STATUS,
        "country": validated["name"],
        "iso2": validated["iso2"],
        "iso3": validated["iso3"],
        "region": validated["region"],
        "capital": validated["capital"],
        "centralBank": validated["central_bank"],
        "currency": validated["currency"],
        "configuredFxRate": str(validated["fx_rate_decimal"]),
        "proposedGrantUsd": decimal_amount(validated["grant_usd_decimal"]),
        "calculatedLocalEquivalent": decimal_amount(validated["grant_local_decimal"]),
        "registryPath": str(REGISTRY_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
        "registrySha256": registry_sha256,
        "fundsCommitted": False,
        "fundsDisbursed": False,
        "credentialsIssued": False,
        "bankInstructionCreated": False,
        "documents": document_entries,
    }
    manifest_path = country_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    archive_path = (
        archive_dir / f"{slug}-country-grant-proposal-pack-{as_of_date.isoformat()}.zip"
    )
    with zipfile.ZipFile(
        archive_path, "w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for filename in DOCUMENTS:
            archive.write(country_dir / filename, arcname=filename)
        archive.write(manifest_path, arcname="manifest.json")

    archive_hash = file_sha256(archive_path)
    (archive_path.with_suffix(archive_path.suffix + ".sha256")).write_text(
        f"{archive_hash}  {archive_path.name}\n", encoding="ascii"
    )
    return {
        "country": validated["name"],
        "iso2": validated["iso2"],
        "slug": slug,
        "proposedGrantUsd": decimal_amount(validated["grant_usd_decimal"]),
        "calculatedLocalEquivalent": decimal_amount(validated["grant_local_decimal"]),
        "archive": str(archive_path.relative_to(output_root)).replace("\\", "/"),
        "archiveSha256": archive_hash,
        "documents": document_entries,
    }


def generate_all(output_root: Path, as_of_date: date) -> dict[str, Any]:
    registry_sha256 = file_sha256(REGISTRY_PATH)
    nations = [validate_nation(nation) for nation in load_registry()]
    nations.sort(key=lambda nation: (nation["iso2"] != "BD", nation["name"]))

    packs = [
        generate_country_pack(nation, output_root, as_of_date, registry_sha256)
        for nation in nations
    ]
    collection_archive_name = (
        f"all-country-grant-proposal-packs-{as_of_date.isoformat()}.zip"
    )
    aggregate = {
        "schema": "korenet.country-grant-proposal-collection/v1",
        "generatedDate": as_of_date.isoformat(),
        "proposalStatus": PROPOSAL_STATUS,
        "registryPath": str(REGISTRY_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
        "registrySha256": registry_sha256,
        "countryCount": len(packs),
        "completePackCount": len(packs),
        "documentsPerCountry": len(DOCUMENTS),
        "generationOrderStartsWith": packs[0]["country"],
        "collectionArchive": collection_archive_name,
        "totalProposedGrantUsd": decimal_amount(
            sum(Decimal(pack["proposedGrantUsd"]) for pack in packs)
        ),
        "fundsCommitted": False,
        "fundsDisbursed": False,
        "packs": packs,
    }
    manifest_path = output_root / "collection-manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(aggregate, indent=2) + "\n", encoding="utf-8")

    collection_archive = output_root / collection_archive_name
    with zipfile.ZipFile(
        collection_archive, "w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        archive.write(manifest_path, arcname="collection-manifest.json")
        for pack in packs:
            pack_archive = output_root / pack["archive"]
            pack_sidecar = pack_archive.with_suffix(pack_archive.suffix + ".sha256")
            archive.write(pack_archive, arcname=pack["archive"])
            archive.write(
                pack_sidecar,
                arcname=str(pack_sidecar.relative_to(output_root)).replace("\\", "/"),
            )
    collection_hash = file_sha256(collection_archive)
    collection_archive.with_suffix(collection_archive.suffix + ".sha256").write_text(
        f"{collection_hash}  {collection_archive.name}\n", encoding="ascii"
    )
    aggregate["collectionArchiveSha256"] = collection_hash
    manifest_path.write_text(json.dumps(aggregate, indent=2) + "\n", encoding="utf-8")
    return aggregate


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT
        / "deliverables"
        / "country_grant_proposals"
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
                "countryCount": result["countryCount"],
                "completePackCount": result["completePackCount"],
                "documentsPerCountry": result["documentsPerCountry"],
                "generationOrderStartsWith": result["generationOrderStartsWith"],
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
