#!/usr/bin/env python3
"""Generate the single-PDF ALLOC-229 ASWM Botswana Pula grant pack.

Document-generation only. The pack binds the sealed allocation, vault declaration,
pairing manifest and beneficiary record into one certificate/letter/disbursement
record. It deliberately distinguishes prepared authorization from executed
settlement and does not fabricate posting receipts, TRNs, UETRs or bank evidence.
"""
from __future__ import annotations

import hashlib
import html
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "AFRA_GLOBAL/_tooling"))
import brand  # noqa: E402

brand.register_fonts()
SERIF, SERIF_B, SERIF_I = brand.SERIF, brand.SERIF_B, brand.SERIF_I
SANS, SANS_B = brand.SANS, brand.SANS_B

W, H = A4
M = 42
NAVY = "#062957"
FOREST = "#084C91"
GREEN = "#D4AF37"
GOLD = "#D4AF37"
INK = "#14243A"
WHITE = "#FFFFFF"
PAPER = "#F0F4FA"
MUTED = "#536276"
RED = "#8A2D2D"

OUT = REPO / "deliverables/aswm-bwp-grant/2026-12-31"
PDF = OUT / "ALLOC229_ASWM_BWP_GRANT_PACK.pdf"
RECEIPT = OUT / "ALLOC229_ASWM_BWP_GRANT_PACK.receipt.json"

ALLOCATION_REF = REPO / "config/blockchain/csrb-allocation-register.v1.33-amendments.json"
VAULT_REF = REPO / "config/vaults/aswm-bob-bwp-grant-vault-declaration.yaml"
PAIRING_REF = REPO / "config/usettl/pairing-manifests/bank-of-botswana.json"
BENEFICIARY_REF = REPO / "config/beneficiaries/aswm-pty-ltd-beneficiary.yaml"
PROSPECT_REF = REPO / "config/usettl/prospects/global-prospect-institutions.json"
ASW_ENVELOPE_REF = REPO / "config/usettl/envelopes/asw.json"

