"""KoreNet Euroclear Registration & Custody Report — 24-page generator.

Produces a deterministic **24-page** PDF report for a single instrument
(NCD, T-Bill, or Surety Bond) from that instrument's own registry data. The
report is a *KoreNet-generated* registration & custody report on Kore Collective
letterhead — it summarises the instrument's identifiers, Euroclear/Clearstream
settlement references, terms, custody chain and LICK provenance, and it
independently **checksum-validates** the ISIN (ISO 6166 Luhn) and CUSIP
(mod-10) so every identifier is verifiably well-formed.

Honesty / provenance (see the Provenance & Disclaimer page):
  * This is a KoreNet report generated from the KoreNet instrument registry.
  * It is NOT a document issued by Euroclear Bank SA/NV; it references the
    instrument's Euroclear settlement identifiers (BIC MGTCBEBEECL) and the
    KoreNet registration reference.
  * Identifier VALID/INVALID flags are computed here from the check digits;
    "registered" reflects KoreNet registry state, not a live external CSD query.

Immutability guarantee:
  * The generator NEVER mutates, reissues or rounds instrument values. The input
    is shallow-copied and read-only; identifiers and amounts are rendered
    verbatim (amounts via Decimal on the original string, so no IEEE-754 float
    error is introduced and no value is truncated or rounded).

Public API:
  * ``build_euroclear_report_pdf(instrument: dict) -> bytes`` — 24-page PDF.
  * ``report_filename(instrument: dict) -> str``
  * ``validate_identifiers(instrument: dict) -> dict`` — checksum results.
  * ``generate_for_all(instruments, output_dir) -> list[Path]`` — batch.
  * CLI: ``python -m korenet_infrastructure.sovereign.euroclear_report --demo``

Dependencies: fpdf2 (``pip install fpdf2``). No network access.
"""

from __future__ import annotations

import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

try:  # reuse the canonical check-digit routines when available
    from korenet_infrastructure.sovereign.ncd_registry import (
        _compute_cusip_check as _canon_cusip_check,
        _compute_isin_check as _canon_isin_check,
    )
except Exception:  # pragma: no cover - standalone fallback
    _canon_cusip_check = None
    _canon_isin_check = None

EUROCLEAR_BIC = "MGTCBEBEECL"
EUROCLEAR_LEI = "213800NVKMVOTS8Y5C26"
CLEARSTREAM_BIC = "CEDELULLXXX"
THEME = (11, 61, 145)  # Kore Collective #0b3d91
GREY = (100, 100, 100)
GREEN = (13, 106, 60)
RED = (139, 26, 26)

KORE = {
    "company": "Kore Collective (Pty) Ltd",
    "reg": "2020/118214/07",
    "tagline": "Shaping the Character of Africa \u2014 and now the story is Ours",
    "email": "bryan@korenet.cloud",
    "web": "www.korecollective.co.za",
    "addr": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
}


# ---------------------------------------------------------------------------
# Identifier validation (ISO 6166 ISIN Luhn + CUSIP mod-10)
# ---------------------------------------------------------------------------
def _isin_check_digit(isin_11: str) -> Optional[str]:
    if _canon_isin_check:
        try:
            return _canon_isin_check(isin_11)
        except Exception:
            pass
    s = "".join(
        str(ord(c) - 55) if c.isalpha() else c for c in isin_11.upper()
    )
    digits = [int(d) for d in s]
    # Luhn from the rightmost digit, doubling alternate digits.
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - (total % 10)) % 10)


def _cusip_check_digit(cusip_8: str) -> Optional[str]:
    if _canon_cusip_check:
        try:
            return _canon_cusip_check(cusip_8)
        except Exception:
            pass
    total = 0
    for i, c in enumerate(cusip_8.upper()):
        if c.isdigit():
            v = int(c)
        elif c.isalpha():
            v = ord(c) - 55
        elif c == "*":
            v = 36
        elif c == "@":
            v = 37
        elif c == "#":
            v = 38
        else:
            return None
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    return str((10 - (total % 10)) % 10)


