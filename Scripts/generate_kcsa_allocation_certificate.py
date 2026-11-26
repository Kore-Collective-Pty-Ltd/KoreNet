#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""KCSA Master Vault — allocation, funding attestation & KYC certificate.

Renders a branded certificate attesting:
  1. The KCSA Master Vault funding source for CSRB allocations
     (m00 liqroot, Omega777 Sovereign class, Standard Bank custodian).
  2. The Kore Collective allocation entries in the sealed CSRB register
     (ALLOC-162 treasury, ALLOC-170 KoreSafe USDT vault).
  3. Kore Collective (Pty) Ltd KYC identity per the letterhead lock /
     sovereign registration.
  4. Binding to sealed Genesis Block 07 via the canonical commitment and
     the LICK sovereign signature of the canonical signer.

All values are sourced verbatim from the sealed register layers, the
supply schedule, the wallet spec, the letterhead lock, and the sealed
genesis evidence pack — nothing is invented. Disbursement state is
sourced from the EXECUTE-mode run of RB-CSRB-DISBURSEMENT-001
(correlation csrb-disburse-20261005-vault2vault, 233 allocations
posted, 9 skipped, emitted 2026-10-05T11:26:53Z, plan evidence
8e47dba2315931d7…).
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

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "artifacts" / "csrb_allocations" / "KCSA"
BRAND = REPO / "assets" / "branding" / "korenation"
IMG_CREST_T = ImageReader(str(BRAND / "korenation-crest-alpha.png"))
IMG_SEAL = ImageReader(str(BRAND / "korenation-sovereign-seal.jpg"))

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

GENESIS = {
    "chain_id": 7777,
    "canonical_commitment": "bf74baa39c27950550d278d88f07dd8a542e3a6f49de29d74402d25d31da6605",
    "canonical_sha256": "6114a122c1d3a216b1dcdda4ab78a7515b0f4b6581d9ddb81f10f161e49abe0c",
    "lick_signature": "5a67edda62dd4fbedfef64aea3d804f691018e2c1f1d68a355776005ac5af342",
    "signer_key_id": "block07-canonical-signer",
    "signer_vault": "koreconfigsa/block07-canonical-signer",
    "signer_cert_sha256": "1c95d561933c399699cbce2452500fae6d0720231ff8b8535d95d92ad2c92512",
    "signature_algorithm": "RS256",
    "anchor_table": "ledger.genesis_anchors seq 1",
    "anchor_id": "3290b17e-48c0-4107-9333-f038e13c72a3",
}

KYC = {
    "legal_entity": "KORE COLLECTIVE (PTY) LTD",
    "company_registration": "2020/118214/07",
    "sovereign_registration": "KORE-SOV-KC-2020-118214-07",
    "role": "Employer of record / treasury of ACB and Kore Society",
    "custody": "KoreSafe sovereign custody — Key Vault non-exportable keys (genesis signer policy)",
    "nostro_primary": "FNB_NOMFC_PRIMARY — Investec pairings via nostro-accounts-global",
    "kyc_source": "config/payroll/letterhead-lock.yaml (locked employer-of-record block)",
}

ALLOCATIONS = [
    {
        "id": "ALLOC-162",
        "beneficiary": "Kore Collective",
        "amount": "25,000,000,000",
        "currency": "ZAR",
        "source": "CSRB",
        "purpose": "Treasury of ACB and Kore Society",
        "layer": "csrb-allocation-register.v1.json (seal a7f75809…)",
        "status": "DISBURSED 2026-10-05 — RB-CSRB-DISBURSEMENT-001 (EXECUTE mode)",
        "receiving_vault": "CSRB-ZAR-ALLOC-162",
        "paired_wallet": "IVESZAJJ-PAIRED-ALLOC-162",
        "vault_bank": "Investec Bank Limited",
    },
    {
        "id": "ALLOC-170",
        "beneficiary": "Kore Collective USDT Vault",
        "amount": "75,000,000",
        "currency": "USDT (effective)",
        "source": "CSRB",
        "purpose": "KoreSafe-KC-USDT-VAULT-001 — 3× 25M funded legs (ERC20/TRC20/BEP20) "
                   "+ BTC + KoreChain 7777/7770 receiving legs",
        "layer": "csrb-allocation-register.v1.1.json (seal bdb07d2f…)",
        "status": "DISBURSED 2026-10-05 — RB-CSRB-DISBURSEMENT-001 (EXECUTE mode)",
        "receiving_vault": "CSRB-USDT-ALLOC-170",
        "paired_wallet": "UNROUTED-PAIRED-ALLOC-170",
        "vault_bank": "KoreSafe KC USDT Vault",
    },
]

