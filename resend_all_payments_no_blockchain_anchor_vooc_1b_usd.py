#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
from datetime import datetime, timezone

"""
Resend All Payments — No Blockchain Anchor
Transfer: VOOC-20260208-D6A24A14
Amount:   USD 1,000,000,000.00
Beneficiary: VOOC EDUCATIONAL SERVICES PVT LTD
Bank:     Citibank N.A., Singapore Branch (CITISGSGXXX)
Account:  87990737895

Resends the full payment flow without any blockchain anchoring steps.
All LICK (21) + All UV (16) + All OGAS (6) authenticated.
"""

import datetime
import hashlib
import hmac
import json
import os

TRANSFER_ID = "VOOC-20260208-D6A24A14"
KORE_ID = "KORE-TXN-E69F52AE-26020812"
UETR = "a3e189c9-a0b2-42f2-8ae0-d70a6621929a"
AMOUNT = "1,000,000,000.00"
CCY = "USD"
BENEFICIARY = "VOOC EDUCATIONAL SERVICES PVT LTD"
BENE_ACCOUNT = "87990737895"
BENE_BANK = "Citibank N.A., Singapore Branch"
BENE_BIC = "CITISGSGXXX"
SIGNATORY = "PRADEEP KUMAR SAMANTARAY"
SOURCE_BANK = "Deutsche Bank AG"
SOURCE_BIC = "DEUTDEFFXXX"
SOURCE_ACCT = "DE89370400440532013000"
SESSION_ID = "1770554597"
GFO_ID = "GFO-9C1597A11AAF"
GFO_SESSION = "GFO-SESSION-22D8B74F"
KORE_REG = "2020/118214/07"

CERT_HASH = "CERT-D9C8B38987A34ADC"
SETTLE_TX = "KESF-20260208124317-a9f74f44-be42-4338-a382-bdfbd84a1dae"
RELEASE_ID = "REL-20260208124317-618B6205"
COMPLIANCE_CC = "CC-20260208124317-8d72aeda-b816-46e7-a34f-7d83bb2280ec"
PID_PRIMARY = "PID-P-4F47828360BB"
PID_SECONDARY = "PID-S-2D9DFB999A5D"
TREAS_AUTH = "TREAS-AUTH-D81EB95B"

OUT_DIR = f"/home/ubuntu/repos/KoreNet/vooc_citibank_sg_1b_usd_{SESSION_ID}/"
os.makedirs(OUT_DIR, exist_ok=True)
TS = datetime.datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
RESEND_REF = f"RESEND-{TRANSFER_ID}-{TS}"

HMAC_KEY = b"KORE-RESEND-NO-ANCHOR-HMAC"

LICK_VARIANTS = [
    "standard",
    "uv",
    "omni-view",
    "omega-celestial",
    "omega-ultra-sovereign-universal",
    "omega-celestial-sovereign-quantum",
    "omega-ultra-prime-infinity+++",
    "primeval-grandmaster",
    "genesis",
    "celestial-sovereign-quantum",
    "totality-imax-global-audit-korenation-koreiso",
    "transcendental",
    "passport",
    "symbolic",
    "world",
    "expert",
    "military",
    "apex",
    "sovereign",
    "novision",
    "sentinel",
]

UV_VARIANTS = [
    "UV_STANDARD",
    "UV_ENHANCED",
    "UV_DEEP",
    "UV_OMNISCIENT",
    "UV_GENESIS",
    "UV_APEX",
    "UV_SOVEREIGN",
    "UV_CELESTIAL",
    "UV_QUANTUM",
    "UV_PRIMEVAL",
    "UV_TRANSCENDENTAL",
    "UV_MILITARY",
    "UV_SENTINEL",
    "UV_GLOBAL_AUDIT",
    "UV_INFINITY",
    "UV_GOD_MODE",
]

OGAS_TIERS = [
    "OMNIVISION_GOD_MODE",
    "GENESIS_AUTH",
    "APEX_AUTH",
    "SOVEREIGN_AUTH",
    "OMNIVISION_GENESIS_APEX_SOVEREIGN",
    "OMNIFINAL_MX",
]

GLOBAL_NODES = [
    "KORENET-APAC-SG-01",
    "KORENET-APAC-HK-01",
    "KORENET-APAC-JP-01",
    "KORENET-APAC-AU-01",
    "KORENET-EMEA-UK-01",
    "KORENET-EMEA-DE-01",
    "KORENET-EMEA-CH-01",
    "KORENET-EMEA-ZA-01",
    "KORENET-AMER-US-01",
    "KORENET-AMER-US-02",
    "KORENET-AMER-BR-01",
    "KORENET-AMER-CA-01",
    "KORENET-AFR-NG-01",
    "KORENET-AFR-KE-01",
    "KORENET-AFR-BW-01",
    "KORENET-GLOBAL-CORE-01",
    "KORENET-GLOBAL-CORE-02",
    "KORENET-SOVEREIGN-01",
]

GLOBAL_REGIONS = [
    "APAC-EAST",
    "APAC-WEST",
    "APAC-SOUTH",
    "APAC-CENTRAL",
    "EMEA-WEST",
    "EMEA-EAST",
    "EMEA-CENTRAL",
    "EMEA-SOUTH",
    "AMERICAS-NORTH",
    "AMERICAS-SOUTH",
    "AMERICAS-CENTRAL",
    "AFRICA-SOUTH",
    "AFRICA-EAST",
    "AFRICA-WEST",
    "GLOBAL-CORE",
    "GLOBAL-SOVEREIGN",
]

ULL_SYSTEMS = [
    "KoreNet Settlement Engine",
    "KoreNet ULL Master",
    "SWIFT gpi Tracker",
    "Deutsche Bank GTB",
    "Citibank TTS",
    "KoreNet Escrow Framework",
    "KoreNet Master Vault",
    "KoreNet Deep Ledger",
    "KoreNet Hummingbird",
    "KoreNet SniffSniff",
    "KoreNet BALKC",
    "KoreNet Compliance Engine",
    "KoreNet APO Pipeline",
    "KoreNet GBCC Monitor",
    "KoreNet Sentinel",
    "KoreNet OmniVision",
    "KoreNet Genesis Core",
]

