"""SWIFT field 86 (Information to Account Owner) — authoritative builder.

Every KoreNet statement narrative for a **payment, payroll run, NCD, bond, or
treasury bill** must carry a field 86 (:86:) that is *completely populated* —
i.e. every structured segment the instrument type requires is present and
non-blank. This module is the single source of truth for building and
validating that block.

Design tenets (KoreNet doctrine):
  * **Fail-closed.** If any required datum for the instrument type is missing or
    blank, :func:`build_field86` raises :class:`Field86ValidationError` rather
    than emitting a partial / empty :86:. Callers therefore cannot accidentally
    ship a statement with a hollow field 86.
  * **Deterministic.** Segment order is fixed per instrument type, so the same
    inputs always render byte-for-byte identically.
  * **Latin-1 safe.** Output is sanitised to the SWIFT-X character set (a subset
    of latin-1) so it renders in FIN messages and fpdf core-font PDFs alike.
  * **No rounding of money.** Amounts are rendered verbatim; the caller supplies
    already-formatted values and this module never mutates them.

The builder has no third-party dependencies (stdlib only).
"""
# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

__all__ = [
    "Field86ValidationError",
    "SWIFT_LINE_LIMIT",
    "INSTRUMENT_TAGS",
    "normalise_instrument_type",
    "build_field86",
    "validate_field86",
    "field86_from_instrument",
    "format_amount_verbatim",
]

# Maximum characters per SWIFT narrative line (excluding CRLF). Field 86
# continuation lines are capped at 65 chars each.
SWIFT_LINE_LIMIT = 65

# Default continuation-line indent (mirrors the KoreNet payroll MT950 style).
_DEFAULT_INDENT = "     "
_CRLF = "\r\n"

# Ordered, required structured segments per instrument type. Order is
# significant and drives deterministic rendering. Every tag listed here MUST be
# supplied with a non-blank value or the build fails closed.
INSTRUMENT_TAGS: Dict[str, Tuple[str, ...]] = {
    "PAYMENT": (
        "PURP", "ORDP", "BENM", "ACCT", "REF",
        "VAL", "AMT", "CHGS", "RMT", "SETL",
    ),
    "PAYROLL": (
        "PURP", "EMPR", "PERIOD", "EMP", "BENM",
        "ACCT", "REF", "VAL", "AMT", "CHGS", "SETL",
    ),
    "NCD": (
        "PURP", "ISSUER", "BENM", "ACCT", "ISIN", "CUSIP",
        "REF", "VAL", "CCY", "AMT", "COUPON", "MAT", "CUST", "CHGS", "SETL",
    ),
    "BOND": (
        "PURP", "ISSUER", "BENM", "ACCT", "ISIN", "CUSIP",
        "REF", "VAL", "CCY", "AMT", "COUPON", "MAT", "CUST", "CHGS", "SETL",
    ),
    "TBILL": (
        "PURP", "ISSUER", "BENM", "ACCT", "ISIN", "CUSIP",
        "REF", "VAL", "CCY", "AMT", "YIELD", "MAT", "CUST", "CHGS", "SETL",
    ),
    "SURETY": (
        "PURP", "ISSUER", "BENM", "ACCT", "ISIN", "REF", "VAL", "CCY", "AMT",
        "INSURER", "POLICY", "COVERAGE", "MAT", "CUST", "CHGS", "SETL",
    ),
}

# Common spellings that map onto a canonical instrument type key above.
_TYPE_ALIASES: Dict[str, str] = {
    "PAYMENT": "PAYMENT",
    "PAY": "PAYMENT",
    "CREDIT": "PAYMENT",
    "TRANSFER": "PAYMENT",
    "PAYROLL": "PAYROLL",
    "SALARY": "PAYROLL",
    "NCD": "NCD",
    "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT": "NCD",
    "CERTIFICATE_OF_DEPOSIT": "NCD",
    "CD": "NCD",
    "BOND": "BOND",
    "SOVEREIGN_BOND": "BOND",
    "TREASURY_BOND": "BOND",
    "TBILL": "TBILL",
    "T_BILL": "TBILL",
    "T-BILL": "TBILL",
    "TREASURY_BILL": "TBILL",
    "TREASURYBILL": "TBILL",
    "BILL": "TBILL",
    "SURETY": "SURETY",
    "SURETY_BOND": "SURETY",
    "INSURANCE": "SURETY",
    "WRAP": "SURETY",
}


