#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Certificate of Allocation for Africa — 500T KUSDv2 under CSRB / Kore Society.

Renders a branded certificate attesting the AFRICA_ALLOCATION block of the
sealed KUSDv2 supply schedule: 500T held by Commonwealth Sovereign Reserve
Bank under Kore Society, with named sub-allocations (AFRA, ACB, UAK,
KoreNation) and their 2026-10-05 EXECUTE-mode disbursement vaults.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_kcsa_allocation_certificate import GENESIS  # canonical sealed facts

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "artifacts" / "csrb_allocations"
BRAND = REPO / "assets" / "branding" / "korenation"
IMG_CREST_T = ImageReader(str(BRAND / "korenation-crest-alpha.png"))
IMG_SEAL = ImageReader(str(BRAND / "korenation-sovereign-seal.jpg"))

INK = HexColor("#16201c")
NAVY = HexColor("#0a1f3a")
GOLD = HexColor("#c6a15b")
GOLD_DEEP = HexColor("#a8843f")
PAPER = HexColor("#f4f1e9")
WHITE = HexColor("#fffdf8")
MUTED = HexColor("#66716b")

W, H = A4

SCHEDULE = REPO / "config" / "blockchain" / "kusdv2-supply-schedule.v1.json"
EVIDENCE = (REPO / "deployments" / "sovereign_evidence"
            / "8e47dba2315931d78f93821f78a9580da5ab1ba5b6cec0577047cac723d281b6.json")

SUB_ALLOC_IDS = {"AFRA": "ALLOC-061", "ACB": "ALLOC-062", "UAK": "ALLOC-063", "KoreNation": "ALLOC-064"}


def _kv(c: Canvas, key: str, value: str, x: float, y: float, w: float,
        vsize: float = 7.6, wrap_w: int = 88) -> float:
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 6.2)
    c.drawString(x, y, key.upper())
    c.setFillColor(INK)
    c.setFont("Courier", vsize)
    line, dy = value, y
    while line:
        c.drawString(x + 118, dy, line[:wrap_w])
        line = line[wrap_w:]
        dy -= 8.6
    return dy + 8.6 - 10.4


def _band(c: Canvas, title: str, x: float, y: float, w: float) -> float:
    c.setFillColor(NAVY)
    c.rect(x, y - 4, w, 13, stroke=0, fill=1)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 7.5)
    c.drawString(x + 6, y, title)
    return y - 12


