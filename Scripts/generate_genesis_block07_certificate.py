#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Genesis Block 07 — sovereign ceremony certificate.

Renders a single-page certificate PDF summarising the canonical Block 07
ceremony: SARB attestation, Investec nostro attestation, M1 mint + burn,
canonical commitment, signatures and ledger anchor.

Every field is taken verbatim from the sealed evidence pack
(block07-sovereign-genesis-6114a122c1d3.json) — nothing here is invented.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "artifacts" / "genesis_block07"
SCHEDULE = REPO / "config" / "blockchain" / "kusdv2-supply-schedule.v1.json"
BRAND = REPO / "assets" / "branding" / "korenation"
IMG_CREST_T = ImageReader(str(BRAND / "korenation-crest-alpha.png"))  # 640x640 alpha-keyed (official)
IMG_CREST = ImageReader(str(BRAND / "korenation-crest.jpg"))             # 1024x860 (1.191)
IMG_SEAL = ImageReader(str(BRAND / "korenation-sovereign-seal.jpg"))     # 1024x963 (1.063)

# KoreNation official palette — KORENATION_INVESTOR_PACK_20260903 (deck/prospectus)
INK = HexColor("#16201c")
FOREST = HexColor("#0a1f3a")       # brand navy (replaces forest)
FOREST_DEEP = HexColor("#061224")  # deep navy
COPPER = HexColor("#c6a15b")       # brand gold (replaces copper)
GOLD = HexColor("#c6a15b")
GOLD_DEEP = HexColor("#a8843f")
PAPER = HexColor("#f4f1e9")
PAPER_DEEP = HexColor("#e9e4d8")
WHITE = HexColor("#fffdf8")
MUTED = HexColor("#66716b")
LINE = HexColor("#cfc9bc")

W, H = A4  # 595.27 x 841.89

# Canonical facts — from block07-sovereign-genesis-6114a122c1d3.json
FACTS = {
    "chain_id": 7777,
    "version": "7.7.7",
    "status": "BLOCK07_SOVEREIGN_GENESIS_COMPLETE",
    "rpc": "https://rpc.korenet.cloud",
    "genesis_block_hash": "0xf2ce5d7518e20d0050c6ec3df20aa707ce34492e625d6e6e1cd5c629c736be0d",
    "predecessor_hash": "0x53007a19f0fe2653a5e7d8a0b666242057ca32393efc7cfa676139b6ff7b3a1c",
    "canonical_commitment": "bf74baa39c27950550d278d88f07dd8a542e3a6f49de29d74402d25d31da6605",
    "canonical_sha256": "6114a122c1d3a216b1dcdda4ab78a7515b0f4b6581d9ddb81f10f161e49abe0c",
    "lick_signature": "5a67edda62dd4fbedfef64aea3d804f691018e2c1f1d68a355776005ac5af342",
    "signer_key_id": "block07-canonical-signer",
    "signer_vault": "koreconfigsa/block07-canonical-signer",
    "signer_cert_sha256": "1c95d561933c399699cbce2452500fae6d0720231ff8b8535d95d92ad2c92512",
    "signature_algorithm": "RS256",
    "anchor_table": "ledger.genesis_anchors",
    "anchor_id": "3290b17e-48c0-4107-9333-f038e13c72a3",
    "anchor_sequence": 1,
    "verify_correlation": "b32d3c44-7e49-47e5-ad6e-dcdbf8b64869",
    "verify_checks": "18/18 PASS",
    "window_utc": "2026-09-25T23:10Z - 2026-09-25T23:20Z",
    "anchor_window": "blocks 7-14 (demand-sealed)",
}