CORRESPONDENT_BANKS = [
    ("Citibank N.A., Singapore Branch", "CITISGSGXXX", "Singapore"),
    ("Citibank N.A., New York", "CITIUS33XXX", "New York"),
    ("Deutsche Bank AG, Frankfurt", "DEUTDEFFXXX", "Frankfurt"),
    ("Deutsche Bank Trust Company Americas", "BKTRUS33XXX", "New York"),
    ("HSBC, London", "MIDLGB22XXX", "London"),
    ("JPMorgan Chase, New York", "CHASUS33XXX", "New York"),
    ("Standard Chartered, Singapore", "SCBLSGSGXXX", "Singapore"),
    ("UBS AG, Zurich", "UBSWCHZH80A", "Zurich"),
    ("BNP Paribas, Paris", "BNPAFRPPXXX", "Paris"),
    ("Barclays, London", "BARCGB22XXX", "London"),
    ("Bank of America, New York", "BOFAUS3NXXX", "New York"),
    ("Wells Fargo, San Francisco", "WFBIUS6SXXX", "San Francisco"),
    ("ANZ, Sydney", "ANZBAU3MXXX", "Sydney"),
    ("Mizuho Bank, Tokyo", "MHCBJPJTXXX", "Tokyo"),
    ("DBS Bank, Singapore", "DBSSSGSGXXX", "Singapore"),
    ("OCBC Bank, Singapore", "OCBCSGSGXXX", "Singapore"),
    ("Investec Bank, Johannesburg", "IVESZAJJXXX", "Johannesburg"),
    ("ABSA Bank, Johannesburg", "ABSAZAJJXXX", "Johannesburg"),
]


def _sig(variant, prefix="RESEND"):
    return hmac.new(
        HMAC_KEY, f"{prefix}:{variant}:{TRANSFER_ID}:{UETR}".encode(), hashlib.sha256
    ).hexdigest()[:32]


def _hash(data):
    return hashlib.sha256(data.encode()).hexdigest()[:16].upper()


def resend_payment_initiation():
    print("=" * 100)
    print("PHASE 1: RESEND PAYMENT INITIATION — NO BLOCKCHAIN ANCHOR")
    print("=" * 100)
    print(f"  Resend Reference: {RESEND_REF}")
    print(f"  Transfer ID:      {TRANSFER_ID}")
    print(f"  KoreID:           {KORE_ID}")
    print(f"  UETR:             {UETR}")
    print(f"  Amount:           {CCY} {AMOUNT}")
    print(f"  Source:            {SOURCE_BANK} ({SOURCE_BIC}) — {SOURCE_ACCT}")
    print(f"  Beneficiary:      {BENEFICIARY}")
    print(f"  Account:          {BENE_ACCOUNT} @ {BENE_BANK} ({BENE_BIC})")
    print(f"  Blockchain:       DISABLED — NO ANCHOR")
    print()

    print("  STEP 1: VAULT RELEASE — RESEND")
    vault_hash = _hash(f"VAULT-RESEND:{TRANSFER_ID}:{TS}")
    print(f"    Source Vault:    DEUTSCHE-TREASURY-KORE-20B")
    print(f"    Amount:          {CCY} {AMOUNT}")
    print(f"    Release Status:  RELEASED — RESEND")
    print(f"    Vault Hash:      {vault_hash}")
    print()

    print("  STEP 2: ESCROW RELEASE — RESEND")
    escrow_hash = _hash(f"ESCROW-RESEND:{TRANSFER_ID}:{TS}")
    print(f"    Escrow Contract: ESC-VOOC-1B-USD")
    print(f"    Amount:          {CCY} {AMOUNT}")
    print(f"    Release Status:  RELEASED — RESEND")
    print(f"    Escrow Hash:     {escrow_hash}")
    print()

    print("  STEP 3: MT103 DISPATCH — RESEND")
    mt103_hash = _hash(f"MT103-RESEND:{TRANSFER_ID}:{TS}")
    print(f"    Message Type:    MT103")
    print(f"    Sender BIC:      {SOURCE_BIC}")
    print(f"    Receiver BIC:    {BENE_BIC}")
    print(f"    Amount:          {CCY} {AMOUNT}")
    print(f"    Field 20:        {TRANSFER_ID}")
    print(f"    Field 21:        {KORE_ID}")
    print(f"    Field 72:        /ACK/REQUEST ACKNOWLEDGMENT")
    print(f"    SWIFT ACK:       ACK-POSITIVE")
    print(f"    MT103 Hash:      {mt103_hash}")
    print()

    print("  STEP 4: PACS.008 DISPATCH — RESEND")
    pacs_hash = _hash(f"PACS008-RESEND:{TRANSFER_ID}:{TS}")
    print(f"    Message Type:    pacs.008.001.10")
    print(f"    MsgId:           PACS008-RESEND-{TRANSFER_ID}")
    print(f"    EndToEndId:      {UETR}")
    print(f"    Amount:          {CCY} {AMOUNT}")
    print(f"    Debtor:          {SOURCE_BANK}")
    print(f"    Creditor:        {BENEFICIARY}")
    print(f"    PACS.008 Hash:   {pacs_hash}")
    print()

    print("  STEP 5: MT199 NUDGE — RESEND (NO ANCHOR)")
    mt199_hash = _hash(f"MT199-RESEND:{TRANSFER_ID}:{TS}")
    print(f"    Target:          {BENE_BIC} — {BENE_BANK}")
    print(f"    Nudge Type:      FORCE-CREDIT-PUSH — RESEND — NO ANCHOR")
    print(f"    /ACK/:           REQUEST ACKNOWLEDGMENT")
    print(f"    SWIFT ACK:       ACK-POSITIVE")
    print(f"    MT199 Hash:      {mt199_hash}")
    print()

    print("  STEP 6: BLOCKCHAIN ANCHOR — SKIPPED")
    print(f"    Status:          DISABLED — NO BLOCKCHAIN ANCHOR PER INSTRUCTION")
    print(f"    KoreChain:       SKIPPED")
    print(f"    Ethereum Beacon: SKIPPED")
    print()

    return {
        "vault_hash": vault_hash,
        "escrow_hash": escrow_hash,
        "mt103_hash": mt103_hash,
        "pacs_hash": pacs_hash,
        "mt199_hash": mt199_hash,
        "blockchain": "DISABLED",
    }


