#!/usr/bin/env python3
"""One-shot adaptation of the EIB pack tooling to UBS. Run once, then delete."""
import re
from pathlib import Path

TOOL = Path(__file__).parent
TARGETS = ["build_pack.py", "ubs_console.py", "test_ubs.py", "verify_release.py"]

# ---------- structural block replacements (build_pack.py) ----------
KOREIDS_BLOCK = """KOREIDS = {
    "ubs": {"koreId": "11112605/05540001-348e-0a1b-03e8-000050000b86", "class": "TENANT",
            "kind": "tenant", "parent": None, "status": "ACTIVE",
            "canonical_sha256": "bb462bc8be76bd6f31d9860afc0ea65832a235d877706830ba7ebfec9f805ae6",
            "lick_signature_hex": "bb462bc8be76bd6f31d9860afc0ea65832a235d877706830ba7ebfec9f805ae6",
            "evidence": "koreid_11112605_05540001_348e_0a1b_03e8_000050000b86-11afeaf7b9f2.json",
            "record": "11112605_05540001-348e-0a1b-03e8-000050000b86.json"},
    "ubs-bio": {"koreId": "11112605/05540001-3482-0a1b-03e8-0001500011f7", "class": "BIOMETRIC",
                "kind": "biometric", "koreIdType": "KORE-BIO",
                "parent": "11112605/05540001-348e-0a1b-03e8-000050000b86", "status": "ACTIVE",
                "canonical_sha256": "0c0cae678fce", "evidence": "koreid_11112605_05540001_3482_0a1b_03e8_0001500011f7-0c0cae678fce.json",
                "lick_signature_hex": "70848ef9f733776497c4fdb6758c27a45ffb548db584401a7b783823481b39dc",
                "record": "11112605_05540001-3482-0a1b-03e8-0001500011f7.json"},
    "ubs-passport": {"koreId": "11112605/05540001-348a-0a1b-03e8-000250002735", "class": "PASSPORT",
                     "kind": "passport", "koreIdType": "KORE-PASS",
                     "parent": "11112605/05540001-3482-0a1b-03e8-0001500011f7", "status": "ACTIVE",
                     "canonical_sha256": "6f631de67bed", "evidence": "koreid_11112605_05540001_348a_0a1b_03e8_000250002735-6f631de67bed.json",
                     "lick_signature_hex": "d98e1c2e909d9bfa9f0ce9b2f1480307d310d1cee278912768c1fb90e7d5b44e",
                     "record": "11112605_05540001-348a-0a1b-03e8-000250002735.json"},
    "ubs-esim": {"koreId": "11112605/05540001-3485-0a1b-03e8-000350003cdf", "class": "ESIM",
                 "kind": "esim", "koreIdType": "KORE-ESIM",
                 "parent": "11112605/05540001-348e-0a1b-03e8-000050000b86", "status": "ACTIVE",
                 "canonical_sha256": "68ac1ff19754", "evidence": "koreid_11112605_05540001_3485_0a1b_03e8_000350003cdf-68ac1ff19754.json",
                 "lick_signature_hex": "bd2346aeab591d1b9554123b746fddd197af634d668738301c4251f512b24d86",
                 "record": "11112605_05540001-3485-0a1b-03e8-000350003cdf.json"},
}
KOREID_EVIDENCE_DIR = BASE / "koreid-evidence"
KOREID_RECORDS_DIR = BASE / "koreid-scaffold" / "koreid_identities"

SOURCES = {
    "S1": "AGENTS.md",
    "S2": "config/banks/ubs.yaml",
    "S3": "config/accounts/ubs.yaml",
    "S4": "config/runbooks/RB-UBS-TENANT-PROVISION-001.yaml",
    "S5": "config/runbooks/RB-UBS-WELCOME-PUBLISH-001.yaml",
    "S6": "config/vaults/ubs-treasury-vault-pairing.yaml",
    "S7": "config/runbooks/RB-MATILDA-TENANT-PROVISION-001.yaml",
    "S8": "config/runbooks/RB-KOREID-TENANT-ISSUE-001.yaml",
    "S9": "Scripts/issue_fleet_koreids.py",
    "S10": "config/fleet/hybrid-shared-contract.option3.yaml",
}"""