OP_ID = "OP-ALLOC229-ASWM-BWP-20261231-001"
ALLOC_ID = "ALLOC-229"
VAULT_ID = "M00LIQROOT-BOB-ASWM-BWP-GRANT-001"
EUR_AMOUNT = "EUR 1,000,000,000,000.00"
BWP_AMOUNT = "BWP 15,426,680,000,000.00"
FX_RATE = "15.426680"
PURPOSE = "REFERENCE CASH GRANT FOR INVESTMENT PURPOSES"
DOC_DATE = "31 DEC 2026"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_sha256_json_except_seal(path: Path) -> str:
    data = json.loads(path.read_text(encoding="utf-8"))
    unsigned = {k: v for k, v in data.items() if k != "seal"}
    return hashlib.sha256(json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def ptext(c: Canvas, text: str, x: float, top: float, width: float, size: float = 10,
          color: str = INK, font: str = SERIF, leading: float | None = None,
          align: int = 0) -> float:
    style = ParagraphStyle(
        "x", fontName=font, fontSize=size, leading=leading or size * 1.38,
        textColor=HexColor(color), alignment=align, spaceAfter=0,
    )
    p = Paragraph(html.escape(text).replace("\n", "<br/>") , style)
    _, h = p.wrap(width, H)
    p.drawOn(c, x, H - top - h)
    return h


def label(c: Canvas, text: str, x: float, top: float, size: float = 8,
          color: str = MUTED, font: str = SANS_B) -> None:
    c.setFont(font, size)
    c.setFillColor(HexColor(color))
    c.drawString(x, H - top - size, text)


def image(c: Canvas, path: Path, x: float, top: float, w: float, h: float) -> None:
    with Image.open(path) as im:
        has_alpha = im.mode in ("RGBA", "LA") or "transparency" in im.info
        art = im.convert("RGBA" if has_alpha else "RGB")
    c.drawImage(ImageReader(art), x, H - top - h, w, h, preserveAspectRatio=True, anchor="c", mask="auto")


def table(c: Canvas, rows: list[tuple[str, str]], x: float, top: float, widths=(142, 360),
          font_size=8.7, row_pad=5) -> float:
    data = []
    for k, v in rows:
        ks = ParagraphStyle("k", fontName=SANS_B, fontSize=font_size, leading=font_size*1.22, textColor=HexColor(FOREST))
        vs = ParagraphStyle("v", fontName=SERIF, fontSize=font_size+0.2, leading=(font_size+0.2)*1.28, textColor=HexColor(INK))
        data.append([Paragraph(html.escape(k), ks), Paragraph(html.escape(v).replace("\n", "<br/>"), vs)])
    t = Table(data, colWidths=list(widths), hAlign="LEFT")
    t.setStyle(TableStyle([
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("GRID", (0,0), (-1,-1), 0.35, HexColor("#C9D3E2")),
        ("BACKGROUND", (0,0), (0,-1), HexColor(PAPER)),
        ("LEFTPADDING", (0,0), (-1,-1), row_pad),
        ("RIGHTPADDING", (0,0), (-1,-1), row_pad),
        ("TOPPADDING", (0,0), (-1,-1), row_pad),
        ("BOTTOMPADDING", (0,0), (-1,-1), row_pad),
    ]))
    _, h = t.wrap(sum(widths), H)
    t.drawOn(c, x, H - top - h)
    return h


class Pack:
    def __init__(self, path: Path):
        self.c = Canvas(str(path), pagesize=A4)
        self.c.setTitle("KoreNation | ALLOC-229 ASWM BWP Grant Pack | OP-ALLOC229-ASWM-BWP-20261231-001")
        self.c.setAuthor("KoreNation / Commonwealth Sovereign Reserve Bank - prepared governed grant pack")
        self.page = 0

    def start(self, title: str, category: str, dark=False, footer="CONFIDENTIAL / PREPARED AUTHORIZATION / GOVERNED EXECUTION PENDING"):
        if self.page:
            self.c.showPage()
        self.page += 1
        self.c.setFillColor(HexColor("#061B34" if dark else WHITE))
        self.c.rect(0, 0, W, H, fill=1, stroke=0)
        self.c.setFillColor(HexColor(NAVY))
        self.c.rect(0, H-54, W, 54, fill=1, stroke=0)
        image(self.c, REPO/"assets/branding/korenation_crest.png", 12, 6, 39, 39)
        label(self.c, "KoreNation", 61, 13, 19, WHITE, SERIF_B)
        label(self.c, "KORE COLLECTIVE / CSRB", W-194, 20, 7.7, WHITE, SANS_B)
        self.c.setFillColor(HexColor(GREEN))
        self.c.rect(0, H-58, W/2, 4, fill=1, stroke=0)
        self.c.setFillColor(HexColor(FOREST))
        self.c.rect(W/2, H-58, W/2, 4, fill=1, stroke=0)
        label(self.c, category.upper(), M, 78, 7.5, GOLD if dark else FOREST, SANS_B)
        ptext(self.c, title, M, 96, W-2*M, 22, WHITE if dark else NAVY, SERIF_B, 25)
        self.c.setStrokeColor(HexColor(GOLD))
        self.c.line(M, 42, W-M, 42)
        self.c.setFont(SANS, 6.6)
        self.c.setFillColor(HexColor(PAPER if dark else MUTED))
        self.c.drawString(M, 27, f"{footer} / {DOC_DATE} / OPERATIONS ID {OP_ID}")
        self.c.drawRightString(W-M, 27, f"{self.page:02d}")
        image(self.c, REPO/"assets/branding/korenation_seal.png", W-40, 8, 27, 27)

    def save(self):
        self.c.save()


def build() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    amendment = json.loads(ALLOCATION_REF.read_text(encoding="utf-8"))
    alloc = amendment["allocations"][0]
    vault = yaml.safe_load(VAULT_REF.read_text(encoding="utf-8"))
    pairing = json.loads(PAIRING_REF.read_text(encoding="utf-8"))
    seal = amendment["seal"]["sha256"]
    seal_verify = canonical_sha256_json_except_seal(ALLOCATION_REF)
    if seal_verify != seal:
        raise RuntimeError(f"v1.33 seal mismatch: declared {seal}, calculated {seal_verify}")
    if alloc.get("operationsId") != OP_ID:
        raise RuntimeError("allocation operationsId mismatch")
    if vault["vaults"][0]["vault_id"] != alloc["receivingVaultId"]:
        raise RuntimeError("vault/allocation receiving vault mismatch")

    doc = Pack(PDF)

    # Cover / document control
    doc.start("ASWM Botswana Pula\nCash Grant Pack", "Single governed document pack", dark=False,
              footer="CONFIDENTIAL / DOCUMENT CONTROL / PREPARED AUTHORIZATION")
    top = 170
    top += ptext(doc.c, "One PDF containing the allocation certificate, grant award letter, vault seeding/pairing record and disbursement certificate for ALLOC-229.", M, top, W-2*M, 13, INK, SERIF, 18) + 18
    rows = [
        ("Operations ID", OP_ID),
        ("Allocation reference", ALLOC_ID),
        ("Beneficiary", "African Sovereign Wealth Management Pty Ltd, Cape Town, South Africa"),
        ("Attention", "Mr GE Serfontein"),
        ("Purpose / reference", PURPOSE),
 
        ("Declared amount", EUR_AMOUNT),
        ("Settlement amount", BWP_AMOUNT),
        ("Custody location", "Bank of Botswana, Gaborone, Botswana"),
        ("Receiving vault", VAULT_ID),
        ("Execution state", "PREPARED — not executed; no posting receipt, TRN, UETR or settlement finality is evidenced in this pack"),
    ]
    table(doc.c, rows, M, top, widths=(150, 360), font_size=8.8)
    ptext(doc.c, "This pack is a governed registry and document-control artifact. It is not a bank statement, bank confirmation, proof of completed payment, or representation that funds are spendable.", M, 704, W-2*M, 8.8, MUTED, SERIF_I, 12)

    # Allocation certificate
    doc.start("Allocation Certificate", "CSRB allocation register / sealed amendment v1.33")
    rows = [
        ("Certificate of allocation", "Commonwealth Sovereign Reserve Bank allocation entry, sealed in amendment v1.33"),
        ("Operations ID", OP_ID),
        ("Allocation ID", ALLOC_ID),
        ("Beneficiary", "African Sovereign Wealth Management Pty Ltd"),
        ("Attention", "Mr GE Serfontein"),
        ("Purpose", PURPOSE),
        ("Declared allocation", EUR_AMOUNT),
        ("Settlement allocation", BWP_AMOUNT),
        ("FX basis", "EUR/BWP 15.426680 — X-Rates December 2026 monthly average, owner-selected declared reference basis"),
        ("Source", "CSRB / KCSA-MASTER-VAULT-OMEGA777"),
        ("Destination custodian", "Bank of Botswana (BBOTBWGX / BBOTBWGXXXX), branch code 91-01-67 (910167)"),
        ("Receiving vault", VAULT_ID),
        ("Settlement rail", "USETTL + universal settlement"),
        ("Register status", alloc["status"]),
    ]
    h = table(doc.c, rows, M, 145, widths=(138, 372), font_size=8.65)
    top = 145 + h + 18
    top += ptext(doc.c, f"Register seal SHA-256: {seal}", M, top, W-2*M, 7.6, FOREST, SANS, 10) + 8
    ptext(doc.c, "Certificate meaning: the allocation is recorded and sealed for governed disbursement. It does not certify that vault creation, funding, bank posting, settlement or external release has already occurred.", M, top, W-2*M, 9.4, INK, SERIF_I, 13)

    # Award letter
    doc.start("Grant Award Letter", "Award notification / beneficiary copy")
    top = 145
    top += ptext(doc.c, "To African Sovereign Wealth Management Pty Ltd,\nCape Town, South Africa\nAttention: Mr GE Serfontein", M, top, W-2*M, 12.5, NAVY, SERIF_B, 17) + 14
    body = (
        f"The Commonwealth Sovereign Reserve Bank (CSRB), under Kore Society, records a cash grant award of {EUR_AMOUNT}, "
        f"declared for settlement as {BWP_AMOUNT}, in favour of African Sovereign Wealth Management Pty Ltd. "
        f"The purpose/reference is: {PURPOSE}."
    )
    top += ptext(doc.c, body, M, top, W-2*M, 11.2, INK, SERIF, 16) + 12
    top += ptext(doc.c, f"The award is recorded as {ALLOC_ID} in sealed amendment v1.33 to the CSRB Allocation Register. The receiving arrangement is the declared Botswana Pula custody vault at the Bank of Botswana: {VAULT_ID}.", M, top, W-2*M, 11.2, INK, SERIF, 16) + 12
    top += ptext(doc.c, "Conditions of award", M, top, W-2*M, 10.5, FOREST, SANS_B, 14) + 7
    conditions = [
        "The award becomes externally usable only after the receiving vault or account is confirmed by Bank of Botswana evidence and beneficiary KYC/mandate evidence is bound.",
        "Bank of Botswana is presently recorded as a USETTL prospect, not an admitted member. Admission or an owner-approved admitted-member alternative is required before any members-only crossing.",
        "Creation and funding must execute through RB-BANK-VAULT-CREATE-001 then RB-BANK-VAULT-FUND-001 under the exact confirmation controls, signed approval envelope, PNR armed state and kill-switch clear.",
        "No bank-side signature, account number, ledger posting, settlement finality or spendable balance is represented by this letter.",
    ]
    for item in conditions:
        top += ptext(doc.c, "• " + item, M+8, top, W-2*M-8, 9.8, INK, SERIF, 13.5) + 5
    top += 8
    ptext(doc.c, "Issued for authorised signatory review by\nKoreNation Sovereign Banking / Commonwealth Sovereign Reserve Bank\nNo signature is represented here.", M, top, W-2*M, 10.2, FOREST, SERIF, 14)

    # Seeding/pairing record
    doc.start("Vault Seeding + Pairing Record", "Declaration layer / prospect pairing manifest")
    rows = [
        ("Operations ID", OP_ID),
        ("Vault declaration", "config/vaults/aswm-bob-bwp-grant-vault-declaration.yaml"),
        ("Vault ID", VAULT_ID),
        ("Vault class / type", "OMEGA777 / sovereign"),
        ("Currency", "BWP"),
        ("Declared target amount", BWP_AMOUNT),
        ("Creation state", "DECLARED — not created; zero-balance locked creation is pending gated execution"),
        ("Funding state", "DECLARED — not funded; no ledger or bank posting evidenced"),
        ("Compliance posture", "QUARANTINED / OBSERVE_ONLY_UNTIL_GATED_ACTIVATION"),
        ("Pairing ID", pairing["pairingId"]),
        ("Pairing manifest", "config/usettl/pairing-manifests/bank-of-botswana.json"),
        ("Pairing status", pairing["bankChannelStatus"]),
        ("Credential status", pairing["credentialStatus"]),
        ("Runtime connectivity", str(pairing["bankRuntimeConnectivityVerified"]).lower()),
        ("USETTL status", "Bank of Botswana: PROSPECT PENDING ADMISSION; beneficiary member ASW: ADMITTED but member-node BLOCKED"),
    ]
    table(doc.c, rows, M, 145, widths=(142, 368), font_size=8.45)
    top = 610
    ptext(doc.c, "Seeding/pairing meaning: local governed declarations and a schema-valid prospect pairing manifest have been prepared. They are not bank-signed evidence, not USETTL admission, and not a completed runtime pairing.", M, top, W-2*M, 9.2, INK, SERIF_I, 13)

    # Disbursement certificate
    doc.start("Disbursement Certificate", "Governed disbursement authorization / execution pending")
    rows = [
        ("Operations ID", OP_ID),
        ("Certificate reference", f"DISBURSEMENT-CERT-{ALLOC_ID}"),
        ("Allocation", f"{ALLOC_ID} / {BWP_AMOUNT}"),
        ("Beneficiary", "African Sovereign Wealth Management Pty Ltd — attention Mr GE Serfontein"),
        ("Receiving vault", VAULT_ID),
        ("Custodian", "Bank of Botswana, 17938 Khama Crescent, Gaborone, Botswana; postal Private Bag 154"),
        ("Bank identifiers", "BIC BBOTBWGX / BBOTBWGXXXX; branch 91-01-67 (910167); IBAN not applicable in Botswana"),
        ("Disbursement method", "USETTL + universal settlement; governed vault creation/funding followed by node-desk execution once prerequisites are satisfied"),
        ("Certificate status", "PREPARED AUTHORIZATION — NOT EXECUTED"),
        ("Posting evidence", "None evidenced: no TRN, no UETR, no bank posting receipt, no ledger posting receipt, no settlement-finality receipt"),
    ]
    table(doc.c, rows, M, 145, widths=(142, 368), font_size=8.55)
    top = 610
    ptext(doc.c, "Certification boundary: this certificate certifies the prepared disbursement instruction and its controls. It must not be presented as proof that disbursement has completed. Completion requires the gated sequence and system evidence listed on the final page.", M, top, W-2*M, 9.4, RED, SERIF_B, 13)

    # Evidence and execution checklist
    doc.start("Evidence + Execution Checklist", "Governance annex / authorised recipient list")
    top = 140
    top += ptext(doc.c, "Owner-supplied authorised recipient list for central-bank engagement", M, top, W-2*M, 10.5, FOREST, SANS_B, 14) + 6
    rec_rows = [
        ("Lesego Caster Moseki", "Governor, Bank of Botswana"),
        ("Kealeboga S Masalila", "Deputy Governor, Bank of Botswana"),
        ("Kenneth Molosi", "Chairman, Bank of Botswana Board"),
    ]
    top += table(doc.c, rec_rows, M, top, widths=(190, 320), font_size=8.8) + 9
    top += ptext(doc.c, "These names are recorded from the owner-supplied image as engagement recipients. No approval, signature or bank mandate by any listed person is asserted.", M, top, W-2*M, 8.8, INK, SERIF_I, 12) + 10
    top += ptext(doc.c, "Execution sequence required before a completed disbursement certificate may be issued", M, top, W-2*M, 10.5, FOREST, SANS_B, 14) + 6
    steps = [
        "1. Admit Bank of Botswana to USETTL or select an owner-approved admitted-member alternative.",
        "2. Obtain bank-signed pairing and central-bank vault/account confirmation.",
        "3. Execute RB-BANK-VAULT-CREATE-001 under its exact confirmation phrase and approval envelope.",
        "4. Execute RB-BANK-VAULT-FUND-001 for the exact BWP amount and vault under its exact confirmation phrase and approval envelope.",
        "5. Create, match and settle the USETTL node-desk crossing only when both sides are members in good standing and runtime prerequisites are satisfied.",
        "6. Record posting receipts, ledger entries, TRN/UETR or equivalent system evidence before marking the disbursement EXECUTED or VERIFIED.",
    ]
    for step in steps:
        top += ptext(doc.c, step, M+8, top, W-2*M-8, 8.8, INK, SERIF, 12.2) + 3
    top += 7
    refs = [
        ("Allocation amendment", "config/blockchain/csrb-allocation-register.v1.33-amendments.json"),
        ("Beneficiary record", "config/beneficiaries/aswm-pty-ltd-beneficiary.yaml"),
        ("Vault declaration", "config/vaults/aswm-bob-bwp-grant-vault-declaration.yaml"),
        ("Pairing manifest", "config/usettl/pairing-manifests/bank-of-botswana.json"),
        ("ASW member evidence", "config/usettl/envelopes/asw.json"),
    ]
    table(doc.c, refs, M, min(top, 650), widths=(142, 368), font_size=7.7, row_pad=3)

    doc.save()

    pdf_sha = sha256_file(PDF)
    receipt = {
        "artifact": str(PDF.relative_to(REPO)).replace("\\", "/"),
        "sha256": pdf_sha,
        "generatedAtUtc": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "operationsId": OP_ID,
        "allocationId": ALLOC_ID,
        "registerSealSha256": seal,
        "registerSealVerified": True,
        "executionState": "PREPARED_NOT_EXECUTED",
        "evidenceBoundary": "No posting receipt, TRN, UETR, bank confirmation, settlement finality or spendable-balance evidence is included or claimed.",
        "inputs": {
            "allocation": {"path": str(ALLOCATION_REF.relative_to(REPO)).replace("\\", "/"), "sha256": sha256_file(ALLOCATION_REF)},
            "vaultDeclaration": {"path": str(VAULT_REF.relative_to(REPO)).replace("\\", "/"), "sha256": sha256_file(VAULT_REF)},
            "pairingManifest": {"path": str(PAIRING_REF.relative_to(REPO)).replace("\\", "/"), "sha256": sha256_file(PAIRING_REF)},
            "beneficiary": {"path": str(BENEFICIARY_REF.relative_to(REPO)).replace("\\", "/"), "sha256": sha256_file(BENEFICIARY_REF)},
        },
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


if __name__ == "__main__":
    receipt = build()
    print(json.dumps({"pdf": receipt["artifact"], "sha256": receipt["sha256"], "operationsId": receipt["operationsId"]}, indent=2))