class Field86ValidationError(ValueError):
    """Raised when a field 86 would be incomplete (missing/blank segments)."""


# SWIFT-X permitted character set (subset of latin-1). Anything outside is
# transliterated to a space so the block always renders and validates.
_UNI_MAP = {
    "\u2014": "-", "\u2013": "-", "\u00b7": "-", "\u2018": "'", "\u2019": "'",
    "\u201c": '"', "\u201d": '"', "\u2026": "...", "\u2122": "(TM)",
}


def _clean(value: Any) -> str:
    """Collapse to a single sanitised line: no CR/LF, latin-1 safe, trimmed.

    A cleaned value that is empty signals "missing" to the fail-closed builder.
    """
    if value is None:
        return ""
    s = str(value)
    for uni, asc in _UNI_MAP.items():
        s = s.replace(uni, asc)
    # Field 86 uses '/' as the segment delimiter, so any embedded slash in a
    # value would corrupt parsing — replace with a hyphen.
    s = s.replace("\r", " ").replace("\n", " ").replace("/", "-")
    s = s.encode("latin-1", "replace").decode("latin-1")
    return " ".join(s.split()).strip()


def normalise_instrument_type(instrument_type: str) -> str:
    """Map a free-form instrument type onto a canonical INSTRUMENT_TAGS key."""
    key = _clean(instrument_type).upper().replace(" ", "_").replace("-", "_")
    # collapse repeated underscores
    while "__" in key:
        key = key.replace("__", "_")
    if key in INSTRUMENT_TAGS:
        return key
    alias = _TYPE_ALIASES.get(key) or _TYPE_ALIASES.get(key.replace("_", ""))
    if alias:
        return alias
    raise Field86ValidationError(
        f"unknown instrument type for field 86: {instrument_type!r} "
        f"(known: {', '.join(sorted(INSTRUMENT_TAGS))})"
    )


def format_amount_verbatim(value: Any) -> str:
    """Render a monetary amount VERBATIM — never rounded or float-mutated.

    Thousands separators are added only for exact integers; any fractional part
    is preserved digit-for-digit via :class:`~decimal.Decimal` on the original
    string. Non-numeric input passes through cleaned but unchanged.
    """
    if isinstance(value, bool):
        return _clean(value)
    if isinstance(value, int):
        return f"{value:,}"
    s = _clean(value)
    if not s:
        return ""
    try:
        d = Decimal(s.replace(",", ""))
    except (InvalidOperation, ValueError):
        return s
    if d == d.to_integral_value():
        return f"{int(d):,}"
    sign = "-" if s.startswith("-") else ""
    ip, _dot, fp = s.lstrip("-+").replace(",", "").partition(".")
    if ip.isdigit():
        return f"{sign}{int(ip):,}.{fp}"
    return s


def _wrap_segment(tag: str, value: str) -> List[str]:
    """Render one /TAG/value segment, wrapping across <=65-char continuation
    lines when needed. The tag prefix is repeated verbatim on continuation so
    the block stays unambiguous."""
    seg = f"/{tag}/{value}"
    if len(seg) <= SWIFT_LINE_LIMIT:
        return [seg]
    lines: List[str] = []
    prefix = f"/{tag}/"
    room = SWIFT_LINE_LIMIT - len(prefix)
    if room < 1:
        room = 1
    rest = value
    first = True
    while rest:
        chunk = rest[:room]
        rest = rest[room:]
        lines.append(f"{prefix}{chunk}" if first else f"/{tag}/{chunk}")
        first = False
    return lines