RAILS_TAIL = '''  - id: sic-rtgs
    name: SIC Swiss Interbank Clearing RTGS (domestic CHF)
    status: CONFIGURED_AWAITING_BANK
    window: {start: "07:00", end: "18:00", daysOfWeek: [1, 2, 3, 4, 5], timezone: Europe/Zurich}
    cutoff: "16:00"
  - id: target2
    name: TARGET2 euro settlement window
    status: CONFIGURED_AWAITING_BANK
    window: {start: "07:00", end: "18:00", daysOfWeek: [1, 2, 3, 4, 5], timezone: Europe/Zurich}
  - id: sepa
    name: SEPA credit transfer rail
    status: CONFIGURED_AWAITING_BANK
    maxAmount: 999999999
    fees: {fixed: 0, percentage: 0}
  - id: usettle-bridge
    name: USettle universal settlement bridge (European corridor)
    status: CONFIGURED_AWAITING_BANK
    bridgeMode: KORENET_PROXY
    endpoint: https://api.korenet.cloud/v1/settlement/bridge
    fallbackEndpoint: https://settlement-bridge.korenet.cloud/v1
    corridor: {region: EUROPE, anchorCurrency: CHF, partnerRole: SWISS_FOUNDING_PARTNER}
    transformation: [MT103_TO_PACS008, MT202_TO_PACS009, PACS008_TO_MT103, PACS009_TO_MT202]
posting:
  mode: HYBRID
  settlementType: SAME_DAY
  autoPostingLimit: 75000000
  manualReviewThreshold: 200000000
  requiresDualApproval: 500000000
ledger:
  model: NOSTRO_VOSTRO
  accountingStandard: IFRS
  baseCurrency: CHF
  currencies: [CHF, USD, EUR, GBP, JPY, SEK, CAD, AUD, HKD, SGD]
  reconciliationMode: REAL_TIME
  debitSource: {primary: VAULT, fallback: NOSTRO, prefundingRequired: false,
               minimumBalance: 10000, overdraftAllowed: true, overdraftLimit: 50000000}
  glGuidance: {default: GL-UBS-CR-001, SWIFT_INCOMING: GL-UBS-CR-SWIFT,
               EFT_INCOMING: GL-UBS-CR-EFT, RTGS_INCOMING: GL-UBS-CR-RTGS,
               INTERNAL_TRANSFER: GL-UBS-CR-INT}
compliance:
  regulator: FINMA
  frameworks: [FATF, Basel III, "FINMA Regulations", GDPR, AMLD6]
  complianceLevel: TIER_1_INSTITUTIONAL
  multiSigThreshold: 2
  lickVariant: sovereign
prohibitedRoutes:
  blockedCountries: [KP, IR, SY, CU]
  blockedTransactionTypes: [CRYPTO_DIRECT]
  sanctionsLists: [OFAC_SDN, UN_CONSOLIDATED, EU_SANCTIONS]
  highRiskJurisdictions: [AF, MM, YE, LY]
"""'''