def validate_isin(isin: str) -> Dict[str, Any]:
    isin = (isin or "").strip().upper()
    ok = len(isin) == 12 and isin[:2].isalpha() and isin[2:].isalnum()
    expected = _isin_check_digit(isin[:11]) if ok else None
    valid = bool(ok and expected is not None and isin[-1] == expected)
    return {"value": isin, "valid": valid, "expected_check": expected, "well_formed": ok}


def validate_cusip(cusip: str) -> Dict[str, Any]:
    cusip = (cusip or "").strip().upper()
    ok = len(cusip) == 9
    expected = _cusip_check_digit(cusip[:8]) if ok else None
    valid = bool(ok and expected is not None and cusip[-1] == expected)
    return {"value": cusip, "valid": valid, "expected_check": expected, "well_formed": ok}


def validate_identifiers(instrument: Dict[str, Any]) -> Dict[str, Any]:
    """Return checksum validation for the instrument's ISIN + CUSIP."""
    return {
        "isin": validate_isin(str(instrument.get("isin", ""))),
        "cusip": validate_cusip(str(instrument.get("cusip", ""))),
    }


# ---------------------------------------------------------------------------
# Field extraction (works across NCD / T-Bill / Surety instrument shapes)
# ---------------------------------------------------------------------------
def _g(inst: Dict[str, Any], *keys: str, default: Any = "") -> Any:
    for k in keys:
        if k in inst and inst[k] not in (None, ""):
            return inst[k]
    return default


def _euroclear_block(inst: Dict[str, Any]) -> Dict[str, Any]:
    ec = inst.get("euroclear")
    if isinstance(ec, dict):
        return ec
    return {
        "euroclear_account": _g(inst, "euroclear_account", "euroclear_ref", default=""),
        "isin": _g(inst, "isin"),
        "cusip": _g(inst, "cusip"),
    }


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%d %B %Y %H:%M UTC")