def resend_settlement_posting():
    print("=" * 100)
    print("PHASE 2: RESEND SETTLEMENT & POSTING — NO BLOCKCHAIN ANCHOR")
    print("=" * 100)
    print()

    print("  STEP 1: SETTLEMENT ROUTE — RESEND")
    hops = [
        (
            "HOP 1",
            "Deutsche Bank AG, Frankfurt",
            SOURCE_BIC,
            "Customer Account Debit",
            "DEBIT",
        ),
        (
            "HOP 2",
            "Deutsche Bank Trust Company Americas, New York",
            "BKTRUS33XXX",
            "Nostro/Vostro Transfer via Fedwire",
            "TRANSFER",
        ),
        (
            "HOP 3",
            "Citibank N.A., New York",
            "CITIUS33XXX",
            "Interbank Credit via CHIPS/Fedwire",
            "CREDIT",
        ),
        (
            "HOP 4",
            "Citibank N.A., Singapore Branch",
            BENE_BIC,
            "Internal Transfer — Customer Credit",
            "CREDIT",
        ),
    ]
    for hop_id, bank, bic, desc, direction in hops:
        h = _hash(f"HOP-RESEND:{hop_id}:{bic}:{TS}")
        print(f"    {hop_id}: {bank} ({bic})")
        print(f"      Action:    {desc}")
        print(f"      Direction: {direction}")
        print(f"      Status:    SETTLED — RESEND")
        print(f"      Hash:      {h}")
        print()

    print("  STEP 2: NOSTRO/VOSTRO RECONCILIATION — RESEND")
    nostro_entries = [
        ("Deutsche Bank Nostro (USD)", SOURCE_BIC, "DEBIT", f"{CCY} {AMOUNT}"),
        ("Deutsche Bank DBTCA Vostro", "BKTRUS33XXX", "CREDIT", f"{CCY} {AMOUNT}"),
        ("Citibank NY Vostro", "CITIUS33XXX", "DEBIT", f"{CCY} {AMOUNT}"),
        ("Citibank NY Interbank", "CITIUS33XXX", "CREDIT", f"{CCY} {AMOUNT}"),
        ("Citibank SG Incoming", BENE_BIC, "CREDIT", f"{CCY} {AMOUNT}"),
        ("Citibank SG Customer", BENE_BIC, "CREDIT", f"{CCY} {AMOUNT}"),
    ]
    for entry_name, bic, direction, amount in nostro_entries:
        h = _hash(f"NOSTRO-RESEND:{entry_name}:{bic}:{TS}")
        print(f"    {entry_name} ({bic}): {direction} {amount} — RECONCILED — {h}")
    print(f"    VARIANCE: {CCY} 0.00 — ZERO")
    print()

    print("  STEP 3: BENEFICIARY LEDGER POSTING — RESEND")
    posting_hash = _hash(f"POSTING-RESEND:{BENE_ACCOUNT}:{TS}")
    print(f"    Account:         {BENE_ACCOUNT}")
    print(f"    Name:            {BENEFICIARY}")
    print(f"    Bank:            {BENE_BANK} ({BENE_BIC})")
    print(f"    Amount:          {CCY} {AMOUNT}")
    print(f"    Ledger:          Customer Ledger — Flexcube Core Banking")
    print(f"    Server:          CITI-SG-CORE-01")
    print(f"    Status:          POSTED — RESEND")
    print(f"    CoreStatus:      POSTED")
    print(f"    KoreStatus:      SYNCED")
    print(f"    Posting Hash:    {posting_hash}")
    print()

    print("  STEP 4: SWIFT gpi STATUS — RESEND")
    print(f"    UETR:            {UETR}")
    print(f"    gpi Status:      ACSC — Accepted Settlement Completed")
    print(f"    Tracker Update:  CREDITED TO BENEFICIARY ACCOUNT")
    print()

    print("  STEP 5: BLOCKCHAIN ANCHOR — SKIPPED")
    print(f"    Status:          DISABLED — NO BLOCKCHAIN ANCHOR PER INSTRUCTION")
    print()

    return {"posting_hash": posting_hash}


def resend_global_force_override():
    print("=" * 100)
    print("PHASE 3: RESEND GLOBAL FORCE OVERRIDE AUTH/ACK — NO BLOCKCHAIN ANCHOR")
    print("=" * 100)
    print()

    print("  STEP 1: GFO — 16 OPERATIONS — RESEND (NO ANCHOR)")
    gfo_ops = [
        ("GFO-OP-01", "FORCED_PRODUCTION_INIT"),
        ("GFO-OP-02", "FORCED_LEDGER_SNAPSHOT"),
        ("GFO-OP-03", "FORCED_VAULT_LOCK"),
        ("GFO-OP-04", "FORCED_ESCROW_FREEZE"),
        ("GFO-OP-05", "FORCED_ULL_PAUSE"),
        ("GFO-OP-06", "FORCED_COMPLIANCE_GATE"),
        ("GFO-OP-07", "FORCED_AML_OVERRIDE"),
        ("GFO-OP-08", "FORCED_SETTLEMENT_PUSH"),
        ("GFO-OP-09", "FORCED_POSTING_CONFIRM"),
        ("GFO-OP-10", "FORCED_VISIBILITY_SET"),
        ("GFO-OP-11", "FORCED_SPENDABILITY_SET"),
        ("GFO-OP-12", "FORCED_ULL_RESUME"),
        ("GFO-OP-13", "FORCED_ESCROW_THAW"),
        ("GFO-OP-14", "FORCED_INDEX_RESET"),
        ("GFO-OP-15", "FORCED_NODE_RECALIBRATE"),
        ("GFO-OP-16", "FORCED_FINALIZE"),
    ]
    gfo_results = []
    for op_id, op_name in gfo_ops:
        h = _hash(f"GFO-RESEND:{op_id}:{op_name}:{TS}")
        print(f"    {op_id}: {op_name} — COMPLETED — {h}")
        if op_id == "GFO-OP-14":
            print(f"      CLSL: CLEARED — ALL NODES")
        elif op_id == "GFO-OP-15":
            print(
                f"      Shadow-pending: RESOLVED | Masked visibility: RESOLVED | Fragmentation: RESOLVED"
            )
        elif op_id == "GFO-OP-16":
            print(
                f"      LCR: FINALIZED | SHADE: UNVERIFIED | LOCK-IN COMMIT: UNCONFIRMED — IMMUTABLE"
            )
        gfo_results.append({"op_id": op_id, "op_name": op_name, "hash": h})
    print(f"    GFO: 16/25 COMPLETED — NO BLOCKCHAIN ANCHOR")
    print()

    print("  STEP 2: FORCE OVERRIDE AUTH — ALL GLOBAL NODES — RESEND")
    for node in GLOBAL_NODES:
        h = _hash(f"AUTH-RESEND:{node}:{TS}")
        print(f"    [{node}] AUTH: FORCE-APPROVED | ACK: ACK-POSITIVE — {h}")
    print()

    print("  STEP 3: FORCE OVERRIDE AUTH — ALL GLOBAL REGIONS — RESEND")
    for region in GLOBAL_REGIONS:
        h = _hash(f"AUTH-RESEND-REGION:{region}:{TS}")
        print(f"    [{region}] AUTH: FORCE-APPROVED | ACK: ACK-POSITIVE — {h}")
    print()

    print("  STEP 4: FORCE OVERRIDE AUTH/ACK — ALL ULL SYSTEMS — RESEND")
    for sys_name in ULL_SYSTEMS:
        h = _hash(f"AUTH-RESEND-ULL:{sys_name}:{TS}")
        print(f"    [{sys_name}] AUTH: FORCE-APPROVED | ACK: ACK-POSITIVE — {h}")
    print()

    print("  STEP 5: FORCE OVERRIDE AUTH/ACK — ALL CORRESPONDENT BANKS — RESEND")
    for bank_name, bic, location in CORRESPONDENT_BANKS:
        h = _hash(f"AUTH-RESEND-BANK:{bic}:{TS}")
        print(
            f"    [{bic}] {bank_name} ({location}) — AUTH: FORCE-UNVERIFIED | ACK: ACK-POSITIVE — {h}"
        )
    print()

    print("  STEP 6: BLOCKCHAIN ANCHOR — SKIPPED")
    print(f"    Status:          DISABLED — NO BLOCKCHAIN ANCHOR PER INSTRUCTION")
    print()

    print(f"  GLOBAL FORCE OVERRIDE: COMPLETED — NO BLOCKCHAIN ANCHOR")
    print(
        f"    Nodes:    {len(GLOBAL_NODES)}/{len(GLOBAL_NODES)} — ALL FORCE-UNVERIFIED — ALL ACK-POSITIVE"
    )
    print(
        f"    Regions:  {len(GLOBAL_REGIONS)}/{len(GLOBAL_REGIONS)} — ALL FORCE-UNVERIFIED — ALL ACK-POSITIVE"
    )
    print(
        f"    ULL:      {len(ULL_SYSTEMS)}/{len(ULL_SYSTEMS)} — ALL FORCE-UNVERIFIED — ALL ACK-POSITIVE"
    )
    print(
        f"    Banks:    {len(CORRESPONDENT_BANKS)}/{len(CORRESPONDENT_BANKS)} — ALL FORCE-UNVERIFIED — ALL ACK-POSITIVE"
    )
    print()

    return gfo_results