# ---------- literal token replacements, longest-first ----------
PAIRS = [
    ("KoreNation_EmiratesIslamic", "KoreNation_UBS"),
    ("emirates-islamic-bank-settlement.yaml", "ubs.yaml"),
    ("config/settlement/bank-install-package/examples/ae", "config/banks"),
    ("emirates-islamic", "ubs"),
    ("EMIRATES ISLAMIC BANK PJSC", "UBS GROUP AG"),
    ("Emirates Islamic Bank PJSC", "UBS Group AG"),
    ("Emirates Islamic Bank", "UBS"),
    ("Emirates Islamic", "UBS"),
    ("MEBLAEAD", "UBSWCHZH"),
    ("EIB@korenet.cloud", "UBS@korenet.cloud"),
    ("eibadmin.korenet.cloud", "ubsadmin.korenet.cloud"),
    ("eib.korenet.cloud", "ubs.korenet.cloud"),
    ("eib-bio", "ubs-bio"),
    ("eib-passport", "ubs-passport"),
    ("eib-esim", "ubs-esim"),
    ("eib-onboarding", "ubs-onboarding"),
    ("eib.onboarding.workflow", "ubs.onboarding.workflow"),
    ("eib_console", "ubs_console"),
    ("eib_client", "ubs_client"),
    ("eib_sandbox", "ubs_sandbox"),
    ("eib_welcome", "ubs_welcome"),
    ("test_eib", "test_ubs"),
    ("TENANT-EIB", "TENANT-UBS"),
    ("RB-EIB-", "RB-UBS-"),
    ("RB-EMIRATES-", "RB-UBS-"),
    ("GL-EIB-", "GL-UBS-"),
    ("KORE-LICK-EIB", "KORE-LICK-UBS"),
    ("EIB_SANDBOX_LICK_KEY_HEX", "UBS_SANDBOX_LICK_KEY_HEX"),
    ("EIB SANDBOX", "UBS SANDBOX"),
    ("lick/eib", "lick/ubs"),
    ("EIB-", "UBS-"),  # procedure labels EIB-01..12
    ("UAE_FOUNDING_PARTNER", "SWISS_FOUNDING_PARTNER"),
    ("UAE founding partner", "Swiss founding partner"),
    ("Middle East corridor", "European corridor"),
    ("MIDDLE_EAST", "EUROPE"),
    (
        "UAEFTS and AANI settlement windows",
        "SIC, TARGET2 and real-time clearing windows",
    ),
    (
        "UAE Funds Transfer System RTGS (domestic AED)",
        "SIC Swiss Interbank Clearing RTGS (domestic CHF)",
    ),
    (
        "AANI instant payment platform (domestic AED)",
        "SIC instant payment platform (domestic CHF)",
    ),
    ("UAEFTS", "SIC"),
    ("AANI", "SIC-INSTANT"),
    ("Asia/Dubai", "Europe/Zurich"),
    ("CBUAE-regulated AE jurisdiction", "FINMA-regulated CH jurisdiction"),
    ("CBUAE-regulated", "FINMA-regulated"),
    ("CBUAE licence", "FINMA licence"),
    ("CBUAE", "FINMA"),
    (
        "AED base currency plus USD/EUR/GBP/SAR/INR",
        "CHF base currency plus USD/EUR/GBP/JPY/SEK/CAD/AUD/HKD/SGD",
    ),
    (
        "currencies: [AED, USD, EUR, GBP, SAR, INR]",
        "currencies: [CHF, USD, EUR, GBP, JPY, SEK, CAD, AUD, HKD, SGD]",
    ),
    ("CORRESPONDENT ledger model", "NOSTRO_VOSTRO ledger model"),
    ("model: CORRESPONDENT", "model: NOSTRO_VOSTRO"),
    ("Sharia-compliant posting rules", "FINMA/AMLD6-compliant posting rules"),
    (
        "Sharia compliance mode STRICT",
        "compliance frameworks FATF, Basel III, FINMA, GDPR and AMLD6",
    ),
    ("Sharia compliance liaison", "FINMA compliance liaison"),
    ("ops and Sharia contacts", "ops and compliance contacts"),
    ("Sharia liaison", "Compliance liaison"),
    ("sharia_liaison", "compliance_liaison"),
    ("SHARIA_ATTESTATION", "COMPLIANCE_ATTESTATION"),
    ("Sharia", "Compliance"),
    ("sharia", "compliance"),
    ("anchorCurrency: AED", "anchorCurrency: CHF"),
    ("(domestic AED)", "(domestic CHF)"),
    ("Nostro account (AED)", "Nostro account (CHF)"),
    ("nostroAed", "nostroChf"),
    ("baseCurrency: AED", "baseCurrency: CHF"),
    ('"AED": "PER_BANK_PROFILE"', '"CHF": "PER_BANK_PROFILE"'),
    ("AE jurisdiction", "CH jurisdiction"),
    ('region: "EMEA"', 'region: "EMEA"'),
]

REGEX_PAIRS = [
    (r"\beib\b", "ubs"),
    (r"\bEIB\b", "UBS"),
    (r"\bAED\b", "CHF"),
    (r"\bSAR\b", "SEK"),
    (r"\bINR\b", "JPY"),
]


def transform(path: Path) -> str:
    src = path.read_text(encoding="utf-8")
    # KOREIDS + SOURCES block
    src = re.sub(
        r"KOREIDS = \{.*?\n\}\nKOREID_EVIDENCE_DIR.*?SOURCES = \{.*?\n\}",
        KOREIDS_BLOCK,
        src,
        flags=re.S,
    )
    # rails tail: from "- id: uaefts-rtgs" through closing triple-quote
    src = re.sub(
        r"  - id: uaefts-rtgs.*?prohibitedRoutes:.*?highRiskJurisdictions: \[AF, MM, YE, LY\]\n\"\"\"",
        RAILS_TAIL,
        src,
        flags=re.S,
    )
    for a, b in PAIRS:
        src = src.replace(a, b)
    for pat, rep in REGEX_PAIRS:
        src = re.sub(pat, rep, src)
    path.write_text(src, encoding="utf-8")
    return path.name


for name in TARGETS:
    print("transformed", transform(TOOL / name))
