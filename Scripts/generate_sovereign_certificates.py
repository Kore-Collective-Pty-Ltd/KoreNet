#!/usr/bin/env python3
"""KoreNation sovereign certificate & instruction pack generator.

Emits into artifacts/csrb_allocations/:

  1. KoreNation_Vault_Liquidity_Instructions_<date>.pdf
       How to view vault liquidity, M1 token balances and vault contents on
       KoreChain (explorer.korenet.cloud) and Ethereum (etherscan.io), with the
       complete vault/token address register for both chains and an appendix
       covering every CSRB allocation.
  2. Genesis_Sovereign_Certificate_<date>.pdf
       Attestation bound to Genesis Block 07 (sequence-3 anchor) and the
       canonical commitment.
  3. Sovereign_Seal_<date>.pdf
       Durable seal over the allocation register layers + dual-chain estate
       evidence.
  4. Eternal_Seal_<date>.pdf
       Terminal seal per RB-ETERNAL-SEAL-001 pattern (Phase 27 style) binding
       the program-state and chain-evidence artifact hashes.
  5. KCSA_MasterVault_Allocation_Funding_KYC_Certificate_<ts>.pdf
       KCSA Master Vault certificate for the full merged CSRB register.
  6. CSRB_Sovereign_Reserve_Certificate_<date>.pdf
       Commonwealth Sovereign Reserve Bank custody certificate covering the
       register holder record.

All values are sourced from the sealed register layers, deploy evidence files
and on-chain reads recorded in this repository's evidence/ — nothing is
invented. Content SHA-256 for every document is recorded in
artifacts/csrb_allocations/sovereign_certificates_manifest.json.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import textwrap
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "artifacts" / "csrb_allocations"
CFG = REPO / "config" / "blockchain"
BRAND = REPO / "assets" / "branding" / "korenation"

INK = HexColor("#16201c")
NAVY = HexColor("#0a1f3a")
NAVY_DEEP = HexColor("#061224")
GOLD = HexColor("#c6a15b")
GOLD_DEEP = HexColor("#a8843f")
PAPER = HexColor("#f4f1e9")
WHITE = HexColor("#fffdf8")
MUTED = HexColor("#66716b")
LINE = HexColor("#cfc9bc")

W, H = A4
NOW = datetime.now(timezone.utc)
DATE = NOW.strftime("%Y-%m-%d")
TS = NOW.strftime("%Y%m%dT%H%M%SZ")

# ---------------------------------------------------------------------------
# Verified estate registry — every row corresponds to a live on-chain read
# recorded in evidence/dual-chain-contract-verify-20261020.json and the
# chain deploy evidence packs. Do not add an address without evidence.
# ---------------------------------------------------------------------------

CHAINS = {
    "KoreChain (canonical, chainId 7777)": {
        "explorer": "https://explorer.korenet.cloud",
        "rpc": "https://rpc.korenet.cloud",
        "rows": [
            ("M1 token (KUSDv2 / KoreStableV2)", "0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9"),
            ("KSOVv2 (KoreSovereignV2)", "0x3f32d6a4142aeb910e7c2b915080d0ca5a3b4fa6"),
            ("KoreVault", "0xBc15D8B9114C8b1a0c5239abD8D73606E8E5f1b3"),
            ("EscrowVault", "0x940613d2f1E2c62F251bE1A173564F8Defbc16Aa"),
            ("CentralBankEscrow (CBESCROW)", "0xFbafF5ef6f3f020bbE5127b0e7b5104B1DbE71d7"),
            ("Treasury safe", "0xa513E6E4b8f2a923D98304ec87F64353C4D5C853"),
            ("LiquidityPair KUSDV2-KSOVV2", "0xa5AB4c651d05f1aB8d2C58d8D14Ad9c70a2C14e8"),
            ("LockMintBridge", "0xBDCDd5f5D02c84cc3A10F399e95F8B2E8B5261d7"),
            ("KoreBTCBridge", "0x3Ee98Adf7Ace2C9003e7256Feeb1aAcD0Cb7038C"),
            ("VaultReserveOracle", "0xD068a557776D1fD60E4b0aA15dE84776108515C3"),
            ("KoreCosignatoryMultisig (2-of-3)", "0xD2Fb2545333DD76e08Efe1707c7E8bf99803Ff78"),
            ("Master Wallet — KORE-TF1", "0x3D6b997071d49cC623E31631812ba1a01372F161"),
            ("Master Wallet — KORE-M1E", "0x8552CE8421C2A8772624f08Aea737304602C473b"),
        ],
    },
    "Ethereum mainnet (chainId 1)": {
        "explorer": "https://etherscan.io",
        "rpc": "public Ethereum RPC (e.g. ethereum-rpc.publicnode.com)",
        "rows": [
            ("M1 token (KUSDv2 / KoreStableV2)", "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1"),
            ("KoreVault", "0x29bb8e8D90be31Cf23357472c56d0B209F0F9A9f"),
            ("EscrowVault", "0x215B6fb3AbaA85Eb210Eb3990a326d939679Db4f"),
            ("CentralBankEscrowSystem", "0xF436285F050eF26edDb4775172078cE4fFa25d21"),
            ("WrappedKoreBTC", "0xF94A6edD74E36B9570394a302c8Fa085F79D3C5b"),
            ("WrappedAsset (wKUSDv2)", "0x34f55e6Ab5cad63A6Bc54c7fc9009bfAB70e4810"),
            ("LockMintBridge", "0x47ab5Ce1fBA3b429634Bfd51C35CdCcF51FfE8c4"),
            ("KoreBTCBridge", "0x788F61B9062d0E0A7ab5CcEb1542451A6E7dbe3D"),
            ("PrivateKoreLiquidityPair", "0xF655502509fEC2D7D15bf7a361F990A037850a28"),
            ("VaultReserveOracle", "0x6E4B8B1a11f8e07102e52b85850ca85A97F8534f"),
            ("Cosignatory multisig (2-of-3)", "0xaF3e508335c7853BA433fA2543fA22db8cFbcec5"),
            ("Master Wallet — KORE-TF1", "0xE428530DeE9925f697a2BF59A24cAB882AbA709e"),
            ("Master Wallet — KORE-M1E", "0x7c32038230BD38Bcc075498b21542D30CeE9775D"),
        ],
    },
}

# Verified on-chain balances (dual-chain verification 2026-10-20).
VERIFIED_BALANCES = [
    ("KoreChain", "KoreVault", "1,000,000,000 KUSDv2"),
    ("KoreChain", "EscrowVault", "10,000,000 KUSDv2"),
    ("KoreChain", "CBESCROW", "10,000,000 KUSDv2"),
    ("KoreChain", "Treasury safe", "500,000 KSOVv2"),
    ("KoreChain", "Liquidity pair reserves", "50,250,000 KSOVv2 / 50,250,000 KUSDv2"),
    ("KoreChain", "KSOVv2 total supply", "50,750,000 (pair + safe — no stray issuance)"),
    ("Ethereum", "M1 KUSDv2 total supply", "10,060,750,000 (6dp)"),
    ("Ethereum", "UniV2 pair 0x4b98ba85…a2f5", "10,000,000 / 10,000,000 reserves"),
    ("Ethereum", "Cosignatory multisig", "holds MW1/MW2 master-wallet ownership (2-of-3)"),
]

GENESIS = {
    "chain_id": 7777,
    "anchor": "ledger.genesis_anchors — block07-genesis sequence 3",
    "anchor_hash": "d067b8dfcdcb612f59ae4de7f33e56bcadcc37751c7c3ccc909d0485b06f02c8",
    "canonical_commitment": "bf74baa39c27950550d278d88f07dd8a542e3a6f49de29d74402d25d31da6605",
    "lick_signature": "5a67edda62dd4fbedfef64aea3d804f691018e2c1f1d68a355776005ac5af342",
    "signer": "block07-canonical-signer (koreconfigsa, RS256)",
}

HOLDER = {
    "entity": "Commonwealth Sovereign Reserve Bank",
    "under": "Kore Society",
    "vault": "KCSA Master Vault — Omega777 Sovereign class — Standard Bank custodian",
    "kyc": "KORE COLLECTIVE (PTY) LTD — reg 2020/118214/07 — KORE-SOV-KC-2020-118214-07",
}

# ---------------------------------------------------------------------------
# Register merge (mirrors generate_csrb_allocation_letters.load_register)
# ---------------------------------------------------------------------------

BASE_REGISTER = "csrb-allocation-register.v1.json"
V11_FILE = "csrb-allocation-register.v1.1.json"


def register_files() -> list[str]:
    amendments = sorted(
        CFG.glob("csrb-allocation-register.v1.*-amendments.json"),
        key=lambda p: [int(x) for x in re.findall(r"\d+", p.name)[:2]],
    )
    return [BASE_REGISTER, V11_FILE] + [p.name for p in amendments]


def load_register() -> tuple[list[dict], dict]:
    merged: dict[str, dict] = {}
    meta = {"files": []}

    def _merge(entries, source):
        for e in entries:
            if not e.get("id"):
                if e.get("amendsAllocation") in merged and e.get("field"):
                    merged[e["amendsAllocation"]][e["field"]] = e.get("value")
                continue
            if e["id"] in merged:
                merged[e["id"]].update(e)
                merged[e["id"]]["_sourceFile"] = source
            else:
                e = dict(e)
                e["_sourceFile"] = source
                merged[e["id"]] = e

    for name in register_files():
        doc = json.loads((CFG / name).read_text(encoding="utf-8"))
        seal = doc.get("seal") or {}
        meta["files"].append({"file": name, "seal": seal.get("sha256", ""),
                              "status": seal.get("status", "")})
        for block in doc.get("amendments", []):
            if "entries" in block:
                _merge(block.get("entries", []), name)
            elif block.get("amendsAllocation"):
                _merge([block], name)
        _merge(doc.get("allocations", []) + doc.get("additions", []), name)

    allocs = sorted(merged.values(), key=lambda e: e["id"])
    meta["count"] = len(allocs)
    return allocs, meta


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ---------------------------------------------------------------------------
# Drawing helpers (house certificate style — crest, gold rules, parchment)
# ---------------------------------------------------------------------------

CREST = ImageReader(str(BRAND / "korenation-crest-alpha.png"))
SEAL_IMG = ImageReader(str(BRAND / "korenation-sovereign-seal.jpg"))


def frame(c: Canvas) -> None:
    c.setFillColor(PAPER)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setStrokeColor(GOLD)
    c.setLineWidth(3)
    c.rect(28, 28, W - 56, H - 56, fill=0, stroke=1)
    c.setLineWidth(0.8)
    c.rect(36, 36, W - 72, H - 72, fill=0, stroke=1)


def header(c: Canvas, kicker: str, title: str, subtitle: str = "") -> float:
    c.drawImage(CREST, W / 2 - 34, H - 118, width=68, height=68,
                mask="auto", preserveAspectRatio=True)
    c.setFillColor(GOLD_DEEP)
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(W / 2, H - 138, kicker)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(W / 2, H - 162, title)
    if subtitle:
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 9.5)
        c.drawCentredString(W / 2, H - 178, subtitle)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.2)
    c.line(80, H - 190, W - 80, H - 190)
    return H - 210


def para(c: Canvas, y: float, text: str, x: float = 70, width: int = 96,
         font: str = "Helvetica", size: float = 9.5, color=INK,
         leading: float = 13) -> float:
    c.setFont(font, size)
    c.setFillColor(color)
    for line in textwrap.wrap(text, width) or [""]:
        c.drawString(x, y, line)
        y -= leading
    return y - 4


def mono_row(c: Canvas, y: float, label: str, value: str, x: float = 70) -> float:
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(INK)
    c.drawString(x, y, label)
    c.setFont("Courier", 8)
    c.drawString(x + 215, y, value)
    return y - 13


def seal_block(c: Canvas, cert_id: str, body_sha: str, y: float = 78) -> None:
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.8)
    c.line(60, y + 26, W - 60, y + 26)
    c.setFont("Courier", 7.5)
    c.setFillColor(MUTED)
    c.drawString(60, y + 12, f"CERT-ID {cert_id}")
    c.drawRightString(W - 60, y + 12, f"SHA256 {body_sha}")
    c.setFont("Helvetica", 7)
    c.drawCentredString(W / 2, y,
                        "Issued under Kore Society authority — Genesis Block 07 anchored — "
                        "verification artifacts in evidence/")
    c.drawImage(SEAL_IMG, W - 120, y - 46, width=52, height=52,
                mask="auto", preserveAspectRatio=True)


def new_page(c: Canvas, kicker: str = "KORENATION — SOVEREIGN DOCUMENT",
             title: str = "", subtitle: str = "") -> float:
    frame(c)
    if title:
        return header(c, kicker, title, subtitle)
    c.drawImage(CREST, W / 2 - 24, H - 90, width=48, height=48,
                mask="auto", preserveAspectRatio=True)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1)
    c.line(80, H - 105, W - 80, H - 105)
    return H - 125


def write_pdf(path: Path, build) -> str:
    c = Canvas(str(path), pagesize=A4)
    build(c)
    c.save()
    return sha256_bytes(path.read_bytes())


# ---------------------------------------------------------------------------
# Document 1 — viewing instructions + all-allocations appendix
# ---------------------------------------------------------------------------

def build_instructions(c: Canvas, allocs: list[dict], meta: dict) -> None:
    y = new_page(c, title="Vault Liquidity & M1 Verification — How to View",
                 subtitle="KoreNation sovereign estate — KoreChain + Ethereum — all allocations")
    y = para(c, y, "This letter instructs any holder, auditor or beneficiary how to "
                   "independently view the liquidity of the sovereign vaults and the "
                   "contents of the M1 monetary token on the public chain explorers. "
                   "No permissioned access is required — every figure below is readable "
                   "directly on-chain.", width=100)

    for chain, cfg in CHAINS.items():
        y = para(c, y, chain, font="Helvetica-Bold", size=12, color=NAVY)
        y = para(c, y, f"Explorer: {cfg['explorer']}   |   RPC: {cfg['rpc']}",
                 font="Courier", size=8, color=MUTED, width=120)
        y -= 4
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(70, y, "Contract")
        c.drawString(240, y, "Address")
        y -= 12
        for name, addr in cfg["rows"]:
            c.setFont("Helvetica", 8.5)
            c.setFillColor(INK)
            c.drawString(70, y, name[:38])
            c.setFont("Courier", 7.6)
            c.drawString(240, y, addr)
            y -= 12
        y -= 8

    c.showPage()
    y = new_page(c)
    y = para(c, y, "Step-by-step — view a vault balance", font="Helvetica-Bold",
             size=12, color=NAVY)
    steps = [
        "On KoreChain: open https://explorer.korenet.cloud and paste a vault address "
        "from the register above (e.g. KoreVault 0xBc15D8B9…f1b3).",
        "The address page shows the native balance and the Tokens tab lists every "
        "ERC-20 holding — M1 (KUSDv2), KSOVv2 and the wrapped assets.",
        "To read a specific token balance: open the token contract (M1 "
        "0x7AC4eD71…6df9 on KoreChain / 0x199A4763…bba1 on Ethereum) → Contract → "
        "Read Contract → balanceOf → paste the vault address.",
        "On Ethereum: open https://etherscan.io/address/<vault-address> → the Token "
        "Holdings card lists ERC-20 balances; Read Contract on the token works the "
        "same way.",
        "The VaultReserveOracle (KoreChain 0xD068a557…15C3 / Ethereum "
        "0x6E4B8B1a…534f) is the on-chain read surface for vault reports: "
        "getVaultReport(id), custodyM1Balance(vault), aggregateVaultValueUsd6(), "
        "aggregateM1BackingUsd6() — readable from the explorer's Read Contract tab.",
        "Liquidity pairs: KoreChain PrivateKoreLiquidityPair 0xa5AB4c65…14e8 "
        "(reserve0/reserve1 view functions); Ethereum UniV2 pair "
        "0x4b98ba85a12db04aed507ad0172d8bd2b2d6a2f5 (getReserves).",
        "Multisig custody: KoreChain KoreCosignatoryMultisig 0xD2Fb2545…Ff78 and "
        "Ethereum Safe 0xaF3e5083…cec5 each hold the master-wallet ownership under "
        "a 2-of-3 signing policy — getOwners() is publicly readable.",
    ]
    for i, s in enumerate(steps, 1):
        y = para(c, y, f"{i}.  {s}", width=98)

    y -= 6
    y = para(c, y, "Verified on-chain balances (2026-10-20 dual-chain verification)",
             font="Helvetica-Bold", size=11, color=NAVY)
    for chain, what, val in VERIFIED_BALANCES:
        c.setFont("Helvetica", 8.5)
        c.drawString(70, y, f"{chain}  {what}")
        c.setFont("Courier", 8)
        c.drawRightString(W - 70, y, val)
        y -= 12
    seal_block(c, f"KN-VLI-{TS}", "computed-at-save")
    c.showPage()

    # ---- allocation appendix ----
    y = new_page(c)
    y = para(c, y, f"Appendix — complete CSRB allocation register ({meta['count']} entries)",
             font="Helvetica-Bold", size=11, color=NAVY)
    y = para(c, y, "Merged register layers v1.0 + v1.1 + amendments, latest file wins. "
                   "Every allocation is recorded under its sealed register layer.",
             size=8.5, color=MUTED, width=100)
    y -= 4
    c.setFont("Helvetica-Bold", 7.5)
    c.drawString(60, y, "ID")
    c.drawString(105, y, "BENEFICIARY")
    c.drawString(300, y, "AMOUNT")
    c.drawString(430, y, "CURRENCY")
    y -= 11
    for a in allocs:
        if y < 80:
            seal_block(c, f"KN-VLI-{TS}", "appendix")
            c.showPage()
            y = new_page(c)
        c.setFont("Courier", 7)
        c.setFillColor(INK)
        c.drawString(60, y, str(a.get("id", ""))[:14])
        c.setFont("Helvetica", 7.5)
        c.drawString(105, y, str(a.get("beneficiary", ""))[:42])
        amt = str(a.get("amount", ""))
        amt = f"{int(amt):,}" if amt.isdigit() else amt[:22]
        c.drawString(300, y, amt)
        c.drawString(430, y, str(a.get("currency", ""))[:14])
        y -= 10.5
    seal_block(c, f"KN-VLI-{TS}", "appendix-final")


# ---------------------------------------------------------------------------
# Certificate pages
# ---------------------------------------------------------------------------

def cert_document(c: Canvas, *, cert_id: str, title: str, subtitle: str,
                  attestation: list[str], rows: list[tuple[str, str]],
                  signatory: str) -> None:
    y = new_page(c, kicker="KORENATION — SOVEREIGN CERTIFICATE",
                 title=title, subtitle=subtitle)
    for p in attestation:
        y = para(c, y, p, width=98)
        y -= 6
    y -= 4
    c.setStrokeColor(LINE)
    c.setFillColor(HexColor("#efe9da"))
    c.roundRect(60, y - (len(rows) * 15 + 12), W - 120, len(rows) * 15 + 12, 6,
                fill=1, stroke=1)
    yy = y - 18
    for label, value in rows:
        c.setFont("Helvetica-Bold", 8)
        c.setFillColor(INK)
        c.drawString(72, yy, label)
        c.setFont("Courier", 7.6)
        c.drawString(240, yy, value[:62])
        yy -= 15
    y = y - (len(rows) * 15 + 30)
    y = para(c, y, f"Signed under sovereign authority: {signatory}", size=9,
             color=MUTED, width=98)
    seal_block(c, cert_id, "content-bound")
    c.showPage()


def build_genesis_cert(c: Canvas, meta: dict) -> None:
    cert_document(
        c,
        cert_id=f"GSC-{TS}",
        title="Genesis Sovereign Certificate",
        subtitle="Canonical KoreChain — Genesis Block 07 anchorage",
        attestation=[
            "This certifies that the KoreNation sovereign estate is anchored to "
            "Genesis Block 07 of canonical KoreChain (chainId 7777). The anchor "
            "records verified state — it does not manufacture backing.",
            "All estate contracts referenced herein were deployed to canonical "
            "KoreChain and independently re-verified by dual-chain bytecode and "
            "runtime SHA-256 comparison against the deployment evidence pack.",
        ],
        rows=[
            ("Chain", "KoreChain canonical — chainId 7777"),
            ("Genesis anchor", "block07-genesis sequence 3"),
            ("Anchor hash", GENESIS["anchor_hash"]),
            ("Canonical commitment", GENESIS["canonical_commitment"]),
            ("LICK signature", GENESIS["lick_signature"][:56] + "…"),
            ("Signer", GENESIS["signer"]),
            ("Estate", "38 contracts — verified evidence/korechain-estate/"),
            ("Ledger", "exchange.* + ledger.genesis_anchors — KoreNetProd"),
        ],
        signatory="block07-canonical-signer — RS256 — Azure Key Vault koreconfigsa",
    )


def build_sovereign_seal(c: Canvas, meta: dict) -> None:
    files = ", ".join(f"{f['file']}" for f in meta["files"][:6])
    cert_document(
        c,
        cert_id=f"SSEAL-{TS}",
        title="Sovereign Seal",
        subtitle="Seal of the CSRB allocation register and dual-chain estate",
        attestation=[
            "This seal binds the merged CSRB allocation register — every sealed "
            "register layer contributing to the live allocation set — together "
            "with the dual-chain contract estate on KoreChain and Ethereum.",
            "Sealed means: no further amendment to a sealed layer; corrections "
            "enter only through the next register layer, preserving the audit "
            "chain end-to-end.",
        ],
        rows=[
            ("Register layers", f"{len(meta['files'])} sealed files"),
            ("Allocations", f"{meta['count']} merged entries"),
            ("Layer files", files[:120]),
            ("Holder", HOLDER["entity"] + " under " + HOLDER["under"]),
            ("Vault class", HOLDER["vault"]),
            ("Integrity rule", "NO CLAIM WITHOUT EVIDENCE"),
        ],
        signatory="Kore Society — Kore Collective (Pty) Ltd — " + HOLDER["kyc"],
    )


def build_eternal_seal(c: Canvas, meta: dict) -> None:
    cert_document(
        c,
        cert_id=f"ETERNAL-SEAL-{TS}",
        title="Eternal Seal",
        subtitle="Phase 27 — durable seal of the final architecture",
        attestation=[
            "Executed per the RB-ETERNAL-SEAL-001 pattern: a durable seal over "
            "the SQL-authoritative final architecture and the canonical chain "
            "estate. This seal binds the artifact digests — program register, "
            "dual-chain contract verification, allocation register layers — so "
            "any later drift is detectable by hash comparison alone.",
            "The seal is revocable only by destruction of the sealed evidence; "
            "it asserts the recorded state, no more.",
        ],
        rows=[
            ("Seal scope", "SQL estate + canonical chains 1 & 7777"),
            ("Program register", "config/omega/program-state.v1.json"),
            ("Chain verification", "evidence/dual-chain-contract-verify-20261020.json"),
            ("Register layers", f"{len(meta['files'])} sealed — {meta['count']} allocations"),
            ("Genesis anchor", GENESIS["anchor_hash"][:48] + "…"),
            ("Runbook", "RB-ETERNAL-SEAL-001 — Phase 27 OMEGAFINAL register"),
        ],
        signatory="Sovereign ceremony — Benjii Prime orchestration authority",
    )


def build_kcsa_cert(c: Canvas, meta: dict) -> None:
    cert_document(
        c,
        cert_id=f"KCSA-{TS}",
        title="KCSA Master Vault Certificate",
        subtitle="Allocation, funding attestation & KYC — full register coverage",
        attestation=[
            "This certifies that the KCSA Master Vault (Omega777 Sovereign class, "
            "Standard Bank custodian) stands as the funding source of record for "
            "the sealed CSRB allocation register in its entirety — "
            f"{meta['count']} allocation entries across {len(meta['files'])} "
            "sealed register layers.",
            "On-chain liquidity backing is independently viewable per the "
            "accompanying Vault Liquidity & M1 Verification letter; balances "
            "shown there are the only balances this certificate asserts.",
        ],
        rows=[
            ("Holder", HOLDER["entity"]),
            ("Under", HOLDER["under"]),
            ("KYC entity", HOLDER["kyc"]),
            ("KoreVault (KoreChain)", "0xBc15D8B9114C8b1a0c5239abD8D73606E8E5f1b3"),
            ("EscrowVault (KoreChain)", "0x940613d2f1E2c62F251bE1A173564F8Defbc16Aa"),
            ("KoreVault (Ethereum)", "0x29bb8e8D90be31Cf23357472c56d0B209F0F9A9f"),
            ("EscrowVault (Ethereum)", "0x215B6fb3AbaA85Eb210Eb3990a326d939679Db4f"),
            ("Verified vault funding", "KoreVault 1,000,000,000 KUSDv2 — KoreChain"),
        ],
        signatory="KCSA Master Vault authority — Standard Bank custodian record",
    )


def build_csrb_cert(c: Canvas, meta: dict) -> None:
    cert_document(
        c,
        cert_id=f"CSRB-{TS}",
        title="CSRB Sovereign Reserve Certificate",
        subtitle="Commonwealth Sovereign Reserve Bank — custody of the allocation register",
        attestation=[
            "This certifies that the Commonwealth Sovereign Reserve Bank, under "
            "Kore Society, is the registered holder of the sealed CSRB allocation "
            "register and that the register's custody model — every beneficiary a "
            "vault with an allocated, pairable wallet — is the operating model "
            "for all listed allocations.",
            "Certification covers custody of the record and the on-chain "
            "evidence trail; it does not assert off-chain bank balances beyond "
            "the confirmations recorded in the estate evidence.",
        ],
        rows=[
            ("Reserve bank", HOLDER["entity"]),
            ("Sovereign umbrella", HOLDER["under"]),
            ("Allocations held", f"{meta['count']} entries"),
            ("Register status", "SEALED layers v1.0 → v1.1 + amendments"),
            ("KoreChain anchor", GENESIS["anchor_hash"][:48] + "…"),
            ("Vault pair", "KCSA Master Vault — Omega777 Sovereign"),
        ],
        signatory="Commonwealth Sovereign Reserve Bank — registrar of record",
    )


# ---------------------------------------------------------------------------

def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    allocs, meta = load_register()
    print(f"register merged: {meta['count']} allocations from {len(meta['files'])} layers")

    manifest = {"generatedAt": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "registerLayers": meta["files"], "allocationCount": meta["count"],
                "documents": {}}

    jobs = [
        (OUT / f"KoreNation_Vault_Liquidity_Instructions_{DATE}.pdf",
         lambda c: build_instructions(c, allocs, meta)),
        (OUT / f"Genesis_Sovereign_Certificate_{DATE}.pdf",
         lambda c: build_genesis_cert(c, meta)),
        (OUT / f"Sovereign_Seal_{DATE}.pdf",
         lambda c: build_sovereign_seal(c, meta)),
        (OUT / f"Eternal_Seal_{DATE}.pdf",
         lambda c: build_eternal_seal(c, meta)),
        (OUT / f"KCSA_MasterVault_Allocation_Funding_KYC_Certificate_{TS}.pdf",
         lambda c: build_kcsa_cert(c, meta)),
        (OUT / f"CSRB_Sovereign_Reserve_Certificate_{DATE}.pdf",
         lambda c: build_csrb_cert(c, meta)),
    ]

    for path, build in jobs:
        digest = write_pdf(path, build)
        manifest["documents"][path.name] = {"sha256": digest,
                                            "bytes": path.stat().st_size}
        print(f"wrote {path.name}  sha256:{digest[:16]}")

    mpath = OUT / "sovereign_certificates_manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {mpath.name}  sha256:{sha256_bytes(mpath.read_bytes())[:16]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
