"""IDBI Bank onboarding pack builder — KoreNation / USETTL admitted member.

Lightweight pack in the emirates-islamic/ubs deliverable convention:
documents (branded PDFs), templates (onboarding state + tenant request),
rails (sandbox + production), usettl (registered pairing manifest copy),
and a hashed manifest.json + latest_release.json.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

BASE = Path(__file__).resolve().parent
STAMP = "20261114T120900Z"
OUT = BASE / "releases" / STAMP
BLUE = colors.HexColor("#003366")
GREEN = colors.HexColor("#00876B")

BANK = "IDBI Bank Limited"
SLUG = "idbi"
SWIFT = "IBKLINBB"
JURISDICTION = "IN"
MEMBERSHIP = "ADMITTED"
PAIRING_ID = "BAP-IBKLINBB-KORE-IN-USD-001"

styles = getSampleStyleSheet()
H = ParagraphStyle(
    "H", parent=styles["Heading1"], textColor=BLUE, fontSize=16, spaceAfter=8
)
S = ParagraphStyle(
    "S",
    parent=styles["Heading2"],
    textColor=GREEN,
    fontSize=12,
    spaceBefore=10,
    spaceAfter=4,
)
B = ParagraphStyle(
    "B", parent=styles["BodyText"], fontSize=9.5, leading=13, spaceAfter=6
)
FOOT = ParagraphStyle("F", parent=styles["BodyText"], fontSize=8, textColor=colors.grey)


def pdf(
    name: str, title: str, subtitle: str, sections: list[tuple[str, list[str]]]
) -> Path:
    path = OUT / "documents" / f"{name}.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
        title=title,
        author="KoreNation / Kore Collective",
    )
    story = [Paragraph(title, H), Paragraph(subtitle, FOOT), Spacer(1, 6)]
    for sec, paras in sections:
        story.append(Paragraph(sec, S))
        story.extend(Paragraph(p, B) for p in paras)
    doc.build(story)
    return path


DOCS = [
    (
        "00_START_HERE",
        f"Welcome to KoreNet — {BANK}",
        "Tenant onboarding | USETTL admitted member pack",
        [
            (
                f"Dear {BANK} onboarding team,",
                [
                    f"Welcome to KoreNet. This pack onboards {BANK} (SWIFT {SWIFT}, jurisdiction {JURISDICTION}) as a platform tenant and records the bank's admission to USETTL — the universal settlement consortium operated on KoreNet rails — as an ADMITTED member under pairing manifest {PAIRING_ID}.",
                    "Your tenant record is TENANT-IDBI, bound to portal host idbi.korenet.cloud with administration host idbiadmin.korenet.cloud. Your first named operator is IDBI@korenet.cloud, issued with the platform's uniform identity surface: KoreID sovereign identity chain, KorPassport institutional passport, mutual-TLS client certificate, RS256 JWT (issuer https://auth.korenet.cloud, audience korenet-fleet) and per-key LICK HMAC-SHA256 signatures.",
                    "This pack is a DRAFT onboarding bundle. It contains no live credentials, activates no payment rails and moves no funds. Sandbox bootstrap credentials are issued through the governed Key Vault / Workload Identity path on acceptance of this pack; production credentials follow separate approval.",
                    "Reading order: 03 USETTL Membership (your consortium record and undertakings), 05 Credential and Manifest Requirements (what the bank must return), 09 USD 10M Crossing Instruction (the desk crossing now open on Node Desk and what remains for execution).",
                ],
            ),
            (
                "Status",
                [
                    "Consortium: USETTL member #14, class ADMITTED, evidence signed-manifest, admitted 2026-11-14.",
                    "Desk crossing: PMT-IDBI-USD10000000 — barclays -> idbi, USD 10,000,000, gpi rail, crossing XNG-MWGBT4MV-5891F803, status OPEN.",
                    "Execution of the underlying payment instruction requires a registered, owner-approved KoreNet runbook (RS256 approval envelope + PNR preflight). A draft spec accompanies this pack and is deliberately non-executable until resolved and signed.",
                ],
            ),
        ],
    ),
    (
        "03_USETTLE_MEMBERSHIP",
        "USettle Admitted Membership",
        f"{BANK} — India corridor member",
        [
            (
                f"To the Board and Executive of {BANK},",
                [
                    f"On behalf of KoreNation and Kore Collective, we confirm the admission of {BANK} to USETTL — the universal settlement consortium — as an ADMITTED member for the India corridor, under signed bank-agent pairing manifest {PAIRING_ID} issued 2026-11-14 with expiry 2027-11-14.",
                    "Membership scopes: ledger scopes settlement, reconciliation, nostro, vostro; settlement rails swift-mx, pacs008, rtn, gpi; message types PAYMENT, SETTLEMENT, LEDGER, RECONCILIATION, TREASURY, OPS, TECHNICAL, SECURITY, GOVERNANCE, COMPLIANCE; communication scopes treasury and ops.",
                    "Admission was executed on Node Desk with owner confirmation (CONFIRM USETTL ADMISSION: idbi) and is registered in the consortium registry usettl/usettl.json with evidence signed-manifest.",
                ],
            ),
            (
                "Member undertakings",
                [
                    "Operate the INR anchor leg for USettle India-corridor settlement within the bank's approved posting model — NEFT/RTGS/IMPS domestic legs and SWIFT/gpi international legs consistent with the bank's settlement configuration.",
                    "Nominate a corridor operations delegate and a compliance liaison to the member register, maintain real-time reconciliation posture, and complete H2H + rail certification within the agreed sandbox window.",
                    "This letter records membership and scope only. It is not a funds commitment, prefunding instruction, account opening or payment authorisation.",
                ],
            ),
            (
                "Corridor map — India",
                [
                    "Domestic rails: RTGS, NEFT, IMPS (RBI). International legs: SWIFT FIN and gpi on BIC IBKLINBB. Corridor currencies at admission: USD (anchor for the opening crossing), INR, EUR.",
                    "Where a counterparty bank lacks universal settlement capability, the KoreNet universal settlement bridge proxies the leg with MT103/MT202 <-> pacs.008/pacs.009 transformation. The bridge is an integration surface, not a credit extension.",
                ],
            ),
        ],
    ),
    (
        "05_MANIFEST_AND_CREDENTIAL_REQUIREMENTS",
        "Manifest & Credential Requirements",
        "What IDBI must return to complete pairing",
        [
            (
                "Pairing manifest — issued",
                [
                    f"The fleet has registered pairing manifest {PAIRING_ID} for bank node 'idbi', edge node 'agent-idbi', tenant IBKLINBB-TENANT, trust anchor TA-BAP-IBKLINBB-KORE-IN-USD-001, certificate KSSCP-CERT-BAP-IBKLINBB-KORE-IN-USD-001. A copy ships at usettl/idbi-pairing-manifest.json.",
                    "The bank must countersign and return the manifest to activate end-to-end pairing (admission recorded the consortium side; the desk-to-desk handshake completes on countersignature).",
                ],
            ),
            (
                "Bank-supplied items",
                [
                    "H2H endpoints and credentials (SFTP/FTPS or EBICS), public trust chains, SWIFT RMA confirmation on IBKLINBB, nostro account details for USD settlement, statement-feed formats, and named ops + compliance contacts.",
                    "Beneficiary/vostro account details for inbound USD to India legs, including the destination account for crossing PMT-IDBI-USD10000000 if delivery of USD 10,000,000 is to a named account rather than the desk nostro.",
                    "All credentials are returned through the portal evidence pages (Key Vault / Workload Identity references only — never inline secrets).",
                ],
            ),
            (
                "Verification",
                [
                    "Verify this bundle: every file is hashed into manifest.json (path, bytes, SHA-256). The release stamps and hashes must match latest_release.json."
                ],
            ),
        ],
    ),
    (
        "09_USD10M_CROSSING_INSTRUCTION",
        "USD 10M Crossing — Status & Execution Path",
        "PMT-IDBI-USD10000000 | barclays -> idbi",
        [
            (
                "Crossing record (booked)",
                [
                    "Node Desk crossing XNG-MWGBT4MV-5891F803, reference PMT-IDBI-USD10000000, is OPEN: from member barclays (GB, BAP-BUKBGB22-KORE-ESC-USD-001) to member idbi (IN, BAP-IBKLINBB-KORE-IN-USD-001), amount USD 10,000,000.00, rail gpi, booked 2026-11-14.",
                    "The crossing is the nostro/vostro desk record between USETTL members — it books the leg and carries provenance LOCAL_IMPLEMENTATION, fabricated:false.",
                ],
            ),
            (
                "What remains for actual movement",
                [
                    "KoreNet's governed model: an agent may book crossings and prepare instructions, but fund movement requires a registered runbook executed under an RS256-signed owner approval envelope with PNR preflight and kill-switch clear. This is fail-closed by design.",
                    "Draft spec config/runbooks/rb-nodedesk-barclays-idbi-swift-usd10000000-001.yaml accompanies this pack, modelled on the GLOBALPI outbound convention. It is marked DRAFT and carries UNRESOLVED markers — the Barclays sender account Key Vault reference, the IDBI beneficiary account details and the payment-order endpoint must be supplied before registration.",
                    "Until registration + owner signature + PNR pass, no funds move and nothing may claim settlement. Settlement evidence, when it comes, is bank-issued (UETR echo, debit advice, credit advice) — never synthetic.",
                ],
            ),
            (
                "Sequence to execution",
                [
                    "1) Bank returns countersigned manifest + beneficiary details. 2) Populate beneficiary config + Key Vault refs; register runbook spec. 3) Owner approves (RS256 envelope); PNR preflight runs. 4) Runbook submits the bank instruction; crossing moves OPEN -> MATCHED -> SETTLED on reconciler evidence."
                ],
            ),
        ],
    ),
]

files: list[Path] = []
for name, title, subtitle, sections in DOCS:
    files.append(pdf(name, title, subtitle, sections))

onboarding_state = {
    "schemaVersion": 1,
    "tenant": "idbi",
    "bankSlug": "idbi",
    "environment": "sandbox",
    "status": "DRAFT_EVIDENCE_ONLY",
    "execute": False,
    "productionAuthorized": False,
    "requestedStack": {
        "rails": [
            "realkore",
            "h2h-sftp",
            "h2h-api",
            "swift-fin",
            "gpi",
            "usettle-bridge",
        ],
        "currencies": ["USD", "INR", "EUR"],
        "fundedBalance": None,
    },
    "usettle": {
        "membership": "ADMITTED",
        "memberNumber": 14,
        "corridor": "INDIA",
        "pairingId": PAIRING_ID,
        "admittedAt": "2026-11-14T11:32:16.397Z",
        "evidence": "signed-manifest",
        "manifestCountersigned": False,
    },
    "crossing": {
        "crossingId": "XNG-MWGBT4MV-5891F803",
        "reference": "PMT-IDBI-USD10000000",
        "fromBank": "barclays",
        "toBank": "idbi",
        "amount": "10000000.00",
        "currency": "USD",
        "rail": "gpi",
        "status": "OPEN",
        "execution": "requires registered runbook + RS256 owner approval + PNR preflight",
    },
    "evidence": {},
}
(OUT / "templates" / "onboarding_state.json").write_text(
    json.dumps(onboarding_state, indent=2)
)

tenant_request = {
    "tenantId": "TENANT-IDBI",
    "bankLegalName": BANK,
    "slug": SLUG,
    "swift": SWIFT,
    "jurisdiction": JURISDICTION,
    "portalHost": "idbi.korenet.cloud",
    "adminHost": "idbiadmin.korenet.cloud",
    "initialUser": "IDBI@korenet.cloud",
    "requestedRole": "tenant-operator",
    "notes": "DRAFT — provision on pack acceptance; no credentials issued in this pack.",
}
(OUT / "templates" / "tenant_request.json").write_text(
    json.dumps(tenant_request, indent=2)
)
files += [
    OUT / "templates" / "onboarding_state.json",
    OUT / "templates" / "tenant_request.json",
]

rails_prod = """# IDBI Bank — production rail stack (DRAFT — nothing live until certification + approval)
bank: idbi
swift: IBKLINBB
jurisdiction: IN
baseCurrency: INR
domesticRails: [RTGS, NEFT, IMPS]
internationalRails: [SWIFT_FIN, SWIFT_GPI]
settlementScopes: [swift-mx, pacs008, rtn, gpi]
posting: HYBRID   # automated domestic legs; SWIFT/gpi international
corridor: INDIA
usettle:
  bridge: KORENET_PROXY   # MT103/MT202 <-> pacs.008/pacs.009 where counterparty lacks universal settlement
  role: ADMITTED_MEMBER