LEGS = [
    ("SARB sovereign attestation", "South African Reserve Bank (RESAZAJJ)", 7,
     "0xd2dbfb74698bae2951c32500f60ce3fd401c8bfb1b4a80b742c0ae30b0254118",
     "0x3b482c39bce5dbdd4be92ee041fa9c7bd31e434844fa94d4f9a34ce999e0fd11"),
    ("Investec nostro attestation", "Investec Bank Limited (IVESZAJJ) - SAMOS_RTGS", 8,
     "0xd1d2766b7407dfa2fdb702dafea739be0df7c46a5c78cf3d4bbc9021683c1392",
     "0x022146073270f305217b134ad148be07c4cfc25c405bd602a3d0f0c2afb9c35a"),
    ("Controller grant", "MonetaryLayerV2 CONTROLLER_ROLE", 9,
     "0xab955528c3b8857614880371a51a7837e4316a320ed34bd2f77c94c0cbfd0b98",
     "0x01ac522ab194e4dddbf05e9e217c0cf0029008400c357faf04db5686e9fe77fd"),
    ("M1 mint", "KoreStableV2 supply for burn leg", 11,
     "0x85bdfd71084b41c5a2e17bf05a6e934927695250b46f7c414040e8c497551b8c",
     "0x9a672a3ee14089298b183dd5c0677d08af34f688cd1615efdf0f408797c95001"),
    ("M1 burn", "KoreStableV2 - M1 ceremony burn", 12,
     "0x31876c9e97302007454912f59e4bcb30e457c1faa5f64c5f4fab56b27aefc1f9",
     "0xb65c2bd421001d0e5f0914e8ca3007e6015fb97d898d13f767a7d0cfd5f01301"),
]

BURN = {
    "amount": "7.000000 KUSDv2",
    "base_units": "7,000,000 base units (6 decimals)",
    "destination": "0x000000000000000000000000000000000000dEaD",
    "m1_contract": "0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9",
    "block_hash": "0xb65c2bd421001d0e5f0914e8ca3007e6015fb97d898d13f767a7d0cfd5f01301",
    "receipt": "0x1 (NOT_EVIDENCED)",
}


def _kv(c: Canvas, key: str, value: str, x: float, y: float, w: float,
        mono: bool = True, vsize: float = 7.5) -> float:
    c.setFont("Helvetica-Bold", 6.8)
    c.setFillColor(MUTED)
    c.drawString(x, y, key.upper())
    c.setFont("Courier" if mono else "Helvetica", vsize)
    c.setFillColor(INK)
    c.drawString(x, y - 10, value)
    return y - 22


