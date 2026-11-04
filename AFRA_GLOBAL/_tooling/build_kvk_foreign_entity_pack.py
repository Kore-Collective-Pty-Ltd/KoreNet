"""Kore Collective (Pty) Ltd — KVK foreign entity registration pack.

Builds a KoreNation-letterhead PDF supporting registration of Kore Collective
(Pty) Ltd as a buitenlandse vennootschap (foreign legal entity) with the Kamer
van Koophandel (KVK), for the purpose of formalising the Dutch establishment
behind the existing Investec Bank N.V. EUR treasury account and the pending
ABN AMRO onboarding.

Only verifiable platform data is included. NL establishment address, SBI code
selection and certified supporting documents are marked "to follow" rather than
fabricated.

Output: deliverables/kvk-foreign-entity/2026-09-29/
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import build_investec_jv_binder as inv
from build_csrb_disbursement_letters import LetterBinder

REPO = inv.REPO
OUT = REPO / "deliverables/kvk-foreign-entity/2026-09-29"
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
DOC_DATE = "29 SEP 2026"
FOOTER = "CONFIDENTIAL / KVK REGISTRATION PACK / FOREIGN ENTITY"

ENTITY = {
    "legal_name": "Kore Collective (Pty) Ltd",
    "registration": "2020/118214/07",
    "kore_id": "KORE-ENT-058F062B-0E5A",
    "entity_type": "Private company (Pty Ltd), South Africa",
    "foreign_registry": "CIPC (Companies and Intellectual Property Commission), South Africa",
    "registration_date": "09/03/2020",
    "enterprise_status": "In Business",
    "financial_year_end": "February",
    "tax_number": "9043142281",
    "registered_office": "169 Trichardt Road, Parkrand, Gauteng 1685, South Africa",
    "nl_establishment_address": "ACE Global offices, World Trade Center, Prinses Margrietplantsoen 33, 2595 AM The Hague (Den Haag), The Netherlands",
    "developer_contact": "bryan@korecollective.co.za",
    "portal_identity": "kore-collective@clients.korenet.co.za",
}

DIRECTORS = [
    [
        "Bryan Wayne Maiden",
        "Sole Director (appointed 09/03/2020)",
        "bryan@korecollective.co.za",
        "SA passport A10475783 (issued 21 Apr 2023, expires 21 Apr 2033) + SA ID document - copies attached",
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
        "Francis Hendrika van Heerden",
        "Incorporator and signatory on existing Investec account mandate (no longer an officer)",
        "-",
        "SA ID document attached",
    ],
]

KVK_FORMS = [
    [
        "Form 6",
        "NL establishment of a foreign legal entity (vestiging van buitenlandse rechtspersoon)",
        "Core registration - legal name, foreign registry, vestiging address, activities, commencement date",
    ],
    [
        "Form 11",
        "Officials of the legal entity (functionarissen)",
        "Directors and authorised officials - identity, appointment date, signing authority (sole director: Maiden)",
    ],
    [
        "Form 13",
        "Authorised representative / manager of the NL establishment (beheerder/gevolmachtigde)",
        "Only if a local manager or ACE Global representative is appointed - requires Dutch volmacht with original signatures",
    ],
]

REQUIRED_DOCUMENTS = [
    [
        "Latest CIPC registration confirmation (foreign registry)",
        "ATTACHED - COR21.1 certificate (13 Jul 2026, ref 9461768929) - supersedes registered office in COR14.3",
    ],
    [
        "CIPC incorporation set (full instrument)",
        "ATTACHED - COR14.1 notice + COR14.1A initial director annexure + COR14.3 certificate (reprints issued 29 Sep 2026)",
    ],
    [
        "Memorandum of Incorporation",
        "ATTACHED - CIPC COR15.1A MoI certificate (2 Mar 2025, ref ERICAM9231421681)",
    ],
    [
        "Proof of foreign registered office address",
        "ATTACHED - 169 Trichardt Road lease + COR21.1 confirmation",
    ],
    [
        "NL establishment address evidence (lease/ownership)",
        "DRAFT ATTACHED - occupancy confirmation letter prepared for ACE Global issue (see pack document)",
    ],
    [
        "Passport copy - Bryan Wayne Maiden (sole director)",
        "ATTACHED - SA passport A10475783 (expires 21 Apr 2033) + SA ID document",
    ],
    [
        "ID copy - Francis Hendrika van Heerden (incorporator/signatory)",
        "ATTACHED - SA ID document",
    ],
    [
        "CIPC disclosure certificate (current board)",
        "ATTACHED - issued 14 Apr 2026 - confirms sole director: Bryan Wayne Maiden",
    ],
    [
        "UBO information per home-jurisdiction register",
        "ATTACHED - securities register: Bryan Wayne Maiden, 100% shareholder / 100% beneficial owner",
    ],
    [
        "Power of attorney (if filing via representative)",
        "IF APPLICABLE - Dutch volmacht with ORIGINAL director signatures (Form 13 route)",
    ],
    [
        "Foreign registry proof currency",
        "MUST BE <=1 MONTH OLD at filing - COR14.1/14.1A reprints dated 29 Sep 2026 satisfy this; file before 29 Oct 2026",
    ],
    [
        "Statutory registration fee",
        "PAYABLE at registration per current KVK tariff (one-off ~EUR 80)",
    ],
]

NL_FOOTPRINT = [
    [
        "Investec Bank N.V.",
        "NL",
        "EUR",
        "INVENL2X",
        "1070313920 (IBAN NL53INVE1070313920)",
        "Corporate treasury",
    ],
    [
        "Wise (business)",
        "US/EU",
        "Multi",
        "TRWIGB22",
        "Profile 70201339 (EUR IBAN ..83817)",
        "Cross-border payouts",
    ],
    [
        "ABN AMRO Bank N.V.",
        "NL",
        "EUR",
        "ABNANL2A",
        "application in progress",
        "EUR business account + API subscription",
    ],
]


def build_pdf() -> Path:
    path = OUT / "KVK_FOREIGN_ENTITY_REGISTRATION_PACK.pdf"
    doc = LetterBinder(path)

    # --- Page 1: cover letter ------------------------------------------------
    doc.start(
        "KVK registration pack\nForeign legal entity",
        "Registration request / Kamer van Koophandel",
        footer=FOOTER,
    )
    top = (
        doc.text(
            "To the Registrar, Kamer van Koophandel (KVK)", 48, 175, 14, NAVY, "Georgia"
        )
        + 16
    )
    top = (
        doc.text(
            "Kore Collective (Pty) Ltd, a private company incorporated in South Africa under "
            "registration number 2020/118214/07, respectfully submits this pack in support of its "
            "registration as a foreign legal entity (buitenlandse vennootschap) with the Kamer van "
            "Koophandel, including the establishment of a Dutch branch (vestiging).",
            48,
            top,
            12.5,
        )
        + 14
    )
    top = (
        doc.text(
            "Registration is sought to formalise an existing Dutch operating presence - a live EUR "
            "treasury account with Investec Bank N.V. (INVENL2X) is already in operation - and to "
            "support the pending EUR business account application with ABN AMRO Bank N.V., for which "
            "a KvK registration number is a prerequisite.",
            48,
            top,
            12.5,
        )
        + 14
    )
    top = (
        doc.text(
            "All data herein is drawn from the Kore Collective corporate registry record "
            "(KoreID KORE-ENT-058F062B-0E5A) and the attached CIPC instruments: the COR21.1 "
            "certificate of confirmation (latest registry instrument, July 2026), the complete "
            "incorporation set (COR14.1 notice, COR14.1A director annexure, COR14.3 certificate), "
            "the COR15.1A Memorandum of Incorporation, registered "
            "office lease evidence, and identity documents for the sole director and "
            "incorporator. Items marked "
            "to follow will be supplied immediately on request through "
            "your standard channels.",
            48,
            top,
            12.5,
        )
        + 14
    )
    top = doc.text(
        "Reference: KVK-FRGN-KORECOL-20260929", 48, top + 10, 11, FOREST, "Arial-Bold"
    )

    # --- Page 2: entity identity ---------------------------------------------
    doc.start(
        "Entity identity", "Foreign legal entity / corporate details", footer=FOOTER
    )
    top = doc.table(
        [
            ["Field", "Value"],
            ["Legal name", ENTITY["legal_name"]],
            ["Foreign registration number", ENTITY["registration"]],
            ["Foreign registry", ENTITY["foreign_registry"]],
            ["Entity type (home)", ENTITY["entity_type"]],
            [
                "NL entity type sought",
                "Buitenlandse vennootschap (foreign legal entity)",
            ],
            ["KoreID (internal identity)", ENTITY["kore_id"]],
            ["Primary contact", ENTITY["developer_contact"]],
            ["Portal identity", ENTITY["portal_identity"]],
            ["Incorporation date", ENTITY["registration_date"]],
            ["Enterprise status", ENTITY["enterprise_status"]],
            ["Financial year end", ENTITY["financial_year_end"]],
            [
                "Registered office (home)",
                ENTITY["registered_office"] + " (per COR21.1, effective 11 Jul 2026)",
            ],
            ["NL establishment address", ENTITY["nl_establishment_address"]],
            ["Tax reference (home)", ENTITY["tax_number"] + " (SARS, per COR14.3)"],
            [
                "VAT/BTW status",
                "Will register with Belastingdienst if required post-registration",
            ],
        ],
        [240, 514],
        175,
        size=10,
    )
    top += 20
    doc.text(
        "The Dutch establishment is located at the ACE Global offices, World Trade "
        "Center, Prinses Margrietplantsoen 33, 2595 AM The Hague. Kore Collective operates "
        "a multi-currency "
        "treasury platform across ZA, NL and GB jurisdictions; the establishment supports "
        "EUR treasury operations, SEPA-linked payouts and bank API integrations on behalf "
        "of the group.",
        48,
        top,
        12,
    )

    # --- Page 3: KVK form mapping --------------------------------------------
    doc.start(
        "Registration scope\nKVK form mapping",
        "Foreign entity registration / forms",
        footer=FOOTER,
    )
    top = doc.table(
        [["KVK form", "Purpose", "Content supplied"]] + KVK_FORMS,
        [90, 250, 414],
        175,
        size=9.5,
    )
    top += 18
    top = (
        doc.text(
            "Business activities will be declared under the applicable SBI code at registration "
            "(proposed: financial services auxiliary / financial technology operations - to be "
            "finalised with the registrar against the SBI classification).",
            48,
            top,
            12,
        )
        + 12
    )
    doc.text(
        "Commencement date of the NL establishment will be declared as the actual date of "
        "first economic activity; no retroactive declaration is intended.",
        48,
        top,
        12,
    )

    # --- Page 4: officials ----------------------------------------------------
    doc.start("Officials of the\nlegal entity", "Form 11 / persons", footer=FOOTER)
    top = doc.table(
        [["Name", "Role", "Contact", "Verification"]] + DIRECTORS,
        [170, 200, 184, 200],
        175,
        size=9.5,
    )
    top += 14
    top = (
        doc.text(
            "Kore Collective (Pty) Ltd has a sole director, Bryan Wayne Maiden, who is the "
            "registering official for KVK purposes and the controlling person for the NL "
            "establishment. Sole-director composition is confirmed by the attached CIPC "
            "Disclosure Certificate issued 14 April 2026 (the most recent registry extract).",
            48,
            top,
            12,
        )
        + 14
    )
    top = (
        doc.text(
            "Additional authorised persons (non-officials of the legal entity):",
            48,
            top,
            12,
        )
        + 8
    )
    top = doc.table(
        [["Name", "Role", "Contact", "Verification"]] + MANDATE_SIGNATORIES,
        [170, 200, 184, 200],
        top + 6,
        size=9.5,
    )
    top += 14
    doc.text(
        "Non-director signatories hold mandate authority on existing bank accounts only and "
        "are not presented as officials of the legal entity for KVK registration purposes.",
        48,
        top,
        11,
    )

    # --- Page 5: supporting documents -----------------------------------------
    doc.start(
        "Supporting documents\nrequirements checklist",
        "KVK registration / evidence",
        footer=FOOTER,
    )
    top = doc.table(
        [["Document / item", "Status"]] + REQUIRED_DOCUMENTS, [360, 394], 175, size=9.5
    )
    top += 18
    doc.text(
        "Where certified copies are required, documents will be provided as certified true "
        "copies with English translation where the source is not in English, per KVK "
        "requirements. An apostilled CIPC extract can be produced if the registrar requires "
        "legalised foreign documents.",
        48,
        top,
        12,
    )

    # --- Page 6: NL footprint & intended use ----------------------------------
    doc.start(
        "Dutch footprint and\nintended use", "Registration rationale", footer=FOOTER
    )
    top = doc.table(
        [["Institution", "Country", "Currency", "SWIFT/BIC", "Account", "Purpose"]]
        + NL_FOOTPRINT,
        [140, 55, 60, 80, 210, 209],
        175,
        size=9,
    )
    top += 18
    top = (
        doc.text(
            "Intended NL activities: EUR treasury management, settlement receipt and payout "
            "operations across SEPA, correspondent and nostro reconciliation, and operation of "
            "bank API integrations for account information and payment initiation within agreed "
            "bank limits.",
            48,
            top,
            12,
        )
        + 12
    )
    doc.text(
        "The establishment will not offer regulated financial services to third parties in "
        "the Netherlands; activities are intra-group treasury operations. Any DNB/AFM "
        "licensing analysis will be confirmed with counsel if the activity scope changes.",
        48,
        top,
        12,
    )

    # --- Page 7: compliance posture -------------------------------------------
    doc.start("Compliance posture", "KVK registration / integrity", footer=FOOTER)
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
                "UBO register (home jurisdiction)",
                "ATTACHED - securities register: Bryan Wayne Maiden holds 100% of issued shares - sole UBO",
            ],
            [
                "Transaction monitoring",
                "Active - KoreNet ledger reconciliation and anomaly detection in operation",
            ],
            [
                "Data protection",
                "GDPR compliant processing for NL activities; POPIA for ZA data subjects",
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
    top = doc.text(
        "We welcome any additional integrity due-diligence requirements and will respond to "
        "follow-up requests within 48 hours.",
        48,
        top,
        12,
    )
    top += 30
    top = doc.text(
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


def build_ace_letter_pdf() -> Path:
    """Draft occupancy/establishment confirmation letter for ACE Global to issue."""
    path = OUT / "ACE_GLOBAL_OCCUPANCY_CONFIRMATION_LETTER_DRAFT.pdf"
    doc = LetterBinder(path)

    doc.start(
        "Occupancy confirmation\ndraft letter",
        "For issue on ACE Global letterhead",
        footer="CONFIDENTIAL / DRAFT FOR ACE GLOBAL ISSUE / KVK EVIDENCE",
    )

    top = (
        doc.text(
            "DRAFT - to be issued on ACE Global letterhead",
            48,
            175,
            12,
            GOLD,
            "Arial-Bold",
        )
        + 14
    )
    top = (
        doc.text(
            "ACE Global\nWorld Trade Center\nPrinses Margrietplantsoen 33\n2595 AM 's-Gravenhage (Den Haag)\nThe Netherlands",
            48,
            top,
            12,
            NAVY,
        )
        + 18
    )
    top = doc.text("Date: [•]", 48, top, 12) + 14
    top = (
        doc.text(
            "To the Registrar\nKamer van Koophandel (KVK)\nThe Netherlands", 48, top, 12
        )
        + 16
    )
    top = (
        doc.text(
            "RE: Confirmation of registered establishment address - Kore Collective (Pty) Ltd",
            48,
            top,
            12.5,
            FOREST,
            "Arial-Bold",
        )
        + 14
    )
    top = (
        doc.text(
            "ACE Global hereby confirms that Kore Collective (Pty) Ltd, a private company "
            "incorporated in the Republic of South Africa under registration number "
            "2020/118214/07, is established within the offices of ACE Global at World Trade "
            "Center, Prinses Margrietplantsoen 33, 2595 AM The Hague, under a services and "
            "occupancy agreement dated [•].",
            48,
            top,
            12,
        )
        + 12
    )
    top = (
        doc.text(
            "This address serves as the company's registered establishment address "
            "(vestigingsadres) in the Netherlands for the purposes of registration with the "
            "Kamer van Koophandel. Kore Collective (Pty) Ltd is entitled to receive official "
            "correspondence at this address and to conduct its establishment activities from "
            "these premises for the duration of the agreement.",
            48,
            top,
            12,
        )
        + 12
    )
    top = (
        doc.text(
            "Hierbij bevestigt ACE Global dat Kore Collective (Pty) Ltd is gevestigd op het "
            "adres Prinses Margrietplantsoen 33, 2595 AM Den Haag, als vestigingsadres voor "
            "inschrijving in het Handelsregister.",
            48,
            top,
            11,
            FOREST,
        )
        + 14
    )
    top = (
        doc.text(
            "We confirm this letter may be relied upon by the Kamer van Koophandel as evidence "
            "of the company's Dutch establishment address.",
            48,
            top,
            12,
        )
        + 22
    )

    top = doc.text("For and on behalf of ACE Global", 48, top, 12, NAVY) + 34
    top = doc.text("Name: ______________________________", 48, top, 12) + 8
    top = doc.text("Title: _______________________________", 48, top, 12) + 8
    top = doc.text("Signature: ____________________________", 48, top, 12) + 8
    doc.text("Company stamp:", 48, top, 12)
    doc.canvas.rect(48, top - 95, 190, 85, stroke=1, fill=0)

    doc.canvas.save()
    return path


def build() -> Path:
    import brand

    brand.register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    pdf = build_pdf()
    ace_letter = build_ace_letter_pdf()
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    manifest = {
        "generated": "2026-09-29",
        "document": pdf.name,
        "sha256": sha,
        "draftLetters": [
            {
                "file": ace_letter.name,
                "sha256": hashlib.sha256(ace_letter.read_bytes()).hexdigest(),
                "status": "DRAFT - for issue on ACE Global letterhead as NL establishment address evidence",
            },
        ],
        "purpose": "KVK registration of Kore Collective (Pty) Ltd as buitenlandse vennootschap (foreign legal entity) with NL establishment (vestiging)",
        "entity": ENTITY,
        "directors": [s[0] for s in DIRECTORS],
        "mandateSignatories": [s[0] for s in MANDATE_SIGNATORIES],
        "kvkForms": [f[0] for f in KVK_FORMS],
        "requiredDocuments": [d[0] for d in REQUIRED_DOCUMENTS],
        "addressee": "Kamer van Koophandel (KVK)",
        "note": "Registration pack generated from platform registry; full CIPC set (COR14.1, COR14.1A, COR14.3, COR15.1A MoI, COR21.1, disclosure certificate Apr 2026), registered-office lease and director ID documents attached under supporting/; remaining certified documents to follow on request.",
    }
    supporting = OUT / "supporting"
    if supporting.is_dir():
        manifest["supportingDocuments"] = [
            {"file": f.name, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
            for f in sorted(supporting.iterdir())
            if f.is_file()
        ]
    (OUT / "KVK_PACK_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print("built:", pdf)
    print("sha256:", sha[:16])
    return pdf


if __name__ == "__main__":
    build()
