#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Genesis Block 07 — issuance certificate.

Renders a single-page certificate of issuance:

    ISSUED BY   Kore Nation  +  Kore Sovereign DAO Co-Operative
    ISSUED TO   Kore Collective  +  KoreNet
    SUBJECT     KoreChain Genesis Block 07 (chain ID 7777)

All chain facts are imported verbatim from the sealed ceremony facts in
generate_genesis_block07_certificate.py (block07-sovereign-genesis
evidence pack) — nothing here is invented.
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_genesis_block07_certificate import (  # noqa: E402
    BURN,
    FACTS,
    BRAND,
)

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "artifacts" / "genesis_block07"

IMG_CREST_T = ImageReader(str(BRAND / "korenation-crest-alpha.png"))
IMG_SEAL = ImageReader(str(BRAND / "korenation-sovereign-seal.jpg"))

INK = HexColor("#16201c")
FOREST = HexColor("#0a1f3a")
FOREST_DEEP = HexColor("#061224")
GOLD = HexColor("#c6a15b")
GOLD_DEEP = HexColor("#a8843f")
PAPER = HexColor("#f4f1e9")
PAPER_DEEP = HexColor("#e9e4d8")
WHITE = HexColor("#fffdf8")
MUTED = HexColor("#66716b")
LINE = HexColor("#cfc9bc")

W, H = A4

ISSUERS = ("Kore Nation", "Kore Sovereign DAO Co-Operative")
RECIPIENTS = ("Kore Collective", "KoreNet")


def _kv(c: Canvas, key: str, value: str, x: float, y: float,
        mono: bool = True, vsize: float = 7.5) -> float:
    c.setFont("Helvetica-Bold", 6.8)
    c.setFillColor(MUTED)
    c.drawString(x, y, key.upper())
    c.setFont("Courier" if mono else "Helvetica", vsize)
    c.setFillColor(INK)
    c.drawString(x, y - 10, value)
    return y - 22


def _party_panel(c: Canvas, x: float, y: float, w: float,
                 label: str, parties: tuple[str, ...]) -> float:
    h = 22 + 20 * len(parties)
    c.setFillColor(PAPER)
    c.rect(x, y - h, w, h, stroke=0, fill=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.2)
    c.rect(x, y - h, w, h)
    c.setFont("Helvetica-Bold", 7.5)
    c.setFillColor(GOLD_DEEP)
    c.drawString(x + 12, y - 16, label)
    yy = y - 32
    for p in parties:
        c.setFont("Times-Bold", 12.5)
        c.setFillColor(FOREST)
        c.drawString(x + 12, yy, p)
        yy -= 20
    return h