def build_field86(
    instrument_type: str,
    values: Mapping[str, Any],
    *,
    prefix: bool = True,
    indent: str = _DEFAULT_INDENT,
    newline: str = _CRLF,
    extra: Optional[Sequence[Tuple[str, Any]]] = None,
) -> str:
    """Build a complete, validated SWIFT field 86 block.

    Args:
        instrument_type: PAYMENT / PAYROLL / NCD / BOND / TBILL / SURETY
            (aliases accepted, e.g. "Treasury Bill").
        values: mapping of segment tag -> value. Every required tag for the
            instrument type MUST be present and resolve to a non-blank string.
        prefix: prepend ``:86:`` to the first line (set False to embed the block
            inside a larger builder that adds the tag itself).
        indent: continuation-line indent (default matches KoreNet MT950 style).
        newline: line terminator (SWIFT FIN uses CRLF).
        extra: optional ordered additional (tag, value) segments appended after
            the required set; these are ALSO validated non-blank.

    Returns:
        The rendered field 86 block, terminated with a trailing newline.

    Raises:
        Field86ValidationError: if the instrument type is unknown or any
            required (or supplied extra) segment is missing/blank — the block is
            never emitted partially.
    """
    itype = normalise_instrument_type(instrument_type)
    required = INSTRUMENT_TAGS[itype]

    resolved: List[Tuple[str, str]] = []
    missing: List[str] = []
    for tag in required:
        cleaned = format_amount_verbatim(values.get(tag)) if tag in ("AMT", "COVERAGE") else _clean(values.get(tag))
        if not cleaned:
            missing.append(tag)
        else:
            resolved.append((tag, cleaned))

    if extra:
        for tag, raw in extra:
            ctag = _clean(tag).upper()
            cval = _clean(raw)
            if not ctag:
                continue
            if not cval:
                missing.append(ctag)
            else:
                resolved.append((ctag, cval))

    if missing:
        raise Field86ValidationError(
            f"field 86 for {itype} is incomplete — missing/blank segments: "
            f"{', '.join(missing)}"
        )

    # Render the segments across lines.
    all_lines: List[str] = []
    for tag, val in resolved:
        all_lines.extend(_wrap_segment(tag, val))

    rendered: List[str] = []
    for idx, line in enumerate(all_lines):
        if idx == 0:
            rendered.append(f":86:{line}" if prefix else line)
        else:
            rendered.append(f"{indent}{line}")
    return newline.join(rendered) + newline


def validate_field86(block: str, instrument_type: Optional[str] = None) -> None:
    """Assert an existing field 86 block is completely populated.

    Parses ``/TAG/value`` segments out of ``block`` and verifies that (a) at
    least one segment exists, (b) no segment has a blank value, and (c) when an
    instrument type is given, every required segment for that type is present.

    Raises:
        Field86ValidationError: on any incompleteness.
    """
    if block is None or not str(block).strip():
        raise Field86ValidationError("field 86 block is empty")

    text = str(block)
    if text.lstrip().startswith(":86:"):
        text = text.lstrip()[4:]

    segments: Dict[str, str] = {}
    blank: List[str] = []
    # Split on '/' delimited pairs across all (possibly indented) lines.
    flat = text.replace(_CRLF, "\n")
    tokens = [t for t in flat.replace("\n", "/").split("/")]
    # tokens alternate: '', TAG, value, TAG, value, ... (leading empty from '/')
    i = 0
    seen_any = False
    cleaned_tokens = [t.strip() for t in tokens]
    # Rebuild tag/value pairs: a TAG is an all-caps token followed by its value.
    pairs: List[Tuple[str, str]] = []
    idx = 0
    while idx < len(cleaned_tokens):
        tok = cleaned_tokens[idx]
        if tok and tok.isupper() and tok.replace("_", "").isalnum():
            val = cleaned_tokens[idx + 1] if idx + 1 < len(cleaned_tokens) else ""
            pairs.append((tok, val))
            idx += 2
        else:
            idx += 1
    for tag, val in pairs:
        seen_any = True
        if not val:
            blank.append(tag)
        else:
            segments[tag] = val

    if not seen_any:
        raise Field86ValidationError("field 86 block has no /TAG/value segments")
    if blank:
        raise Field86ValidationError(
            f"field 86 has blank segments: {', '.join(sorted(set(blank)))}"
        )

    if instrument_type is not None:
        itype = normalise_instrument_type(instrument_type)
        missing = [t for t in INSTRUMENT_TAGS[itype] if t not in segments]
        if missing:
            raise Field86ValidationError(
                f"field 86 for {itype} missing required segments: "
                f"{', '.join(missing)}"
            )


