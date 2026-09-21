"""Presidential-briefing one-pagers: compliance posture at a glance, per region.

Each output is exactly one page - a dense executive summary of the relevant
compliance bible, not a replacement for it. Every regulator, statute/
regulation and status line here is copied from, and must stay consistent
with, the corresponding full bible; this script does not introduce any claim
the full bible does not already make.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import uuid4

import brand
import build_eu_banking_compliance_bible as eu_bible
import build_netherlands_banking_compliance_bible as nl_bible
import build_rmb_fnb_jv_binder as rmb_fnb
import build_sa_banking_compliance_bible as sa_bible
import build_uganda_banking_compliance_bible as ug_bible
import build_uk_banking_compliance_bible as uk_bible
import build_us_banking_compliance_bible as us_bible
import build_zambia_banking_compliance_bible as zm_bible
from reportlab.lib.colors import HexColor

REPO = rmb_fnb.REPO
OUT_US = REPO / "deliverables/us-compliance-bible/2026-09-11"
OUT_EU = REPO / "deliverables/eu-compliance-bible/2026-09-11"
OUT_SA = REPO / "deliverables/sa-compliance-bible/2026-09-10"
OUT_UG = REPO / "deliverables/uganda-compliance-bible/2026-09-11"
OUT_ZM = REPO / "deliverables/zambia-compliance-bible/2026-09-11"
OUT_NL = REPO / "deliverables/netherlands-compliance-bible/2026-09-11"
OUT_UK = REPO / "deliverables/uk-compliance-bible/2026-09-11"
NAVY, FOREST, GOLD, WHITE, INK = rmb_fnb.NAVY, rmb_fnb.FOREST, rmb_fnb.GOLD, rmb_fnb.WHITE, rmb_fnb.INK


def build_one_pager(binder_cls, out_path, region, subtitle, regime_rows, key_points, status_lines, footer_ref):
    brand.register_fonts()
    binder = binder_cls(out_path)
    binder.canvas.setTitle(f"KoreNation | {region} Presidential Briefing | Kore Collective")
    binder.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")

    binder.start(f"{region} Compliance Posture", "PRESIDENTIAL BRIEFING / ONE-PAGE SUMMARY / 11 SEPTEMBER 2026")
    top = binder.text(subtitle, 48, 177, 11.5, width=754) + 14
    top = binder.table([("Regime", "Regulator / authority")] + regime_rows, [330, 424], top, 9) + 16

    top = binder.text("KEY POINTS", 48, top, 10.5, GOLD, "Arial-Bold") + 5
    top = binder.text("  /  ".join(key_points), 48, top, 10, width=754) + 14

    top = binder.text("STATUS", 48, top, 10.5, GOLD, "Arial-Bold") + 5
    for line in status_lines:
        top = binder.text("- " + line, 48, top, 10, width=754) + 6

    binder.text(
        f"This one-page briefing summarises {footer_ref}; it does not replace it and carries the same status: "
        "not legal advice, and no representation that any licence, registration, exemption or clearance has been obtained.",
        48, 771, 8, FOREST)
    binder.canvas.save()
    return binder.page


def build():
    OUT_US.mkdir(parents=True, exist_ok=True)
    OUT_EU.mkdir(parents=True, exist_ok=True)
    OUT_SA.mkdir(parents=True, exist_ok=True)
    OUT_UG.mkdir(parents=True, exist_ok=True)
    OUT_ZM.mkdir(parents=True, exist_ok=True)
    OUT_NL.mkdir(parents=True, exist_ok=True)
    OUT_UK.mkdir(parents=True, exist_ok=True)

    us_pages = build_one_pager(
        us_bible.Binder, OUT_US / "US_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf", "United States",
        "One page summarising the United States Banking & Financial Compliance Bible: the real federal (and, "
        "for money transmission, state-by-state) regimes that would apply to any Kore Collective / KoreNation "
        "proposed US banking, payments or financial-services relationship. No named US bank relationship exists today.",
        [("AML: Bank Secrecy Act / USA PATRIOT Act (CIP, EDD, 314 sharing)", "FinCEN (US Treasury)"),
         ("Sanctions", "OFAC (US Treasury)"),
         ("National bank chartering", "OCC"),
         ("Bank holding companies / systemic oversight", "Federal Reserve, FSOC"),
         ("Deposit insurance / resolution", "FDIC"),
         ("Consumer financial protection (UDAAP)", "CFPB"),
         ("Money transmission (no single US licence)", "State regulators (per state) + FinCEN MSB"),
         ("Securities / broker-dealers", "SEC, FINRA"),
         ("Wire transfer law / federal tax", "UCC Article 4A (state-adopted); IRS / FATCA")],
        ["No single US 'banking licence'", "Federal + state duties stack", "No US licence held today",
         "Each proposal needs its own US counsel"],
        ["No US banking charter, FinCEN MSB registration, state money-transmitter licence, broker-dealer/investment-adviser registration, or CFPB authorisation is held by Kore, KoreNation or any proposed US entity.",
         "No dated, bank-specific US sovereign JV proposal exists in this programme today.",
         "Full reference: deliverables/us-compliance-bible/2026-09-11/US_BANKING_COMPLIANCE_BIBLE.pdf (12 chapters, 27 pages)."],
        "the 12-chapter US Banking & Financial Compliance Bible")

    eu_pages = build_one_pager(
        eu_bible.Binder, OUT_EU / "EU_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf", "European Union",
        "One page summarising the European Union Banking & Financial Compliance Bible: the real EU-level (and, "
        "where directives require it, member-state) regimes that would apply to any Kore Collective / KoreNation "
        "proposed EU banking, payments or financial-services relationship. The UK left the EU in 2020 and is out of scope.",
        [("Prudential supervision", "ECB (SSM, significant banks); national authority (others - e.g. BaFin, ACPR, DNB)"),
         ("Capital / liquidity requirements", "CRD IV/CRR (as amended by CRD VI)"),
         ("Payment institutions / open banking (PSD2)", "National authority, EEA passportable"),
         ("AML (4th/5th/6th AMLD, AMLR)", "National FIUs; AMLA (phasing in)"),
         ("Crypto-assets (MiCA)", "National authority, EEA passportable"),
         ("Data protection", "National DPA; European Data Protection Board"),
         ("Investment services (MiFID II)", "National authority; ESMA (coordination)"),
         ("Euro payments / derivatives reporting", "SEPA/TARGET2 (Eurosystem); EMIR trade repositories")],
        ["27 member states, not one regime", "EU regimes stack, not substitute", "No EU authorisation held today",
         "Each proposal needs its own EU counsel"],
        ["No CRD IV credit-institution authorisation, PSD2 payment-institution authorisation, MiCA CASP authorisation, MiFID II investment-firm authorisation, or member-state licence is held by Kore, KoreNation or any proposed EU entity.",
         "No dated, bank-specific EU sovereign JV proposal exists in this programme today.",
         "Full reference: deliverables/eu-compliance-bible/2026-09-11/EU_BANKING_COMPLIANCE_BIBLE.pdf (10 chapters, 20 pages)."],
        "the 10-chapter EU Banking & Financial Compliance Bible")

    sa_pages = build_one_pager(
        sa_bible.Binder, OUT_SA / "SA_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf", "South Africa",
        "One page summarising the South Africa Banking Compliance Bible: the real statutes and regulators that "
        "apply across all eleven South African banks Kore Collective has already prepared bespoke proposals for. "
        "None certifies a licence, registration, exemption or clearance already obtained at any of the eleven banks.",
        [("AML / customer due diligence", "Financial Intelligence Centre (FIC), under FICA"),
         ("Banking / deposit-taking, Twin Peaks", "Prudential Authority (SARB); FSCA"),
         ("Exchange control", "SARB Financial Surveillance Department"),
         ("Market conduct / financial advice (FAIS)", "FSCA"),
         ("Payment system participation", "PASA, under the National Payment System Act"),
         ("Companies / governance", "CIPC; King IV (code of practice)"),
         ("Data protection", "Information Regulator, under POPIA"),
         ("Tax / PAYE / UIF", "SARS"),
         ("Anti-corruption / proceeds of crime", "PRECCA; POCA"),
         ("Credit / competition", "National Credit Regulator; Competition Commission")],
        ["Same statutes apply to all 11 banks", "Only bank-specific facts differ", "No SA licence held today",
         "Each proposal needs its own SA counsel"],
        ["No FICA/Banks Act/FAIS/PASA clearance, and no Competition Commission filing, is represented as obtained at any of the eleven named banks.",
         "The eleven banks are: Absa, Access Bank SA, Bidvest, Capitec, Capitec Business, FNB, Investec, Nedbank, RMB, Standard Bank and TymeBank.",
         "Full reference: deliverables/sa-compliance-bible/2026-09-10/SOUTH_AFRICA_BANKING_COMPLIANCE_BIBLE.pdf (16 chapters, 42 pages)."],
        "the 16-chapter South Africa Banking Compliance Bible")

    ug_pages = build_one_pager(
        ug_bible.Binder, OUT_UG / "UGANDA_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf", "Uganda",
        "One page summarising the Uganda Banking & Financial Compliance Bible: the real Ugandan regimes that "
        "would apply to any Kore Collective / KoreNation proposed banking, payments or financial-services "
        "relationship in Uganda. No named Ugandan bank relationship exists today.",
        [("Banking / deposit-taking", "Bank of Uganda (BOU)"),
         ("AML / financial intelligence", "Financial Intelligence Authority (FIA)"),
         ("Payment systems", "Bank of Uganda (BOU)"),
         ("Securities / capital markets", "Capital Markets Authority (CMA)"),
         ("Insurance", "Insurance Regulatory Authority (IRA)"),
         ("Pensions", "Uganda Retirement Benefits Regulatory Authority (URBRA)"),
         ("Tier 4 microfinance / money lending", "Uganda Microfinance Regulatory Authority (UMRA)"),
         ("Tax", "Uganda Revenue Authority (URA)"),
         ("Data protection", "Personal Data Protection Office (PDPO)")],
        ["No single Ugandan 'financial licence'", "Regulators separately administered", "No Uganda licence held today",
         "Each proposal needs its own Ugandan counsel"],
        ["No BOU banking/payment licence, CMA securities licence, IRA insurance licence, URBRA pension registration, or UMRA Tier 4 registration is held by Kore, KoreNation or any proposed Ugandan entity.",
         "No dated, bank-specific Uganda sovereign JV proposal exists in this programme today.",
         "Full reference: deliverables/uganda-compliance-bible/2026-09-11/UGANDA_BANKING_COMPLIANCE_BIBLE.pdf (10 chapters, 19 pages)."],
        "the 10-chapter Uganda Banking & Financial Compliance Bible")

    zm_pages = build_one_pager(
        zm_bible.Binder, OUT_ZM / "ZAMBIA_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf", "Zambia",
        "One page summarising the Zambia Banking & Financial Compliance Bible: the real Zambian regimes that "
        "would apply to any Kore Collective / KoreNation proposed banking, payments or financial-services "
        "relationship in Zambia. No named Zambian bank relationship exists today.",
        [("Banking / deposit-taking", "Bank of Zambia (BOZ)"),
         ("AML / financial intelligence", "Financial Intelligence Centre (FIC)"),
         ("Payment systems", "Bank of Zambia (BOZ)"),
         ("Securities / capital markets", "Securities and Exchange Commission (SEC Zambia)"),
         ("Pensions and insurance", "Pensions and Insurance Authority (PIA)"),
         ("Company registration", "Patents and Companies Registration Agency (PACRA)"),
         ("Tax", "Zambia Revenue Authority (ZRA)"),
         ("Data protection", "Office of the Data Protection Commissioner")],
        ["No single Zambian 'financial licence'", "Regulators separately administered", "No Zambia licence held today",
         "Each proposal needs its own Zambian counsel"],
        ["No BOZ banking/payment licence, SEC Zambia securities licence, PIA pension/insurance licence, or PACRA incorporation is held by Kore, KoreNation or any proposed Zambian entity.",
         "No dated, bank-specific Zambia sovereign JV proposal exists in this programme today.",
         "Full reference: deliverables/zambia-compliance-bible/2026-09-11/ZAMBIA_BANKING_COMPLIANCE_BIBLE.pdf (10 chapters, 19 pages)."],
        "the 10-chapter Zambia Banking & Financial Compliance Bible")

    nl_pages = build_one_pager(
        nl_bible.Binder, OUT_NL / "NETHERLANDS_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf", "Netherlands",
        "One page summarising the Netherlands Banking & Financial Compliance Bible: the real Dutch regimes that "
        "would apply to any Kore Collective / KoreNation proposed banking, payments or financial-services "
        "relationship in the Netherlands. Read alongside the EU-level bible; the EU regimes described there "
        "apply here in full.",
        [("Prudential supervision", "De Nederlandsche Bank (DNB); ECB/SSM for significant banks"),
         ("Conduct supervision", "Autoriteit Financiele Markten (AFM)"),
         ("AML / unusual-transaction reporting", "FIU-Nederland, under the Wwft"),
         ("Payment institutions (PSD2 in NL)", "DNB"),
         ("Crypto-assets (MiCA in NL)", "AFM (lead), DNB (prudential aspects)"),
         ("Data protection", "Autoriteit Persoonsgegevens (AP)"),
         ("Company registration", "Kamer van Koophandel (KVK)"),
         ("Tax", "Belastingdienst")],
        ["Read alongside the EU-level bible", "DNB = prudential, AFM = conduct", "No Dutch licence held today",
         "Each proposal needs its own Dutch counsel"],
        ["No Wft banking, payment-institution, investment-firm, insurance or crypto-asset-service-provider licence from DNB or the AFM is held by Kore, KoreNation or any proposed Dutch entity.",
         "This bible does not repeat the EU-level bible's CRD IV/CRR, PSD2, AMLD, MiCA, GDPR or MiFID II chapters - both apply together.",
         "Full reference: deliverables/netherlands-compliance-bible/2026-09-11/NETHERLANDS_BANKING_COMPLIANCE_BIBLE.pdf (8 chapters, 16 pages)."],
        "the 8-chapter Netherlands Banking & Financial Compliance Bible")

    uk_pages = build_one_pager(
        uk_bible.Binder, OUT_UK / "UK_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf", "United Kingdom",
        "One page summarising the United Kingdom Banking & Financial Compliance Bible: the real UK regimes, "
        "post-Brexit, that would apply to any Kore Collective / KoreNation proposed banking, payments or "
        "financial-services relationship in the UK. Not covered by the EU-level bible.",
        [("Prudential supervision", "Prudential Regulation Authority (PRA, Bank of England)"),
         ("Conduct supervision", "Financial Conduct Authority (FCA)"),
         ("AML / suspicious activity reports", "National Crime Agency (NCA / UKFIU)"),
         ("Sanctions", "Office of Financial Sanctions Implementation (OFSI)"),
         ("Payments / e-money", "FCA (PSRs, EMRs)"),
         ("Cryptoassets", "FCA (MLR registration today; FSMA 2023 framework phasing in)"),
         ("Data protection", "Information Commissioner's Office (ICO)"),
         ("Company registration", "Companies House"),
         ("Tax", "HM Revenue & Customs (HMRC)")],
        ["UK diverged from EU law post-Brexit", "Not covered by the EU-level bible", "No UK authorisation held today",
         "Each proposal needs its own UK counsel"],
        ["No FCA/PRA authorisation, PSR/EMR licence, or FCA cryptoasset registration is held by Kore, KoreNation or any proposed UK entity.",
         "No dated, bank-specific UK sovereign JV proposal exists in this programme today.",
         "Full reference: deliverables/uk-compliance-bible/2026-09-11/UK_BANKING_COMPLIANCE_BIBLE.pdf (9 chapters, 17 pages)."],
        "the 9-chapter United Kingdom Banking & Financial Compliance Bible")

    manifest = {
        "eventType": "presidential_one_pagers.local_build", "correlationId": str(uuid4()),
        "causationId": "owner-presidential-one-pagers-20260911",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "status": "COMPLETE DISCUSSION DRAFT / NOT LEGAL ADVICE / NO NAMED BANK RELATIONSHIP IN ANY REGION",
        "outputs": {
            "us": {"pages": us_pages, "path": str(OUT_US / "US_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf")},
            "eu": {"pages": eu_pages, "path": str(OUT_EU / "EU_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf")},
            "sa": {"pages": sa_pages, "path": str(OUT_SA / "SA_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf")},
            "uganda": {"pages": ug_pages, "path": str(OUT_UG / "UGANDA_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf")},
            "zambia": {"pages": zm_pages, "path": str(OUT_ZM / "ZAMBIA_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf")},
            "netherlands": {"pages": nl_pages, "path": str(OUT_NL / "NETHERLANDS_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf")},
            "uk": {"pages": uk_pages, "path": str(OUT_UK / "UK_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf")},
        },
    }
    (REPO / "deliverables/us-compliance-bible/2026-09-11/US_PRESIDENTIAL_BRIEFING_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({name: out["pages"] for name, out in manifest["outputs"].items()}))


if __name__ == "__main__":
    build()