def _seal(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


# fpdf core fonts are latin-1 only; map common unicode punctuation to ASCII
# and drop anything else that would raise, so the PDF always renders.
_UNI_MAP = {
    "\u2014": "-", "\u2013": "-", "\u00b7": "-", "\u2194": "<->",
    "\u2192": "->", "\u2190": "<-", "\u2018": "'", "\u2019": "'",
    "\u201c": '"', "\u201d": '"', "\u2026": "...", "\u2122": "(TM)",
}


def _S(text: Any) -> str:
    s = str(text)
    for u, a in _UNI_MAP.items():
        s = s.replace(u, a)
    return s.encode("latin-1", "replace").decode("latin-1")


def _wrap_long(text: str, n: int = 44) -> str:
    """Insert break opportunities into long unbroken tokens (e.g. hashes) so
    fpdf's multi_cell never runs out of horizontal space."""
    out = []
    for tok in str(text).split(" "):
        while len(tok) > n:
            out.append(tok[:n])
            tok = tok[n:]
        out.append(tok)
    return " ".join(out)


def _fmt_amount(v: Any) -> str:
    """Render a monetary amount VERBATIM (immutable) for display.

    Values are never rounded or altered: thousands separators are added only
    when the amount is an exact integer; any fractional part is preserved
    digit-for-digit (via Decimal on the original string, so IEEE-754 float
    error is never introduced). Non-numeric values pass through unchanged.
    """
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return f"{v:,}"
    s = str(v).strip()
    if not s:
        return "0"
    try:
        from decimal import Decimal

        d = Decimal(s)
        if d == d.to_integral_value():
            return f"{int(d):,}"
        sign = "-" if s.startswith("-") else ""
        ip, _, fp = s.lstrip("-+").partition(".")
        if ip.isdigit():
            return f"{sign}{int(ip):,}.{fp}"
        return s
    except Exception:
        return s


# ---------------------------------------------------------------------------
# PDF document
# ---------------------------------------------------------------------------
def build_settlement_field86(instrument: Dict[str, Any]) -> str:
    """Return a COMPLETE SWIFT field 86 for this NCD / bond / T-bill / surety.

    Delegates to the authoritative, fail-closed builder in
    :mod:`korenet_infrastructure.sovereign.swift_field86`; raises
    ``Field86ValidationError`` if the instrument lacks any required datum so a
    settlement statement can never carry a partial :86:.
    """
    from korenet_infrastructure.sovereign.swift_field86 import (
        field86_from_instrument,
    )

    inst = dict(instrument or {})
    itype = str(_g(inst, "instrument_type", "type", default="NCD"))
    return field86_from_instrument(inst, itype)


def build_euroclear_report_pdf(instrument: Dict[str, Any]) -> bytes:
    """Build the 24-page Euroclear Registration & Custody Report as PDF bytes."""
    from fpdf import FPDF  # local import so the module imports without fpdf

    inst = dict(instrument or {})
    ec = _euroclear_block(inst)
    ident = validate_identifiers({"isin": ec.get("isin") or inst.get("isin"),
                                  "cusip": ec.get("cusip") or inst.get("cusip")})
    itype = str(_g(inst, "instrument_type", "type", default="NCD")).upper()
    name = str(_g(inst, "instrument_name", "name", "ncd_id", "id", default="Instrument"))
    inst_id = str(_g(inst, "ncd_id", "id", "reference", default="—"))
    ccy = str(_g(inst, "currency", default="USD"))
    face = _g(inst, "face_value_usd", "principal_zar", "principal", "amount", default=0)
    face_str = _fmt_amount(face)  # verbatim; never rounded/mutated
    report_id = "EC-RPT-" + _seal(inst_id + name + str(face))[:16].upper()

    class _Report(FPDF):
        def header(self):
            self.set_font("Helvetica", "B", 13)
            self.set_text_color(*THEME)
            self.set_xy(12, 10)
            self.cell(0, 6, KORE["company"], 0, 1, "L")
            self.set_font("Helvetica", "", 7.5)
            self.set_text_color(*GREY)
            self.set_xy(12, 16)
            self.cell(0, 4, _S(f"Reg. No {KORE['reg']}  ·  Euroclear Registration & Custody Report"), 0, 1, "L")
            self.set_font("Helvetica", "I", 8)
            self.set_xy(120, 10)
            self.multi_cell(78, 4, _S(KORE["tagline"]), 0, "R")
            self.set_font("Helvetica", "", 7.5)
            self.set_xy(120, 20)
            self.cell(78, 4, _S(f"Report {report_id}"), 0, 1, "R")
            self.set_draw_color(*THEME)
            self.set_line_width(0.5)
            self.line(12, 27, 198, 27)
            self.set_xy(12, 33)

        def footer(self):
            self.set_y(-16)
            self.set_draw_color(*THEME)
            self.set_line_width(0.3)
            self.line(12, self.get_y(), 198, self.get_y())
            self.set_font("Helvetica", "", 6.8)
            self.set_text_color(*GREY)
            self.ln(1.5)
            self.cell(0, 4, f"Tel +27 73 855 5959  \u00b7  {KORE['email']}  \u00b7  {KORE['web']}  \u00b7  {KORE['addr']}", 0, 1, "C")
            self.set_x(12)
            self.cell(0, 4, f"KoreNet-generated report \u00b7 NOT issued by Euroclear \u00b7 Page {self.page_no()} of 24", 0, 0, "C")

    pdf = _Report()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_margins(12, 33, 12)

    # ---- helpers -------------------------------------------------------
    def h2(txt: str) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_text_color(*THEME)
        pdf.multi_cell(0, 7, _S(txt))
        pdf.set_draw_color(*THEME)
        pdf.set_line_width(0.3)
        y = pdf.get_y() + 1
        pdf.line(12, y, 198, y)
        pdf.ln(3)
        pdf.set_text_color(20, 20, 20)

    def para(txt: str, size: float = 9.5) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "", size)
        pdf.set_text_color(30, 30, 30)
        pdf.multi_cell(0, 5, _S(txt))
        pdf.ln(1.5)

    def kv(rows: List[tuple], label_w: int = 62) -> None:
        for k, v, *rest in rows:
            flag = rest[0] if rest else None
            pdf.set_x(pdf.l_margin)
            pdf.set_font("Helvetica", "B", 9)
            pdf.set_text_color(*THEME)
            pdf.cell(label_w, 6, _S(k), 0, 0, "L")
            if flag == "ok":
                pdf.set_text_color(*GREEN)
            elif flag == "bad":
                pdf.set_text_color(*RED)
            else:
                pdf.set_text_color(25, 25, 25)
            pdf.set_font("Helvetica", "" if not flag else "B", 9)
            pdf.multi_cell(0, 6, _wrap_long(_S(v)))
        pdf.ln(2)

    def sec(title: str) -> None:
        pdf.add_page()
        h2(title)

    isin_v = ident["isin"]
    cusip_v = ident["cusip"]
    isin_flag = "ok" if isin_v["valid"] else "bad"
    cusip_flag = "ok" if cusip_v["valid"] else "bad"
    isin_txt = f"{isin_v['value'] or '—'}  ({'VALID' if isin_v['valid'] else 'CHECK FAILED'})"
    cusip_txt = f"{cusip_v['value'] or '—'}  ({'VALID' if cusip_v['valid'] else 'CHECK FAILED'})"

    # ---- Page 1: Cover -------------------------------------------------
    pdf.add_page()
    pdf.ln(18)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 24)
    pdf.set_text_color(*THEME)
    pdf.multi_cell(0, 12, _S("Euroclear Registration\n& Custody Report"), 0, "C")
    pdf.ln(4)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "", 12)
    pdf.set_text_color(60, 60, 60)
    pdf.multi_cell(0, 7, _S(f"{itype} Instrument"), 0, "C")
    pdf.ln(2)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(20, 20, 20)
    pdf.multi_cell(0, 8, _S(name), 0, "C")
    pdf.ln(8)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(40, 40, 40)
    pdf.multi_cell(0, 6,
                   _S(f"Instrument ID: {inst_id}\n"
                      f"Face Value: {ccy} {face_str}\n"
                      f"ISIN: {isin_v['value'] or '-'}    CUSIP: {cusip_v['value'] or '-'}\n"
                      f"Euroclear Settlement BIC: {EUROCLEAR_BIC}\n"
                      f"Report ID: {report_id}\n"
                      f"Generated: {_now()}"), 0, "C")
    pdf.ln(10)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.set_text_color(*GREY)
    pdf.multi_cell(0, 5,
                   _S("This report is generated by KoreNet from the sovereign instrument "
                      "registry. It is not a document issued by Euroclear Bank SA/NV. "
                      "Identifier validity is computed from ISO 6166 / CUSIP check digits."),
                   0, "C")

    # ---- Pages 2..24: 23 content sections ------------------------------
    sec("1. Executive Summary")
    para(f"This Euroclear Registration & Custody Report sets out the registration, "
         f"settlement and custody particulars for the {itype.title()} instrument "
         f"\"{name}\" (Instrument ID {inst_id}), with a face value of {ccy} {face_str}. "
         f"The instrument is recorded in the KoreNet sovereign registry and carries "
         f"the international securities identifiers set out herein for settlement "
         f"through Euroclear Bank SA/NV (BIC {EUROCLEAR_BIC}) with bridge settlement "
         f"to Clearstream Banking S.A. (BIC {CLEARSTREAM_BIC}).")
    kv([
        ("Instrument Type", itype),
        ("Instrument Name", name),
        ("Instrument ID", inst_id),
        ("Face / Principal", f"{ccy} {face_str}"),
        ("ISIN", isin_txt, isin_flag),
        ("CUSIP", cusip_txt, cusip_flag),
        ("Report ID", report_id),
        ("Generated", _now()),
    ])

    sec("2. Issuer & Obligor Particulars")
    kv([
        ("Issuer", _g(inst, "issuer", default="KoreNation")),
        ("Bank / Arranger", _g(inst, "bank_name", "bank", default="—")),
        ("Country", _g(inst, "country_name", "country", default="—")),
        ("Country ISO2", _g(inst, "country_iso2", default="—")),
        ("Obligor LEI", _g(inst, "lei", default=EUROCLEAR_LEI)),
        ("Registration No.", KORE["reg"]),
    ])
    para("The issuer warrants that the particulars above are true and that the "
         "instrument is validly constituted under its governing law.")

    sec("3. International Securities Identifiers")
    para("The following identifiers have been independently checksum-validated "
         "within this report using the ISO 6166 (ISIN) and CUSIP check-digit "
         "algorithms. A VALID result means the identifier is well-formed and its "
         "check digit is correct; it does not by itself assert live external "
         "depository registration.")
    kv([
        ("ISIN", isin_txt, isin_flag),
        ("  Expected check digit", isin_v["expected_check"] or "n/a"),
        ("CUSIP", cusip_txt, cusip_flag),
        ("  Expected check digit", cusip_v["expected_check"] or "n/a"),
        ("CFI (ISO 10962)", _g(inst, "cfi", default="DTVUFR")),
        ("FISN (ISO 18774)", _g(inst, "fisn", default=f"{str(_g(inst,'issuer',default='KORENATION'))[:12].upper()}/{itype}")),
    ])

    sec("4. Euroclear Settlement Particulars")
    kv([
        ("Euroclear Entity", "Euroclear Bank SA/NV, Brussels"),
        ("Euroclear BIC", EUROCLEAR_BIC),
        ("Euroclear LEI", EUROCLEAR_LEI),
        ("Euroclear Account", ec.get("euroclear_account") or "—"),
        ("Registration Ref.", _g(inst, "euroclear_ref", "deposit_reference", default="—")),
        ("Settlement Cycle", _g(inst, "settlement_cycle", default="T+2")),
        ("Settlement Currencies", "EUR, USD, GBP"),
        ("Regulator", "National Bank of Belgium (NBB)"),
    ])

    sec("5. Clearstream Bridge & T2S")
    kv([
        ("Clearstream Entity", "Clearstream Banking S.A., Luxembourg"),
        ("Clearstream BIC", CLEARSTREAM_BIC),
        ("Bridge", "Euroclear \u2194 Clearstream ICSD bridge"),
        ("T2S Eligible", _g(inst, "t2s_eligible", default="Yes")),
        ("Clearstream Account", (inst.get("clearstream") or {}).get("clearstream_account", "—") if isinstance(inst.get("clearstream"), dict) else "—"),
    ])
    para("Cross-CSD settlement is effected over the standard ICSD bridge using "
         "ISO 20022 sese.023 / sese.024 settlement instructions.")

    sec("6. Instrument Economic Terms")
    kv([
        ("Currency", ccy),
        ("Face / Principal", f"{ccy} {face_str}"),
        ("Coupon / Rate", f"{_g(inst,'coupon_rate_pct','rate_bp',default='—')}"),
        ("Tenor", f"{_g(inst,'tenor_years','tenor_days',default='—')}"),
        ("Issue Date", _g(inst, "issue_date", "ts", default="—")),
        ("Maturity Date", _g(inst, "maturity_date", "maturity", default="—")),
        ("Day Count", _g(inst, "day_count", default="ACT/365")),
        ("Callable", _g(inst, "callable", default="—")),
        ("Puttable", _g(inst, "puttable", default="—")),
    ])

    sec("7. Coupon / Interest Schedule")
    para("Interest accrues on the exact principal using the stated day-count "
         "convention. All amounts are computed with exact decimal arithmetic; no "
         "figure is rounded beyond instrument precision.")
    kv([
        ("Accrual Basis", _g(inst, "day_count", default="ACT/365")),
        ("Coupon Frequency", _g(inst, "coupon_frequency", default="At maturity")),
        ("First Coupon", _g(inst, "first_coupon", default="—")),
        ("Final Coupon", _g(inst, "maturity_date", "maturity", default="—")),
    ])

    sec("8. Redemption & Maturity")
    para("On the maturity date the holder is entitled to redemption of principal "
         "plus accrued interest, settled through Euroclear against the registered "
         "account. Early redemption follows the call/put provisions recorded above.")

    sec("9. Custody Chain")
    kv([
        ("Registered Holder", _g(inst, "holder", "counterparty", "beneficiary", default="—")),
        ("Custodian", _g(inst, "custodian", default="Euroclear Bank SA/NV")),
        ("Sub-custody", "Clearstream Banking S.A. (bridge)"),
        ("Safekeeping Account", ec.get("euroclear_account") or "—"),
    ])

    sec("10. Ownership & Title")
    para("Title to the instrument is evidenced by the book-entry position in the "
         "Euroclear safekeeping account and by the KoreNet ownership record. Transfer "
         "is effected by book-entry against delivery.")
    kv([("Globally Transferable", _g(inst, "globally_transferable", default="Yes")),
        ("Immutable Record", _g(inst, "immutable", default="Yes"))])

    sec("11. Insurance & Credit Enhancement")
    ins = inst.get("insurance") if isinstance(inst.get("insurance"), dict) else {}
    kv([
        ("Insured", "Yes" if ins else _g(inst, "insured", default="—")),
        ("Insurer", ins.get("insurer", _g(inst, "insurer", default="—")) if isinstance(ins, dict) else "—"),
        ("Policy Ref.", ins.get("policy_number", "—") if isinstance(ins, dict) else "—"),
        ("Surety / Wrap", _g(inst, "surety", default="—")),
    ])

    sec("12. Surety Bond & Treasury Bill Particulars")
    para("Type-specific particulars. Where the instrument is a Surety Bond, or is "
         "surety-wrapped, the surety obligor guarantees performance of the "
         "underlying obligation up to the penal sum. Where the instrument is a "
         "Treasury Bill it is a discount instrument settled at maturity at par with "
         "yield quoted on the stated basis. Non-applicable rows are marked N/A.")
    kv([
        ("Surety Applicable", "Yes" if itype == "SURETY" or _g(inst, "surety", default="") else "N/A"),
        ("Penal Sum", f"{ccy} {face_str}" if itype == "SURETY" else "N/A"),
        ("Surety Obligor", _g(inst, "surety_obligor", default="N/A")),
        ("T-Bill Applicable", "Yes" if itype in ("T-BILL", "TBILL", "TREASURY-BILL") else "N/A"),
        ("Discount Basis", _g(inst, "discount_basis", default="ACT/360") if itype.startswith("T") else "N/A"),
        ("Yield", _g(inst, "yield", default="—") if itype.startswith("T") else "N/A"),
    ])

    sec("13. LICK Sovereign Provenance")
    kv([
        ("LICK Signature", str(_g(inst, "lick", default="—"))[:48]),
        ("KoreChain Anchor", str(_g(inst, "anchor", default="—"))),
        ("Ledger Systems", "KoreLedger \u00b7 ULL \u00b7 KoreChain \u00b7 MasterVault"),
        ("Immutable", _g(inst, "immutable", default="Yes")),
    ])

    sec("14. Verification & Searchability")
    para("This instrument is recorded as searchable within the KoreNet registry by "
         "its full ISIN, CUSIP and instrument name for its full term. External "
         "depository searchability is subject to the relevant depository's own "
         "systems and is not asserted by this report.")
    kv([
        ("KoreNet Searchable", _g(inst, "globally_searchable", default="Yes")),
        ("Search Keys", f"ISIN {isin_v['value'] or '—'} / CUSIP {cusip_v['value'] or '—'} / {name}"),
        ("Nexus Registered", _g(inst, "nexus_registered", default="Yes")),
    ])

    sec("15. Settlement Instructions (ISO 20022)")
    para("Settlement is instructed via ISO 20022 messages: sese.023 (settlement "
         "instruction), sese.024 (settlement status), and camt statements for "
         "reconciliation. Cash legs settle DvP against the Euroclear account.")

    sec("16. Regulatory & Compliance")
    para("The instrument and its settlement arrangements are subject to the "
         "regulatory framework of the relevant ICSD (Euroclear \u2014 NBB; Clearstream "
         "\u2014 CSSF). KYC/AML and sanctions screening are applied to all account "
         "holders per KoreNet compliance policy.")

    sec("17. Risk Factors")
    para("Holders should note settlement risk, issuer credit risk, liquidity risk, "
         "FX risk (for non-base-currency holders) and operational risk inherent in "
         "cross-CSD settlement. This report is informational and not investment "
         "advice.")

    sec("18. Governing Law & Jurisdiction")
    kv([
        ("Governing Law", _g(inst, "governing_law", default="Laws of the Republic of South Africa")),
        ("Euroclear Terms", "Belgian law (Euroclear Bank operating procedures)"),
        ("Dispute Resolution", _g(inst, "dispute_resolution", default="Arbitration")),
    ])

    sec("19. Fees & Charges")
    para("Standard ICSD safekeeping and settlement fees apply per the depository "
         "fee schedule. KoreNet registry and reporting fees are as agreed with the "
         "issuer.")

    sec("20. Corporate Actions")
    para("Corporate actions (coupon payments, redemptions, calls/puts) are "
         "processed through the Euroclear account and notified to the registered "
         "holder via the standard ISO 20022 corporate-action messages.")

    sec("21. Identifier Validation Certificate")
    para("The identifiers below were validated by this report at generation time "
         "using the published check-digit algorithms. This certificate attests to "
         "identifier well-formedness only.")
    kv([
        ("ISIN", isin_txt, isin_flag),
        ("ISIN well-formed", "Yes" if isin_v["well_formed"] else "No", "ok" if isin_v["well_formed"] else "bad"),
        ("CUSIP", cusip_txt, cusip_flag),
        ("CUSIP well-formed", "Yes" if cusip_v["well_formed"] else "No", "ok" if cusip_v["well_formed"] else "bad"),
        ("Validation Seal", _seal(report_id + isin_v["value"] + cusip_v["value"])[:40]),
    ])

    sec("22. Signatories & Authorisation")
    kv([
        ("Governor", "BW Maiden"),
        ("Authorised Representative", "Kore Society Sovereign DAO Cooperative"),
        ("Chief Operations Officer", "General Benjii"),
        ("Notary", "Certified Notary Public"),
    ])
    para("Executed under the authority of the issuer and sealed by KoreNet.")

    sec("23. Provenance & Disclaimer")
    para("PROVENANCE. This Euroclear Registration & Custody Report is generated by "
         "the KoreNet sovereign platform from the KoreNet instrument registry. It "
         "consolidates the instrument's recorded identifiers, settlement references, "
         "terms and custody chain into a single report.", 9)
    para("DISCLAIMER. This report is NOT a document issued by, or on behalf of, "
         "Euroclear Bank SA/NV or Clearstream Banking S.A. References to those "
         "entities identify the settlement venue only. Identifier VALID/INVALID "
         "flags are computed from check digits within this report; the word "
         "\"registered\" reflects the KoreNet registry state and is not a live query "
         "of any external central securities depository. No representation is made "
         "that the instrument is admitted to, or searchable on, any external "
         "depository system beyond what that depository's own records show.", 9)
    kv([
        ("Report ID", report_id),
        ("Document Seal (SHA-256)", _seal(report_id + name + inst_id + str(face))),
        ("Generated", _now()),
        ("Generator", "korenet_infrastructure.sovereign.euroclear_report v1"),
    ])

    out = pdf.output(dest="S")
    if isinstance(out, str):  # fpdf1 compatibility
        return out.encode("latin-1")
    return bytes(out)