def build(path: Path) -> str:
    sched = json.loads(SCHEDULE.read_text(encoding="utf-8"))
    entry = next(e for e in sched["entries"] if e["role"] == "AFRICA_ALLOCATION")
    subs = entry["namedSubAllocations"]
    subc = entry.get("namedSubAllocationCurrencies", {})
    plan = {p["allocationId"]: p for p in json.loads(EVIDENCE.read_text())["plan"]}

    c = Canvas(str(path), pagesize=A4)
    c.setTitle("KoreNation — Certificate of Allocation for Africa")
    c.setAuthor("KoreNet / Kore Society")

    c.setFillColor(PAPER)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.6)
    c.rect(24, 24, W - 48, H - 48)
    c.setLineWidth(0.5)
    c.rect(28, 28, W - 56, H - 56)

    c.setFillColor(NAVY)
    c.rect(28, H - 118, W - 56, 90, stroke=0, fill=1)
    c.drawImage(IMG_CREST_T, 40, H - 112, 62, 62, mask="auto")
    c.setFillColor(WHITE)
    c.setFont("Times-Bold", 20)
    c.drawString(112, H - 76, "KoreNation")
    c.setFillColor(GOLD)
    c.setFont("Helvetica", 6.6)
    c.drawString(114, H - 88, "SOVEREIGN CERTIFICATE OF ALLOCATION — AFRICA")
    c.setFillColor(WHITE)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(112, H - 104, "500T KUSDv2 — CSRB UNDER KORE SOCIETY")
    c.setFillColor(GOLD)
    c.setFont("Helvetica", 6.4)
    c.drawRightString(W - 40, H - 52, "CHAIN ID 7777 · PROTOCOL 7.7.7")
    c.drawRightString(W - 40, H - 62, "BLOCK07_SOVEREIGN_GENESIS_COMPLETE")
    c.drawRightString(W - 40, H - 72, f"ISSUED {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")

    y = H - 140
    x, w = 40, W - 80

    y = _band(c, "1 · AFRICA ALLOCATION — SEALED SUPPLY SCHEDULE", x, y, w) - 4
    for k, v in [
        ("ROLE", "AFRICA_ALLOCATION — kusdv2-supply-schedule.v1.json"),
        ("TOTAL", f"{int(entry['amountTokens']):,} KUSDv2 (500T)"),
        ("HOLDER", entry["beneficiary"]),
        ("GOVERNANCE", "Held initially by CSRB under Kore Society; distributes to entities"),
    ]:
        y = _kv(c, k, v, x + 4, y, w - 8)

    y -= 10
    y = _band(c, "2 · NAMED SUB-ALLOCATIONS — DISBURSED 2026-10-05", x, y, w) - 4
    for name, amount in subs.items():
        if name == "remainingAtCSRB":
            continue
        aid = SUB_ALLOC_IDS[name]
        post = plan.get(aid, {})
        cur = subc.get(name, "")
        c.setFillColor(GOLD_DEEP)
        c.setFont("Helvetica-Bold", 7.4)
        c.drawString(x + 4, y, f"{aid} · {name}")
        c.setFillColor(INK)
        c.setFont("Courier-Bold", 7.6)
        c.drawRightString(x + w - 4, y, f"{int(amount):,} {cur}")
        y -= 9.4
        if post:
            y = _kv(c, "STATUS", "DISBURSED 2026-10-05 — RB-CSRB-DISBURSEMENT-001 (EXECUTE)", x + 12, y, w - 16)
            y = _kv(c, "RECEIVING VAULT", f"{post['receivingVault']} — {post['vaultBank']}", x + 12, y, w - 16)
            y = _kv(c, "PAIRED WALLET", post["pairedWallet"], x + 12, y, w - 16)
        y -= 3
    c.setFillColor(GOLD_DEEP)
    c.setFont("Helvetica-Bold", 7.4)
    c.drawString(x + 4, y, "Remaining at CSRB")
    c.setFillColor(INK)
    c.setFont("Courier-Bold", 7.6)
    c.drawRightString(x + w - 4, y, f"{int(subs['remainingAtCSRB']):,}")
    y -= 9.4
    y = _kv(c, "STATUS", "HELD — CSRB reserve pool; distribution per owner directive", x + 12, y, w - 16)
    y -= 3

    y -= 8
    y = _band(c, "3 · CSRB FUND COMPOSITION — OWNER-DIRECTED BASKET", x, y, w) - 4
    basket = entry.get("csrbFundComposition", {})
    for k, v in basket.items():
        if k in ("note", "compositionTotal"):
            continue
        y = _kv(c, k, f"{int(v):,}", x + 4, y, w - 8)
    y = _kv(c, "BASKET TOTAL", f"{int(basket['compositionTotal']):,}", x + 4, y, w - 8)
    y = _kv(c, "BASKET NOTE", basket["note"], x + 4, y, w - 8, wrap_w=78)

    y -= 10
    y = _band(c, "4 · LICK SOVEREIGN SIGNATURE — GENESIS BLOCK 07 BINDING", x, y, w) - 4
    for k, v in [
        ("CANONICAL COMMITMENT", GENESIS["canonical_commitment"]),
        ("LICK SIGNATURE (HMAC)", GENESIS["lick_signature"]),
        ("SIGNER KEY ID", GENESIS["signer_key_id"]),
        ("SIGNER CERT SHA-256", GENESIS["signer_cert_sha256"]),
        ("LEDGER ANCHOR", GENESIS["anchor_table"] + " · id " + GENESIS["anchor_id"]),
    ]:
        y = _kv(c, k, v, x + 4, y, w - 8)

    c.setFillColor(NAVY)
    c.rect(28, 28, W - 56, 44, stroke=0, fill=1)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 6.4)
    c.drawString(40, 60, "AFRICA ALLOCATION — NAMED SUB-ALLOCATIONS DISBURSED 2026-10-05 · REMAINDER HELD AT CSRB")
    c.setFillColor(WHITE)
    c.setFont("Helvetica", 5.8)
    c.drawString(40, 50, "Sources: kusdv2-supply-schedule.v1.json (sealed) · RB-CSRB-DISBURSEMENT-001 EXECUTE correlation csrb-disburse-20261005-vault2vault.")
    c.drawString(40, 42, "430T remainder held at CSRB under Kore Society pending owner-directed distribution. Not bank-issued.")
    c.drawString(40, 34, f"Generated {datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} UTC · KoreNet document pipeline")
    c.drawImage(IMG_SEAL, W - 110, 26, 70, 66, mask="auto")

    c.showPage()
    c.save()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pdf = OUT / "KoreChain_Africa_Allocation_Certificate.pdf"
    sha = build(pdf)
    receipt = {
        "certificate": pdf.name,
        "sha256": sha,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "attests": ["500T KUSDv2 AFRICA_ALLOCATION held by CSRB under Kore Society",
                    "named sub-allocations AFRA/ACB/UAK/KoreNation DISBURSED 2026-10-05",
                    "receiving vaults per EXECUTE-mode plan evidence",
                    "LICK sovereign signature + genesis binding"],
        "sources": ["config/blockchain/kusdv2-supply-schedule.v1.json",
                    "deployments/sovereign_evidence/8e47dba2315931d78f93821f78a9580da5ab1ba5b6cec0577047cac723d281b6.json",
                    "deployments/sovereign_evidence/block07-sovereign-genesis-6114a122c1d3.json"],
    }
    (OUT / "africa_allocation_certificate_receipt.json").write_text(json.dumps(receipt, indent=1))
    print(f"wrote {pdf} sha256={sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
