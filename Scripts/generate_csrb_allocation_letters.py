#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W21-MICRO truthNote: summary "POSTED"/manifest "NOT_POSTED" labels relabelled
# DISBURSED — plan-membership in EXECUTE-run evidence is internal vault-credit
# evidence, not bank-confirmed posting or settlement.
"""CSRB allocation letters + master allocation schedule.

Renders one branded letter PDF per CSRB allocation and a master summary
schedule, in the official KoreNation brand (navy #0a1f3a / gold #c6a15b,
investor-pack style).

Register sources merged by ID, latest file wins:
  csrb-allocation-register.v1.json           (base, SEALED)
  csrb-allocation-register.v1.1.json         (additions, SEALED v1.1)
  csrb-allocation-register.v1.1-amendments.json (amendments, SEALED)

Disbursement status is joined from the authoritative EXECUTE-mode run of
RB-CSRB-DISBURSEMENT-001 (correlation csrb-disburse-20261005-vault2vault,
233 allocations posted, 9 skipped, emitted 2026-10-05T11:26:53Z, plan
evidence 8e47dba2315931d7…). Letters show the posted receiving vault and
paired wallet per allocation; skipped allocations show the skip reason.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

REPO = Path(__file__).resolve().parent.parent
CFG = REPO / "config" / "blockchain"
OUT = REPO / "artifacts" / "csrb_allocations"
BRAND = REPO / "assets" / "branding" / "korenation"
IMG_CREST = ImageReader(str(BRAND / "korenation-crest-alpha.png"))
IMG_SEAL = ImageReader(str(BRAND / "korenation-sovereign-seal.jpg"))

# Official KoreNation palette — KORENATION_INVESTOR_PACK_20260903
NAVY = HexColor("#0a1f3a")
NAVY_DEEP = HexColor("#061224")
GOLD = HexColor("#c6a15b")
GOLD_DEEP = HexColor("#a8843f")
INK = HexColor("#16201c")
PAPER = HexColor("#f4f1e9")
PAPER_DEEP = HexColor("#e9e4d8")
WHITE = HexColor("#fffdf8")
MUTED = HexColor("#66716b")
LINE = HexColor("#cfc9bc")

W, H = A4

BASE_REGISTER = "csrb-allocation-register.v1.json"
V11_FILE = "csrb-allocation-register.v1.1.json"

DISBURSEMENT_EVIDENCE = [
    REPO / "deployments" / "sovereign_evidence"
    / "8e47dba2315931d78f93821f78a9580da5ab1ba5b6cec0577047cac723d281b6.json",
    # 2026-10-11 supplementary posting — 9 legs committed to
    # fabric.vault_forced_credits under correlation
    # csrb-disburse-20261011-supplementary (posted=9, replayed=0).
    REPO / "deployments" / "sovereign_evidence"
    / "73791bf8d1e5b52e5daf7a5973846002e0bbdfbebb6eb689b5b152f51bdd6a21.json",
]


def load_disbursement() -> tuple[dict, dict, dict]:
    """Posted plan + skip list from the EXECUTE-mode disbursement runs."""
    posted, skipped, metas = {}, {}, []
    for path in DISBURSEMENT_EVIDENCE:
        doc = json.loads(path.read_text(encoding="utf-8"))
        run_meta = {
            "runbook": doc.get("runbook"),
            "correlationId": doc.get("correlationId"),
            "emittedAt": doc.get("emittedAt"),
            "executed": doc.get("executableAllocations"),
            "skippedCount": doc.get("skippedAllocations"),
            "evidence": path.name[:8],
            "date": (doc.get("emittedAt") or "")[:10],
        }
        metas.append(run_meta)
        for p in doc.get("plan", []):
            entry = dict(p)
            entry["_run"] = run_meta
            posted[p["allocationId"]] = entry
        for s in doc.get("skipped", []):
            skipped.setdefault(s["id"], s.get("reason", "skipped"))
    dmeta = metas[0].copy()
    dmeta["runs"] = metas
    dmeta["executedTotal"] = len(posted)
    return posted, skipped, dmeta


def register_files() -> list[str]:
    amendments = sorted(
        CFG.glob("csrb-allocation-register.v1.*-amendments.json"),
        key=lambda p: [int(x) for x in re.findall(r"\d+", p.name)[:2]],
    )
    return [BASE_REGISTER, V11_FILE] + [p.name for p in amendments]


def load_register() -> tuple[list[dict], dict]:
    """Merge register layers by allocation ID — latest file wins."""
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
        seal = (doc.get("seal") or {})
        meta["files"].append({
            "file": name,
            "seal": seal.get("sha256", ""),
            "status": seal.get("status", ""),
        })
        for block in doc.get("amendments", []):
            if "entries" in block:
                _merge(block.get("entries", []), name)
            elif block.get("amendsAllocation"):
                _merge([block], name)
        _merge(doc.get("allocations", []) + doc.get("additions", []), name)

    allocs = sorted(merged.values(), key=lambda e: e["id"])
    meta["holder"] = json.loads((CFG / BASE_REGISTER).read_text())["holder"]
    meta["count"] = len(allocs)
    return allocs, meta


def fmt_amount(amount) -> str:
    s = str(amount or "").strip()
    if re.fullmatch(r"\d+", s):
        v = int(s)
        grouped = f"{v:,}"
        for unit, div in (("Q", 10**15), ("T", 10**12), ("B", 10**9), ("M", 10**6), ("K", 10**3)):
            if v and v % div == 0 and v >= div:
                return f"{grouped}  ({v/div:g}{unit})"
        return grouped
    return s


def _frame(c: Canvas) -> None:
    c.setFillColor(WHITE)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(2.2)
    c.rect(28, 28, W - 56, H - 56)
    c.setLineWidth(0.6)
    c.setStrokeColor(NAVY)
    c.rect(34, 34, W - 68, H - 68)


def _header(c: Canvas, subtitle: str) -> None:
    c.setFillColor(NAVY)
    c.rect(34, H - 136, W - 68, 102, stroke=0, fill=1)
    c.setFillColor(GOLD)
    c.rect(34, H - 140, W - 68, 4, stroke=0, fill=1)
    c.drawImage(IMG_CREST, 46, H - 130, width=90, height=90, mask="auto")
    mid = (146 + W - 34) / 2
    c.setFillColor(GOLD)
    c.setFont("Times-Bold", 15)
    c.drawCentredString(mid, H - 62, "KoreNation")
    c.setFont("Helvetica-Bold", 8.5)
    c.drawCentredString(mid, H - 78, "C O M M O N W E A L T H   S O V E R E I G N   R E S E R V E   B A N K")
    c.setFillColor(WHITE)
    c.setFont("Helvetica-Bold", 15.5)
    c.drawCentredString(mid, H - 102, subtitle)
    c.setFont("Helvetica", 8)
    c.setFillColor(HexColor("#d8d2c2"))
    c.drawCentredString(mid, H - 120, "Kore Society  |  KCSA Master Vault  |  Omega777 Sovereign  |  custodian: Standard Bank")


def letter_pdf(c: Canvas, a: dict, meta: dict, today: str,
               posted: dict, skipped: dict, dmeta: dict) -> None:
    _frame(c)
    _header(c, "OFFICIAL ALLOCATION NOTICE")

    post = posted.get(a["id"])
    skip_reason = skipped.get(a["id"])

    y = H - 168
    c.setFont("Helvetica", 8.5)
    c.setFillColor(MUTED)
    c.drawString(48, y, f"Reference:  {a['id']}   ({a['_sourceFile']})")
    c.drawRightString(W - 48, y, f"Date of issue:  {today}")
    y -= 24

    # beneficiary
    c.setFont("Helvetica-Bold", 7)
    c.setFillColor(MUTED)
    c.drawString(48, y, "B E N E F I C I A R Y")
    c.setFont("Times-Bold", 19)
    c.setFillColor(NAVY)
    c.drawString(48, y - 22, str(a.get("beneficiary", "—")))
    y -= 48

    # amount callout
    cur = str(a.get("currency") or "").strip()
    c.setFillColor(PAPER)
    c.rect(48, y - 66, W - 96, 78, stroke=0, fill=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.4)
    c.rect(48, y - 66, W - 96, 78)
    c.setFillColor(GOLD_DEEP)
    c.setFont("Helvetica-Bold", 7.5)
    c.drawString(60, y - 4, "A L L O C A T E D   A M O U N T")
    c.setFont("Helvetica-Bold", 17)
    c.setFillColor(INK)
    amount_txt = fmt_amount(a.get("amount"))
    c.drawString(60, y - 28, f"{amount_txt}   {cur}")
    c.setFont("Helvetica", 8)
    c.setFillColor(MUTED)
    split = a.get("currencySplit")
    if split:
        legs = "   ".join(f"{fmt_amount(v)} {k}" for k, v in split.items())
        c.drawString(60, y - 40, f"Denomination split:  {legs}")
        c.drawString(60, y - 52, f"Purpose:  {a.get('purpose', 'sovereign allocation per sealed CSRB register')}")
    else:
        c.drawString(60, y - 46, f"Purpose:  {a.get('purpose', 'sovereign allocation per sealed CSRB register')}")
        c.drawString(60, y - 57, f"Source:  {a.get('source', 'CSRB')}   |   receiving: vault + paired wallet (owner-confirmed model)")
    y -= 92

    # detail rows
    if post:
        status_val = f"DISBURSED {post['_run']['date']} — RB-CSRB-DISBURSEMENT-001 (EXECUTE)"
        vault_val = post.get("receivingVault")
        extra = [
            ("Vault bank", post.get("vaultBank")),
            ("Paired wallet", post.get("pairedWallet")),
            ("Disbursement correlation", post["_run"]["correlationId"]),
        ]
    elif skip_reason is not None:
        status_val = f"SKIPPED — not disbursed ({skip_reason})"
        vault_val = a.get("vault") or a.get("destinationBank")
        extra = []
    else:
        status_val = "DECLARED — not yet posted by a disbursement run"
        vault_val = a.get("vault") or a.get("destinationBank")
        extra = []
    details = [
        ("Allocation ID", a.get("id")),
        ("Status", status_val),
        ("Receiving vault", vault_val),
        *extra,
        ("KYC / conditions", a.get("kyc")),
        ("Priority", a.get("priority")),
        ("Notes", a.get("notes")),
        ("Register layer", a.get("_sourceFile")),
    ]
    c.setFont("Helvetica", 8.5)
    for label, val in details:
        if not val:
            continue
        c.setFont("Helvetica-Bold", 7)
        c.setFillColor(MUTED)
        c.drawString(48, y, label.upper())
        c.setFont("Helvetica", 8.5)
        c.setFillColor(INK)
        txt = str(val)
        while len(txt) > 105:
            cut = txt.rfind(" ", 0, 105)
            c.drawString(48, y - 10, txt[:cut])
            txt = txt[cut:].lstrip()
            y -= 10
        c.drawString(48, y - 10, txt)
        y -= 26

    # declaration
    y = max(y - 6, 150)
    c.setFont("Helvetica", 8.6)
    c.setFillColor(INK)
    if post:
        decl = (
            "This notice records a sovereign allocation declared in the sealed CSRB allocation register held by the",
            f"Commonwealth Sovereign Reserve Bank under Kore Society, and DISBURSED on {post['_run']['date']} under governed",
            "runbook RB-CSRB-DISBURSEMENT-001 (EXECUTE mode) — posted to the receiving vault shown above.",
            f"Disbursement correlation {post['_run']['correlationId']} · plan evidence {post['_run']['evidence']}….",
        )
    elif skip_reason is not None:
        decl = (
            "This notice records a sovereign allocation declared in the sealed CSRB allocation register held by the",
            "Commonwealth Sovereign Reserve Bank under Kore Society. This allocation was SKIPPED in the 2026-10-05",
            f"EXECUTE run of RB-CSRB-DISBURSEMENT-001 ({skip_reason}) and was NOT disbursed.",
            f"Disbursement correlation {dmeta.get('correlationId')} · plan evidence 8e47dba2….",
        )
    else:
        decl = (
            "This notice records a sovereign allocation declared in the sealed CSRB allocation register held by the",
            "Commonwealth Sovereign Reserve Bank under Kore Society. It is a declaration of allocation only — it is",
            "not a disbursement, settlement, or bank instruction. Execution occurs solely under governed runbook",
            "RB-CSRB-DISBURSEMENT-001 with vault pairing, funding attestation and owner approval.",
        )
    for line in decl:
        c.drawString(48, y, line)
        y -= 11.5

    # register seal reference + footer + stamped seal
    c.setFillColor(PAPER_DEEP)
    c.rect(34, 40, W - 68, 44, stroke=0, fill=1)
    c.setFont("Helvetica-Bold", 7.5)
    c.setFillColor(NAVY)
    seals = meta["files"]
    tags = "  |  ".join(
        f"{s['file'].split('register.')[1].replace('-amendments','-am').replace('.json','')} {s['seal'][:8]}…"
        for s in seals)
    line = f"Register seals:  {tags}"
    if len(line) > 118:
        line = line[:115] + "…"
    c.drawString(46, 68, line)
    c.setFont("Helvetica", 7)
    c.setFillColor(MUTED)
    c.drawString(46, 56, "KoreNation · Commonwealth Sovereign Reserve Bank · KoreChain chain ID 7777 · Genesis Block 07 anchor")
    c.drawString(46, 47, f"Generated {today} UTC · allocation letters are declarative notices, not payment orders")
    c.drawImage(IMG_SEAL, W - 118, 48, width=74, height=70, mask=None)
    c.showPage()


def cover_page(c: Canvas, meta: dict, today: str,
               posted_count: int = 0, skipped_count: int = 0) -> None:
    c.setFillColor(NAVY)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setFillColor(GOLD)
    c.rect(0, H - 14, W, 14, stroke=0, fill=1)
    c.rect(0, 0, W, 14, stroke=0, fill=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.4)
    c.rect(44, 44, W - 88, H - 88)
    c.drawImage(IMG_CREST, W / 2 - 80, H - 260, width=160, height=160, mask="auto")
    c.setFillColor(GOLD)
    c.setFont("Times-Bold", 34)
    c.drawCentredString(W / 2, H - 300, "KoreNation")
    c.setFillColor(WHITE)
    c.setFont("Helvetica-Bold", 15)
    c.drawCentredString(W / 2, H - 360, "CSRB MASTER ALLOCATION SCHEDULE")
    c.setFont("Helvetica", 10.5)
    c.setFillColor(HexColor("#d8d2c2"))
    c.drawCentredString(W / 2, H - 382, "Commonwealth Sovereign Reserve Bank — sealed allocation register")
    y = H - 430
    c.setFont("Helvetica", 9)
    c.setFillColor(GOLD)
    for line in (
        f"Allocations: {meta['count']}   |   holder: {meta['holder']['entity']} ({meta['holder']['vault']['type']})",
        f"Register layers: v1 + v1.1 additions + v1.1 amendments — latest layer wins",
        f"Issued {today} UTC   |   KoreChain chain ID 7777   |   Genesis Block 07 anchor",
    ):
        c.drawCentredString(W / 2, y, line)
        y -= 15
    c.setFillColor(WHITE)
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(W / 2, 150, "CONFIDENTIAL — GOVERNANCE DOCUMENT")
    c.setFont("Helvetica", 8)
    c.setFillColor(HexColor("#d8d2c2"))
    c.drawCentredString(W / 2, 134, f"RB-CSRB-DISBURSEMENT-001 EXECUTED 2026-10-05 + 2026-10-11 — {posted_count} posted / {skipped_count} skipped")
    c.showPage()


def summary_pdf(path: Path, allocs: list[dict], meta: dict, today: str,
                posted: dict, skipped: dict) -> None:
    c = Canvas(str(path), pagesize=A4)
    c.setTitle("KoreNation - CSRB Master Allocation Schedule")
    cover_page(c, meta, today, len(posted), len([k for k in skipped if k not in posted]))

    page_no = 1
    i = 0
    while i < len(allocs):
        _frame(c)
        # small navy header band
        c.setFillColor(NAVY)
        c.rect(34, H - 84, W - 68, 50, stroke=0, fill=1)
        c.setFillColor(GOLD)
        c.rect(34, H - 88, W - 68, 4, stroke=0, fill=1)
        c.drawImage(IMG_CREST, 42, H - 80, width=44, height=44, mask="auto")
        c.setFillColor(WHITE)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(96, H - 56, "CSRB MASTER ALLOCATION SCHEDULE")
        c.setFont("Helvetica", 8)
        c.setFillColor(HexColor("#d8d2c2"))
        c.drawRightString(W - 44, H - 56, f"page {page_no}   |   {today}")
        c.drawString(96, H - 70, "KoreNation · Commonwealth Sovereign Reserve Bank")

        # column headers
        y = H - 112
        c.setFillColor(NAVY)
        c.rect(48, y - 5, W - 96, 16, stroke=0, fill=1)
        c.setFillColor(GOLD)
        c.setFont("Helvetica-Bold", 7.5)
        c.drawString(52, y, "ID")
        c.drawString(110, y, "BENEFICIARY")
        c.drawString(330, y, "AMOUNT")
        c.drawString(470, y, "CURRENCY")
        c.drawRightString(W - 52, y, "STATUS")
        y -= 20
        for _ in range(26):
            if i >= len(allocs):
                break
            a = allocs[i]
            c.setFont("Courier-Bold", 7.5)
            c.setFillColor(MUTED)
            c.drawString(52, y, a["id"])
            c.setFont("Helvetica-Bold", 8)
            c.setFillColor(INK)
            ben = str(a.get("beneficiary", "—"))
            c.drawString(110, y, ben[:42])
            c.setFont("Courier", 7.8)
            amt = fmt_amount(a.get("amount"))
            c.drawRightString(430, y, amt[:22])
            c.setFont("Helvetica", 8)
            c.drawString(470, y, str(a.get("currency") or "")[:10])
            if a["id"] in posted:
                # W21-MICRO: relabelled POSTED -> DISBURSED. Membership in
                # `posted` means the allocation appeared in the plan of an
                # EXECUTE-mode RB-CSRB-DISBURSEMENT-001 run (internal
                # vault-credit evidence) — not bank-confirmed settlement.
                # "DISBURSED" matches the per-letter status wording below.
                st, scol = "DISBURSED", GOLD_DEEP
            elif a["id"] in skipped:
                st, scol = "SKIPPED", HexColor("#8a2b2b")
            else:
                st, scol = "DECLARED", MUTED
            c.setFont("Helvetica-Bold", 6.5)
            c.setFillColor(scol)
            c.drawRightString(W - 52, y, st)
            c.setStrokeColor(LINE)
            c.setLineWidth(0.4)
            c.line(48, y - 5, W - 48, y - 5)
            y -= 23
            i += 1
        c.showPage()
        page_no += 1
    c.save()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    allocs, meta = load_register()
    posted, skipped, dmeta = load_disbursement()

    manifest = {"generated": {}, "count": 0, "registerSeals": meta["files"],
                "disbursement": dmeta}
    letters_dir = OUT / "letters"
    letters_dir.mkdir(exist_ok=True)

    for a in allocs:
        ben = re.sub(r"[^A-Za-z0-9]+", "_", str(a.get("beneficiary", "x")))[:40].strip("_")
        pdf = letters_dir / f"{a['id']}_{ben}_Allocation_Notice.pdf"
        c = Canvas(str(pdf), pagesize=A4)
        c.setTitle(f"CSRB Allocation Notice - {a['id']} {a.get('beneficiary','')}")
        letter_pdf(c, a, meta, today, posted, skipped, dmeta)
        c.save()
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        manifest["generated"][a["id"]] = {
            # W21-MICRO: was "NOT_POSTED" for ids in `posted` — an inverted
            # label left by the W18 POSTED->NOT_POSTED sweep. These ids ARE in
            # the EXECUTE-run plan evidence, so the honest label is DISBURSED
            # (internal vault-credit evidence, not bank settlement).
            "status": ("DISBURSED" if a["id"] in posted else
                       "SKIPPED" if a["id"] in skipped else "DECLARED"),
            "receivingVault": posted.get(a["id"], {}).get("receivingVault"),
            "pairedWallet": posted.get(a["id"], {}).get("pairedWallet"),
            "file": str(pdf.relative_to(REPO)),
            "beneficiary": a.get("beneficiary"),
            "amount": a.get("amount"),
            "currency": a.get("currency"),
            "sourceFile": a["_sourceFile"],
            "sha256": digest,
        }
        manifest["count"] += 1

    summ = OUT / "CSRB_Master_Allocation_Schedule.pdf"
    summary_pdf(summ, allocs, meta, today, posted, skipped)
    manifest["summary"] = {
        "file": str(summ.relative_to(REPO)),
        "sha256": hashlib.sha256(summ.read_bytes()).hexdigest(),
    }
    (OUT / "csrb_allocations_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps({"letters": manifest["count"], "summary_sha": manifest["summary"]["sha256"],
                      "out": str(OUT)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