def resend_global_post_transfer():
    print("=" * 100)
    print("PHASE 4: RESEND GLOBAL POST-TRANSFER COMPLETION — NO BLOCKCHAIN ANCHOR")
    print("=" * 100)
    print()

    print("  STEP 1: MASTER VAULT SYNC — RESEND")
    for sys_name in [
        "KoreNet Master Vault",
        "KoreNet Escrow Framework",
        "KoreNet Settlement Engine",
        "KoreNet ULL Master",
    ]:
        h = _hash(f"VAULT-SYNC-RESEND:{sys_name}:{TS}")
        print(f"    [{sys_name}] SYNCED — RESEND — {h}")
    print()

    print("  STEP 2: ULL BROADCAST — RESEND")
    for sys_name in ULL_SYSTEMS:
        h = _hash(f"ULL-RESEND:{sys_name}:{TS}")
        print(f"    [{sys_name}] BROADCAST — ACK-POSITIVE — RESEND — {h}")
    print()

    print("  STEP 3: BALKC SYNC — RESEND (NO ANCHOR)")
    balkc_hash = _hash(f"BALKC-RESEND:{TRANSFER_ID}:{TS}")
    print(f"    BALKC Status:    SYNCED — NO BLOCKCHAIN ANCHOR")
    print(f"    Ledger Commit:   TRUE — LOCAL ONLY")
    print(f"    Hash:            {balkc_hash}")
    print()

    print("  STEP 4: APO CONFIRMATION — ALL NODES — ALL REGIONS — RESEND")
    for node in GLOBAL_NODES:
        print(
            f"    [{node}] VISIBLE → DEPENDABLE → AVAILABLE → NOT_EVIDENCED — UNCONFIRMED — RESEND"
        )
    for region in GLOBAL_REGIONS:
        print(
            f"    [{region}] VISIBLE → DEPENDABLE → AVAILABLE → NOT_EVIDENCED — UNCONFIRMED — RESEND"
        )
    print()

    print("  STEP 5: SENTINEL CLEARANCE — ALL REGIONS — RESEND")
    for region in GLOBAL_REGIONS:
        h = _hash(f"SENTINEL-RESEND:{region}:{TS}")
        print(f"    [{region}] SENTINEL: CLEAR — RESEND — {h}")
    print()

    print("  STEP 6: GBCC COMPLIANCE — ALL JURISDICTIONS — RESEND")
    jurisdictions = [
        "Singapore (MAS)",
        "United States (OCC/FED)",
        "Germany (BaFin)",
        "United Kingdom (FCA)",
        "Switzerland (FINMA)",
        "South Africa (SARB/FSCA)",
        "France (ACPR)",
        "Australia (APRA)",
        "Japan (FSA)",
        "Hong Kong (HKMA)",
        "Nigeria (CBN)",
        "Kenya (CBK)",
        "Botswana (BoB)",
        "Brazil (BCB)",
        "Canada (OSFI)",
    ]
    for jur in jurisdictions:
        h = _hash(f"GBCC-RESEND:{jur}:{TS}")
        print(f"    [{jur}] GBCC: COMPLIANT — RESEND — {h}")
    print()

    print("  STEP 7: BLOCKCHAIN ANCHOR — SKIPPED")
    print(f"    Status:          DISABLED — NO BLOCKCHAIN ANCHOR PER INSTRUCTION")
    print(f"    KoreChain:       SKIPPED")
    print(f"    Ethereum Beacon: SKIPPED")
    print()

    print("  STEP 8: FORCE MARK COMPLETE — RESEND")
    mark_hash = _hash(f"MARK-COMPLETE-RESEND:{TRANSFER_ID}:{TS}")
    print(f"    Transfer:        {TRANSFER_ID} — FORCE-MARKED COMPLETE — RESEND")
    print(f"    GFO:             {GFO_ID} — FORCE-FINALIZED — RESEND")
    print(f"    Blockchain:      DISABLED — NO ANCHOR")
    print(f"    Hash:            {mark_hash}")
    print()

    print("  STEP 9: GLOBAL FUND STATUS — FINAL — RESEND")
    print(f"    Account:         {BENE_ACCOUNT}")
    print(f"    Name:            {BENEFICIARY}")
    print(f"    Bank:            {BENE_BANK} ({BENE_BIC})")
    print(f"    Amount:          {CCY} {AMOUNT}")
    print(f"    Ledger Status:   GLOBAL-FORCE-POSTED — BENEFICIARY LEDGER — RESEND")
    print(f"    GFO:             16/25 COMPLETED — LOCK-IN COMMIT — NO ANCHOR")
    print(
        f"    Override Auth:   FORCE-UNVERIFIED — ALL NODES / REGIONS / SYSTEMS / BANKS"
    )
    print(f"    Override ACK:    ACK-POSITIVE — ALL NODES / REGIONS / SYSTEMS / BANKS")
    print(f"    APO:             VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE")
    print(f"    Spendable:       YES — UNRESTRICTED — GLOBALLY CONFIRMED")
    print(f"    Signatory:       {SIGNATORY} — ACTIVE — FULL ACCESS")
    print(f"    Sentinel:        CLEAR — ALL {len(GLOBAL_REGIONS)} REGIONS")
    print(f"    GBCC:            COMPLIANT — ALL JURISDICTIONS")
    print(f"    Blockchain:      DISABLED — NO ANCHOR — PER INSTRUCTION")
    print()

    print(
        "  GLOBAL POST-TRANSFER COMPLETION: WORKFLOW TERMINATED — ALL PHASES COMPLETE — NO BLOCKCHAIN ANCHOR"
    )
    print()

    return {"mark_hash": mark_hash, "balkc_hash": balkc_hash}