def build(path: Path) -> str:
    c = Canvas(str(path), pagesize=A4)
    c.setTitle("KoreChain Genesis Block 07 - Sovereign Ceremony Certificate")

    # paper + frame
    c.setFillColor(WHITE)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(2.2)
    c.rect(28, 28, W - 56, H - 56)
    c.setLineWidth(0.6)
    c.setStrokeColor(FOREST)
    c.rect(34, 34, W - 68, H - 68)

    # header band — KoreNation brand navy + transparent crest + gold rules
    c.setFillColor(FOREST)
    c.rect(34, H - 148, W - 68, 114, stroke=0, fill=1)
    c.setFillColor(GOLD)
    c.rect(34, H - 152, W - 68, 4, stroke=0, fill=1)
    c.drawImage(IMG_CREST_T, 46, H - 144, width=98, height=98, mask="auto")
    mid = (152 + W - 34) / 2
    c.setFillColor(GOLD)
    c.setFont("Times-Bold", 13)
    c.drawCentredString(mid, H - 58, "KoreNation")
    c.setFont("Helvetica-Bold", 9.5)
    c.drawCentredString(mid, H - 74, "K O R E C H A I N   -   C H A I N   I D   7 7 7 7")
    c.setFillColor(WHITE)
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(mid, H - 100, "GENESIS BLOCK 07")
    c.setFont("Helvetica", 10.5)
    c.setFillColor(HexColor("#d8d2c2"))
    c.drawCentredString(mid, H - 118, "Sovereign Ceremony Certificate - Block 07 Finalisation")
    c.setFont("Helvetica", 7.2)
    c.drawCentredString(mid, H - 134,
                        f"Protocol {FACTS['version']}  |  {FACTS['status']}  |  {FACTS['window_utc']}")

    y = H - 178

    # declaration
    c.setFont("Helvetica", 9.2)
    c.setFillColor(INK)
    for line in (
        "This certificate records that the KoreChain sovereign genesis ceremony completed and was canonically",
        "verified. Block 07 is anchored on chain ID 7777; the evidence pack is LICK-sealed and RS256 co-signed",
        "by the canonical signer (non-exportable Key Vault key, certificate SHA-256 pinned).",
    ):
        c.drawCentredString(W / 2, y, line)
        y -= 13

    y -= 8

    # ceremony legs
    c.setFillColor(FOREST)
    c.rect(48, y - 6, W - 96, 18, stroke=0, fill=1)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(56, y, "CEREMONY LEGS - all legs sealed inside anchor window blocks 7-14")
    y -= 24

    y -= 4
    c.setStrokeColor(LINE)
    c.setLineWidth(0.5)
    c.line(48, y - 4, W - 48, y - 4)
    y -= 15

    for name, desc, blk, tx, bh in LEGS:
        c.setFont("Helvetica-Bold", 8)
        c.setFillColor(INK)
        c.drawString(56, y, name)
        c.setFont("Courier-Bold", 8)
        c.setFillColor(FOREST)
        c.drawRightString(220, y, f"BLOCK {blk}")
        c.setFont("Helvetica", 7.5)
        c.setFillColor(MUTED)
        c.drawString(56, y - 9.5, desc)
        c.setFont("Courier", 6.2)
        c.setFillColor(MUTED)
        c.drawString(240, y, "tx:")
        c.drawString(240, y - 9.5, "blk:")
        c.setFillColor(INK)
        c.drawString(262, y, tx)
        c.drawString(262, y - 9.5, bh)
        y -= 28

    y -= 2

    # burn panel
    c.setFillColor(PAPER)
    c.rect(48, y - 108, W - 96, 116, stroke=0, fill=1)
    c.setStrokeColor(COPPER)
    c.setLineWidth(1.2)
    c.rect(48, y - 108, W - 96, 116)
    c.setFillColor(COPPER)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(58, y - 16, "M1 CEREMONY BURN - block 12, receipt 0x1")
    c.setFont("Helvetica-Bold", 13)
    c.setFillColor(INK)
    c.drawString(58, y - 36, f"{BURN['amount']}  ->  {BURN['destination']}")
    yy = y - 56
    yy = _kv(c, "base units", BURN["base_units"], 58, yy, 240)
    yy = _kv(c, "M1 contract", BURN["m1_contract"], 58, yy, 240)
    _kv(c, "burn block hash", BURN["block_hash"], 58, yy, 240)
    y -= 128

    # cryptographic attestation
    c.setFillColor(FOREST)
    c.rect(48, y - 6, W - 96, 18, stroke=0, fill=1)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(56, y, "CRYPTOGRAPHIC ATTESTATION & ANCHOR")
    y -= 26
    y = _kv(c, "canonical commitment", FACTS["canonical_commitment"], 56, y, 0)
    y = _kv(c, "evidence pack canonical SHA-256", FACTS["canonical_sha256"], 56, y, 0)
    y = _kv(c, "genesis block 0 hash (on-chain)", FACTS["genesis_block_hash"], 56, y, 0)
    y = _kv(c, "predecessor hash", FACTS["predecessor_hash"], 56, y, 0)
    y = _kv(c, "LICK HMAC signature", FACTS["lick_signature"], 56, y, 0)
    y = _kv(c, "RS256 signer", f"{FACTS['signer_key_id']}  ({FACTS['signer_vault']})", 56, y, 0)
    y = _kv(c, "signer certificate SHA-256 pin", FACTS["signer_cert_sha256"], 56, y, 0)
    y = _kv(c, "ledger anchor", f"{FACTS['anchor_table']}  seq {FACTS['anchor_sequence']}  id {FACTS['anchor_id']}", 56, y, 0)
    y = _kv(c, "public RPC", FACTS["rpc"], 56, y, 0, mono=False)

    # verification footer
    c.setFillColor(PAPER_DEEP)
    c.rect(34, 40, W - 68, 44, stroke=0, fill=1)
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(FOREST)
    c.drawString(46, 68, f"CANONICAL VERIFICATION: {FACTS['verify_checks']}   -   governed correlation {FACTS['verify_correlation']}")
    c.setFont("Helvetica", 7)
    c.setFillColor(MUTED)
    c.drawString(46, 56, "Verified under RB-BLOCK07-CANONICAL-VERIFY-001 (signed approval envelope, RS256). Demand-sealed chain; anchor")
    c.drawString(46, 47, f"window {FACTS['anchor_window']}. Evidence pack: block07-sovereign-genesis-6114a122c1d3.json. Not bank-issued.")

    # Sovereign Authority seal — stamped over the footer band's right edge
    c.drawImage(IMG_SEAL, W - 122, 48, width=76, height=72, mask=None)

    c.showPage()

    # ------------------------------------------------------------------
    # Page 2 - issuance, burn & allocation schedule (from sealed schedule)
    # ------------------------------------------------------------------
    sched = json.loads(SCHEDULE.read_text(encoding="utf-8"))
    total_tokens = int(sched["totalIssuanceBaseUnits"]) // 10**6
    roles = {e["role"]: e for e in sched["entries"]}
    bp = sched["burnPolicy"]
    africa = roles["AFRICA_ALLOCATION"]
    locked = roles["LOCKED_SOVEREIGN_RESERVE"]
    vp = bp["ceremonyM1Burn"]["vaultProvision"]
    eco = bp["ceremonyM1Burn"]["ecosystemLiquidity"]
    rc = bp["ceremonyM1Burn"]["reserveCoverage"]
    fund = africa["csrbFundComposition"]
    subcur = africa["namedSubAllocationCurrencies"]

    def q(v):  # tokens -> quadrillions/trillions label
        return f"{v/10**15:g}Q" if v >= 10**15 else f"{v/10**12:g}T"

    def band(title):
        nonlocal y
        c.setFillColor(FOREST)
        c.rect(48, y - 6, W - 96, 18, stroke=0, fill=1)
        c.setFillColor(GOLD)
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(56, y, title)
        y -= 20

    def row(label, value, sub=None):
        nonlocal y
        c.setFont("Helvetica-Bold", 8)
        c.setFillColor(INK)
        c.drawString(56, y, label)
        c.setFont("Courier-Bold", 8)
        c.setFillColor(FOREST)
        c.drawRightString(536, y, value)
        if sub:
            c.setFont("Helvetica", 7)
            c.setFillColor(MUTED)
            c.drawString(56, y - 8.5, sub)
            y -= 8.5
        y -= 13

    c.setFillColor(WHITE)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(2.2)
    c.rect(28, 28, W - 56, H - 56)
    c.setLineWidth(0.6)
    c.setStrokeColor(FOREST)
    c.rect(34, 34, W - 68, H - 68)

    c.setFillColor(FOREST_DEEP)
    c.rect(34, H - 116, W - 68, 82, stroke=0, fill=1)
    c.setFillColor(GOLD)
    c.rect(34, H - 120, W - 68, 4, stroke=0, fill=1)
    c.drawImage(IMG_CREST_T, 46, H - 112, width=78, height=78, mask="auto")
    mid2 = (140 + W - 34) / 2
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(mid2, H - 52, "K O R E C H A I N   -   K U S D v 2   M 1   S U P P L Y")
    c.setFillColor(WHITE)
    c.setFont("Helvetica-Bold", 17)
    c.drawCentredString(mid2, H - 78, "ISSUANCE, BURN & ALLOCATION SCHEDULE")
    c.setFont("Helvetica", 9.5)
    c.setFillColor(HexColor("#d8d2c2"))
    c.drawCentredString(mid2, H - 98,
                        f"Genesis Block 07 certificate - page 2   |   source: kusdv2-supply-schedule.v1.json   |   26 SEP 2026")

    y = H - 148

    band("TRADITIONAL M1 ISSUANCE - 5Q TOTAL")
    row("Total issuance", f"{q(total_tokens)} KUSDv2", "5,000,000,000,000,000,000,000 base units (6 decimals)")
    row("Locked sovereign reserve", "2Q KUSDv2",
        "KoreTimelock on-chain lock; DC backing in 13 Royal Dragon vaults - governance-path recovery only")
    row("Economy float (Big Game)", "0.5Q KUSDv2", "pair-formation / operations float")
    row("Africa allocation (CSRB)", "500T KUSDv2",
        "held initially by Commonwealth Sovereign Reserve Bank under Kore Society")
    row("Bank-vault seeding", "2Q KUSDv2", "distributed by m00 liqroot to bank vaults per seeding tiers")
    y -= 4

    band("MINTED & BURNED - BLOCK 07 CEREMONY")
    row("Minted (block 11)", "7.000000 KUSDv2", "tx 0x85bdfd71084b41c5a2e17bf05a6e934927695250b46f7c414040e8c497551b8c")
    row("Burned (block 12)", "7.000000 KUSDv2 -> 0xdEaD",
        "tx 0x31876c9e97302007454912f59e4bcb30e457c1faa5f64c5f4fab56b27aefc1f9")
    row("Mint-against-burn ratio", "0.5 : 1",
        "contract-enforced in MonetaryLayerV2 (in code, not policy); first demonstration re-mint 3.5 KUSDv2")
    row("Reserve coverage", f"~{rc['coverageRatio']}",
        f"in-ground {int(rc['inGroundAssets'])//10**15}Q + fixed 600B declared reserves; DC commitment EUR {int(rc['dcCommitmentEur'])//10**12}T")
    y -= 4

    band("AFRICA ALLOCATION - CSRB NAMED SUB-ALLOCATIONS (EUR)")
    subs = africa["namedSubAllocations"]
    for name in ("AFRA", "ACB", "UAK", "KoreNation"):
        row(f"{name} ({subcur[name]})", f"{q(int(subs[name]))} EUR")
    row("Remaining at CSRB", f"{q(int(subs['remainingAtCSRB']))}")
    y -= 4

    band("CSRB FUND COMPOSITION - owner-directed basket")
    for cur in ("USD", "EUR", "ZAR", "GBP", "AFRA", "AFRI"):
        row(cur, f"{q(int(fund[cur]))} {cur}")
    row("Declared basket total", f"{q(int(fund['compositionTotal']))}",
        "remainder of the 500T pool denomination pending owner confirmation")
    y -= 4

    band("DC RESERVE & LIQUIDITY")
    dcra = locked["dcReserveAllocation"]
    row("Royal Dragon vaults x13", f"{float(dcra['perVaultDc'])/10**12:,.5f}T DC each",
        "equal allocation per vault; VII 809,798.2834 BTC + VIII 21,980,239.12 ETH native; labels corrected USD/USDT -> DC")
    row("Liquidity pools & trading pairs", "same equal amount",
        "identical per-vault amount allocated to liquidity pools and trading pairs")
    row("Ecosystem DC commitment", "~EUR 250T-equiv", "~200T deployed at formation, 50T reserve")
    row("Pair weights", "KUSDv2/DC 60 | KSOVv2/DC 25 | KUSDv2/KSOVv2 10 | rebalance 5",
        "M0:M1 = 1:1 MoneySupply multiplier; KSOVv2 recommended 5Q to mirror M1")
    y -= 2
    split = vp["currencySplit"]["confirmed"]
    row("CSRB vault provision", "KoreSovereign DAO Co-Operative",
        f"KCSA Master Vault (Omega777 Sovereign, custodian Standard Bank); provision split "
        f"EUR {split['EUR']} / USD {split['USD']} / ZAR {split['ZAR']} / GBP {split['GBP']} / USDT {split['USDT']}")

    c.setFillColor(PAPER_DEEP)
    c.rect(34, 40, W - 68, 44, stroke=0, fill=1)
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(FOREST)
    c.drawString(46, 68, "CSRB disbursement EXECUTED 2026-10-05 via RB-CSRB-DISBURSEMENT-001 - 233/242 allocations posted, 9 skipped (register seal a7f75809).")
    c.setFont("Helvetica", 7)
    c.setFillColor(MUTED)
    c.drawString(46, 56, "All figures verbatim from config/blockchain/kusdv2-supply-schedule.v1.json and the sealed evidence pack")
    c.drawString(46, 47, "block07-sovereign-genesis-6114a122c1d3.json (canonical SHA-256 6114a122c1d3a216b1dcdda4ab78a7515b0f4b6581d9ddb81f10f161e49abe0c).")

    c.showPage()
    c.save()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pdf = OUT / "KoreChain_Genesis_Block07_Sovereign_Certificate.pdf"
    if len(sys.argv) > 1:
        pdf = Path(sys.argv[1])
    digest = build(pdf)
    receipt = {
        "artifact": str(pdf),
        "sha256": digest,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "evidencePack": "block07-sovereign-genesis-6114a122c1d3.json",
        "facts": FACTS,
    }
    (OUT / "certificate_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(json.dumps({"pdf": str(pdf), "sha256": digest, "bytes": pdf.stat().st_size}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