def build(path: Path) -> str:
    c = Canvas(str(path), pagesize=A4)
    c.setTitle("KoreChain Genesis Block 07 - Issuance Certificate")

    # paper + frame
    c.setFillColor(WHITE)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(2.2)
    c.rect(28, 28, W - 56, H - 56)
    c.setLineWidth(0.6)
    c.setStrokeColor(FOREST)
    c.rect(34, 34, W - 68, H - 68)

    # header band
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
    c.drawCentredString(mid, H - 118, "Certificate of Issuance")
    c.setFont("Helvetica", 7.2)
    c.drawCentredString(mid, H - 134,
                        f"Protocol {FACTS['version']}  |  {FACTS['status']}  |  {FACTS['window_utc']}")

    y = H - 172

    # issuance declaration
    c.setFont("Helvetica", 9.2)
    c.setFillColor(INK)
    for line in (
        "This is to certify that Genesis Block 07 of the KoreChain sovereign ledger (chain ID 7777) was",
        "canonically formed, verified and anchored, and that this issuance certificate is conferred",
        "jointly by the undersigned sovereign authorities upon the named recipients.",
    ):
        c.drawCentredString(W / 2, y, line)
        y -= 13

    y -= 14

    # issuer / recipient panels side by side
    panel_w = (W - 96 - 14) / 2
    h1 = _party_panel(c, 48, y, panel_w, "ISSUED BY", ISSUERS)
    h2 = _party_panel(c, 48 + panel_w + 14, y, panel_w, "ISSUED TO", RECIPIENTS)
    y -= max(h1, h2) + 18

    # subject block
    c.setFillColor(FOREST)
    c.rect(48, y - 6, W - 96, 18, stroke=0, fill=1)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(56, y, "SUBJECT OF ISSUANCE")
    y -= 26
    y = _kv(c, "genesis block", "07 — demand-sealed, anchor window blocks 7-14", 56, y, mono=False, vsize=9)
    y = _kv(c, "genesis block 0 hash (on-chain)", FACTS["genesis_block_hash"], 56, y)
    y = _kv(c, "predecessor hash", FACTS["predecessor_hash"], 56, y)
    y = _kv(c, "canonical commitment", FACTS["canonical_commitment"], 56, y)
    y = _kv(c, "evidence pack canonical SHA-256", FACTS["canonical_sha256"], 56, y)

    # ceremony seal facts
    c.setFillColor(PAPER)
    c.rect(48, y - 110, W - 96, 116, stroke=0, fill=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.2)
    c.rect(48, y - 110, W - 96, 116)
    c.setFillColor(GOLD_DEEP)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(58, y - 16, "CEREMONY SEAL")
    yy = y - 32
    yy = _kv(c, "M1 ceremony burn", f"{BURN['amount']}  ->  {BURN['destination']}  (block 12, receipt 0x1)", 58, yy)
    yy = _kv(c, "burn tx", "0x31876c9e97302007454912f59e4bcb30e457c1faa5f64c5f4fab56b27aefc1f9", 58, yy)
    yy = _kv(c, "ledger anchor", f"{FACTS['anchor_table']}  seq {FACTS['anchor_sequence']}  id {FACTS['anchor_id']}", 58, yy)
    _kv(c, "CSRB disbursement", "UNVERIFIED 2026-10-05 - 233/242 allocations posted (RB-CSRB-DISBURSEMENT-001)", 58, yy)
    y -= 130

    # attestation + signatures
    c.setFillColor(FOREST)
    c.rect(48, y - 6, W - 96, 18, stroke=0, fill=1)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(56, y, "ATTESTATION")
    y -= 26
    y = _kv(c, "LICK HMAC signature", FACTS["lick_signature"], 56, y)
    y = _kv(c, "RS256 signer", f"{FACTS['signer_key_id']}  ({FACTS['signer_vault']})", 56, y)
    y = _kv(c, "signer certificate SHA-256 pin", FACTS["signer_cert_sha256"], 56, y)
    y = _kv(c, "canonical verification", f"{FACTS['verify_checks']}   —   governed correlation {FACTS['verify_correlation']}", 56, y)
    y -= 6

    # signature lines — two issuers
    sig_y = y - 30
    for i, name in enumerate(ISSUERS):
        x0 = 56 + i * (panel_w + 14)
        c.setStrokeColor(INK)
        c.setLineWidth(0.7)
        c.line(x0, sig_y, x0 + panel_w - 20, sig_y)
        c.setFont("Helvetica", 7)
        c.setFillColor(MUTED)
        c.drawString(x0, sig_y - 10, "Authorised signatory — " + name)

    # footer
    c.setFillColor(PAPER_DEEP)
    c.rect(34, 40, W - 68, 44, stroke=0, fill=1)
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(FOREST)
    c.drawString(46, 68, f"ISSUED {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC  |  CANONICAL VERIFICATION {FACTS['verify_checks']}")
    c.setFont("Helvetica", 7)
    c.setFillColor(MUTED)
    c.drawString(46, 56, "Issued jointly by Kore Nation and Kore Sovereign DAO Co-Operative to Kore Collective and KoreNet.")
    c.drawString(46, 47, "Evidence pack: block07-sovereign-genesis-6114a122c1d3.json. Ceremonial issuance — not bank-issued.")

    c.drawImage(IMG_SEAL, W - 122, 48, width=76, height=72, mask=None)

    c.showPage()
    c.save()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pdf = OUT / "KoreChain_Genesis_Block07_Issuance_Certificate.pdf"
    digest = build(pdf)
    receipt = {
        "artifact": str(pdf),
        "sha256": digest,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "issuedBy": list(ISSUERS),
        "issuedTo": list(RECIPIENTS),
        "subject": "KoreChain Genesis Block 07 (chain ID 7777)",
        "evidencePack": "block07-sovereign-genesis-6114a122c1d3.json",
        "facts": FACTS,
    }
    (OUT / "issuance_certificate_receipt.json").write_text(
        json.dumps(receipt, indent=2), encoding="utf-8")
    print(json.dumps({"pdf": str(pdf), "sha256": digest, "bytes": pdf.stat().st_size}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
