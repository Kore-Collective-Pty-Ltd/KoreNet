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

import brand
import build_investec_jv_binder as inv
import yaml
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

REPO = inv.REPO
OUT = Path(
    r"C:\Users\BryanMaiden\OneDrive - Kore Collective\Letters\csrb-allocations-2026-10-15-v1.21"
)
WIDTH, HEIGHT, MARGIN = inv.WIDTH, inv.HEIGHT, inv.MARGIN
NAVY, GREEN, FOREST, GOLD, INK, WHITE, PAPER = (
    inv.NAVY,
    inv.GREEN,
    inv.FOREST,
    inv.GOLD,
    inv.INK,
    inv.WHITE,
    inv.PAPER,
)

REGISTER = REPO / "config/blockchain/csrb-allocation-register.v1.json"
REGISTER_V11 = REPO / "config/blockchain/csrb-allocation-register.v1.1.json"
PAIRING_MANIFEST = REPO / "config/vaults/csrb-currency-vault-pairing.v1.yaml"
SIG_DIR = REPO / "assets/signatures"
SIG_GOVERNOR = SIG_DIR / "bw_maiden_signature.png"
SIG_INITIALS = SIG_DIR / "bw_initials.png"
DOC_DATE = "26 SEP 2026"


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


def load_register_v11() -> dict:
    """Sealed v1.1 amendment register - same canonical seal rule as v1.0."""
    reg = json.loads(REGISTER_V11.read_bytes())
    seal = reg.get("seal", {})
    expected = seal.get("sha256")
    if not expected or expected == "PENDING_COMPUTE":
        raise RuntimeError(
            "v1.1 amendment register is not sealed - refusing to issue letters"
        )
    unsigned = {k: v for k, v in reg.items() if k != "seal"}
    actual = hashlib.sha256(
        json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    if actual != expected:
        raise RuntimeError(
            f"v1.1 seal mismatch: declared {expected[:16]}…, content {actual[:16]}… — refusing to issue letters"
        )
    return reg


def _verify_layer_seal(doc: dict, name: str) -> str:
    """Canonical seal check for a sealed register/amendment layer."""
    seal = doc.get("seal", {})
    expected = seal.get("sha256")
    if not expected or expected == "PENDING_COMPUTE":
        raise RuntimeError(f"{name} is not sealed - refusing to issue letters")
    unsigned = {k: v for k, v in doc.items() if k != "seal"}
    actual = hashlib.sha256(
        json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    if actual != expected:
        raise RuntimeError(
            f"{name} seal mismatch: declared {expected[:16]}…, content {actual[:16]}… — refusing to issue letters"
        )
    return expected


def load_amendment_layers(base_seal: str) -> list[dict]:
    """All sealed csrb-allocation-register.v1.*-amendments.json layers in version
    order - same merge contract as Scripts/rb_csrb_disbursement_001.py: each layer
    must reference the base register seal via `amends`."""
    layers = []
    paths = sorted(
        REGISTER.parent.glob("csrb-allocation-register.v1.*-amendments.json"),
        key=lambda p: [int(x) for x in re.findall(r"\d+", p.name)[:2]],
    )
    for p in paths:
        doc = json.loads(p.read_bytes())
        _verify_layer_seal(doc, p.name)
        if doc.get("amends") != base_seal:
            raise RuntimeError(
                f"{p.name} does not reference the base register seal — refusing to issue letters"
            )
        doc["_layerName"] = p.name
        layers.append(doc)
    return layers


def effective_allocations(
    reg_v1: dict, reg_v11: dict, amend_layers: list[dict] | None = None
) -> list[dict]:
    """v1.0 allocations with v1.1 amendments/additions and all sealed
    v1.*-amendments layers applied (latest layer wins on ID collision)."""
    allocs = [dict(a) for a in reg_v1["allocations"]]
    by_id = {a["id"]: a for a in allocs}
    for rule in reg_v11.get("amendments", []):
        tag = "v1.1 " + str(rule.get("rule", "")).split(" - ")[0]
        for e in rule.get("entries", []):
            a = by_id.get(e.get("id"))
            if a is None:
                continue
            if e.get("currency"):
                a["currency"] = e["currency"]
            if isinstance(e.get("amount"), (int, float)):
                a["amount"] = str(int(e["amount"]))
            if e.get("amountEach") is not None:
                a["amount"] = str(int(e["amountEach"]))
                # Owner ruling: the stated amount goes to EACH person - issue one
                # letter per named individual instead of a joint letter.
                names = [
                    n.strip()
                    for n in re.split(r"\s+and\s+|\s*&\s*", str(a["beneficiary"]))
                    if n.strip()
                ]
                if (
                    len(names) > 1
                    and len(names[0].split()) == 1
                    and len(names[-1].split()) > 1
                ):
                    names[0] = f"{names[0]} {names[-1].split()[-1]}"  # shared surname
                a["letterNames"] = names
            a["amendedBy"] = tag
    for add in reg_v11.get("additions", []):
        a = dict(add)
        if isinstance(a.get("amount"), (int, float)):
            a["amount"] = str(int(a["amount"]))
        elif not a.get("amount") and a.get("totalEffectiveUSDT"):
            a["amount"] = str(int(a["totalEffectiveUSDT"]))
            a["currency"] = "USDT"
        a["purpose"] = a.get("purpose") or a.get("notes") or "v1.1 owner addition"
        a["v11Addition"] = True
        allocs.append(a)
    by_id = {a["id"]: a for a in allocs}
    for layer in amend_layers or []:
        tag = str(layer.get("amendmentVersion") or layer.get("_layerName"))
        for rem in layer.get("removals", []):
            rid = rem.get("id") if isinstance(rem, dict) else rem
            gone = by_id.pop(rid, None)
            if gone is not None:
                allocs[:] = [a for a in allocs if a["id"] != rid]
        for e in layer.get("amendments", []):
            if e.get("amendsAllocation") in by_id and e.get("field"):
                by_id[e["amendsAllocation"]][e["field"]] = e.get("value")
                by_id[e["amendsAllocation"]]["amendedBy"] = tag
        for e in layer.get("allocations", []):
            if not e.get("id"):
                continue
            a = by_id.get(e["id"])
            entry = dict(e)
            if isinstance(entry.get("amount"), (int, float)):
                entry["amount"] = str(int(entry["amount"]))
            if a is None:
                entry["purpose"] = (
                    entry.get("purpose")
                    or entry.get("notes")
                    or f"{tag} owner addition"
                )
                entry["v11Addition"] = True
                allocs.append(entry)
                by_id[entry["id"]] = entry
            else:
                a.update(entry)
                a["amendedBy"] = tag
    return allocs


def load_pairings() -> dict[str, dict]:
    """allocationId -> pairing leg from the sealed currency-vault pairing manifest."""
    if not PAIRING_MANIFEST.is_file():
        return {}
    doc = yaml.safe_load(PAIRING_MANIFEST.read_text(encoding="utf-8")) or {}
    return {
        p["allocationId"]: p for p in doc.get("pairings", []) if p.get("allocationId")
    }


PAIRINGS = load_pairings()


def _disbursement_block(
    doc: "LetterBinder", alloc: dict, top: float, footer: str = "CONFIDENTIAL"
) -> float:
    """Render the disbursement-instruction block for one allocation."""
    if top + 160 >= HEIGHT - 44:
        doc.start(
            "Disbursement instruction (continued)",
            category="Grant award notification",
            footer=footer,
        )
        top = 160
    pair = PAIRINGS.get(alloc["id"])
    top = (
        doc.text("Disbursement instruction", 48, top + 6, 13, FOREST, "Arial-Bold") + 10
    )
    if pair is None:
        return (
            doc.text(
                "- No vault pairing is recorded for this allocation in the sealed pairing "
                "manifest yet; the runbook skips this entry fail-closed until a receiving "
                "vault and route are bound.",
                60,
                top,
                11.5,
            )
            + 8
        )
    rtn = pair.get("rtn") or {}
    lines = [
        f"Receiving vault: {pair.get('vaultId', 'UNPAIRED')}   |   State: {pair.get('state', 'UNKNOWN')}",
        f"Route bank: {pair.get('bank', '-')}  (BIC {pair.get('bic', '-')})   |   Rail: {rtn.get('rail', '-')}   |   RTN node: {rtn.get('nodeId', 'UNROUTED')}",
        "Execution: governed runbook RB-CSRB-DISBURSEMENT-001 (EXECUTE_CSRB_ALLOCATION_REGISTER) - "
        "sealed-register + Block 07 genesis anchor + signed approval envelope required; "
        "unresolved entries are skipped fail-closed.",
    ]
    for line in lines:
        top = doc.text(f"- {line}", 60, top, 11.5) + 8
    return top


def register_amendment_suffix(register: dict) -> str:
    """Amendment chain suffix for citations, e.g. 'v1.1 + v1.7'.

    Populated from register['amendLayers'] (short tags such as 'v1.7');
    falls back to 'v1.1' for callers that do not attach layer info.
    """
    layers = register.get("amendLayers") or ["v1.1"]
    return " + ".join(str(x) for x in layers)


# ---------------------------------------------------------------------------
# Letterhead binder with a parameterised footer/status line
# ---------------------------------------------------------------------------


class LetterBinder(inv.Binder):
    """Same KoreNation letterhead; footer text is per-document, not hardcoded."""

    def start(
        self,
        title,
        category="Grant award notification",
        dark=False,
        footer="CONFIDENTIAL / AWARD NOTIFICATION / NOT BANK-ISSUED",
    ):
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
    1: "One",
    10: "Ten",
    20: "Twenty",
    50: "Fifty",
    100: "One Hundred",
    150: "One Hundred and Fifty",
    200: "Two Hundred",
    400: "Four Hundred",
    500: "Five Hundred",
    660: "Six Hundred and Sixty",
    215: "Two Hundred and Fifteen",
}


def _scaled_words(numeric: int) -> str | None:
    """Return words for clean round amounts, else None."""
    for scale, unit in (
        (1_000_000_000_000, "Trillion"),
        (1_000_000_000, "Billion"),
        (1_000_000, "Million"),
    ):
        if numeric % scale == 0:
            head = numeric // scale
            if unit == "Billion" and head in _WORD_BILLIONS:
                return f"{_WORD_BILLIONS[head]} {unit}"
            if unit == "Trillion" and head in (1, 2, 3, 5, 10, 12, 15, 50, 150):
                words = {
                    1: "One",
                    2: "Two",
                    3: "Three",
                    5: "Five",
                    10: "Ten",
                    12: "Twelve",
                    15: "Fifteen",
                    50: "Fifty",
                    150: "One Hundred and Fifty",
                }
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
    m = re.match(r"USD declared, paid (\w+) as koregrants", currency)
    if m:
        return f"USD {pretty} (paid {m.group(1)} as koregrants)"
    if currency == "USD declared, paid USD":
        return f"USD {pretty} (koregrants)"
    if currency == "USD declared, paid local as koregrants":
        return f"USD {pretty} (paid local currency as koregrants)"
    if len(currency) > 30:  # prose currencies (SPLIT splits, settled-leg notes)
        return pretty if "USDT" not in currency else currency
    return f"{currency} {pretty}"


_CURRENCY_WORDS = {
    "USD": "US Dollars",
    "EUR": "Euro",
    "ZAR": "South African Rand",
    "GBP": "Pounds Sterling",
    "EUR paid as ZAR": "Euro (settled in Rand)",
    "PENDING": "(currency pending)",
}


def amount_words(allocation: dict) -> str:
    amount = str(allocation.get("amount", ""))
    currency = str(allocation.get("currency", ""))
    if not amount.replace(",", "").isdigit():
        return f"{amount} {currency}".strip()
    numeric = int(amount.replace(",", ""))
    words = _scaled_words(numeric) or f"{numeric:,}"
    if currency.startswith("USD declared"):
        currency = "USD"
    if currency.startswith("SPLIT"):
        return currency
    if len(currency) > 30:
        return f"{words} Units (see register for denomination)"
    return f"{words} {_CURRENCY_WORDS.get(currency, currency)}"


# ---------------------------------------------------------------------------
# 1. Disbursement schedule covering all provisioned allocations
# ---------------------------------------------------------------------------


def build_schedule(register: dict, seal_mode: str) -> Path:
    path = OUT / "CSRB_PROVISIONED_ALLOCATIONS_SCHEDULE.pdf"
    allocations = register["allocations"]
    seal = register["seal"]

    doc = LetterBinder(path)
    doc.canvas.setTitle(
        "KoreNation | CSRB Provisioned Allocations - Disbursement Schedule"
    )
    doc.canvas.setAuthor(
        "KoreNation / Commonwealth Sovereign Reserve Bank - schedule of provisioned allocations"
    )

    # --- Cover letter page -------------------------------------------------
    doc.start(
        "Provisioned allocations -\ndisbursement schedule",
        category="CSRB Master Vault / Sealed Registers v1.0 + v1.1",
        footer="CONFIDENTIAL / SCHEDULE OF PROVISIONED ALLOCATIONS / NOT BANK-ISSUED",
    )
    top = doc.text("To all receiving beneficiaries,", 48, 200, 15, NAVY, "Georgia") + 22
    intro = [
        "This letter records the provisioned allocations declared under the Commonwealth Sovereign Reserve Bank (CSRB), under Kore Society, drawn on the KCSA Master Vault (Omega777 Sovereign class, custodian bank: Standard Bank). The complete schedule of provisioned allocations follows on the subsequent pages.",
        "The schedule reproduces the effective register view: sealed v1.0 with sealed v1.1 owner amendments and additions applied - "
        f"{len(allocations)} allocations. Seals SHA-256 {seal['sha256']} ({seal['status']}).",
        "These allocations are provisioned: they are declared and sealed, and are not yet disbursed. Under the register's governance terms, no allocation becomes payable until its currency, source pool, receiving vault or wallet pairing, KYC evidence where applicable, and the owner's signature are bound. Provisioning executes post-ceremony through the governed disbursement runbook (RB-CSRB-DISBURSEMENT-001).",
        "Entries shown as PENDING carry a declared amount with currency to be confirmed at finalization. Under v1.1 owner rules: countries and kingdoms are declared in USD and paid in the recipient's local currency as koregrants; AFRA/ACB/UAK/KoreNation are EUR-denominated; individuals default to ZAR unless owner-named; multi-beneficiary awards pay per person; EUR-denominated entries marked 'ZAR-settled' pay out in Rand at the declared FX basis.",
    ]
    for paragraph in intro:
        top = doc.text(paragraph, 48, top, 12.5) + 16
    doc.text(
        "Issued for the record by\nKoreNation Sovereign Banking / Commonwealth Sovereign Reserve Bank\n"
        "For authorised signatory review; no signature is represented here.",
        48,
        top + 4,
        12,
        FOREST,
    )

    # --- Schedule pages ----------------------------------------------------
    header_h, row_h = 26, 24
    top_start, bottom_limit = 150, HEIGHT - 60
    cols = [
        (48, "ID"),
        (118, "Beneficiary"),
        (400, "Allocation"),
        (560, "Purpose / notes"),
    ]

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
            doc.start(
                "Provisioned allocations - schedule (continued)",
                category="CSRB Master Vault / Sealed Registers v1.0 + v1.1",
                footer="CONFIDENTIAL / SCHEDULE OF PROVISIONED ALLOCATIONS / NOT BANK-ISSUED",
            )
            top = schedule_header()
        fill = WHITE if row_index % 2 == 0 else PAPER
        doc.canvas.setFillColor(HexColor(fill))
        doc.canvas.rect(48, HEIGHT - top - row_h, 754, row_h, fill=1, stroke=0)
        doc.text(alloc["id"], 52, top + 6, 8, FOREST, "Arial-Bold", 62)
        beneficiary = str(alloc["beneficiary"])
        doc.text(
            beneficiary if len(beneficiary) <= 78 else beneficiary[:75] + "...",
            122,
            top + 6,
            8,
            INK,
            "Arial",
            270,
        )
        doc.text(format_amount(alloc), 404, top + 6, 8, NAVY, "Arial", 150)
        note = str(
            alloc.get("purpose") or alloc.get("notes") or alloc.get("instrument") or ""
        )
        doc.text(
            note if len(note) <= 55 else note[:52] + "...",
            564,
            top + 6,
            7,
            FOREST,
            "Arial",
            232,
        )
        top += row_h
        row_index += 1

    # --- Closing page: unresolved items from the register -----------------
    doc.start(
        "Conditions and open items",
        category="CSRB Master Vault / Sealed Registers v1.0 + v1.1",
        footer="CONFIDENTIAL / SCHEDULE OF PROVISIONED ALLOCATIONS / NOT BANK-ISSUED",
    )
    top = (
        doc.text(
            "The register records the following open items, which must be resolved before the affected "
            "allocations become payable:",
            48,
            160,
            12.5,
        )
        + 14
    )
    for item in register.get("unresolved", []):
        top = doc.text(f"- {item}", 60, top, 11) + 8
    top += 10
    doc.text(
        "Governance note recorded in the register: this register is a declaration of intent. No allocation "
        "is executable until per-entry currency, source pool, receiving identifier, KYC evidence where "
        "applicable and owner signature are bound. Provision runs post-ceremony through governed runbooks.",
        48,
        top,
        11.5,
        FOREST,
    )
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
            "Global; the owner has ruled its denomination EUR under register v1.1.",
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
            "Owner ruling under register v1.1: Maldives Development Bank is treated as a bank entity "
            "(institution) - the award is denominated USD, not the country-koregrants pattern.",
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
            "Denomination corrected to EUR by sealed amendment v1.7; receiving vault "
            "CSRB-EUR-ALLOC-033, paired wallet ABNANL2A-PAIRED-ALLOC-033 (ABN AMRO Bank N.V., BIC ABNANL2A).",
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
        "conditions": [
            "Owner ruling under register v1.1: the award is declared in USD and paid in the local "
            "currency (ZAR) as koregrants.",
        ],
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
        allocs = [
            next(a for a in register["allocations"] if a["id"] == i)
            for i in grant["alloc_ids"]
        ]
    else:
        allocs = [
            next(a for a in register["allocations"] if a["id"] == grant["alloc_id"])
        ]
    alloc = allocs[0]
    refs = " + ".join(a["id"] for a in allocs)
    letter_name = grant.get("letterBeneficiary") or alloc["beneficiary"]
    path = OUT / grant["file"]

    doc = LetterBinder(path)
    doc.canvas.setTitle(f"KoreNation | Grant Award {refs} | {alloc['beneficiary']}")
    doc.canvas.setAuthor(
        "KoreNation / Commonwealth Sovereign Reserve Bank - grant award notification"
    )

    doc.start(
        grant["title"],
        category="Grant award notification",
        footer=f"CONFIDENTIAL / AWARD {refs} / PROVISIONED - NOT YET DISBURSED",
    )

    top = doc.text(f"To {grant['recipient']},", 48, 195, 15, NAVY, "Georgia") + 10
    top = (
        doc.text(
            f"Award reference: {refs}   |   Registers: CSRB Allocation Register v1.0 (SEALED) "
            f"as amended by {register_amendment_suffix(register)} (SEALED)",
            48,
            top + 6,
            10,
            FOREST,
            "Arial-Bold",
        )
        + 20
    )

    if grant.get("multi"):
        awards = "; ".join(f"{a['id']}: {format_amount(a)}" for a in allocs)
        body = [
            f"The Commonwealth Sovereign Reserve Bank (CSRB), under Kore Society, is pleased to confirm that grant awards have been "
            f"provisioned in favour of {letter_name}, for the purpose of {grant['subject']}: {awards}.",
            f"These awards are recorded in the sealed CSRB Allocation Register v1.0, as amended by sealed Register {register_amendment_suffix(register)}, under the references shown above, drawn on the "
            "KCSA Master Vault (Omega777 Sovereign class, custodian bank: Standard Bank). The awards are provisioned: they are "
            "declared and sealed, and are not yet disbursed.",
        ]
    else:
        body = [
            f"The Commonwealth Sovereign Reserve Bank (CSRB), under Kore Society, is pleased to confirm that a grant award of {amount_words(alloc)} "
            f"({format_amount(alloc)}) has been provisioned in favour of {letter_name}, for the purpose of {grant['subject']}.",
            f"This award is recorded in the sealed CSRB Allocation Register v1.0, as amended by sealed Register {register_amendment_suffix(register)}, under the reference shown above, drawn on the KCSA Master "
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
        if top + 40 >= HEIGHT - 44:
            doc.start(
                "Conditions of award (continued)",
                category="Grant award notification",
                footer=f"CONFIDENTIAL / AWARD {refs} / PROVISIONED - NOT YET DISBURSED",
            )
            top = 160
        top = doc.text(f"- {condition}", 60, top, 11.5) + 8

    for a in allocs:
        if len(allocs) > 1:
            top = doc.text(
                f"{a['id']} - {a['beneficiary']} ({format_amount(a)})",
                48,
                top + 6,
                11.5,
                NAVY,
                "Arial-Bold",
            )
        top = _disbursement_block(
            doc,
            a,
            top,
            footer=f"CONFIDENTIAL / AWARD {refs} / PROVISIONED - NOT YET DISBURSED",
        )

    if top + 100 >= HEIGHT - 44:
        doc.start(
            "Grant award notification (continued)",
            category="Grant award notification",
            footer=f"CONFIDENTIAL / AWARD {refs} / PROVISIONED - NOT YET DISBURSED",
        )
        top = 160
    top += 8
    doc.text(
        "We look forward to completing the receiving arrangements with you.\n\nRespectfully,\n"
        "KoreNation Sovereign Banking / Commonwealth Sovereign Reserve Bank\n"
        "For authorised signatory review; no signature is represented here.",
        48,
        top,
        12,
        FOREST,
    )
    certificate_page(doc, allocs, refs, letter_name, register)
    doc.canvas.save()
    return path


# ---------------------------------------------------------------------------
# Sovereign Certificate of Grant (designer level) - appended to every letter
# ---------------------------------------------------------------------------


def _sig_image(canvas, path: Path, cx: float, top: float, width: float) -> None:
    if not path.is_file():
        return
    from PIL import Image

    with Image.open(path) as im:
        h = width * (im.height / im.width)
    canvas.drawImage(
        ImageReader(str(path)), cx - width / 2, HEIGHT - top - h, width, h, mask="auto"
    )


def _cline(canvas, value: str, top: float, size: float, color: str, font: str) -> float:
    """Centred line; shrinks/wraps if the value exceeds the frame."""
    w = stringWidth(value, font, size)
    if w <= 700:
        canvas.setFont(font, size)
        canvas.setFillColor(HexColor(color))
        canvas.drawCentredString(WIDTH / 2, HEIGHT - top, value)
        return top + size * 1.35
    mid = len(value) // 2
    split = value.rfind(" ", 0, mid + 20)
    return _cline(
        canvas,
        value[split + 1 :],
        _cline(canvas, value[:split], top, size, color, font),
        size,
        color,
        font,
    )


def certificate_page(
    doc: "LetterBinder",
    allocs: list[dict],
    refs: str,
    letter_name: str | None = None,
    register: dict | None = None,
) -> None:
    alloc = allocs[0]
    cert_name = letter_name or str(alloc["beneficiary"])
    c = doc.canvas
    if doc.page:
        c.showPage()
    doc.page += 1
    doc.contents.append((doc.page, f"Certificate of Grant - {refs}"))

    c.setFillColor(HexColor(PAPER))
    c.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)
    c.setStrokeColor(HexColor(GOLD))
    c.setLineWidth(4)
    c.rect(22, 22, WIDTH - 44, HEIGHT - 44, fill=0, stroke=1)
    c.setStrokeColor(HexColor(NAVY))
    c.setLineWidth(1.5)
    c.rect(32, 32, WIDTH - 64, HEIGHT - 64, fill=0, stroke=1)
    # corner diamonds
    c.setFillColor(HexColor(GOLD))
    for cx, cy in (
        (32, 32),
        (WIDTH - 32, 32),
        (32, HEIGHT - 32),
        (WIDTH - 32, HEIGHT - 32),
    ):
        c.saveState()
        c.translate(cx, cy)
        c.rotate(45)
        c.rect(-5, -5, 10, 10, fill=1, stroke=0)
        c.restoreState()

    doc.mark("crest", WIDTH / 2 - 45, 55, 90, 90)
    top = 165
    top = _cline(c, "KORENATION", top, 13, FOREST, "Georgia")
    top = _cline(
        c,
        "COMMONWEALTH SOVEREIGN RESERVE BANK  ·  KORE SOCIETY",
        top + 2,
        10,
        FOREST,
        "Arial-Bold",
    )
    top += 24
    top = _cline(c, "CERTIFICATE OF GRANT", top, 36, NAVY, "Georgia")
    top = _cline(
        c,
        "S O V E R E I G N   G R A N T   ·   D E S I G N E R   L E V E L   I S S U E",
        top + 4,
        9,
        GOLD,
        "Arial-Bold",
    )
    c.setStrokeColor(HexColor(GOLD))
    c.setLineWidth(1)
    c.line(180, HEIGHT - (top + 8), WIDTH - 180, HEIGHT - (top + 8))
    top += 34

    top = _cline(
        c,
        "This is to certify that a grant award has been provisioned in favour of",
        top,
        12.5,
        INK,
        "Georgia",
    )
    top += 8
    top = _cline(c, cert_name, top, 26, NAVY, "Georgia")
    top += 6
    top = _cline(c, "in the amount of", top, 12, INK, "Georgia")
    top = _cline(c, amount_words(alloc).upper(), top + 2, 17, FOREST, "Georgia")
    top = _cline(c, format_amount(alloc), top + 2, 13, INK, "Arial-Bold")
    top += 16
    top = _cline(c, f"Award reference: {refs}", top, 11, FOREST, "Arial-Bold")
    top = _cline(
        c,
        f"Recorded in the sealed CSRB Allocation Register v1.0 as amended by sealed Register {register_amendment_suffix(register or {})},",
        top + 4,
        10.5,
        INK,
        "Arial",
    )
    top = _cline(
        c,
        "drawn on the KCSA Master Vault (Omega777 Sovereign class, custodian bank: Standard Bank).",
        top + 2,
        10.5,
        INK,
        "Arial",
    )
    pair = PAIRINGS.get(alloc["id"]) if alloc.get("id") else None
    if pair:
        rtn = pair.get("rtn") or {}
        top = _cline(
            c,
            f"Receiving vault: {pair.get('vaultId')}  ·  route {pair.get('bank')} (BIC {pair.get('bic')})",
            top + 4,
            9.5,
            NAVY,
            "Arial-Bold",
        )
        top = _cline(
            c,
            f"Rail {rtn.get('rail', '-')} via RTN node {rtn.get('nodeId', 'UNROUTED')}  ·  state {pair.get('state', '-')}",
            top + 1,
            9,
            FOREST,
            "Arial",
        )
    top = _cline(
        c,
        "Provisioned - not yet disbursed. Payable on binding of receiving identifier, source pool,",
        top + 10,
        9.5,
        FOREST,
        "Arial",
    )
    top = _cline(
        c,
        "KYC evidence where applicable and owner signature; provision via RB-CSRB-DISBURSEMENT-001.",
        top + 1,
        9.5,
        FOREST,
        "Arial",
    )

    # signature block: Governor (owner signature) + attestation (Benjii signature)
    sig_y = 200  # bottom-up coordinate -> ~650pt from top
    _sig_image(c, SIG_GOVERNOR, 230, HEIGHT - sig_y - 62, 190)
    _sig_image(
        c, SIG_DIR / "general_benjii_signature.png", 620, HEIGHT - sig_y - 62, 170
    )
    c.setStrokeColor(HexColor(INK))
    c.setLineWidth(0.8)
    c.line(110, sig_y, 350, sig_y)
    c.line(500, sig_y, 740, sig_y)
    c.setFont("Arial-Bold", 10)
    c.setFillColor(HexColor(NAVY))
    c.drawCentredString(230, sig_y - 14, "Bryan Wayne Maiden")
    c.drawCentredString(620, sig_y - 14, "General Benjii")
    c.setFont("Arial", 9)
    c.setFillColor(HexColor(FOREST))
    c.drawCentredString(
        230, sig_y - 27, "Governor of the Treasury - Primary Authorizer"
    )
    c.drawCentredString(620, sig_y - 27, "Attesting Officer - Kore Society")

    # serial + initials + seal (bottom band)
    c.setFont("Arial", 8.5)
    c.setFillColor(HexColor(FOREST))
    c.drawString(48, 128, f"Certificate no: CERT-{refs.replace(' + ', '-')}")
    c.drawString(
        48,
        116,
        f"Issued {DOC_DATE} under sealed register chain v1.0 + {register_amendment_suffix(register or {})}",
    )
    _sig_image(c, SIG_INITIALS, 240, HEIGHT - 110, 46)
    doc.mark("seal", WIDTH - 118, HEIGHT - 128, 64, 64)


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
            "under the register's v1.1 currency rules (individuals ZAR; named individuals per owner direction; "
            "countries/kingdoms USD-declared paid local as koregrants; other entities USD unless named; "
            "US companies USD; Canadian CAD)."
        )
    elif currency == "EUR paid as ZAR":
        conds.append(
            "The award is EUR-denominated and settles in South African Rand at the declared FX basis."
        )
    elif currency.startswith("USD declared, paid"):
        conds.append(
            f"Owner ruling under register v1.1: the award is declared in USD and paid in the recipient's "
            f"local currency as koregrants ({currency})."
        )
    elif str(alloc.get("amendedBy", "")):
        conds.append(
            f"This entry was amended by sealed register layer {alloc['amendedBy']}; the denomination "
            "shown is the amended value."
        )
    if not amount.replace(",", "").isdigit():
        conds.append(
            f'The award amount is recorded in the register as "{amount}"; it binds to a figure at '
            "execution and is not a fixed declared amount."
        )
    if alloc.get("kyc"):
        conds.append(f"KYC requirement recorded in the register: {alloc['kyc']}.")
    if alloc.get("vault"):
        conds.append(
            f"The register provisions this award into a dedicated vault: {alloc['vault']}."
        )
    if alloc.get("structure"):
        conds.append(f"Structure per the register: {alloc['structure']}.")
    if alloc.get("programme"):
        conds.append(f"Programme designation per the register: {alloc['programme']}.")
    if alloc.get("settleModel"):
        conds.append(f"Settlement model per the register: {alloc['settleModel']}.")
    if alloc.get("settleLocal"):
        conds.append(
            f"The award is declared as shown and settles in {alloc['settleLocal']} locally."
        )
    if alloc.get("destinationBank"):
        conds.append(
            f"Destination bank recorded in the register: {alloc['destinationBank']}."
        )
    if alloc.get("vaultLegs"):
        legs = "; ".join(
            f"{leg['chain']}: {leg.get('amount') and format_amount({'amount': str(leg['amount']), 'currency': leg.get('currency','')}) or 'address only'}"
            for leg in alloc["vaultLegs"]
        )
        conds.append(
            f"Multi-chain vault legs per register v1.1: {legs}. "
            f"Wallet spec: {alloc.get('walletSpec', 'on file')} ({alloc.get('walletId', '')}). "
            "Addresses bind at keygen -> Key Vault before execution."
        )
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
        for name in alloc.get("letterNames") or [beneficiary]:
            short = name if len(name) <= 45 else name[:42] + "..."
            grant = {
                "alloc_id": alloc["id"],
                "file": f"grant-letters/GRANT_AWARD_LETTER_{alloc['id']}_{_slug(name)}.pdf",
                "title": f"Grant award notification -\n{short}",
                "recipient": f"the beneficiary of record - {name}",
                "subject": str(
                    alloc.get("purpose")
                    or "provisioned allocation under the CSRB register"
                ),
                "conditions": auto_conditions(alloc, unresolved),
                "letterBeneficiary": name,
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
PAYROLL_SCHEDULE = (
    REPO / "artifacts/payroll-onboarding/2026-06_full_payrun/full_payrun_schedule.json"
)
PAYSLIP_MANIFEST_0926 = REPO / "artifacts/payroll_payslips/2026-09/manifest.json"
PAYROLL_ROSTER_ENRICHED = (
    REPO / "artifacts/payroll_payslips/2026-09/roster-enriched.json"
)
PAYROLL_OUT = Path(
    r"C:\Users\BryanMaiden\OneDrive - Kore Collective\Letters\csrb-allocations-2026-10-15-v1.21\payroll-alloc-108"
)


def build_certificates(register: dict) -> list[Path]:
    """Standalone CERTIFICATE_OF_GRANT PDF per allocation, in certificates/."""
    out_dir = OUT / "certificates"
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for alloc in register["allocations"]:
        if MERGED_RE.match(str(alloc.get("amount", ""))):
            continue
        for name in alloc.get("letterNames") or [str(alloc["beneficiary"])]:
            path = out_dir / f"CERTIFICATE_OF_GRANT_{alloc['id']}_{_slug(name)}.pdf"
            doc = LetterBinder(path)
            doc.canvas.setTitle(
                f"KoreNation | Certificate of Grant {alloc['id']} | {name}"
            )
            doc.canvas.setAuthor(
                "KoreNation / Commonwealth Sovereign Reserve Bank - certificate of grant"
            )
            certificate_page(doc, [alloc], alloc["id"], name, register)
            doc.canvas.save()
            paths.append(path)
    return paths


def load_payroll_roster() -> list[dict]:
    """Full CRM payroll roster: the enriched export of crm_payroll_employees
    (take-on form fields included) merged with the treaty manifest (sovereign
    IDs + tax jurisdiction), the 2026-06 payrun schedule (reference nett +
    rail) and the 2026-09 payslip run (recorded net pay) where IDs match."""
    treaty = {
        e["employeeId"]: e
        for e in json.loads(PAYROLL_MANIFEST.read_text(encoding="utf-8"))["employees"]
    }
    schedule = {
        e["beneficiaryId"]: e
        for e in json.loads(PAYROLL_SCHEDULE.read_text(encoding="utf-8"))["employees"]
    }
    sept = {
        e["employee_id"]: e
        for e in json.loads(PAYSLIP_MANIFEST_0926.read_text(encoding="utf-8"))[
            "generated"
        ]
    }
    if PAYROLL_ROSTER_ENRICHED.is_file():
        enriched = json.loads(PAYROLL_ROSTER_ENRICHED.read_text(encoding="utf-8"))[
            "employees"
        ]
    else:
        # CRM enriched export not present - fall back to the 2026-09 payslip
        # manifest (id, name, amounts) with take-on fields left blank.
        enriched = [
            {
                "employee_id": e["employee_id"],
                "full_name": e["full_name"],
                "currency": (
                    (e.get("gross") or "").split()[-1] if e.get("gross") else None
                ),
            }
            for e in sept.values()
        ] or list(sept.values())
    roster = []
    for crm in enriched:
        eid = crm["employee_id"]
        t = treaty.get(eid, {})
        s = schedule.get(eid, {})
        sp = sept.get(eid, {})
        roster.append(
            {
                "employeeId": eid,
                "legalName": crm["full_name"],
                "sovereignId": t.get("sovereignId", ""),
                "jurisdiction": t.get("jurisdiction") or s.get("country") or "PENDING",
                "currency": crm.get("currency")
                or s.get("currency")
                or (sp.get("gross") or "").split()[-1],
                "nett": s.get("nett"),
                "rail": s.get("rail", ""),
                "septNetPay": sp.get("net_pay"),
                # take-on form fields (populated where captured; NULL stays blank)
                "surname": crm.get("surname"),
                "firstNames": crm.get("first_names"),
                "otherNames": crm.get("other_names"),
                "title": crm.get("title"),
                "dateOfBirth": crm.get("date_of_birth"),
                "nationalId": crm.get("national_id_number"),
                "postalAddress": crm.get("postal_address"),
                "postalCode": crm.get("postal_code"),
                "physicalAddress": crm.get("physical_address"),
                "homeTel": crm.get("home_tel"),
                "cellPhone": crm.get("cell_phone"),
                "incomeTaxRef": crm.get("income_tax_ref_no"),
                "revenueOffice": crm.get("revenue_office"),
                "uifCardReceived": crm.get("uif_card_received"),
                "uifCardNo": crm.get("uif_card_no"),
                "educationLevel": crm.get("education_level"),
                "dependentsCount": crm.get("dependents_count"),
                "maritalStatus": crm.get("marital_status"),
                "spouseName": crm.get("spouse_name"),
                "spouseCell": crm.get("spouse_cell"),
                "spouseEmployer": crm.get("spouse_employer"),
                "spouseTel": crm.get("spouse_tel"),
                "nextOfKinName": crm.get("next_of_kin_name"),
                "nextOfKinTel": crm.get("next_of_kin_tel"),
                "nextOfKinRelationship": crm.get("next_of_kin_relationship"),
                "site": crm.get("site"),
                "contractType": crm.get("contract_type"),
                "dateEngaged": crm.get("date_engaged"),
                "employeeCode": crm.get("employee_code"),
                "position": crm.get("position"),
                "department": crm.get("department"),
                "bankName": crm.get("bank_name"),
                "branchName": crm.get("branch_name"),
                "branchCode": crm.get("branch_code"),
                "accountHolder": crm.get("beneficial_holder"),
                "accountNumber": crm.get("account_number"),
                "accountType": crm.get("account_type"),
                "swiftBic": crm.get("swift_bic"),
                "iban": crm.get("iban"),
                "email": crm.get("email"),
                "kycStatus": crm.get("kyc_status"),
                "screenedAt": crm.get("screened_at"),
            }
        )
    return roster


def build_payslips(register: dict) -> list[Path]:
    roster = load_payroll_roster()
    alloc = next(a for a in register["allocations"] if a["id"] == "ALLOC-108")
    path = PAYROLL_OUT / "ALLOC108_PROVISIONED_PAYSLIPS.pdf"

    doc = LetterBinder(path)
    doc.canvas.setTitle(
        "KoreNation | ALLOC-108 Payroll - Provisioned Pro-Forma Payslips"
    )
    doc.canvas.setAuthor(
        "KoreNation / Commonwealth Sovereign Reserve Bank - pro-forma payslips"
    )

    # Cover page
    doc.start(
        "ALLOC-108 payroll -\npro-forma payslip pack",
        category="Payroll allocation / pro-forma",
        footer="CONFIDENTIAL / PRO-FORMA PAYSLIPS / PROVISIONED - NOT PAID",
    )
    top = (
        doc.text(
            "Payroll allocation ALLOC-108 - staff salaries",
            48,
            195,
            15,
            NAVY,
            "Georgia",
        )
        + 18
    )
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
    doc.text(
        "Issued for the record by\nKoreNation Sovereign Banking / Commonwealth Sovereign Reserve Bank\n"
        "For authorised signatory review; no signature is represented here.",
        48,
        top + 4,
        12,
        FOREST,
    )

    # One payslip per employee
    for emp in roster:
        name = emp["legalName"]
        doc.start(
            f"Pro-forma payslip - {name}",
            category="ALLOC-108 payroll / pro-forma",
            footer="PRO-FORMA PAYSLIP / PROVISIONED - NOT PAID",
        )
        top = (
            205 if len(name) > 26 else 170
        )  # long names wrap the 30pt title to a second line
        identity = [
            ("Employee", name),
            ("Employee ID", emp["employeeId"]),
            ("Sovereign ID", emp["sovereignId"] or "PENDING - treaty manifest"),
            ("Tax jurisdiction", emp["jurisdiction"]),
        ]
        # take-on form fields - rendered only where captured on the employee
        for label, key in [
            ("National ID no", "nationalId"),
            ("Date of birth", "dateOfBirth"),
            ("Income tax ref", "incomeTaxRef"),
            ("Education", "educationLevel"),
            ("Cell phone", "cellPhone"),
            ("Email", "email"),
            ("Physical address", "physicalAddress"),
        ]:
            if emp.get(key):
                identity.append((label, emp[key]))
        bank_bits = " / ".join(
            b
            for b in [
                emp.get("bankName"),
                f"branch {emp['branchCode']}" if emp.get("branchCode") else None,
                f"acct {emp['accountNumber']}" if emp.get("accountNumber") else None,
                (
                    f"holder: {emp['accountHolder']}"
                    if emp.get("accountHolder") and emp["accountHolder"] != name
                    else None
                ),
            ]
            if b
        )
        if bank_bits:
            identity.append(("Bank", bank_bits))
        identity.append(
            (
                "Screening",
                f"{emp.get('kycStatus') or 'PENDING'}"
                + (
                    f" (screened {str(emp['screenedAt'])[:10]})"
                    if emp.get("screenedAt")
                    else ""
                ),
            )
        )
        for label, value in identity:
            doc.text(label.upper(), 48, top, 9, FOREST, "Arial-Bold")
            top = max(
                doc.text(str(value), 220, top, 11.5, INK, "Arial", 400) + 8, top + 22
            )
        top += 12
        doc.canvas.setFillColor(HexColor(NAVY))
        doc.canvas.rect(48, HEIGHT - top - 22, 754, 22, fill=1, stroke=0)
        for left, label in [(52, "EARNINGS / DEDUCTIONS"), (560, "AMOUNT")]:
            doc.text(label, left, top + 7, 8, WHITE, "Arial-Bold")
        top += 26
        if emp.get("septNetPay"):
            nett_line = (
                f"{emp['septNetPay']} (2026-09 recorded net pay, reference only)"
            )
        elif emp.get("nett") is not None:
            nett_line = f"{emp['currency']} {emp['nett']:,.2f} (2026-06 recorded nett, reference only)"
        else:
            nett_line = "PENDING - binds to CRM payroll extract"
        for line, amt in [
            (
                "Base salary - 12 months per CRM roster",
                "PENDING - binds to CRM payroll extract",
            ),
            (
                f"Applicable tax - {emp['jurisdiction']} per-employee jurisdiction",
                "PENDING - binds to CRM payroll extract",
            ),
            (
                f"Net pay - via {emp['rail']}" if emp.get("rail") else "Net pay",
                nett_line,
            ),
        ]:
            doc.canvas.setFillColor(HexColor(PAPER))
            doc.canvas.rect(48, HEIGHT - top - 20, 754, 20, fill=1, stroke=0)
            doc.text(line, 52, top + 6, 10, INK, "Arial", 480)
            doc.text(amt, 560, top + 6, 9, FOREST, "Arial-Bold", 240)
            top += 24
        top += 14
        doc.text(
            "Register reference ALLOC-108. This is a pro-forma payslip: the 12-month amounts bind when "
            "the CRM payroll extract is bound at execution. The reference figure is a recorded "
            "monthly amount, not the ALLOC-108 computation. No pay is represented as made.",
            48,
            top,
            10.5,
            FOREST,
        )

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
    run.font.name = "Georgia"
    run.font.size = Pt(18)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0x16, 0x20, 0x1C)
    d.add_paragraph("ALLOC-108 payroll capture template - staff salary extract").runs[
        0
    ].font.size = Pt(13)
    d.add_paragraph(
        f"Fill one row per employee ({len(roster)} records) when the live CRM payroll extract is bound. "
        "12-month gross/tax/net fields start blank by design - they bind to the extract, not to the "
        "recorded monthly nett. Do not enter estimated figures; the extract values are the only source."
    )
    cols = [
        "Employee ID",
        "Legal name",
        "National ID no",
        "Date of birth",
        "Income tax ref",
        "Jurisdiction",
        "Currency",
        "Gross (12m)",
        "Tax",
        "Net",
        "Rail",
        "Bank",
        "Branch code",
        "Account no",
        "Account holder",
        "Recorded nett ref",
    ]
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
        for col, key in [
            (11, "bankName"),
            (12, "branchCode"),
            (13, "accountNumber"),
            (14, "accountHolder"),
        ]:
            row[col].text = str(emp[key]) if emp.get(key) else ""
        row[15].text = emp["septNetPay"] or (
            f"{emp['currency']} {emp['nett']:,.2f}"
            if emp.get("nett") is not None
            else ""
        )
    d.add_paragraph()
    d.add_paragraph(
        "Extract bound by (name/signature): ____________________    Date: ____________    "
        "CRM extract reference: ____________________"
    )
    d.save(path)
    return path


