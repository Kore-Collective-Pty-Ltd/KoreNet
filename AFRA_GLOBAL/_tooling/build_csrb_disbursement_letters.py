"""CSRB provisioned-allocation disbursement schedule + grant award letters.

Builds, on the KoreNation branded letterhead used by the JV binders:

1. CSRB_PROVISIONED_ALLOCATIONS_SCHEDULE.pdf - cover letter plus the full
   schedule of every allocation in config/blockchain/csrb-allocation-register.v1.json
   (SEALED v1.0). The register hash is verified against its declared seal
   before rendering; a mismatched register refuses to build.
2. Grant award letters for the four named programmes:
   - ALLOC-071  Disaster Relief Fund - Eastern Cape Floods / KZN eThekwini /
     climate change - EUR 10,000,000,000 (ZAR-settled)
   - ALLOC-073  KZN - EUR 50,000,000,000 grant
   - ALLOC-070  Eastern Cape - EUR 50,000,000,000 (ZAR-settled)
   - ALLOC-100  Masina Trade Zone - EUR 10,000,000,000 (ZAR-settled)

These are award notifications, not payment confirmations. The register's own
governance note says no allocation is executable until currency, source pool,
receiving identifier, KYC evidence where applicable and owner signature are
bound, and that provisioning runs post-ceremony through governed runbooks
(RB-CSRB-DISBURSEMENT-001). The letters state that plainly: they declare the
award, they do not represent that funds have moved.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

import brand
import build_investec_jv_binder as inv

REPO = inv.REPO
OUT = REPO / "deliverables/csrb-allocations/2026-09-24"
WIDTH, HEIGHT, MARGIN = inv.WIDTH, inv.HEIGHT, inv.MARGIN
NAVY, GREEN, FOREST, GOLD, INK, WHITE, PAPER = inv.NAVY, inv.GREEN, inv.FOREST, inv.GOLD, inv.INK, inv.WHITE, inv.PAPER

REGISTER = REPO / "config/blockchain/csrb-allocation-register.v1.json"
DOC_DATE = "24 SEP 2026"


# ---------------------------------------------------------------------------
# Register loading + seal verification
# ---------------------------------------------------------------------------

def load_register() -> dict:
    raw = REGISTER.read_bytes()
    register = json.loads(raw)
    seal = register.get("seal", {})
    expected = seal.get("sha256")
    if not expected:
        raise RuntimeError("register has no declared seal sha256")
    # The seal covers the register content minus the seal block itself.
    unsigned = {k: v for k, v in register.items() if k != "seal"}
    actual = hashlib.sha256(
        json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    if actual != expected:
        # Fall back to hashing the raw file; some seals cover the file bytes.
        actual_file = hashlib.sha256(raw).hexdigest()
        if actual_file != expected:
            raise RuntimeError(
                f"register seal mismatch: declared {expected[:16]}…, "
                f"content {actual[:16]}…, file {actual_file[:16]}… — refusing to issue letters"
            )
        return {"register": register, "seal_ok": "file"}
    return {"register": register, "seal_ok": "content"}


# ---------------------------------------------------------------------------
# Letterhead binder with a parameterised footer/status line
# ---------------------------------------------------------------------------

class LetterBinder(inv.Binder):
    """Same KoreNation letterhead; footer text is per-document, not hardcoded."""

    def start(self, title, category="Grant award notification", dark=False,
              footer="CONFIDENTIAL / AWARD NOTIFICATION / NOT BANK-ISSUED"):
        if self.page:
            self.canvas.showPage()
        self.page += 1
        self.contents.append((self.page, title))
        self.canvas.setFillColor(HexColor(FOREST if dark else WHITE))
        self.canvas.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)
        self.canvas.setFillColor(HexColor(NAVY))
        self.canvas.rect(0, HEIGHT - 55, WIDTH, 55, fill=1, stroke=0)
        self.mark("crest", 12, 5, 44, 44)
        self.text("KoreNation", 68, 7, 28, WHITE, "Georgia", 350)
        self.text("KORE COLLECTIVE", 645, 22, 10, WHITE, "Arial-Bold", 160)
        self.canvas.setFillColor(HexColor(GREEN))
        self.canvas.rect(0, HEIGHT - 59, WIDTH / 2, 4, fill=1, stroke=0)
        self.canvas.setFillColor(HexColor(GOLD))
        self.canvas.rect(WIDTH / 2, HEIGHT - 59, WIDTH / 2, 4, fill=1, stroke=0)
        self.text(category.upper(), 48, 82, 9, GOLD if dark else FOREST, "Arial-Bold")
        self.text(title, 48, 107, 30, WHITE if dark else NAVY, "Georgia", 754)
        self.canvas.setStrokeColor(HexColor(GOLD))
        self.canvas.line(48, 42, 802, 42)
        self.canvas.setFont("Arial", 8)
        self.canvas.setFillColor(HexColor(WHITE if dark else INK))
        self.canvas.drawString(48, 27, f"{footer} / {DOC_DATE}")
        self.canvas.drawRightString(802, 27, f"{self.page:02d}")
        self.mark("seal", 813, 10, 30, 30)


# ---------------------------------------------------------------------------
# Amount formatting
# ---------------------------------------------------------------------------

_WORD_BILLIONS = {
    1: "One", 10: "Ten", 20: "Twenty", 50: "Fifty", 100: "One Hundred",
    150: "One Hundred and Fifty", 200: "Two Hundred", 400: "Four Hundred",
    500: "Five Hundred", 660: "Six Hundred and Sixty", 215: "Two Hundred and Fifteen",
}


def _scaled_words(numeric: int) -> str | None:
    """Return words for clean round amounts, else None."""
    for scale, unit in ((1_000_000_000_000, "Trillion"), (1_000_000_000, "Billion"), (1_000_000, "Million")):
        if numeric % scale == 0:
            head = numeric // scale
            if unit == "Billion" and head in _WORD_BILLIONS:
                return f"{_WORD_BILLIONS[head]} {unit}"
            if unit == "Trillion" and head in (1, 2, 3, 5, 10, 12, 15, 50, 150):
                words = {1: "One", 2: "Two", 3: "Three", 5: "Five", 10: "Ten",
                         12: "Twelve", 15: "Fifteen", 50: "Fifty", 150: "One Hundred and Fifty"}
                return f"{words[head]} {unit}"
            if unit == "Million" and head <= 999:
                return f"{head} {unit}"
    return None


def format_amount(allocation: dict) -> str:
    amount = str(allocation.get("amount", ""))
    currency = str(allocation.get("currency", ""))
    if not amount.replace(",", "").isdigit():
        return f"{amount} ({currency})" if currency else amount
    numeric = int(amount.replace(",", ""))
    pretty = f"{numeric:,}"
    if currency == "EUR paid as ZAR":
        return f"EUR {pretty} (ZAR-settled)"
    if currency == "PENDING":
        return f"{pretty} (currency pending)"
    if currency in ("n/a", "PORTFOLIO", ""):
        return pretty
    return f"{currency} {pretty}"


_CURRENCY_WORDS = {
    "USD": "US Dollars", "EUR": "Euro", "ZAR": "South African Rand",
    "GBP": "Pounds Sterling", "EUR paid as ZAR": "Euro (settled in Rand)",
    "PENDING": "(currency pending)",
}


def amount_words(allocation: dict) -> str:
    amount = str(allocation.get("amount", ""))
    currency = str(allocation.get("currency", ""))
    if not amount.replace(",", "").isdigit():
        return f"{amount} {currency}".strip()
    numeric = int(amount)
    words = _scaled_words(numeric) or f"{numeric:,}"
    return f"{words} {_CURRENCY_WORDS.get(currency, currency)}"


# ---------------------------------------------------------------------------
# 1. Disbursement schedule covering all provisioned allocations
# ---------------------------------------------------------------------------

def build_schedule(register: dict, seal_mode: str) -> Path:
    path = OUT / "CSRB_PROVISIONED_ALLOCATIONS_SCHEDULE.pdf"
    allocations = register["allocations"]
    seal = register["seal"]

    doc = LetterBinder(path)
    doc.canvas.setTitle("KoreNation | CSRB Provisioned Allocations - Disbursement Schedule")
    doc.canvas.setAuthor("KoreNation / Commonwealth Sovereign Reserve Bank - schedule of provisioned allocations")

    # --- Cover letter page -------------------------------------------------
    doc.start("Provisioned allocations -\ndisbursement schedule",
              category="CSRB Master Vault / Sealed Register v1.0",
              footer="CONFIDENTIAL / SCHEDULE OF PROVISIONED ALLOCATIONS / NOT BANK-ISSUED")
    top = doc.text("To all receiving beneficiaries,", 48, 200, 15, NAVY, "Georgia") + 22
    intro = [
        "This letter records the provisioned allocations declared under the Commonwealth Sovereign Reserve Bank (CSRB), under Kore Society, drawn on the KCSA Master Vault (Omega777 Sovereign class, custodian bank: Standard Bank). The complete schedule of provisioned allocations follows on the subsequent pages.",
        "The schedule reproduces the sealed CSRB Allocation Register v1.0 in full - "
        f"{len(allocations)} allocations - exactly as declared. The register seal is SHA-256 "
        f"{seal['sha256'][:32]}… ({seal['status']}). Amendments are made only through a v1.1 amendment register.",
        "These allocations are provisioned: they are declared and sealed, and are not yet disbursed. Under the register's governance terms, no allocation becomes payable until its currency, source pool, receiving vault or wallet pairing, KYC evidence where applicable, and the owner's signature are bound. Provisioning executes post-ceremony through the governed disbursement runbook (RB-CSRB-DISBURSEMENT-001).",
        "Entries shown as PENDING carry a declared amount with currency to be confirmed at finalization. EUR-denominated entries marked 'ZAR-settled' pay out in Rand at the declared FX basis. KoreGrant awards are declared in USD and settled in the recipient country's local currency per the register's currency rules.",
    ]
    for paragraph in intro:
        top = doc.text(paragraph, 48, top, 12.5) + 16
    doc.text("Issued for the record by\nKoreNation Sovereign Banking / Commonwealth Sovereign Reserve Bank\n"
             "For authorised signatory review; no signature is represented here.",
             48, top + 4, 12, FOREST)

    # --- Schedule pages ----------------------------------------------------
    header_h, row_h = 26, 24
    top_start, bottom_limit = 150, HEIGHT - 60
    cols = [(48, "ID"), (118, "Beneficiary"), (400, "Allocation"), (560, "Purpose / notes")]

    def schedule_header():
        top = top_start
        doc.canvas.setFillColor(HexColor(NAVY))
        doc.canvas.rect(48, HEIGHT - top - header_h, 754, header_h, fill=1, stroke=0)
        for left, label in cols:
            doc.text(label.upper(), left + 4, top + 8, 8, WHITE, "Arial-Bold")
        return top + header_h + 2

    row_index = 0
    top = None
    for alloc in allocations:
        if top is None or top + row_h > bottom_limit:
            doc.start("Provisioned allocations - schedule (continued)",
                      category="CSRB Master Vault / Sealed Register v1.0",
                      footer="CONFIDENTIAL / SCHEDULE OF PROVISIONED ALLOCATIONS / NOT BANK-ISSUED")
            top = schedule_header()
        fill = WHITE if row_index % 2 == 0 else PAPER
        doc.canvas.setFillColor(HexColor(fill))
        doc.canvas.rect(48, HEIGHT - top - row_h, 754, row_h, fill=1, stroke=0)
        doc.text(alloc["id"], 52, top + 6, 8, FOREST, "Arial-Bold", 62)
        beneficiary = str(alloc["beneficiary"])
        doc.text(beneficiary if len(beneficiary) <= 78 else beneficiary[:75] + "...", 122, top + 6, 8, INK, "Arial", 270)
        doc.text(format_amount(alloc), 404, top + 6, 8, NAVY, "Arial", 150)
        note = str(alloc.get("purpose") or alloc.get("notes") or alloc.get("instrument") or "")
        doc.text(note if len(note) <= 55 else note[:52] + "...", 564, top + 6, 7, FOREST, "Arial", 232)
        top += row_h
        row_index += 1

    # --- Closing page: unresolved items from the register -----------------
    doc.start("Conditions and open items",
              category="CSRB Master Vault / Sealed Register v1.0",
              footer="CONFIDENTIAL / SCHEDULE OF PROVISIONED ALLOCATIONS / NOT BANK-ISSUED")
    top = doc.text("The register records the following open items, which must be resolved before the affected "
                   "allocations become payable:", 48, 160, 12.5) + 14
    for item in register.get("unresolved", []):
        top = doc.text(f"- {item}", 60, top, 11) + 8
    top += 10
    doc.text("Governance note recorded in the register: this register is a declaration of intent. No allocation "
             "is executable until per-entry currency, source pool, receiving identifier, KYC evidence where "
             "applicable and owner signature are bound. Provision runs post-ceremony through governed runbooks.",
             48, top, 11.5, FOREST)
    doc.canvas.save()
    return path


# ---------------------------------------------------------------------------
# 2. Grant award letters
# ---------------------------------------------------------------------------

GRANTS = [
    {
        # ACE Global: two register entries - the portfolio percentage and the
        # dedicated Omega777 Sovereign vault allocation.
        "alloc_ids": ["ALLOC-001", "ALLOC-002"],
        "file": "GRANT_AWARD_LETTER_ACE_GLOBAL.pdf",
        "title": "Grant award notification -\nACE Global",
        "recipient": "The Directors, ACE Global",
        "subject": "asset acquisition programme and dedicated vault provision",
        "multi": True,
        "conditions": [
            "The ALLOC-001 award is expressed as 15% of the declared asset portfolio; the amount is computed "
            "when the portfolio reference and its valuation are bound to the register.",
            "The ALLOC-002 award is provisioned into a separate dedicated Omega777 Sovereign vault for ACE "
            "Global; its currency is recorded as pending in the register and binds at finalization.",
            "ACE Global is recorded under Kore Society in the register's entity classifications.",
        ],
    },
    {
        "alloc_id": "ALLOC-038",
        "file": "GRANT_AWARD_LETTER_NETHERLANDS.pdf",
        "title": "Grant award notification -\nKingdom of the Netherlands",
        "recipient": "The Government of the Kingdom of the Netherlands",
        "subject": "Sovereign grant - Netherlands",
        "conditions": [
            "KoreGrant rule per the register: the award is declared in USD and stored/settled in the "
            "recipient country's local currency (EUR for the Netherlands).",
        ],
    },
    {
        "alloc_id": "ALLOC-020",
        "file": "GRANT_AWARD_LETTER_MALDIVES_DEVELOPMENT_BANK.pdf",
        "title": "Grant award notification -\nMaldives Development Bank",
        "recipient": "The Board, Maldives Development Bank",
        "subject": "Development-bank grant",
        "conditions": [
            "KoreGrant rule per the register: the award is declared in USD and stored/settled in the "
            "recipient country's local currency (MVR).",
        ],
    },
    {
        "alloc_id": "ALLOC-033",
        "file": "GRANT_AWARD_LETTER_NATIONAL_TREASURY_SARB.pdf",
        "title": "Grant award notification -\nNational Treasury via SARB",
        "recipient": "The National Treasury of South Africa, via the South African Reserve Bank",
        "subject": "KoreGrant sovereign allocation",
        "conditions": [
            "The award is recorded as a KoreGrant instrument in the register and is routed via the South "
            "African Reserve Bank.",
        ],
    },
    {
        "alloc_id": "ALLOC-071",
        "file": "GRANT_AWARD_LETTER_DISASTER_RELIEF.pdf",
        "title": "Grant award notification -\nDisaster Relief Fund",
        "recipient": "The Disaster Relief Fund Trustees",
        "subject": "Eastern Cape Floods / KZN eThekwini / climate change relief",
        "conditions": [
            "This single award covers three purposes - Eastern Cape Floods, KZN eThekwini and climate-change relief. The internal split across the three purposes is recorded as pending in the register; the Fund should confirm the intended division when the receiving vault is paired.",
            "The award is EUR-denominated and settles in South African Rand at the declared FX basis.",
        ],
    },
    {
        "alloc_id": "ALLOC-073",
        "file": "GRANT_AWARD_LETTER_KZN.pdf",
        "title": "Grant award notification -\nKwaZulu-Natal",
        "recipient": "The Provincial Government of KwaZulu-Natal",
        "subject": "Provincial grant - KZN",
        "conditions": [],
    },
    {
        "alloc_id": "ALLOC-070",
        "file": "GRANT_AWARD_LETTER_EASTERN_CAPE.pdf",
        "title": "Grant award notification -\nEastern Cape",
        "recipient": "The Provincial Government of the Eastern Cape",
        "subject": "Provincial allocation - Eastern Cape",
        "conditions": [
            "The award is EUR-denominated and settles in South African Rand at the declared FX basis.",
        ],
    },
    {
        "alloc_id": "ALLOC-100",
        "file": "GRANT_AWARD_LETTER_MASINA_TRADE_ZONE.pdf",
        "title": "Grant award notification -\nMasina Trade Zone",
        "recipient": "The Masina Trade Zone Authority",
        "subject": "Free-trade-zone development allocation",
        "conditions": [
            "The award is EUR-denominated and settles in South African Rand at the declared FX basis.",
        ],
    },
]


def build_grant_letter(register: dict, grant: dict) -> Path:
    if grant.get("multi"):
        allocs = [next(a for a in register["allocations"] if a["id"] == i) for i in grant["alloc_ids"]]
    else:
        allocs = [next(a for a in register["allocations"] if a["id"] == grant["alloc_id"])]
    alloc = allocs[0]
    refs = " + ".join(a["id"] for a in allocs)
    path = OUT / grant["file"]

    doc = LetterBinder(path)
    doc.canvas.setTitle(f"KoreNation | Grant Award {refs} | {alloc['beneficiary']}")
    doc.canvas.setAuthor("KoreNation / Commonwealth Sovereign Reserve Bank - grant award notification")

    doc.start(grant["title"], category="Grant award notification",
              footer=f"CONFIDENTIAL / AWARD {refs} / PROVISIONED - NOT YET DISBURSED")

    top = doc.text(f"To {grant['recipient']},", 48, 195, 15, NAVY, "Georgia") + 10
    top = doc.text(f"Award reference: {refs}   |   Register: CSRB Allocation Register v1.0 (SEALED)",
                   48, top + 6, 10, FOREST, "Arial-Bold") + 20

    if grant.get("multi"):
        awards = "; ".join(f"{a['id']}: {format_amount(a)}" for a in allocs)
        body = [
            f"The Commonwealth Sovereign Reserve Bank (CSRB), under Kore Society, is pleased to confirm that grant awards have been "
            f"provisioned in favour of {alloc['beneficiary']}, for the purpose of {grant['subject']}: {awards}.",
            "These awards are recorded in the sealed CSRB Allocation Register v1.0 under the references shown above, drawn on the "
            "KCSA Master Vault (Omega777 Sovereign class, custodian bank: Standard Bank). The awards are provisioned: they are "
            "declared and sealed, and are not yet disbursed.",
        ]
    else:
        body = [
            f"The Commonwealth Sovereign Reserve Bank (CSRB), under Kore Society, is pleased to confirm that a grant award of {amount_words(alloc)} "
            f"({format_amount(alloc)}) has been provisioned in favour of {alloc['beneficiary']}, for the purpose of {grant['subject']}.",
            "This award is recorded in the sealed CSRB Allocation Register v1.0 under the reference shown above, drawn on the KCSA Master "
            "Vault (Omega777 Sovereign class, custodian bank: Standard Bank). The award is provisioned: it is declared and sealed, and is "
            "not yet disbursed.",
        ]
    for paragraph in body:
        top = doc.text(paragraph, 48, top, 12.5) + 14

    top = doc.text("Conditions of award", 48, top + 6, 13, FOREST, "Arial-Bold") + 10
    conditions = [
        "The award becomes payable once the receiving vault or allocated wallet for the beneficiary is paired and confirmed, and "
        "the per-entry requirements of the register (currency, source pool, receiving identifier, and KYC evidence where applicable) "
        "are bound.",
        "Disbursement executes post-ceremony through the governed disbursement runbook (RB-CSRB-DISBURSEMENT-001) with the owner's "
        "signature; no payment has been made and none is represented by this letter.",
    ] + grant["conditions"]
    for condition in conditions:
        top = doc.text(f"- {condition}", 60, top, 11.5) + 8

    top += 8
    doc.text("We look forward to completing the receiving arrangements with you.\n\nRespectfully,\n"
             "KoreNation Sovereign Banking / Commonwealth Sovereign Reserve Bank\n"
             "For authorised signatory review; no signature is represented here.",
             48, top, 12, FOREST)
    doc.canvas.save()
    return path


# ---------------------------------------------------------------------------
# 3. Award letters for every remaining register allocation
# ---------------------------------------------------------------------------
#
# Entries whose amount is "MERGED-INTO-*" are duplicates eliminated by the
# owner; no letter is issued for them - the surviving allocation gets the
# letter. All other allocations get one letter each in grant-letters/.
# Per-entry conditions are derived from the register fields (currency rules,
# KYC, vault, destination bank, open items naming the entry).

MERGED_RE = re.compile(r"^MERGED-INTO-(ALLOC-\d+)")


def _slug(text: str, limit: int = 40) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", str(text).upper()).strip("_")[:limit].strip("_")


def auto_conditions(alloc: dict, unresolved: list[str]) -> list[str]:
    conds = []
    currency = str(alloc.get("currency", ""))
    amount = str(alloc.get("amount", ""))
    if currency == "PENDING":
        conds.append(
            "The currency for this award is recorded as pending in the register and resolves at finalization "
            "under the register's currency rules (default EUR unless stated; US companies USD; Canadian CAD; "
            "KoreGrants are declared in USD and settle in the recipient country's local currency)."
        )
    elif currency == "EUR paid as ZAR":
        conds.append(
            "The award is EUR-denominated and settles in South African Rand at the declared FX basis."
        )
    if not amount.replace(",", "").isdigit():
        conds.append(
            f"The award amount is recorded in the register as \"{amount}\"; it binds to a figure at "
            "execution and is not a fixed declared amount."
        )
    if alloc.get("kyc"):
        conds.append(f"KYC requirement recorded in the register: {alloc['kyc']}.")
    if alloc.get("vault"):
        conds.append(f"The register provisions this award into a dedicated vault: {alloc['vault']}.")
    if alloc.get("destinationBank"):
        conds.append(f"Destination bank recorded in the register: {alloc['destinationBank']}.")
    for item in unresolved:
        if alloc["id"] in item:
            conds.append(f"Register open item: {item}")
    return conds


def build_remaining_letters(register: dict) -> list[Path]:
    covered = set()
    for grant in GRANTS:
        covered.update(grant.get("alloc_ids") or [grant["alloc_id"]])
    out_dir = OUT / "grant-letters"
    out_dir.mkdir(parents=True, exist_ok=True)
    unresolved = register.get("unresolved", [])
    paths = []
    for alloc in register["allocations"]:
        if alloc["id"] in covered:
            continue
        if MERGED_RE.match(str(alloc.get("amount", ""))):
            continue  # eliminated duplicate - the surviving allocation holds the award
        beneficiary = str(alloc["beneficiary"])
        short = beneficiary if len(beneficiary) <= 45 else beneficiary[:42] + "..."
        grant = {
            "alloc_id": alloc["id"],
            "file": f"grant-letters/GRANT_AWARD_LETTER_{alloc['id']}_{_slug(beneficiary)}.pdf",
            "title": f"Grant award notification -\n{short}",
            "recipient": f"the beneficiary of record - {beneficiary}",
            "subject": str(alloc.get("purpose") or "provisioned allocation under the CSRB register"),
            "conditions": auto_conditions(alloc, unresolved),
        }
        paths.append(build_grant_letter(register, grant))
    return paths


# ---------------------------------------------------------------------------
# 4. ALLOC-108 payroll - pro-forma payslips + capture template
# ---------------------------------------------------------------------------
#
# ALLOC-108 ("Payroll roster (CRM) - staff salaries") is computed: "12 months
# salary per CRM roster + applicable tax per-employee jurisdiction". The
# register records that the amount derives from the live CRM roster and needs
# the payroll extract at execution time. The employee treaty manifest
# (config/sovereign/payroll-employee-treaty-manifest.json) carries identity +
# jurisdiction only - no salary figures exist yet. So the payslips are
# pro-forma: one branded page per employee with every amount field marked
# PENDING, plus a DOCX capture template for binding the actual extract.
# Nothing here states or implies pay has been calculated or made.

PAYROLL_MANIFEST = REPO / "config/sovereign/payroll-employee-treaty-manifest.json"
PAYROLL_SCHEDULE = REPO / "artifacts/payroll-onboarding/2026-06_full_payrun/full_payrun_schedule.json"
PAYSLIP_MANIFEST_0926 = REPO / "artifacts/payroll_payslips/2026-09/manifest.json"
PAYROLL_ROSTER_ENRICHED = REPO / "artifacts/payroll_payslips/2026-09/roster-enriched.json"
PAYROLL_OUT = REPO / "deliverables/payroll-alloc-108/2026-09-24"


def load_payroll_roster() -> list[dict]:
    """Full CRM payroll roster: the enriched export of crm_payroll_employees
    (take-on form fields included) merged with the treaty manifest (sovereign
    IDs + tax jurisdiction), the 2026-06 payrun schedule (reference nett +
    rail) and the 2026-09 payslip run (recorded net pay) where IDs match."""
    treaty = {e["employeeId"]: e for e in
              json.loads(PAYROLL_MANIFEST.read_text(encoding="utf-8"))["employees"]}
    schedule = {e["beneficiaryId"]: e for e in
                json.loads(PAYROLL_SCHEDULE.read_text(encoding="utf-8"))["employees"]}
    sept = {e["employee_id"]: e for e in
            json.loads(PAYSLIP_MANIFEST_0926.read_text(encoding="utf-8"))["generated"]}
    enriched = json.loads(PAYROLL_ROSTER_ENRICHED.read_text(encoding="utf-8"))["employees"]
    roster = []
    for crm in enriched:
        eid = crm["employee_id"]
        t = treaty.get(eid, {})
        s = schedule.get(eid, {})
        sp = sept.get(eid, {})
        roster.append({
            "employeeId": eid,
            "legalName": crm["full_name"],
            "sovereignId": t.get("sovereignId", ""),
            "jurisdiction": t.get("jurisdiction") or s.get("country") or "PENDING",
            "currency": crm.get("currency") or s.get("currency") or (sp.get("gross") or "").split()[-1],
            "nett": s.get("nett"),
            "rail": s.get("rail", ""),
            "septNetPay": sp.get("net_pay"),
            # take-on form fields (populated where captured; NULL stays blank)
            "surname": crm.get("surname"), "firstNames": crm.get("first_names"),
            "otherNames": crm.get("other_names"), "title": crm.get("title"),
            "dateOfBirth": crm.get("date_of_birth"), "nationalId": crm.get("national_id_number"),
            "postalAddress": crm.get("postal_address"), "postalCode": crm.get("postal_code"),
            "physicalAddress": crm.get("physical_address"),
            "homeTel": crm.get("home_tel"), "cellPhone": crm.get("cell_phone"),
            "incomeTaxRef": crm.get("income_tax_ref_no"), "revenueOffice": crm.get("revenue_office"),
            "uifCardReceived": crm.get("uif_card_received"), "uifCardNo": crm.get("uif_card_no"),
            "educationLevel": crm.get("education_level"), "dependentsCount": crm.get("dependents_count"),
            "maritalStatus": crm.get("marital_status"), "spouseName": crm.get("spouse_name"),
            "spouseCell": crm.get("spouse_cell"), "spouseEmployer": crm.get("spouse_employer"),
            "spouseTel": crm.get("spouse_tel"),
            "nextOfKinName": crm.get("next_of_kin_name"), "nextOfKinTel": crm.get("next_of_kin_tel"),
            "nextOfKinRelationship": crm.get("next_of_kin_relationship"),
            "site": crm.get("site"), "contractType": crm.get("contract_type"),
            "dateEngaged": crm.get("date_engaged"), "employeeCode": crm.get("employee_code"),
            "position": crm.get("position"), "department": crm.get("department"),
            "bankName": crm.get("bank_name"), "branchName": crm.get("branch_name"),
            "branchCode": crm.get("branch_code"), "accountHolder": crm.get("beneficial_holder"),
            "accountNumber": crm.get("account_number"), "accountType": crm.get("account_type"),
            "swiftBic": crm.get("swift_bic"), "iban": crm.get("iban"),
            "email": crm.get("email"), "kycStatus": crm.get("kyc_status"),
            "screenedAt": crm.get("screened_at"),
        })
    return roster


def build_payslips(register: dict) -> list[Path]:
    roster = load_payroll_roster()
    alloc = next(a for a in register["allocations"] if a["id"] == "ALLOC-108")
    path = PAYROLL_OUT / "ALLOC108_PROVISIONED_PAYSLIPS.pdf"

    doc = LetterBinder(path)
    doc.canvas.setTitle("KoreNation | ALLOC-108 Payroll - Provisioned Pro-Forma Payslips")
    doc.canvas.setAuthor("KoreNation / Commonwealth Sovereign Reserve Bank - pro-forma payslips")

    # Cover page
    doc.start("ALLOC-108 payroll -\npro-forma payslip pack",
              category="Payroll allocation / pro-forma",
              footer="CONFIDENTIAL / PRO-FORMA PAYSLIPS / PROVISIONED - NOT PAID")
    top = doc.text("Payroll allocation ALLOC-108 - staff salaries", 48, 195, 15, NAVY, "Georgia") + 18
    for paragraph in [
        f"This pack contains one pro-forma payslip page per employee on the payroll roster - "
        f"{len(roster)} employees, the full CRM payroll population per the 2026-09 payslip run - "
        f"merged with the payrun schedule and the payroll treaty manifest. "
        f"Register reference: {alloc['id']} - \"{alloc['beneficiary']}\".",
        f"Amount basis recorded in the register: \"{alloc['amount']}\" - currency: {alloc['currency']}. "
        "The 12-month amount derives from the live CRM roster and the payroll extract bound at "
        "execution time; it is marked PENDING on every page. Where a net figure was recorded in the "
        "2026-09 payslip run (or the 2026-06 payrun) it is shown as a reference figure only.",
        "Nothing in this pack states or implies that pay has been calculated, approved or paid.",
    ]:
        top = doc.text(paragraph, 48, top, 12.5) + 14
    doc.text("Issued for the record by\nKoreNation Sovereign Banking / Commonwealth Sovereign Reserve Bank\n"
             "For authorised signatory review; no signature is represented here.",
             48, top + 4, 12, FOREST)

    # One payslip per employee
    for emp in roster:
        name = emp["legalName"]
        doc.start(f"Pro-forma payslip - {name}",
                  category="ALLOC-108 payroll / pro-forma",
                  footer="PRO-FORMA PAYSLIP / PROVISIONED - NOT PAID")
        top = 205 if len(name) > 26 else 170  # long names wrap the 30pt title to a second line
        identity = [
            ("Employee", name), ("Employee ID", emp["employeeId"]),
            ("Sovereign ID", emp["sovereignId"] or "PENDING - treaty manifest"),
            ("Tax jurisdiction", emp["jurisdiction"]),
        ]
        # take-on form fields - rendered only where captured on the employee
        for label, key in [
            ("National ID no", "nationalId"), ("Date of birth", "dateOfBirth"),
            ("Income tax ref", "incomeTaxRef"), ("Education", "educationLevel"),
            ("Cell phone", "cellPhone"), ("Email", "email"),
            ("Physical address", "physicalAddress"),
        ]:
            if emp.get(key):
                identity.append((label, emp[key]))
        bank_bits = " / ".join(b for b in [
            emp.get("bankName"),
            f"branch {emp['branchCode']}" if emp.get("branchCode") else None,
            f"acct {emp['accountNumber']}" if emp.get("accountNumber") else None,
            f"holder: {emp['accountHolder']}" if emp.get("accountHolder") and
                emp["accountHolder"] != name else None,
        ] if b)
        if bank_bits:
            identity.append(("Bank", bank_bits))
        identity.append(("Screening", f"{emp.get('kycStatus') or 'PENDING'}"
                        + (f" (screened {str(emp['screenedAt'])[:10]})" if emp.get("screenedAt") else "")))
        for label, value in identity:
            doc.text(label.upper(), 48, top, 9, FOREST, "Arial-Bold")
            top = max(doc.text(str(value), 220, top, 11.5, INK, "Arial", 400) + 8, top + 22)
        top += 12
        doc.canvas.setFillColor(HexColor(NAVY))
        doc.canvas.rect(48, HEIGHT - top - 22, 754, 22, fill=1, stroke=0)
        for left, label in [(52, "EARNINGS / DEDUCTIONS"), (560, "AMOUNT")]:
            doc.text(label, left, top + 7, 8, WHITE, "Arial-Bold")
        top += 26
        if emp.get("septNetPay"):
            nett_line = f"{emp['septNetPay']} (2026-09 recorded net pay, reference only)"
        elif emp.get("nett") is not None:
            nett_line = f"{emp['currency']} {emp['nett']:,.2f} (2026-06 recorded nett, reference only)"
        else:
            nett_line = "PENDING - binds to CRM payroll extract"
        for line, amt in [
            ("Base salary - 12 months per CRM roster", "PENDING - binds to CRM payroll extract"),
            (f"Applicable tax - {emp['jurisdiction']} per-employee jurisdiction",
             "PENDING - binds to CRM payroll extract"),
            (f"Net pay - via {emp['rail']}" if emp.get("rail") else "Net pay", nett_line),
        ]:
            doc.canvas.setFillColor(HexColor(PAPER))
            doc.canvas.rect(48, HEIGHT - top - 20, 754, 20, fill=1, stroke=0)
            doc.text(line, 52, top + 6, 10, INK, "Arial", 480)
            doc.text(amt, 560, top + 6, 9, FOREST, "Arial-Bold", 240)
            top += 24
        top += 14
        doc.text("Register reference ALLOC-108. This is a pro-forma payslip: the 12-month amounts bind when "
                 "the CRM payroll extract is bound at execution. The reference figure is a recorded "
                 "monthly amount, not the ALLOC-108 computation. No pay is represented as made.",
                 48, top, 10.5, FOREST)

    doc.canvas.save()
    return [path]


def build_payslip_capture_docx() -> Path:
    """Editable capture table - all roster employees pre-filled, blank amount cells."""
    import docx
    from docx.shared import Pt, RGBColor

    roster = load_payroll_roster()
    path = PAYROLL_OUT / "ALLOC108_PAYSLIP_CAPTURE_TEMPLATE.docx"
    d = docx.Document()
    head = d.add_paragraph()
    run = head.add_run("KoreNation | KORE COLLECTIVE")
    run.font.name = "Georgia"; run.font.size = Pt(18); run.font.bold = True
    run.font.color.rgb = RGBColor(0x16, 0x20, 0x1C)
    d.add_paragraph("ALLOC-108 payroll capture template - staff salary extract").runs[0].font.size = Pt(13)
    d.add_paragraph(
        f"Fill one row per employee ({len(roster)} records) when the live CRM payroll extract is bound. "
        "12-month gross/tax/net fields start blank by design - they bind to the extract, not to the "
        "recorded monthly nett. Do not enter estimated figures; the extract values are the only source.")
    cols = ["Employee ID", "Legal name", "National ID no", "Date of birth", "Income tax ref",
            "Jurisdiction", "Currency", "Gross (12m)", "Tax", "Net", "Rail",
            "Bank", "Branch code", "Account no", "Account holder", "Recorded nett ref"]
    table = d.add_table(rows=1, cols=len(cols))
    table.style = "Light Grid Accent 1"
    for i, c in enumerate(cols):
        table.rows[0].cells[i].text = c
    for emp in roster:
        row = table.add_row().cells
        row[0].text = emp["employeeId"]
        row[1].text = emp["legalName"]
        for col, key in [(2, "nationalId"), (3, "dateOfBirth"), (4, "incomeTaxRef")]:
            row[col].text = str(emp[key]) if emp.get(key) else ""
        row[5].text = emp["jurisdiction"]
        row[6].text = emp["currency"]
        row[10].text = emp["rail"]
        for col, key in [(11, "bankName"), (12, "branchCode"), (13, "accountNumber"), (14, "accountHolder")]:
            row[col].text = str(emp[key]) if emp.get(key) else ""
        row[15].text = (emp["septNetPay"] or
                        (f"{emp['currency']} {emp['nett']:,.2f}" if emp.get("nett") is not None else ""))
    d.add_paragraph()
    d.add_paragraph("Extract bound by (name/signature): ____________________    Date: ____________    "
                    "CRM extract reference: ____________________")
    d.save(path)
    return path


# ---------------------------------------------------------------------------
# Editorial markdown copies
# ---------------------------------------------------------------------------

def write_editorial(register: dict, paths: list[Path]) -> Path:
    md = OUT / "CSRB_ALLOCATION_LETTERS.md"
    lines = [
        "# CSRB provisioned allocations - letter set",
        "",
        f"Date: {DOC_DATE} | Register: config/blockchain/csrb-allocation-register.v1.json",
        f"Seal: SHA-256 `{register['seal']['sha256']}` ({register['seal']['status']})",
        "",
        "Generated documents:",
        "",
    ]
    for p in paths:
        lines.append(f"- `{p.name}`")
    lines += [
        "",
        "Status note: all documents are award notifications against the sealed register. "
        "No disbursement is represented as completed; provision executes post-ceremony via "
        "RB-CSRB-DISBURSEMENT-001.",
    ]
    md.write_text("\n".join(lines), encoding="utf-8")
    return md


def build():
    brand.register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    loaded = load_register()
    register = loaded["register"]

    paths = [build_schedule(register, loaded["seal_ok"])]
    for grant in GRANTS:
        paths.append(build_grant_letter(register, grant))
    paths += build_remaining_letters(register)

    PAYROLL_OUT.mkdir(parents=True, exist_ok=True)
    payroll_paths = build_payslips(register) + [build_payslip_capture_docx()]
    pay_md = PAYROLL_OUT / "ALLOC108_PAYROLL_PACK.md"
    pay_md.write_text(
        "# ALLOC-108 payroll - pro-forma payslip pack\n\n"
        f"Date: {DOC_DATE}\n\n"
        "Pro-forma payslips for the payroll-roster allocation. All amount fields are PENDING - "
        "they bind to the live CRM payroll extract at execution. No pay is represented as made.\n\n"
        "Generated documents:\n\n"
        + "\n".join(f"- `{p.name}`" for p in payroll_paths) + "\n",
        encoding="utf-8",
    )

    md = write_editorial(register, paths)

    print(f"register seal verified ({loaded['seal_ok']})")
    for p in paths:
        print(f"letter: {p}")
    for p in payroll_paths:
        print(f"payroll: {p}")
    print(f"payroll editorial: {pay_md}")
    print(f"editorial: {md}")


if __name__ == "__main__":
    build()