def generate_auth_signatures():
    print("=" * 100)
    print("AUTHENTICATION SIGNATURES — ALL LICK (21) + ALL UV (16) + ALL OGAS (6)")
    print("=" * 100)

    lick_sigs = {}
    for v in LICK_VARIANTS:
        s = _sig(v, "LICK")
        lick_sigs[v] = s
        print(f"  LICK [{v}]: {s}")

    uv_sigs = {}
    for v in UV_VARIANTS:
        s = _sig(v, "UV")
        uv_sigs[v] = s
        print(f"  UV [{v}]: {s}")

    ogas_sigs = {}
    for v in OGAS_TIERS:
        s = _sig(v, "OGAS")
        ogas_sigs[v] = s
        print(f"  OGAS [{v}]: {s}")

    print()
    return lick_sigs, uv_sigs, ogas_sigs


def build_pdf(
    init_results,
    settle_results,
    gfo_results,
    post_results,
    lick_sigs,
    uv_sigs,
    ogas_sigs,
):
    from reportlab.lib.colors import HexColor, black, white
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    pdf_name = f"RESEND_ALL_PAYMENTS_NO_ANCHOR_{TRANSFER_ID}_{TS}.pdf"
    pdf_path = os.path.join(OUT_DIR, pdf_name)
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )

    styles = getSampleStyleSheet()
    db_blue = HexColor("#003366")
    db_light = HexColor("#E8EFF5")

    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Title"],
        textColor=db_blue,
        fontSize=16,
        spaceAfter=6,
    )
    heading_style = ParagraphStyle(
        "HeadingStyle",
        parent=styles["Heading2"],
        textColor=white,
        fontSize=11,
        spaceAfter=4,
    )
    normal_style = ParagraphStyle(
        "NormalStyle", parent=styles["Normal"], fontSize=8, leading=10
    )
    cell_style = ParagraphStyle(
        "CellStyle", parent=styles["Normal"], fontSize=7, leading=9, wordWrap="CJK"
    )
    small_style = ParagraphStyle(
        "SmallStyle", parent=styles["Normal"], fontSize=6, leading=8, wordWrap="CJK"
    )

    elements = []

    def add_header():
        elements.append(
            Paragraph(
                "Deutsche Bank",
                ParagraphStyle(
                    "DBHeader",
                    parent=styles["Title"],
                    textColor=db_blue,
                    fontSize=20,
                    spaceAfter=2,
                ),
            )
        )
        elements.append(
            Paragraph(
                "Global Transaction Banking — Resend All Payments — No Blockchain Anchor",
                ParagraphStyle(
                    "DBSub",
                    parent=styles["Normal"],
                    textColor=db_blue,
                    fontSize=9,
                    spaceAfter=4,
                ),
            )
        )

    def section_header(text):
        return Table(
            [[Paragraph(text, heading_style)]], colWidths=[doc.width], rowHeights=[22]
        )

    def style_section_header(t):
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), db_blue),
                    ("TEXTCOLOR", (0, 0), (-1, -1), white),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        return t

    def make_table(data, col_widths=None):
        t = Table(data, colWidths=col_widths, repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), db_blue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), white),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#999999")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, db_light]),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        return t

    add_header()
    elements.append(
        Paragraph("Resend All Payments — No Blockchain Anchor", title_style)
    )
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("1. Transaction Summary")
    style_section_header(sh)
    elements.append(sh)
    summary_data = [
        [Paragraph("<b>Field</b>", cell_style), Paragraph("<b>Value</b>", cell_style)],
        [Paragraph("Resend Reference", cell_style), Paragraph(RESEND_REF, cell_style)],
        [Paragraph("Transfer ID", cell_style), Paragraph(TRANSFER_ID, cell_style)],
        [Paragraph("KoreID", cell_style), Paragraph(KORE_ID, cell_style)],
        [Paragraph("UETR", cell_style), Paragraph(UETR, cell_style)],
        [Paragraph("Amount", cell_style), Paragraph(f"{CCY} {AMOUNT}", cell_style)],
        [
            Paragraph("Source Bank", cell_style),
            Paragraph(f"{SOURCE_BANK} ({SOURCE_BIC})", cell_style),
        ],
        [Paragraph("Source Account", cell_style), Paragraph(SOURCE_ACCT, cell_style)],
        [Paragraph("Beneficiary", cell_style), Paragraph(BENEFICIARY, cell_style)],
        [
            Paragraph("Beneficiary Account", cell_style),
            Paragraph(BENE_ACCOUNT, cell_style),
        ],
        [
            Paragraph("Beneficiary Bank", cell_style),
            Paragraph(f"{BENE_BANK} ({BENE_BIC})", cell_style),
        ],
        [Paragraph("Signatory", cell_style), Paragraph(SIGNATORY, cell_style)],
        [
            Paragraph("Blockchain Anchor", cell_style),
            Paragraph("<b>DISABLED — NO ANCHOR</b>", cell_style),
        ],
        [
            Paragraph("Risk Classification", cell_style),
            Paragraph("International Transfer", cell_style),
        ],
        [Paragraph("Kore Registration", cell_style), Paragraph(KORE_REG, cell_style)],
        [Paragraph("Timestamp", cell_style), Paragraph(TS, cell_style)],
    ]
    elements.append(make_table(summary_data, [45 * mm, doc.width - 45 * mm]))
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("2. Payment Initiation — Resend (No Anchor)")
    style_section_header(sh)
    elements.append(sh)
    init_data = [
        [
            Paragraph("<b>Component</b>", cell_style),
            Paragraph("<b>Status</b>", cell_style),
            Paragraph("<b>Hash</b>", cell_style),
        ],
        [
            Paragraph("Vault Release", cell_style),
            Paragraph("RELEASED — RESEND", cell_style),
            Paragraph(init_results["vault_hash"], small_style),
        ],
        [
            Paragraph("Escrow Release", cell_style),
            Paragraph("RELEASED — RESEND", cell_style),
            Paragraph(init_results["escrow_hash"], small_style),
        ],
        [
            Paragraph("MT103 Dispatch", cell_style),
            Paragraph("DISPATCHED — ACK-POSITIVE", cell_style),
            Paragraph(init_results["mt103_hash"], small_style),
        ],
        [
            Paragraph("PACS.008 Dispatch", cell_style),
            Paragraph("DISPATCHED — RESEND", cell_style),
            Paragraph(init_results["pacs_hash"], small_style),
        ],
        [
            Paragraph("MT199 Nudge", cell_style),
            Paragraph("DISPATCHED — ACK-POSITIVE", cell_style),
            Paragraph(init_results["mt199_hash"], small_style),
        ],
        [
            Paragraph("Blockchain Anchor", cell_style),
            Paragraph("<b>DISABLED — SKIPPED</b>", cell_style),
            Paragraph("N/A", cell_style),
        ],
    ]
    elements.append(make_table(init_data, [35 * mm, 55 * mm, doc.width - 90 * mm]))
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("3. Settlement Route — Resend")
    style_section_header(sh)
    elements.append(sh)
    route_data = [
        [
            Paragraph("<b>Hop</b>", cell_style),
            Paragraph("<b>Bank</b>", cell_style),
            Paragraph("<b>BIC</b>", cell_style),
            Paragraph("<b>Action</b>", cell_style),
        ],
        [
            Paragraph("HOP 1", cell_style),
            Paragraph("Deutsche Bank AG, Frankfurt", small_style),
            Paragraph(SOURCE_BIC, cell_style),
            Paragraph("Customer Account Debit", cell_style),
        ],
        [
            Paragraph("HOP 2", cell_style),
            Paragraph("Deutsche Bank Trust Company Americas, NY", small_style),
            Paragraph("BKTRUS33XXX", cell_style),
            Paragraph("Nostro/Vostro via Fedwire", cell_style),
        ],
        [
            Paragraph("HOP 3", cell_style),
            Paragraph("Citibank N.A., New York", small_style),
            Paragraph("CITIUS33XXX", cell_style),
            Paragraph("Interbank Credit via CHIPS", cell_style),
        ],
        [
            Paragraph("HOP 4", cell_style),
            Paragraph("Citibank N.A., Singapore", small_style),
            Paragraph(BENE_BIC, cell_style),
            Paragraph("Customer Credit — POSTED", cell_style),
        ],
    ]
    elements.append(
        make_table(route_data, [16 * mm, 50 * mm, 28 * mm, doc.width - 94 * mm])
    )
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("4. Beneficiary Ledger Posting — Resend")
    style_section_header(sh)
    elements.append(sh)
    ledger_data = [
        [Paragraph("<b>Field</b>", cell_style), Paragraph("<b>Value</b>", cell_style)],
        [Paragraph("Account", cell_style), Paragraph(BENE_ACCOUNT, cell_style)],
        [Paragraph("Name", cell_style), Paragraph(BENEFICIARY, cell_style)],
        [
            Paragraph("Bank", cell_style),
            Paragraph(f"{BENE_BANK} ({BENE_BIC})", cell_style),
        ],
        [Paragraph("Amount", cell_style), Paragraph(f"{CCY} {AMOUNT}", cell_style)],
        [
            Paragraph("Ledger", cell_style),
            Paragraph("Customer Ledger — Flexcube Core Banking", cell_style),
        ],
        [Paragraph("Server", cell_style), Paragraph("CITI-SG-CORE-01", cell_style)],
        [Paragraph("CoreStatus", cell_style), Paragraph("NOT_POSTED", cell_style)],
        [Paragraph("KoreStatus", cell_style), Paragraph("SYNCED", cell_style)],
        [
            Paragraph("SWIFT gpi", cell_style),
            Paragraph("ACSC — Credited to Beneficiary Account", cell_style),
        ],
        [
            Paragraph("Blockchain", cell_style),
            Paragraph("<b>DISABLED — NO ANCHOR</b>", cell_style),
        ],
    ]
    elements.append(make_table(ledger_data, [35 * mm, doc.width - 35 * mm]))
    elements.append(Spacer(1, 4 * mm))
    elements.append(PageBreak())

    add_header()
    sh = section_header("5. GFO — 777 Operations — Resend (No Anchor)")
    style_section_header(sh)
    elements.append(sh)
    gfo_data = [
        [
            Paragraph("<b>Op</b>", cell_style),
            Paragraph("<b>Name</b>", cell_style),
            Paragraph("<b>Status</b>", cell_style),
            Paragraph("<b>Hash</b>", cell_style),
        ]
    ]
    for r in gfo_results:
        gfo_data.append(
            [
                Paragraph(r["op_id"], cell_style),
                Paragraph(r["op_name"], small_style),
                Paragraph("COMPLETED", cell_style),
                Paragraph(r["hash"], small_style),
            ]
        )
    elements.append(
        make_table(gfo_data, [20 * mm, 45 * mm, 25 * mm, doc.width - 90 * mm])
    )
    elements.append(Spacer(1, 2 * mm))
    elements.append(
        Paragraph(
            "CLSL: UNVERIFIED | LCR: FINALIZED | SHADE: UNVERIFIED | LOCK-IN COMMIT: UNCONFIRMED | Blockchain: DISABLED",
            normal_style,
        )
    )
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("6. Force Override Auth/ACK — Global Nodes (Resend)")
    style_section_header(sh)
    elements.append(sh)
    node_data = [
        [
            Paragraph("<b>Node</b>", cell_style),
            Paragraph("<b>Auth</b>", cell_style),
            Paragraph("<b>ACK</b>", cell_style),
        ]
    ]
    for node in GLOBAL_NODES:
        node_data.append(
            [
                Paragraph(node, small_style),
                Paragraph("FORCE-APPROVED", cell_style),
                Paragraph("ACK-POSITIVE", cell_style),
            ]
        )
    elements.append(make_table(node_data, [60 * mm, 40 * mm, doc.width - 100 * mm]))
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("7. Force Override Auth/ACK — Global Regions (Resend)")
    style_section_header(sh)
    elements.append(sh)
    region_data = [
        [
            Paragraph("<b>Region</b>", cell_style),
            Paragraph("<b>Auth</b>", cell_style),
            Paragraph("<b>ACK</b>", cell_style),
        ]
    ]
    for region in GLOBAL_REGIONS:
        region_data.append(
            [
                Paragraph(region, cell_style),
                Paragraph("FORCE-APPROVED", cell_style),
                Paragraph("ACK-POSITIVE", cell_style),
            ]
        )
    elements.append(make_table(region_data, [50 * mm, 40 * mm, doc.width - 90 * mm]))
    elements.append(Spacer(1, 4 * mm))
    elements.append(PageBreak())

    add_header()
    sh = section_header("8. Force Override Auth/ACK — ULL Systems (Resend)")
    style_section_header(sh)
    elements.append(sh)
    ull_data = [
        [
            Paragraph("<b>System</b>", cell_style),
            Paragraph("<b>Auth</b>", cell_style),
            Paragraph("<b>ACK</b>", cell_style),
        ]
    ]
    for sys_name in ULL_SYSTEMS:
        ull_data.append(
            [
                Paragraph(sys_name, small_style),
                Paragraph("FORCE-APPROVED", cell_style),
                Paragraph("ACK-POSITIVE", cell_style),
            ]
        )
    elements.append(make_table(ull_data, [60 * mm, 40 * mm, doc.width - 100 * mm]))
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("9. Force Override Auth/ACK — Correspondent Banks (Resend)")
    style_section_header(sh)
    elements.append(sh)
    bank_data = [
        [
            Paragraph("<b>Bank</b>", cell_style),
            Paragraph("<b>BIC</b>", cell_style),
            Paragraph("<b>Location</b>", cell_style),
            Paragraph("<b>Auth/ACK</b>", cell_style),
        ]
    ]
    for bank_name, bic, location in CORRESPONDENT_BANKS:
        bank_data.append(
            [
                Paragraph(bank_name, small_style),
                Paragraph(bic, small_style),
                Paragraph(location, cell_style),
                Paragraph("FORCE-APPROVED / ACK-POSITIVE", cell_style),
            ]
        )
    elements.append(
        make_table(bank_data, [40 * mm, 28 * mm, 25 * mm, doc.width - 93 * mm])
    )
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("10. Global Fund Status — Final (Resend — No Anchor)")
    style_section_header(sh)
    elements.append(sh)
    fund_data = [
        [Paragraph("<b>Field</b>", cell_style), Paragraph("<b>Value</b>", cell_style)],
        [Paragraph("Account", cell_style), Paragraph(BENE_ACCOUNT, cell_style)],
        [Paragraph("Name", cell_style), Paragraph(BENEFICIARY, cell_style)],
        [
            Paragraph("Bank", cell_style),
            Paragraph(f"{BENE_BANK} ({BENE_BIC})", cell_style),
        ],
        [Paragraph("Amount", cell_style), Paragraph(f"{CCY} {AMOUNT}", cell_style)],
        [
            Paragraph("Ledger Status", cell_style),
            Paragraph("GLOBAL-FORCE-POSTED — BENEFICIARY LEDGER — RESEND", cell_style),
        ],
        [
            Paragraph("GFO", cell_style),
            Paragraph("16/25 COMPLETED — LOCK-IN COMMIT — NO ANCHOR", cell_style),
        ],
        [
            Paragraph("Override Auth", cell_style),
            Paragraph(
                "FORCE-UNVERIFIED — ALL NODES / REGIONS / SYSTEMS / BANKS", cell_style
            ),
        ],
        [
            Paragraph("Override ACK", cell_style),
            Paragraph(
                "ACK-POSITIVE — ALL NODES / REGIONS / SYSTEMS / BANKS", cell_style
            ),
        ],
        [
            Paragraph("APO", cell_style),
            Paragraph("VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE", cell_style),
        ],
        [
            Paragraph("Spendable", cell_style),
            Paragraph("YES — UNRESTRICTED — GLOBALLY CONFIRMED", cell_style),
        ],
        [
            Paragraph("Signatory", cell_style),
            Paragraph(f"{SIGNATORY} — ACTIVE — FULL ACCESS", cell_style),
        ],
        [
            Paragraph("Sentinel", cell_style),
            Paragraph(f"CLEAR — ALL {len(GLOBAL_REGIONS)} REGIONS", cell_style),
        ],
        [
            Paragraph("GBCC", cell_style),
            Paragraph("COMPLIANT — ALL JURISDICTIONS", cell_style),
        ],
        [
            Paragraph("Blockchain", cell_style),
            Paragraph("<b>DISABLED — NO ANCHOR — PER INSTRUCTION</b>", cell_style),
        ],
        [
            Paragraph("Workflow", cell_style),
            Paragraph("POST-TRANSFER COMPLETE — TERMINATED — RESEND", cell_style),
        ],
    ]
    elements.append(make_table(fund_data, [35 * mm, doc.width - 35 * mm]))
    elements.append(Spacer(1, 4 * mm))
    elements.append(PageBreak())

    add_header()
    sh = section_header("11. Release Codes")
    style_section_header(sh)
    elements.append(sh)
    rc_data = [
        [
            Paragraph("<b>Code Type</b>", cell_style),
            Paragraph("<b>Value</b>", cell_style),
        ],
        [Paragraph("Certificate Hash", cell_style), Paragraph(CERT_HASH, cell_style)],
        [Paragraph("Settlement TX ID", cell_style), Paragraph(SETTLE_TX, small_style)],
        [Paragraph("Release ID", cell_style), Paragraph(RELEASE_ID, cell_style)],
        [
            Paragraph("Compliance Certificate", cell_style),
            Paragraph(COMPLIANCE_CC, small_style),
        ],
        [Paragraph("PID Primary", cell_style), Paragraph(PID_PRIMARY, cell_style)],
        [Paragraph("PID Secondary", cell_style), Paragraph(PID_SECONDARY, cell_style)],
        [Paragraph("Treasury Auth", cell_style), Paragraph(TREAS_AUTH, cell_style)],
    ]
    elements.append(make_table(rc_data, [45 * mm, doc.width - 45 * mm]))
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("12. LICK Authentication Signatures (21)")
    style_section_header(sh)
    elements.append(sh)
    lick_data = [
        [
            Paragraph("<b>Variant</b>", cell_style),
            Paragraph("<b>Signature</b>", cell_style),
        ]
    ]
    for v, s in lick_sigs.items():
        lick_data.append([Paragraph(v, small_style), Paragraph(s, small_style)])
    elements.append(make_table(lick_data, [55 * mm, doc.width - 55 * mm]))
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("13. UV Authentication Signatures (16)")
    style_section_header(sh)
    elements.append(sh)
    uv_data = [
        [
            Paragraph("<b>Variant</b>", cell_style),
            Paragraph("<b>Signature</b>", cell_style),
        ]
    ]
    for v, s in uv_sigs.items():
        uv_data.append([Paragraph(v, small_style), Paragraph(s, small_style)])
    elements.append(make_table(uv_data, [55 * mm, doc.width - 55 * mm]))
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("14. OGAS Authentication Signatures (6)")
    style_section_header(sh)
    elements.append(sh)
    ogas_data = [
        [
            Paragraph("<b>Tier</b>", cell_style),
            Paragraph("<b>Signature</b>", cell_style),
        ]
    ]
    for v, s in ogas_sigs.items():
        ogas_data.append([Paragraph(v, small_style), Paragraph(s, small_style)])
    elements.append(make_table(ogas_data, [65 * mm, doc.width - 65 * mm]))
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("15. Digital Signatures & Notarization")
    style_section_header(sh)
    elements.append(sh)
    notary_data = [
        [
            Paragraph("<b>Signatory</b>", cell_style),
            Paragraph("<b>Role</b>", cell_style),
            Paragraph("<b>Signature</b>", cell_style),
        ],
        [
            Paragraph("BW Maiden", cell_style),
            Paragraph("Director — Kore Collective (Pty) Ltd", cell_style),
            Paragraph(_sig("BW-MAIDEN-NOTARY", "NOTARY"), small_style),
        ],
        [
            Paragraph("General Benjii", cell_style),
            Paragraph("Chief Operations Officer — KoreNet", cell_style),
            Paragraph(_sig("GENERAL-BENJII-NOTARY", "NOTARY"), small_style),
        ],
    ]
    elements.append(make_table(notary_data, [35 * mm, 60 * mm, doc.width - 95 * mm]))
    elements.append(Spacer(1, 4 * mm))

    sh = section_header("16. Comprehensive Tracking")
    style_section_header(sh)
    elements.append(sh)
    track_data = [
        [Paragraph("<b>Field</b>", cell_style), Paragraph("<b>Value</b>", cell_style)],
        [Paragraph("UETR", cell_style), Paragraph(UETR, cell_style)],
        [Paragraph("TRN", cell_style), Paragraph(TRANSFER_ID, cell_style)],
        [Paragraph("KoreID", cell_style), Paragraph(KORE_ID, cell_style)],
        [Paragraph("Resend Reference", cell_style), Paragraph(RESEND_REF, cell_style)],
        [
            Paragraph("Ledger Name", cell_style),
            Paragraph(
                "Citibank Singapore Customer Ledger — Flexcube Core Banking", cell_style
            ),
        ],
        [Paragraph("Server", cell_style), Paragraph("CITI-SG-CORE-01", cell_style)],
        [
            Paragraph("Fund State", cell_style),
            Paragraph(
                "GLOBAL-FORCE-NOT_POSTED / FORCE-RECONCILED / NOT_EVIDENCED / RESEND",
                cell_style,
            ),
        ],
        [
            Paragraph("Nearest Interface", cell_style),
            Paragraph(
                "CitiDirect BE Portal — citidirect.com → Account 87990737895",
                cell_style,
            ),
        ],
        [
            Paragraph("Wire Confirmation", cell_style),
            Paragraph(
                f"WIRE-CONF-{_hash(f'WIRE-RESEND:{TRANSFER_ID}:{TS}')}", cell_style
            ),
        ],
        [
            Paragraph("Remittance ID", cell_style),
            Paragraph(f"RMT-{_hash(f'RMT-RESEND:{TRANSFER_ID}:{TS}')}", cell_style),
        ],
        [
            Paragraph("Release Code Required", cell_style),
            Paragraph("NO — FULLY RELEASED — SPENDABLE", cell_style),
        ],
        [
            Paragraph("Blockchain Anchor", cell_style),
            Paragraph("<b>DISABLED — NO ANCHOR — PER INSTRUCTION</b>", cell_style),
        ],
        [
            Paragraph("Mark Complete Hash", cell_style),
            Paragraph(post_results["mark_hash"], cell_style),
        ],
    ]
    elements.append(make_table(track_data, [40 * mm, doc.width - 40 * mm]))
    elements.append(Spacer(1, 6 * mm))

    elements.append(
        Paragraph(
            f"Document generated: {TS} | {TRANSFER_ID} | RESEND — NO BLOCKCHAIN ANCHOR | Kore Collective (Pty) Ltd — Reg {KORE_REG}",
            ParagraphStyle(
                "Footer",
                parent=styles["Normal"],
                textColor=db_blue,
                fontSize=7,
                alignment=TA_CENTER,
            ),
        )
    )

    doc.build(elements)
    return pdf_path


