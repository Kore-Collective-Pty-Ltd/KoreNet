"""Kore Collective (Pty) Ltd comprehensive KYC pack for bank onboarding.

Builds a single KoreNation-letterhead PDF for ABN AMRO and ClearBank
onboarding teams: entity identity, directors/signatories, existing banking
footprint, intended account use, compliance posture, and the specific
accounts requested (ABN AMRO EUR business account + Wise/SEPA-linked ops;
ClearBank GBP treasury accounts for Kore Collective and Erwin Mulder).

Only verifiable platform data is included. IDs, addresses, and supporting
documents are marked "to follow" rather than fabricated.

Output: deliverables/bank-onboarding/2026-09-28/
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import build_investec_jv_binder as inv
from build_csrb_disbursement_letters import LetterBinder

REPO = inv.REPO
OUT = REPO / "deliverables/bank-onboarding/2026-09-28"
WIDTH, HEIGHT = inv.WIDTH, inv.HEIGHT
NAVY, GREEN, FOREST, GOLD, INK, WHITE, PAPER = (
    inv.NAVY,
    inv.GREEN,
    inv.FOREST,
    inv.GOLD,
    inv.INK,
    inv.WHITE,
    inv.PAPER,
)
DOC_DATE = "28 SEP 2026"
FOOTER = "CONFIDENTIAL / KYC PACK / BANK ONBOARDING"

ENTITY = {
    "legal_name": "Kore Collective (Pty) Ltd",
    "registration": "2020/118214/07",
    "kore_id": "KORE-ENT-058F062B-0E5A",
    "entity_type": "Private company (Pty Ltd), South Africa",
    "developer_contact": "bryan@korecollective.co.za",
    "portal_identity": "kore-collective@clients.korenet.co.za",
}

DIRECTORS = [
    [
        "Bryan Wayne Maiden",
        "Sole Director / Sovereign Authority",
        "bryan@korecollective.co.za",
        "Certified ID to follow",
    ],
]

MANDATE_SIGNATORIES = [
    [
        "David Andrew Ford",
        "Signatory on existing Investec account mandate (non-director)",
        "-",
        "Certified ID to follow",
    ],
    [
        "Francis van Heerden",
        "Signatory on existing Investec account mandate (non-director)",
        "-",
        "Certified ID to follow",
    ],
]

EXISTING_ACCOUNTS = [
    [
        "Investec Bank Limited",
        "ZA",
        "ZAR",
        "IVESZAJJ",
        "1092140632",
        "Corporate treasury",
    ],
    [
        "Investec Bank N.V.",
        "NL",
        "EUR",
        "INVENL2X",
        "1070313920 (IBAN NL53INVE1070313920)",
        "Corporate treasury",
    ],
    [
        "Investec Bank plc",
        "GB",
        "GBP",
        "IVESGB2L",
        "10924564 (IBAN GB41IVES12345610924564)",
        "Treasury + wealth",
    ],
    [
        "First National Bank",
        "ZA",
        "ZAR",
        "FIRNZAJJ",
        "63193789155",
        "Operating / payroll",
    ],
    [
        "Wise (business)",
        "US/EU",
        "Multi",
        "TRWIGB22",
        "Profile 70201339 (EUR IBAN ..83817)",
        "Cross-border payouts",
    ],
]

REQUESTED_ACCOUNTS = [
    [
        "ABN AMRO Bank N.V.",
        "ABNANL2A",
        "Kore Collective (Pty) Ltd",
        "EUR business account + API subscription",
        "developer.abnamro.com (bryan@korecollective.co.za)",
    ],
    [
        "ClearBank Ltd",
        "CLBKGB22",
        "Kore Collective (Pty) Ltd",
        "GBP treasury account",
        "ClearBank institutional onboarding",
    ],
    [
        "ClearBank Ltd",
        "CLBKGB22",
        "Erwin Mulder (designated beneficiary)",
        "GBP current account",
        "Under ClearBank partner/agency arrangement",
    ],
]


def build_pdf() -> Path:
    path = OUT / "KORE_COLLECTIVE_KYC_PACK.pdf"
    doc = LetterBinder(path)

    # --- Page 1: cover letter ---------------------------------------------
    doc.start(
        "Kore Collective (Pty) Ltd\nKnow-Your-Customer pack",
        "Bank onboarding request / ABN AMRO and ClearBank",
        footer=FOOTER,
    )
    top = (
        doc.text(
            "To the Onboarding Teams, ABN AMRO Bank N.V. and ClearBank Ltd",
            48,
            175,
            14,
            NAVY,
            "Georgia",
        )
        + 16
    )
    top = (
        doc.text(
            "Kore Collective (Pty) Ltd respectfully submits this comprehensive KYC pack in support of "
            "new business account applications with ABN AMRO Bank N.V. (EUR treasury account) and "
            "ClearBank Ltd (GBP treasury accounts). The pack covers entity identity, directors and "
            "authorised signatories, existing banking footprint, intended use, and our compliance "
            "posture.",
            48,
            top,
            12.5,
        )
        + 14
    )
    top = (
        doc.text(
            "All data herein is drawn from the Kore Collective corporate registry record "
            "(KoreID KORE-ENT-058F062B-0E5A). Supporting certified documents - incorporation "
            "certificate, share register, director IDs, proof of address - will follow immediately "
            "on request through your standard document channels.",
            48,
            top,
            12.5,
        )
        + 14
    )
    top = doc.text(
        "Reference: KYC-PACK-KORECOL-20260928", 48, top + 10, 11, FOREST, "Arial-Bold"
    )

    # --- Page 2: entity identity --------------------------------------------
    doc.start("Entity identity", "KYC pack / corporate details", footer=FOOTER)
    top = doc.table(
        [
            ["Field", "Value"],
            ["Legal name", ENTITY["legal_name"]],
            ["Registration number", ENTITY["registration"]],
            ["Entity type", ENTITY["entity_type"]],
            ["Country of incorporation", "South Africa"],
            ["KoreID (internal identity)", ENTITY["kore_id"]],
            ["Primary contact (developer)", ENTITY["developer_contact"]],
            ["Portal identity", ENTITY["portal_identity"]],
            [
                "Registered address",
                "To be confirmed against incorporation certificate - will follow",
            ],
            ["Tax reference", "To follow with certified documents"],
        ],
        [220, 534],
        175,
        size=10,
    )
    top += 20
    doc.text(
        "Kore Collective operates a multi-currency treasury platform across ZA, NL and GB "
        "jurisdictions, with established nostro and operating relationships at Investec and FNB "
        "in South Africa and a Wise business profile for cross-border settlement.",
        48,
        top,
        12,
    )

    # --- Page 3: directors & signatories ------------------------------------
    doc.start(
        "Directors and\nauthorised signatories", "KYC pack / persons", footer=FOOTER
    )
    top = doc.table(
        [["Name", "Role", "Contact", "Verification"]] + DIRECTORS,
        [170, 200, 184, 200],
        175,
        size=9.5,
    )
    top += 18
    (
        doc.text(
            "Kore Collective (Pty) Ltd has a sole director, Bryan Wayne Maiden, who is also the "
            "entity's designated contact and controlling person for onboarding purposes.",
            48,
            top,
            12,
        )
        + 14
    )
    top = (
        doc.text(
            "Additional authorised signatories recorded on the entity's existing Investec account "
            "mandate (non-directors, listed for completeness):",
            48,
            top,
            11.5,
        )
        + 8
    )
    top = doc.table(
        [["Name", "Role", "Contact", "Verification"]] + MANDATE_SIGNATORIES,
        [170, 200, 184, 200],
        top,
        size=9.5,
    )
    top += 14
    doc.text(
        "Individual KYC documents (certified passport/ID, proof of residence) for each person "
        "are available on request and will be routed via your secure upload channel.",
        48,
        top,
        12,
    )

    # --- Page 4: existing banking footprint -----------------------------------
    doc.start("Existing banking\nfootprint", "KYC pack / relationships", footer=FOOTER)
    top = doc.table(
        [["Bank", "Region", "Ccy", "BIC", "Account", "Purpose"]] + EXISTING_ACCOUNTS,
        [130, 40, 36, 80, 250, 218],
        175,
        size=9.5,
    )
    top += 18
    doc.text(
        "Account details above are held in the Kore Collective treasury registry. Statements and "
        "bank confirmation letters for the Investec and FNB relationships are available on "
        "request.",
        48,
        top,
        12,
    )

    # --- Page 5: requested accounts + intended use ------------------------------
    doc.start(
        "Accounts requested and\nintended use", "KYC pack / request", footer=FOOTER
    )
    top = doc.table(
        [["Bank", "BIC", "Account holder", "Requested", "Channel"]]
        + REQUESTED_ACCOUNTS,
        [110, 70, 170, 210, 194],
        175,
        size=9,
    )
    top += 16
    top = (
        doc.text(
            "Intended use: corporate treasury operations - inbound settlement receipt, treasury "
            "transfers between group accounts, supplier and payroll disbursements, and API-driven "
            "balance/statement visibility into our internal ledger (read-only reporting plus "
            "payment initiation within agreed limits).",
            48,
            top,
            12,
        )
        + 12
    )
    doc.text(
        "API access requested: account information, balances, transactions/statements, and "
        "payment initiation. OAuth 2.0 client credentials preferred; we will complete any "
        "mTLS/eIDAS enrolment your developer programme requires.",
        48,
        top,
        12,
    )

    # --- Page 6: compliance posture ------------------------------------------
    doc.start("Compliance posture", "KYC pack / AML and sanctions", footer=FOOTER)
    top = doc.table(
        [
            ["Item", "Status"],
            ["AML status (internal screening)", "CLEAR"],
            [
                "Sanctions screening",
                "CLEAR - screened against UN, OFAC, EU consolidated lists",
            ],
            [
                "PEP screening",
                "NOT_CHECKED - will complete enhanced due diligence if any holder is assessed a PEP",
            ],
            [
                "Transaction monitoring",
                "Active - KoreNet ledger reconciliation and anomaly detection in operation",
            ],
            [
                "Data protection",
                "POPIA (ZA) and GDPR (EU) compliant processing; data-sharing addendum welcome",
            ],
            [
                "Source of funds",
                "Treasury reserves and operating revenue - documentation available on request",
            ],
        ],
        [260, 494],
        175,
        size=10,
    )
    top += 18
    doc.text(
        "We welcome any additional due-diligence requirements specific to your onboarding "
        "process and will respond to follow-up requests within 48 hours.",
        48,
        top,
        12,
    )
    top += 30
    doc.text(
        "Submitted for and on behalf of Kore Collective (Pty) Ltd", 48, top, 12, NAVY
    )
    doc.text(
        "Bryan Wayne Maiden, Director - bryan@korecollective.co.za",
        48,
        top + 20,
        12,
        INK,
    )

    doc.canvas.save()
    return path


def build() -> Path:
    import brand

    brand.register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    pdf = build_pdf()
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    manifest = {
        "generated": "2026-09-28",
        "document": pdf.name,
        "sha256": sha,
        "entity": ENTITY,
        "directors": [s[0] for s in DIRECTORS],
        "mandateSignatories": [s[0] for s in MANDATE_SIGNATORIES],
        "requestedAccounts": REQUESTED_ACCOUNTS,
        "addressees": ["ABN AMRO Bank N.V. (developer.abnamro.com)", "ClearBank Ltd"],
        "note": "KYC pack generated from platform registry; supporting certified documents to follow on request.",
    }
    (OUT / "KYC_PACK_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print("built:", pdf)
    print("sha256:", sha[:16])
    return pdf


if __name__ == "__main__":
    build()