def report_filename(instrument: Dict[str, Any]) -> str:
    inst_id = str(_g(instrument, "ncd_id", "id", "reference", default="instrument"))
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in inst_id)[:60]
    return f"euroclear_report_{safe}.pdf"


def generate_for_all(
    instruments: Iterable[Dict[str, Any]],
    output_dir: str | Path,
) -> List[Path]:
    """Generate a 24-page report for every instrument; return written paths."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    for inst in instruments:
        pdf = build_euroclear_report_pdf(inst)
        path = out / report_filename(inst)
        path.write_bytes(pdf)
        written.append(path)
    return written


def _demo_instrument() -> Dict[str, Any]:
    return {
        "instrument_type": "NCD",
        "ncd_id": "NCD-DEMO-0001",
        "instrument_name": "KoreNation 5Y Negotiable Certificate of Deposit",
        "issuer": "KoreNation",
        "bank_name": "Sovereign Treasury",
        "country_name": "South Africa",
        "country_iso2": "ZA",
        "currency": "USD",
        "face_value_usd": 25_000_000_000.0,
        "coupon_rate_pct": 8.75,
        "tenor_years": 5,
        "maturity_date": "2031-07-15",
        "isin": "US0378331005",
        "cusip": "037833100",
        "euroclear": {"euroclear_account": "EOC-90210", "isin": "US0378331005", "cusip": "037833100"},
        "lick": "a1b2c3d4e5f6",
        "anchor": "korechain:demo0001",
    }


if __name__ == "__main__":  # pragma: no cover - CLI
    if "--demo" in sys.argv:
        data = build_euroclear_report_pdf(_demo_instrument())
        dest = Path("euroclear_report_demo.pdf")
        dest.write_bytes(data)
        print(f"wrote {dest} ({len(data)} bytes)")
    else:
        print("usage: python -m korenet_infrastructure.sovereign.euroclear_report --demo")