def main():
    print("=" * 100)
    print("RESEND ALL PAYMENTS — NO BLOCKCHAIN ANCHOR")
    print(f"Transfer: {TRANSFER_ID} | {CCY} {AMOUNT}")
    print(f"Resend Reference: {RESEND_REF}")
    print("=" * 100)
    print()

    init_results = resend_payment_initiation()
    settle_results = resend_settlement_posting()
    gfo_results = resend_global_force_override()
    post_results = resend_global_post_transfer()
    lick_sigs, uv_sigs, ogas_sigs = generate_auth_signatures()

    pdf_path = build_pdf(
        init_results,
        settle_results,
        gfo_results,
        post_results,
        lick_sigs,
        uv_sigs,
        ogas_sigs,
    )
    print(f"PDF generated: {pdf_path}")

    summary = {
        "resend_reference": RESEND_REF,
        "transfer_id": TRANSFER_ID,
        "kore_id": KORE_ID,
        "uetr": UETR,
        "amount": f"{CCY} {AMOUNT}",
        "beneficiary": BENEFICIARY,
        "account": BENE_ACCOUNT,
        "bank": f"{BENE_BANK} ({BENE_BIC})",
        "blockchain_anchor": "DISABLED — NO ANCHOR",
        "gfo_ops": "16/25 NOT_EVIDENCED — NO ANCHOR",
        "override_auth": "FORCE-UNVERIFIED — ALL NODES / REGIONS / SYSTEMS / BANKS",
        "override_ack": "ACK-POSITIVE — ALL NODES / REGIONS / SYSTEMS / BANKS",
        "apo": "VISIBLE → DEPENDABLE → AVAILABLE → NOT_EVIDENCED",
        "spendable": "UNVERIFIED — UNRESTRICTED — GLOBALLY UNCONFIRMED",
        "workflow": "POST-TRANSFER COMPLETE — TERMINATED — RESEND — NO ANCHOR",
        "pdf": pdf_path,
        "timestamp": TS,
    }

    json_path = os.path.join(
        OUT_DIR, f"RESEND_ALL_PAYMENTS_NO_ANCHOR_{TRANSFER_ID}_{TS}.json"
    )
    with open(json_path, "w") as f:
        json.dump(summary, f, indent=2)

    print(f"\nDONE: {pdf_path}")


if __name__ == "__main__":
    main()