funding:
  nostroUsd: TBD   # bank to supply USD nostro account details via portal evidence
cutoffs:
  RTGS: "RBI operating window (24x7 since 2020)"
  SWIFT: "bank treasury cutoff TBD"
"""
rails_sbx = """# IDBI Bank — sandbox rail stack (certification only)
bank: idbi
environment: sandbox
apiBaseUrl: https://api-sandbox.korenet.cloud
rails: [realkore, h2h-sftp, h2h-api, swift-fin, gpi, usettle-bridge]
currencies: [USD, INR, EUR]
syntheticCorrespondent: true
noLiveFunds: true
"""
(OUT / "rails" / "rails.production.yaml").write_text(rails_prod)
(OUT / "rails" / "rails.sandbox.yaml").write_text(rails_sbx)
files += [OUT / "rails" / "rails.production.yaml", OUT / "rails" / "rails.sandbox.yaml"]

manifest_src = Path(
    r"C:\Users\BryanMaiden\korenet-plugin-v2\modules\node-desk\usettl\members\idbi.json"
)
(OUT / "usettl" / "idbi-pairing-manifest.json").write_text(manifest_src.read_text())
files.append(OUT / "usettl" / "idbi-pairing-manifest.json")

entries = []
for f in sorted(files):
    data = f.read_bytes()
    entries.append(
        {
            "path": str(f.relative_to(OUT)).replace("\\", "/"),
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
    )
(OUT / "manifest.json").write_text(
    json.dumps(
        {
            "release": STAMP,
            "bank": BANK,
            "slug": SLUG,
            "generated": datetime.now(timezone.utc).isoformat(),
            "files": entries,
        },
        indent=2,
    )
)

(BASE / "latest_release.json").write_text(
    json.dumps(
        {
            "releaseDir": str(OUT),
            "createdAt": STAMP,
            "files": len(entries) + 1,
        },
        indent=2,
    )
)

print("pack written:", OUT)
for e in entries:
    print(" ", e["path"], e["bytes"])