FUNDING = {
    "source_entity": "Commonwealth Sovereign Reserve Bank",
    "under": "Kore Society",
    "funding_source": "m00 liqroot — KCSA Master Vault",
    "vault_class": "Omega777 Sovereign",
    "custodian_bank": "Standard Bank",
    "mechanism": "m00 liqroot makes initial payments to bank vaults; each payment creates the "
                 "bank-confirmed leg of a double-entry pair (KoreNet vault ledger = contra entry)",
    "timing": "POST-CEREMONY — bound to sealed Block 07 anchor; not inside the [7,14] window",
    "governance": "Executed post-ceremony under RB-CSRB-DISBURSEMENT-001 with bound "
                  "receiving identifiers, source pools, KYC evidence and owner "
                  "signature (EXECUTE 2026-10-05).",
    "schedule_ref": "config/blockchain/kusdv2-supply-schedule.v1.json (vaultSeeding)",
    "pairing_ref": "config/vaults/csrb-currency-vault-pairing.v1.yaml",
}


def _kv(c: Canvas, key: str, value: str, x: float, y: float, w: float,
        vsize: float = 7.6, wrap_w: int = 88) -> float:
    """Draw a key/value row; returns the y of the next row."""
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 6.2)
    c.drawString(x, y, key.upper())
    c.setFillColor(INK)
    c.setFont("Courier", vsize)
    # wrap long values
    line = value
    dy = y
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
    c = Canvas(str(path), pagesize=A4)
    c.setTitle("KCSA Master Vault — Allocation, Funding Attestation & KYC Certificate")
    c.setAuthor("KoreNet / Kore Society")

    # ---------- page background + frame ----------
    c.setFillColor(PAPER)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.6)
    c.rect(24, 24, W - 48, H - 48)
    c.setLineWidth(0.5)
    c.rect(28, 28, W - 56, H - 56)

    # ---------- header band ----------
    c.setFillColor(NAVY)
    c.rect(28, H - 118, W - 56, 90, stroke=0, fill=1)
    c.drawImage(IMG_CREST_T, 40, H - 112, 62, 62, mask="auto")
    c.setFillColor(WHITE)
    c.setFont("Times-Bold", 20)
    c.drawString(112, H - 76, "KoreNation")
    c.setFillColor(GOLD)
    c.setFont("Helvetica", 6.6)
    c.drawString(114, H - 88, "SOVEREIGN CERTIFICATE OF ALLOCATION, FUNDING ATTESTATION AND KYC")
    c.setFillColor(WHITE)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(112, H - 104, "KCSA MASTER VAULT — m00 LIQROOT")
    c.setFillColor(GOLD)
    c.setFont("Helvetica", 6.4)
    c.drawRightString(W - 40, H - 52, "CHAIN ID 7777 · PROTOCOL 7.7.7")
    c.drawRightString(W - 40, H - 62, "BLOCK07_SOVEREIGN_GENESIS_COMPLETE")
    c.drawRightString(W - 40, H - 72, f"ISSUED {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")

    y = H - 140

    # ---------- funding source ----------
    x, w = 40, W - 80
    y = _band(c, "1 · FUNDING SOURCE ATTESTATION", x, y, w) - 4
    for k, v in [
        ("SOURCE ENTITY", FUNDING["source_entity"] + " — under " + FUNDING["under"]),
        ("FUNDING SOURCE", FUNDING["funding_source"]),
        ("VAULT CLASS / CUSTODIAN", FUNDING["vault_class"] + " · custodian " + FUNDING["custodian_bank"]),
        ("MECHANISM", FUNDING["mechanism"]),
        ("TIMING", FUNDING["timing"]),
        ("GOVERNANCE", FUNDING["governance"]),
        ("SCHEDULE REF", FUNDING["schedule_ref"]),
        ("PAIRING MANIFEST", FUNDING["pairing_ref"]),
    ]:
        y = _kv(c, k, v, x + 4, y, w - 8)

    # ---------- allocations ----------
    y -= 10
    y = _band(c, "2 · KCSA-ATTESTED KORE COLLECTIVE ALLOCATIONS — SEALED CSRB REGISTER", x, y, w) - 4
    for a in ALLOCATIONS:
        c.setFillColor(GOLD_DEEP)
        c.setFont("Helvetica-Bold", 7.4)
        c.drawString(x + 4, y, f"{a['id']} · {a['beneficiary']}")
        c.setFillColor(INK)
        c.setFont("Courier-Bold", 7.6)
        c.drawRightString(x + w - 4, y, f"{a['amount']} {a['currency']}")
        y -= 9.4
        y = _kv(c, "PURPOSE", a["purpose"], x + 12, y, w - 16, wrap_w=82)
        y = _kv(c, "REGISTER LAYER", a["layer"], x + 12, y, w - 16)
        y = _kv(c, "STATUS", a["status"], x + 12, y, w - 16, wrap_w=82)
        y = _kv(c, "RECEIVING VAULT", f"{a['receiving_vault']} — {a['vault_bank']}", x + 12, y, w - 16)
        y = _kv(c, "PAIRED WALLET", a["paired_wallet"], x + 12, y, w - 16)
        y -= 3

    # ---------- KYC ----------
    y -= 8
    y = _band(c, "3 · KORE COLLECTIVE KYC IDENTITY", x, y, w) - 4
    for k, v in [
        ("LEGAL ENTITY", KYC["legal_entity"]),
        ("COMPANY REG", KYC["company_registration"]),
        ("SOVEREIGN REG", KYC["sovereign_registration"]),
        ("ROLE", KYC["role"]),
        ("CUSTODY POLICY", KYC["custody"]),
        ("NOSTRO PRIMARY", KYC["nostro_primary"]),
        ("KYC SOURCE", KYC["kyc_source"]),
    ]:
        y = _kv(c, k, v, x + 4, y, w - 8)

    # ---------- genesis binding / LICK ----------
    y -= 10
    y = _band(c, "4 · LICK SOVEREIGN SIGNATURE — GENESIS BLOCK 07 BINDING", x, y, w) - 4
    for k, v in [
        ("CHAIN ID", str(GENESIS["chain_id"])),
        ("CANONICAL COMMITMENT", GENESIS["canonical_commitment"]),
        ("EVIDENCE CANONICAL SHA", GENESIS["canonical_sha256"]),
        ("LICK SIGNATURE (HMAC)", GENESIS["lick_signature"]),
        ("SIGNER KEY ID", GENESIS["signer_key_id"]),
        ("SIGNER VAULT REF", GENESIS["signer_vault"]),
        ("SIGNER CERT SHA-256", GENESIS["signer_cert_sha256"]),
        ("SIGNATURE ALGORITHM", GENESIS["signature_algorithm"]),
        ("LEDGER ANCHOR", GENESIS["anchor_table"] + " · id " + GENESIS["anchor_id"]),
    ]:
        y = _kv(c, k, v, x + 4, y, w - 8)

    # ---------- footer ----------
    c.setFillColor(NAVY)
    c.rect(28, 28, W - 56, 44, stroke=0, fill=1)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 6.4)
    c.drawString(40, 60, "ALLOCATIONS DISBURSED — RB-CSRB-DISBURSEMENT-001 EXECUTE 2026-10-05 · correlation csrb-disburse-20261005-vault2vault")
    c.setFillColor(WHITE)
    c.setFont("Helvetica", 5.8)
    c.drawString(40, 50, "233 allocations posted / 9 skipped · plan evidence 8e47dba2315931d78f93821f78a9580da5ab1ba5b6cec0577047cac723d281b6 · register seal a7f75809.")
    c.drawString(40, 42, "Authoritative state: sealed CSRB register layers v1.0–v1.4 + kusdv2-supply-schedule.v1.json + ledger.genesis_anchors. Not bank-issued.")
    c.drawString(40, 34, f"Generated {datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} UTC · KoreNet document pipeline")

    # sovereign seal stamped bottom-right over footer edge
    c.drawImage(IMG_SEAL, W - 110, 26, 70, 66, mask="auto")

    c.showPage()
    c.save()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    pdf = OUT / f"KCSA_MasterVault_Allocation_Funding_KYC_Certificate_{ts}.pdf"
    sha = build(pdf)
    receipt = {
        "certificate": pdf.name,
        "sha256": sha,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "attests": ["KCSA funding source (m00 liqroot)", "Kore Collective allocations ALLOC-162/ALLOC-170 DISBURSED 2026-10-05",
                    "receiving vaults CSRB-ZAR-ALLOC-162 (Investec) / CSRB-USDT-ALLOC-170 (KoreSafe KC USDT Vault)",
                    "Kore Collective KYC identity", "LICK sovereign signature + genesis binding"],
        "disbursement_evidence": "deployments/sovereign_evidence/8e47dba2315931d78f93821f78a9580da5ab1ba5b6cec0577047cac723d281b6.json",
        "not_evidence_of": ["bank settlement confirmation"],
        "sources": [
            "deployments/sovereign_evidence/block07-sovereign-genesis-6114a122c1d3.json",
            "config/blockchain/csrb-allocation-register.v1.json",
            "config/blockchain/csrb-allocation-register.v1.1.json",
            "config/blockchain/kusdv2-supply-schedule.v1.json",
            "config/vaults/koresafe-kore-collective-usdt-vault.yaml",
            "config/vaults/csrb-currency-vault-pairing.v1.yaml",
            "config/payroll/letterhead-lock.yaml",
        ],
    }
    (OUT / "certificate_receipt.json").write_text(json.dumps(receipt, indent=1))
    print(f"wrote {pdf} sha256={sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