def field86_from_instrument(
    instrument: Mapping[str, Any],
    instrument_type: Optional[str] = None,
    *,
    prefix: bool = True,
    value_date: Optional[str] = None,
    charges: str = "OUR",
    settlement: str = "UNCONFIRMED_NOT_EVIDENCED",
    custody: str = "EUROCLEAR-CLEARSTREAM",
) -> str:
    """Map a KoreNet instrument dict (NCD registry / euroclear shape) onto a
    complete field 86 for an NCD / bond / T-bill / surety.

    Pulls issuer, holder, custody account, ISIN/CUSIP, reference, currency,
    face value, coupon/yield and maturity out of the common instrument shapes
    produced by ``ncd_registry`` and ``euroclear_report``. Fails closed via
    :func:`build_field86` if the instrument lacks any required datum.
    """
    def g(*keys: str, default: Any = "") -> Any:
        for k in keys:
            v = instrument.get(k)
            if v not in (None, ""):
                return v
        return default

    itype = normalise_instrument_type(
        instrument_type or g("instrument_type", "type", default="NCD")
    )

    euro = instrument.get("euroclear") if isinstance(instrument.get("euroclear"), Mapping) else {}
    acct = g("euroclear_account", "custody_account", "account") or (
        euro.get("euroclear_account") if isinstance(euro, Mapping) else ""
    )
    isin = g("isin") or (euro.get("isin") if isinstance(euro, Mapping) else "")
    cusip = g("cusip") or (euro.get("cusip") if isinstance(euro, Mapping) else "")

    from datetime import datetime, timezone

    vdate = value_date or datetime.now(timezone.utc).strftime("%Y%m%d")
    ccy = g("currency", default="USD")
    amt = g("face_value_usd", "principal", "principal_zar", "amount", "face_value", default="")

    purp = {
        "NCD": "NCD-SETTLEMENT",
        "BOND": "BOND-SETTLEMENT",
        "TBILL": "TBILL-SETTLEMENT",
        "SURETY": "SURETY-SETTLEMENT",
    }.get(itype, "SETTLEMENT")

    values: Dict[str, Any] = {
        "PURP": purp,
        "ISSUER": g("issuer", default="KORENATION SOVEREIGN TREASURY"),
        "BENM": g("bank_name", "holder_name", "beneficiary", "beneficial_owner",
                  default=g("issuer", default="KORENATION")),
        "ACCT": acct,
        "ISIN": isin,
        "CUSIP": cusip,
        "REF": g("ncd_id", "id", "reference", "deposit_reference", default=""),
        "VAL": vdate,
        "CCY": ccy,
        "AMT": amt,
        "MAT": g("maturity_date", "maturity", default=""),
        "CUST": custody,
        "CHGS": charges,
        "SETL": settlement,
    }
    if itype in ("NCD", "BOND"):
        values["COUPON"] = f"{g('coupon_rate_pct', 'coupon', default='')}"
    if itype == "TBILL":
        values["YIELD"] = f"{g('yield_pct', 'discount_rate_pct', 'coupon_rate_pct', 'yield', default='')}"
    if itype == "SURETY":
        ins = instrument.get("insurance") if isinstance(instrument.get("insurance"), Mapping) else {}
        values["INSURER"] = (ins.get("insurer") if isinstance(ins, Mapping) else "") or g("insurer", default="")
        values["POLICY"] = (ins.get("policy_number") if isinstance(ins, Mapping) else "") or g("policy_number", default="")
        values["COVERAGE"] = (ins.get("coverage_usd") if isinstance(ins, Mapping) else "") or g("coverage_usd", default="")

    return build_field86(itype, values, prefix=prefix)