# ---------------------------------------------------------------------------
# Combined grants + payslips summary (single PDF)
# ---------------------------------------------------------------------------


def _currency_bucket(currency: str) -> str:
    c = str(currency)
    if c.startswith("USD"):
        return "USD"
    if c.startswith("EUR"):
        return "EUR"
    if c in ("ZAR", "GBP", "CAD", "KUSDv2", "USDT"):
        return c
    if c.startswith("SPLIT"):
        return "SPLIT (USD+USDT)"
    if c in ("PENDING", "PORTFOLIO", "n/a", ""):
        return "PENDING/non-numeric"
    return "OTHER"


def build_combined_summary(
    register: dict,
    reg_v11: dict,
    roster: list[dict],
    amend_layers: list[dict] | None = None,
) -> Path:
    """One PDF: grants summary (totals, amendments, additions) + payslip roster."""
    path = OUT / "GRANTS_AND_PAYSLIPS_SUMMARY.pdf"
    allocs = register["allocations"]
    amend_layers = amend_layers or []
    layer_label = "v1.0 + v1.1" + "".join(
        f" + {l.get('amendmentVersion', l.get('_layerName'))}" for l in amend_layers
    )

    doc = LetterBinder(path)
    doc.canvas.setTitle(
        f"KoreNation | Grants & Payslips - Combined Summary (registers {layer_label})"
    )
    doc.canvas.setAuthor(
        "KoreNation / Commonwealth Sovereign Reserve Bank - combined summary"
    )

    # Cover + totals
    doc.start(
        "Grants and payslips -\ncombined summary",
        category=f"CSRB Master Vault / Sealed Registers {layer_label}",
        footer="CONFIDENTIAL / COMBINED SUMMARY / NOT BANK-ISSUED",
    )
    top = (
        doc.text(
            f"Effective register view - sealed v1.0 as amended by sealed {layer_label} ({DOC_DATE})",
            48,
            195,
            15,
            NAVY,
            "Georgia",
        )
        + 20
    )

    totals: dict[str, int] = {}
    non_numeric = 0
    for a in allocs:
        amt = str(a.get("amount", ""))
        if amt.replace(",", "").isdigit():
            b = _currency_bucket(str(a.get("currency", "")))
            totals[b] = totals.get(b, 0) + int(amt.replace(",", ""))
        else:
            non_numeric += 1

    amend_adds = sum(len(l.get("allocations", [])) for l in amend_layers)
    top = (
        doc.text(
            f"Allocations: {len(allocs)} effective ({len(reg_v11.get('additions', []))} added by v1.1, "
            f"{sum(len(r.get('entries', [])) for r in reg_v11.get('amendments', []))} amended, "
            f"{amend_adds} entries across {len(amend_layers)} sealed amendment layers). "
            f"Payroll roster: {len(roster)} employees under ALLOC-108.",
            48,
            top,
            12.5,
        )
        + 16
    )

    top = (
        doc.text(
            "Declared totals by currency bucket (provisioned, not disbursed)",
            48,
            top,
            13,
            FOREST,
            "Arial-Bold",
        )
        + 8
    )
    for bucket in sorted(totals):
        doc.canvas.setFillColor(HexColor(PAPER if (top // 26) % 2 else WHITE))
        doc.canvas.rect(48, HEIGHT - top - 22, 754, 22, fill=1, stroke=0)
        doc.text(bucket, 60, top + 6, 10.5, NAVY, "Arial-Bold", 200)
        doc.text(f"{totals[bucket]:,}", 300, top + 6, 10.5, INK, "Arial", 300)
        top += 26
    top = (
        doc.text(
            f"Non-numeric/composite amounts (portfolio %, splits, pending): {non_numeric} entries - "
            "see register for terms. Per-person awards are summed at the per-person figure.",
            48,
            top + 8,
            10,
            FOREST,
        )
        + 14
    )

    # v1.1 additions table
    doc.start(
        "v1.1 additions",
        category="Combined summary",
        footer="CONFIDENTIAL / COMBINED SUMMARY / NOT BANK-ISSUED",
    )
    top = (
        doc.text(
            "New beneficiaries and vaults added by sealed register v1.1:", 48, 160, 12.5
        )
        + 14
    )
    for a in reg_v11.get("additions", []):
        line = f"{a['id']}  -  {a['beneficiary']}  -  {format_amount(a)}"
        if top + 15.4 > HEIGHT - 80:
            doc.start(
                "v1.1 additions (continued)",
                category="Combined summary",
                footer="CONFIDENTIAL / COMBINED SUMMARY / NOT BANK-ISSUED",
            )
            top = 160
        top = doc.text(line, 60, top, 11) + 8
    top += 8
    for layer in amend_layers:
        lname = str(layer.get("amendmentVersion") or layer.get("_layerName"))
        for a in layer.get("allocations", []):
            line = f"{a['id']}  -  {a.get('beneficiary')}  -  {format_amount(a)}  [{lname}]"
            if top + 15.4 > HEIGHT - 80:
                doc.start(
                    f"{lname} entries (continued)",
                    category="Combined summary",
                    footer="CONFIDENTIAL / COMBINED SUMMARY / NOT BANK-ISSUED",
                )
                top = 160
            top = doc.text(line, 60, top, 11) + 8
        if top + 15 > HEIGHT - 80:
            doc.start(
                f"{lname} note (continued)",
                category="Combined summary",
                footer="CONFIDENTIAL / COMBINED SUMMARY / NOT BANK-ISSUED",
            )
            top = 160
        top = doc.text(f"Layer note: {layer.get('note', '')}", 60, top, 9, FOREST) + 10
    for item in reg_v11.get("unresolved", []):
        if top + 15.4 > HEIGHT - 80:
            doc.start(
                "Open items (continued)",
                category="Combined summary",
                footer="CONFIDENTIAL / COMBINED SUMMARY / NOT BANK-ISSUED",
            )
            top = 160
        top = doc.text(f"Open: {item}", 60, top, 9.5, FOREST) + 6

    # Payslip roster table
    header_h, row_h = 26, 20
    cols = [
        (48, "Employee ID"),
        (180, "Legal name"),
        (470, "Jurisdiction"),
        (620, "Recorded net ref"),
    ]
    top = None
    doc.start(
        "ALLOC-108 payroll roster - pro-forma payslips",
        category="Payroll summary / pro-forma",
        footer="CONFIDENTIAL / PRO-FORMA PAYSLIPS / PROVISIONED - NOT PAID",
    )
    top = 150
    doc.canvas.setFillColor(HexColor(NAVY))
    doc.canvas.rect(48, HEIGHT - top - header_h, 754, header_h, fill=1, stroke=0)
    for left, label in cols:
        doc.text(label.upper(), left + 4, top + 8, 8, WHITE, "Arial-Bold")
    top += header_h + 2
    for i, emp in enumerate(roster):
        if top + row_h > HEIGHT - 60:
            doc.start(
                "ALLOC-108 payroll roster (continued)",
                category="Payroll summary / pro-forma",
                footer="CONFIDENTIAL / PRO-FORMA PAYSLIPS / PROVISIONED - NOT PAID",
            )
            top = 150
            doc.canvas.setFillColor(HexColor(NAVY))
            doc.canvas.rect(
                48, HEIGHT - top - header_h, 754, header_h, fill=1, stroke=0
            )
            for left, label in cols:
                doc.text(label.upper(), left + 4, top + 8, 8, WHITE, "Arial-Bold")
            top += header_h + 2
        doc.canvas.setFillColor(HexColor(WHITE if i % 2 == 0 else PAPER))
        doc.canvas.rect(48, HEIGHT - top - row_h, 754, row_h, fill=1, stroke=0)
        doc.text(emp["employeeId"], 52, top + 5, 8.5, FOREST, "Arial-Bold", 124)
        doc.text(emp["legalName"][:40], 184, top + 5, 8.5, INK, "Arial", 280)
        doc.text(str(emp["jurisdiction"]), 474, top + 5, 8.5, INK, "Arial", 140)
        ref = emp.get("septNetPay") or (
            f"{emp.get('currency','')} {emp['nett']:,.2f}"
            if emp.get("nett") is not None
            else "PENDING"
        )
        doc.text(str(ref), 624, top + 5, 8, FOREST, "Arial", 170)
        top += row_h

    doc.start(
        "Status",
        category="Combined summary",
        footer="CONFIDENTIAL / COMBINED SUMMARY / NOT BANK-ISSUED",
    )
    doc.text(
        "All entries are provisioned declarations, not disbursements. Grant letters carry a sovereign "
        "Certificate of Grant; payroll pages are pro-forma pending the CRM extract. Nothing here "
        "represents that funds or pay have moved.",
        48,
        160,
        12,
        FOREST,
    )
    doc.canvas.save()
    return path


# ---------------------------------------------------------------------------
# Editorial markdown copies
# ---------------------------------------------------------------------------


def write_editorial(register: dict, paths: list[Path]) -> Path:
    md = OUT / "CSRB_ALLOCATION_LETTERS.md"
    lines = [
        "# CSRB provisioned allocations - letter set",
        "",
        f"Date: {DOC_DATE} | Registers: config/blockchain/csrb-allocation-register.v1.json + .v1.1.json (effective view)",
        f"Seal: {register['seal']['sha256']} ({register['seal']['status']})",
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


# ---------------------------------------------------------------------------
# 5. Per-allocation pack - ONE document per allocation
# ---------------------------------------------------------------------------
#
# Owner instruction (v1.22): CSRB is vault-to-vault inside Universal
# Settlement; each allocation gets a single combined document carrying the
# grant letter, the certificate, the chain addresses, the disbursement
# instruction and the liquidity/funding evidence.
#
# Funding evidence is read from the live fabric ledger extract
# (artifacts/csrb-evidence/pack_evidence.json): fabric.Vaults balances and
# fabric.settlement_transactions records keyed by koreId. A vault is only
# described as FUNDED when the ledger shows a balance covering the award;
# pairing-manifest configuration alone never earns that word.

PACKS_OUT = Path(
    r"C:\Users\BryanMaiden\OneDrive - Kore Collective\Letters\csrb-allocations-2026-10-16-v1.22-packs"
)
EVIDENCE_JSON = REPO / "artifacts/csrb-evidence/pack_evidence.json"

CHAIN_ADDRESSES = {
    "USDT": {
        "vault": "KORESAFE-KC-USDT-VAULT-001 (KoreSafe KC USDT Vault)",
        "chains": ["ETH", "TRON", "BSC", "BTC", "KoreChain-7777", "KoreChain-7770"],
    },
    "KUSDv2": {
        "escrowVault": "0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85",
        "chainId": "7777 (KoreChain)",
    },
}


def load_pack_evidence() -> dict:
    if not EVIDENCE_JSON.is_file():
        return {"settlements": {}, "vaults": {}, "_loaded": False}
    doc = json.loads(EVIDENCE_JSON.read_text(encoding="utf-8"))
    doc["_loaded"] = True
    return doc


def _vault_for_alloc(
    alloc: dict, pair: dict | None, vaults: dict
) -> tuple[str, dict | None]:
    """Resolve the fabric vault record for an allocation."""
    candidates = []
    if pair and pair.get("vaultId") and pair["vaultId"] != "UNPAIRED":
        candidates.append(pair["vaultId"])
    suffix = alloc["id"]  # ALLOC-NNN
    candidates += [vid for vid in vaults if vid.endswith("-" + suffix)]
    for vid in candidates:
        if vid in vaults:
            return vid, vaults[vid]
    return (candidates[0] if candidates else "UNPAIRED"), None


def _numeric_amount(alloc: dict) -> int | None:
    try:
        return int(str(alloc.get("amount", "")).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _evidence_page(doc: LetterBinder, alloc: dict, evidence: dict, footer: str) -> None:
    """Vault funding + universal settlement + chain-address record page."""
    pair = PAIRINGS.get(alloc["id"])
    vaults = evidence.get("vaults", {})
    settle = evidence.get("settlements", {}).get(f"CSRB-{alloc['id']}")
    vault_id, vault = _vault_for_alloc(alloc, pair, vaults)
    want = _numeric_amount(alloc)
    att = (evidence.get("attestations") or {}).get(f"CSRB-{alloc['id']}")
    child_atts = _child_legs(alloc["id"], evidence.get("attestations") or {})
    child_legs = _child_legs(alloc["id"], evidence.get("settlements", {}))

    doc.start(
        "Vault funding & universal settlement record",
        category="Allocation evidence",
        footer=footer,
    )
    top = 165

    # --- receiving vault / funding evidence -------------------------------
    top = doc.text("Receiving vault & funding", 48, top, 13, FOREST, "Arial-Bold") + 10
    if pair is None:
        vault_lines = [
            f"Receiving vault: {vault_id}",
            "Vault pairing: NOT PAIRED - no pairing leg exists in the sealed manifest; "
            "the governed runbook skips this entry fail-closed.",
        ]
        funded = False
    else:
        vault_lines = [
            f"Receiving vault: {vault_id}   |   Pairing state: {pair.get('state', 'UNKNOWN')}",
            f"Route bank: {pair.get('bank', '-')}  (BIC {pair.get('bic', '-')})   |   "
            f"Rail: {(pair.get('rtn') or {}).get('rail', '-')}   |   RTN node: {(pair.get('rtn') or {}).get('nodeId', 'UNROUTED')}",
        ]
        if pair.get("settlementNote"):
            vault_lines.append(f"Pairing settlement note: {pair['settlementNote']}")
        funded = (
            vault is not None and want is not None and float(vault["balance"]) >= want
        )
        if vault is None:
            vault_lines.append(
                "Ledger balance: NO VAULT RECORD in fabric.Vaults - pairing is "
                "configuration only; funding is NOT evidenced."
            )
        else:
            bal = float(vault["balance"])
            vault_lines.append(
                f"Ledger balance (fabric.Vaults): {bal:,.2f}"
                + (
                    f"   |   Covers award: {'YES - VAULT FUNDED' if funded else 'NO - UNDERFUNDED'}"
                    if want is not None
                    else ""
                )
            )
    for line in vault_lines:
        top = doc.text(f"- {line}", 60, top, 11.5) + 8

    # --- universal settlement record --------------------------------------
    top = (
        doc.text("Universal settlement record", 48, top + 8, 13, FOREST, "Arial-Bold")
        + 10
    )
    if settle is None and child_legs:
        settle_lines = [
            f"Disbursed via {len(child_legs)} split legs "
            f"({' / '.join(k.replace('CSRB-', '') for k, _ in child_legs[:4])}"
            + (" …" if len(child_legs) > 4 else "")
            + ") - per-leg evidence on the attestation & valuation page.",
        ]
    elif settle is None:
        settle_lines = [
            "No universal-settlement initiation record exists for this allocation "
            "(koreId CSRB-"
            + alloc["id"]
            + " not present in fabric.settlement_transactions).",
        ]
    else:
        settle_lines = [
            f"Settlement payment id: {settle['paymentId']}",
            f"Atomic settlement (KoreChain) id: {settle.get('atomicSettlementId') or '-'}",
            f"Amount recorded: {float(settle['amount']):,.2f} {settle['currency']}",
            f"Ledger status: {settle['status']}"
            + (
                f"   |   Settled at: {settle['settledAt']}"
                if settle.get("settledAt")
                else ""
            ),
            f"Legs: {settle.get('sourceAccount', '-')} -> {settle.get('destinationAccount', '-')} "
            "(internal vault-to-vault; no external bank rail is required or used).",
        ]
    for line in settle_lines:
        top = doc.text(f"- {line}", 60, top, 11.5) + 8

    # --- chain addresses ----------------------------------------------------
    top = doc.text("Chain addresses", 48, top + 8, 13, FOREST, "Arial-Bold") + 10
    cur = str(alloc.get("currency", ""))
    chain_lines: list[str] = []
    if "KUSDv2" in cur:
        k = CHAIN_ADDRESSES["KUSDv2"]
        chain_lines = [
            f"KoreChain escrowVault contract: {k['escrowVault']}",
            f"Chain: {k['chainId']}",
        ]
    elif "USDT" in cur:
        k = CHAIN_ADDRESSES["USDT"]
        chain_lines = [
            f"Custody wallet: {k['vault']}",
            f"Settlement chains: {', '.join(k['chains'])}",
        ]
    elif pair and (pair.get("rtn") or {}).get("rtnState") == "ON-CHAIN":
        chain_lines = [
            f"On-chain rail reference: {(pair.get('rtn') or {}).get('railRef', '-')}"
        ]
    else:
        chain_lines = [
            "Fiat allocation - no on-chain address bound; settlement executes "
            "ledger-internal vault-to-vault under Universal Settlement.",
        ]
    for line in chain_lines:
        top = doc.text(f"- {line}", 60, top, 11.5) + 8

    # --- liquidity & disbursement instruction --------------------------------
    top = (
        doc.text(
            "Liquidity & disbursement instruction",
            48,
            top + 8,
            13,
            FOREST,
            "Arial-Bold",
        )
        + 10
    )
    liq_lines = [
        "Value position: the award is drawn on the KCSA Master Vault and provisioned "
        "into the receiving fabric vault through the governed disbursement runbook "
        "RB-CSRB-DISBURSEMENT-001 (EXECUTE_CSRB_ALLOCATION_REGISTER).",
        "Internal credit: leg 1 executes ledger-internal vault-to-vault under "
        "Universal Settlement; it does not transit an external bank rail.",
        "Bank-side funding (leg 2), where the paired account is a real account at "
        "another bank, is a separate governed step and is never represented as "
        "complete by this document.",
    ]
    attested = att is not None and att.get("status") == "CONFIRMED"
    settled = settle is not None and str(settle.get("status")) == "SETTLED"
    legs_settled = bool(child_legs) and all(
        str(s.get("status")) == "SETTLED" for _, s in child_legs
    )
    if funded and settled and attested:
        liq_lines.append(
            "Disbursement state: FULLY DISBURSED - the receiving fabric vault "
            "holds a covering balance, Universal Settlement recorded the leg "
            "SETTLED, and the sovereign posting attestation is CONFIRMED."
        )
    elif legs_settled:
        liq_lines.append(
            f"Disbursement state: FULLY DISBURSED VIA {len(child_legs)} SPLIT LEGS - "
            "this allocation executes as sub-allocations; every child leg is "
            "recorded SETTLED in Universal Settlement."
        )
    elif funded:
        liq_lines.append(
            "Funding state: VAULT FUNDED - the receiving fabric vault holds a ledger "
            "balance that covers this award in full."
        )
    elif want is None:
        liq_lines.append(
            "Funding state: UNRESOLVED - the register amount is not yet a bound "
            "number; funding cannot be evidenced until valuation/amount is fixed."
        )
    else:
        liq_lines.append(
            "Funding state: NOT EVIDENCED - no covering ledger balance is recorded "
            "for the receiving vault; the entry remains pending."
        )
    for line in liq_lines:
        top = doc.text(f"- {line}", 60, top, 11.5) + 8

    # --- page 2: attestation + valuation -----------------------------------
    _att_and_valuation_page(
        doc,
        alloc,
        att,
        child_atts,
        child_legs,
        evidence.get("fx") or {},
        want,
        vault,
        footer,
    )


def _att_and_valuation_page(
    doc: LetterBinder,
    alloc: dict,
    att: dict | None,
    child_atts: list[tuple[str, dict]],
    child_legs: list[tuple[str, dict]],
    fx: dict,
    want: int | None,
    vault: dict | None,
    footer: str,
) -> None:
    """Sovereign attestation + USD oracle valuation evidence page."""
    doc.start(
        "Sovereign attestation & USD valuation record",
        category="Allocation evidence",
        footer=footer,
    )
    top = 165

    # --- sovereign attestation --------------------------------------------
    top = (
        doc.text("Sovereign attestation & demand", 48, top, 13, FOREST, "Arial-Bold")
        + 10
    )
    if att is None and child_atts:
        n_ok = sum(1 for _, a in child_atts if a.get("status") == "CONFIRMED")
        att_lines = (
            [
                f"Attested via {len(child_atts)} split legs "
                f"({n_ok}/{len(child_atts)} CONFIRMED sovereign attestations):",
            ]
            + [
                f"  {k}: {a['status']} - {(a.get('statement') or '-')[:90]}"
                for k, a in child_atts[:12]
            ]
            + (["  …"] if len(child_atts) > 12 else [])
        )
    elif att is None:
        att_lines = [
            "No posting-attestation record exists for this allocation in "
            "ledger_finality.posting_attestations (attestation coverage gap).",
        ]
    else:
        att_lines = [
            f"Attestation id: {att['id']}",
            f"Status: {att['status']}   |   Issuer: {att.get('issuerName') or '-'} "
            f"({att.get('issuerType') or '-'})   |   Bank: {att.get('bankCode') or '-'}",
            f"Responded at: {att.get('respondedAt') or '-'}   |   Within SLA: "
            f"{'YES' if att.get('withinSla') else '-'}",
            f"Record hash (SHA-256): {att.get('recordHash') or '-'}",
            f"LICK signature: {(att.get('lickSignature') or '-')[:88]}",
            f"Statement: {(att.get('statement') or '-')[:140]}",
        ]
    for line in att_lines:
        top = doc.text(f"- {line}", 60, top, 11.5) + 8

    # --- USD valuation (oracle) --------------------------------------------
    top = (
        doc.text(
            "USD valuation (fabric.fx_rates oracle)",
            48,
            top + 8,
            13,
            FOREST,
            "Arial-Bold",
        )
        + 10
    )

    def _usd(amount: float | None, currency: str) -> float | None:
        if amount is None:
            return None
        c = str(currency or "").upper()
        if c in ("USD", "USDT", "KUSDV2"):
            return amount
        direct = fx.get(f"{c}->USD")
        if direct:
            return amount * direct
        inverse = fx.get(f"USD->{c}")
        if inverse:
            return amount / inverse
        via = fx.get(f"{c}->EUR")
        if via and fx.get("EUR->USD"):
            return amount * via * fx["EUR->USD"]
        return None

    val_lines: list[str] = []
    alloc_cur = _currency_bucket(str(alloc.get("currency", "")))
    award_usd = _usd(float(want) if want is not None else None, alloc_cur)
    if award_usd is not None:
        val_lines.append(
            f"Award USD equivalent: USD {award_usd:,.2f}   "
            f"(oracle basis {alloc_cur}->USD)"
        )
    else:
        val_lines.append(
            f"Award USD equivalent: UNRESOLVED - no oracle rate bound for {alloc_cur}"
        )
    if child_legs:
        legs_usd, legs_bad = 0.0, 0
        for _, s in child_legs:
            u = _usd(float(s["amount"]), str(s.get("currency") or ""))
            if u is None:
                legs_bad += 1
            else:
                legs_usd += u
        val_lines.append(
            f"Split-leg aggregate: USD {legs_usd:,.2f} across {len(child_legs)} "
            f"settled legs ({legs_bad} legs without an oracle rate)"
        )
    if vault is not None:
        vcur = str(vault.get("currency") or alloc_cur)
        vault_usd = _usd(float(vault["balance"]), vcur)
        if vault_usd is not None:
            val_lines.append(
                f"Receiving vault USD equivalent: USD {vault_usd:,.2f}   "
                f"(vault balance {float(vault['balance']):,.2f} {vcur})"
            )
        else:
            val_lines.append(
                f"Receiving vault USD equivalent: UNRESOLVED - no oracle rate for {vcur}"
            )
    cur_raw = str(alloc.get("currency", ""))
    if "KUSDv2" in cur_raw:
        val_lines.append("Coin: KUSDv2 - USD-pegged stablecoin (1.00 USD per coin)")
    elif "USDT" in cur_raw:
        val_lines.append("Coin: USDT - USD-pegged stablecoin (1.00 USD per coin)")
    val_lines.append(
        "Oracle source: fabric.fx_rates (rates as stamped at evidence extraction)."
    )
    for line in val_lines:
        top = doc.text(f"- {line}", 60, top, 11.5) + 8

    if child_legs:
        _split_legs_page(doc, alloc, child_legs, fx, footer)


def _split_legs_page(
    doc: LetterBinder,
    alloc: dict,
    child_legs: list[tuple[str, dict]],
    fx: dict,
    footer: str,
) -> None:
    """Dedicated page listing every split settlement leg for a parent."""
    doc.start(
        "Split-leg settlement detail",
        category="Allocation evidence",
        footer=footer,
    )
    top = 165
    top = (
        doc.text(
            f"Split settlement legs for {alloc['id']}",
            48,
            top,
            13,
            FOREST,
            "Arial-Bold",
        )
        + 10
    )

    def _usd(amount, currency):
        c = str(currency or "").upper()
        if c in ("USD", "USDT", "KUSDV2"):
            return amount
        if fx.get(f"{c}->USD"):
            return amount * fx[f"{c}->USD"]
        if fx.get(f"USD->{c}"):
            return amount / fx[f"USD->{c}"]
        if fx.get(f"{c}->EUR") and fx.get("EUR->USD"):
            return amount * fx[f"{c}->EUR"] * fx["EUR->USD"]
        return None

    for k, s in child_legs:
        lu = _usd(float(s["amount"]), str(s.get("currency") or ""))
        top = (
            doc.text(
                f"- {k.replace('CSRB-', '')}: {float(s['amount']):,.2f} "
                f"{s['currency']} {s['status']}"
                + (f" = USD {lu:,.2f}" if lu is not None else "")
                + (
                    f"  [{s.get('atomicSettlementId')}]"
                    if s.get("atomicSettlementId")
                    else ""
                ),
                60,
                top,
                11.5,
            )
            + 8
        )


def build_allocation_pack(register: dict, alloc: dict, evidence: dict) -> Path:
    """One combined PDF per allocation: letter + certificate + evidence."""
    beneficiary = str(alloc["beneficiary"])
    refs = alloc["id"]
    unresolved = register.get("unresolved", [])
    footer = f"CONFIDENTIAL / AWARD {refs} / CSRB VAULT-TO-VAULT SETTLEMENT RECORD"

    path = PACKS_OUT / f"ALLOCATION_PACK_{refs}_{_slug(beneficiary)}.pdf"
    doc = LetterBinder(path)
    doc.canvas.setTitle(f"KoreNation | Allocation Pack {refs} | {beneficiary}")
    doc.canvas.setAuthor(
        "KoreNation / Commonwealth Sovereign Reserve Bank - allocation pack"
    )

    # ---- letter page -------------------------------------------------------
    doc.start(
        f"Grant award notification -\n{beneficiary if len(beneficiary) <= 45 else beneficiary[:42] + '...'}",
        category="Grant award notification",
        footer=footer,
    )
    top = (
        doc.text(
            f"To the beneficiary of record - {beneficiary},",
            48,
            195,
            15,
            NAVY,
            "Georgia",
        )
        + 10
    )
    top = (
        doc.text(
            f"Award reference: {refs}   |   Registers: CSRB Allocation Register v1.0 (SEALED) "
            f"as amended by {register_amendment_suffix(register)} (SEALED)",
            48,
            top + 6,
            10,
            FOREST,
            "Arial-Bold",
        )
        + 20
    )
    body = [
        f"The Commonwealth Sovereign Reserve Bank (CSRB), under Kore Society, confirms the grant award of "
        f"{amount_words(alloc)} ({format_amount(alloc)}) in favour of {beneficiary}, for the purpose of "
        f"{str(alloc.get('purpose') or 'provisioned allocation under the CSRB register')}.",
        "This award settles vault-to-vault inside KoreNet Universal Settlement: value is provisioned into "
        "the receiving fabric vault recorded on the evidence page of this document. Funding state and "
        "settlement evidence are recorded there exactly as they stand on the ledger - this document "
        "asserts nothing the ledger does not show.",
    ]
    for paragraph in body:
        top = doc.text(paragraph, 48, top, 12.5) + 14

    conditions = auto_conditions(alloc, unresolved)
    if conditions:
        top = (
            doc.text("Conditions of award", 48, top + 6, 13, FOREST, "Arial-Bold") + 10
        )
        for condition in conditions:
            if top + 40 >= HEIGHT - 44:
                doc.start(
                    "Conditions of award (continued)",
                    category="Grant award notification",
                    footer=footer,
                )
                top = 160
            top = doc.text(f"- {condition}", 60, top, 11.5) + 8

    top = _disbursement_block(doc, alloc, top, footer=footer)

    if top + 100 >= HEIGHT - 44:
        doc.start(
            "Grant award notification (continued)",
            category="Grant award notification",
            footer=footer,
        )
        top = 160
    top += 8
    doc.text(
        "We look forward to completing the receiving arrangements with you.\n\nRespectfully,\n"
        "KoreNation Sovereign Banking / Commonwealth Sovereign Reserve Bank\n"
        "For authorised signatory review; no signature is represented here.",
        48,
        top,
        12,
        FOREST,
    )

    # ---- certificate page ----------------------------------------------------
    certificate_page(doc, [alloc], refs, beneficiary, register)

    # ---- evidence page ---------------------------------------------------------
    _evidence_page(doc, alloc, evidence, footer)

    doc.canvas.save()
    return path


def _child_legs(alloc_id: str, records: dict) -> list[tuple[str, dict]]:
    """Evidence rows whose key is a split child of this allocation."""
    pref = f"CSRB-{alloc_id}-"
    return sorted(
        ((k, v) for k, v in records.items() if k.startswith(pref)),
        key=lambda kv: kv[0],
    )


def _pack_state(alloc: dict, evidence: dict) -> str:
    pair = PAIRINGS.get(alloc["id"])
    vault_id, vault = _vault_for_alloc(alloc, pair, evidence.get("vaults", {}))
    want = _numeric_amount(alloc)
    if vault is not None and want is not None and float(vault["balance"]) >= want:
        state = f"FUNDED ({vault_id})"
    elif want is None:
        state = "UNRESOLVED amount"
    elif vault is None:
        state = f"NOT EVIDENCED ({vault_id} has no ledger record)"
    else:
        state = f"UNDERFUNDED ({vault_id})"
    settles = evidence.get("settlements", {})
    settle = settles.get(f"CSRB-{alloc['id']}")
    if settle is not None:
        return f"{state} | settlement: {settle.get('status', 'NONE')}"
    legs = _child_legs(alloc["id"], settles)
    if legs:
        n_ok = sum(1 for _, s in legs if s.get("status") == "SETTLED")
        return f"{state} | settlement: {n_ok}/{len(legs)} legs SETTLED"
    return f"{state} | settlement: NONE"


def build_allocation_packs(register: dict) -> list[Path]:
    evidence = load_pack_evidence()
    PACKS_OUT.mkdir(parents=True, exist_ok=True)
    paths = []
    report = []
    pending: list[dict] = []
    for alloc in register["allocations"]:
        if MERGED_RE.match(str(alloc.get("amount", ""))):
            report.append((alloc["id"], "SKIPPED - merged duplicate"))
            continue
        try:
            paths.append(build_allocation_pack(register, alloc, evidence))
        except PermissionError:
            # Target PDF held open in a viewer — retry after the rest.
            pending.append(alloc)
            continue
        report.append((alloc["id"], _pack_state(alloc, evidence)))
    for alloc in pending:
        try:
            paths.append(build_allocation_pack(register, alloc, evidence))
            report.append((alloc["id"], _pack_state(alloc, evidence)))
        except PermissionError:
            report.append(
                (alloc["id"], "LOCKED - target PDF open elsewhere, not regenerated")
            )
    (PACKS_OUT / "_pack_report.txt").write_text(
        "CSRB per-allocation pack build report\n"
        f"Allocations processed: {len(register['allocations'])}\n"
        f"Documents emitted: {len(paths)}\n\n"
        + "\n".join(f"{aid}: {st}" for aid, st in report)
        + "\n",
        encoding="utf-8",
    )
    return paths


def build():
    brand.register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    loaded = load_register()
    reg_v11 = load_register_v11()
    reg_v1 = loaded["register"]

    # Sealed amendment layers (v1.1-amendments … v1.N-amendments), each
    # verified against the base register seal.
    amend_layers = load_amendment_layers(reg_v1["seal"]["sha256"])

    # Effective register: v1.0 allocations + v1.1 amendments/additions +
    # all sealed amendment layers applied (latest layer wins).
    eff_allocs = effective_allocations(reg_v1, reg_v11, amend_layers)
    s1 = reg_v1["seal"]["sha256"][:16]
    s2 = reg_v11["seal"]["sha256"][:16]
    layer_seals = " / ".join(
        f"{l.get('amendmentVersion', l['_layerName'])} {l['seal']['sha256'][:12]}…"
        for l in amend_layers
    )
    register = dict(reg_v1)
    register["allocations"] = eff_allocs
    register["unresolved"] = reg_v1.get("unresolved", []) + reg_v11.get(
        "unresolved", []
    )
    register["seal"] = {
        "sha256": f"v1.0 {s1}… / v1.1 {s2}… / {layer_seals}",
        "status": f"SEALED v1.0 + SEALED v1.1 + {len(amend_layers)} amendment layers",
    }

    paths = [build_schedule(register, loaded["seal_ok"])]
    for grant in GRANTS:
        paths.append(build_grant_letter(register, grant))
    paths += build_remaining_letters(register)
    paths += build_certificates(register)

    PAYROLL_OUT.mkdir(parents=True, exist_ok=True)
    roster = load_payroll_roster()
    payroll_paths = build_payslips(register) + [build_payslip_capture_docx()]
    paths.append(build_combined_summary(register, reg_v11, roster, amend_layers))
    pay_md = PAYROLL_OUT / "ALLOC108_PAYROLL_PACK.md"
    pay_md.write_text(
        "# ALLOC-108 payroll - pro-forma payslip pack\n\n"
        f"Date: {DOC_DATE}\n\n"
        "Pro-forma payslips for the payroll-roster allocation. All amount fields are PENDING - "
        "they bind to the live CRM payroll extract at execution. No pay is represented as made.\n\n"
        "Generated documents:\n\n"
        + "\n".join(f"- `{p.name}`" for p in payroll_paths)
        + "\n",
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


def build_packs_only():
    """Emit only the per-allocation combined packs (v1.22 instruction)."""
    brand.register_fonts()
    loaded = load_register()
    reg_v11 = load_register_v11()
    reg_v1 = loaded["register"]
    amend_layers = load_amendment_layers(reg_v1["seal"]["sha256"])
    eff_allocs = effective_allocations(reg_v1, reg_v11, amend_layers)
    register = dict(reg_v1)
    register["allocations"] = eff_allocs
    register["unresolved"] = reg_v1.get("unresolved", []) + reg_v11.get(
        "unresolved", []
    )
    register["amendLayers"] = ["v1.1"] + [
        str(l.get("amendmentVersion") or l.get("_layerName")) for l in amend_layers
    ]
    paths = build_allocation_packs(register)
    print(f"packs emitted: {len(paths)} -> {PACKS_OUT}")
    print(f"report: {PACKS_OUT / '_pack_report.txt'}")


if __name__ == "__main__":
    import sys

    if "--packs" in sys.argv:
        build_packs_only()
    else:
        build()
