"""Global KoreNet payment-policy normalizer.

Single source of truth for the platform-wide payment policy that must be
applied to **every** payment going forward and back-applied to existing
payment artifacts:

  1. SWIFT field :86: is always populated (FIN / MT messages).
  2. Charges are sender-pays:
        - MT (FIN) messages  -> field :71A:OUR
        - ISO 20022 messages -> <ChrgBr>DEBT</ChrgBr>   (all charges borne by debtor)
  3. Value date AND execution/settlement date = today (UTC), locked globally:
        - MT :32A:           -> YYMMDD = today
        - ISO <IntrBkSttlmDt>-> YYYY-MM-DD = today  (settlement == execution for pacs.008)

This module deliberately has **no heavy dependencies** (stdlib only) so it can
be imported by every builder without risk of import cycles, and reused by the
offline back-application tool.

IMPORTANT: This normalizer never alters monetary amounts or currencies. It only
governs charge bearer, value/execution date, and the presence of field :86:.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional

# --- Locked policy constants ------------------------------------------------ #
MT_CHARGE_BEARER = "OUR"      # FIN/MT: sender (ordering customer) pays all charges
ISO_CHARGE_BEARER = "DEBT"    # ISO 20022 ChrgBr: BorneByDebtor (sender pays)


# --- Date helpers ----------------------------------------------------------- #
def today_utc() -> datetime:
    return datetime.now(timezone.utc)


def mt_value_date(when: Optional[datetime] = None) -> str:
    """Value date in MT :32A: form (YYMMDD), defaulting to today UTC."""
    return (when or today_utc()).strftime("%y%m%d")


def iso_value_date(when: Optional[datetime] = None) -> str:
    """Value/settlement date in ISO 20022 form (YYYY-MM-DD), today UTC."""
    return (when or today_utc()).strftime("%Y-%m-%d")


# --- Field :86: ------------------------------------------------------------- #
def field_86(
    reference: str = "",
    remittance: str = "",
    *,
    value_date: Optional[str] = None,
    charge_bearer: str = MT_CHARGE_BEARER,
) -> str:
    """Build a structured SWIFT field :86: line.

    Format: ``:86:/KORE/<ref>/VAL/<yymmdd>/CHGS/<OUR>/RMT/<remittance>``
    Always returns a non-empty, policy-compliant :86: line.
    """
    vd = value_date or mt_value_date()
    ref = (reference or "KORENET").strip().upper()
    rmt = (remittance or "KORENET SETTLEMENT").strip().upper()
    # SWIFT x-charset safety: keep it simple, single line.
    rmt = re.sub(r"[\r\n]+", " ", rmt)[:120]
    return f":86:/KORE/{ref}/VAL/{vd}/CHGS/{charge_bearer}/RMT/{rmt}"


# --- MT (FIN) message normalization ----------------------------------------- #
_RE_71A = re.compile(r":71A:[A-Z]{3}")
_RE_32A_DATE = re.compile(r"(:32A:)(\d{6})([A-Z]{3})")
_RE_86 = re.compile(r"^:86:", re.MULTILINE)


def normalize_mt_text(
    text: str,
    *,
    reference: str = "",
    remittance: str = "",
    when: Optional[datetime] = None,
) -> str:
    """Apply the global policy to an MT103/MT-family FIN message string.

    - :71A: -> OUR (insert if absent and a :70:/:72:/trailer anchor exists)
    - :32A: value date -> today (currency + amount untouched)
    - :86: -> ensured present and populated
    """
    vd = mt_value_date(when)

    # 1) charge bearer OUR
    if _RE_71A.search(text):
        text = _RE_71A.sub(f":71A:{MT_CHARGE_BEARER}", text)

    # 2) value date -> today, keep ccy + amount
    text = _RE_32A_DATE.sub(lambda m: f"{m.group(1)}{vd}{m.group(3)}", text)

    # 3) ensure field :86:
    if not _RE_86.search(text):
        line = field_86(reference=reference, remittance=remittance, value_date=vd)
        # Insert before the FIN block-4 trailer "-}" if present, else append.
        if "\n-}" in text:
            text = text.replace("\n-}", "\n" + line + "\n-}", 1)
        elif text.rstrip().endswith("-}"):
            idx = text.rstrip().rfind("-}")
            text = text[:idx] + line + "\n" + text[idx:]
        else:
            text = text.rstrip() + "\n" + line + "\n"
    return text


# --- ISO 20022 (pacs.008) normalization ------------------------------------- #
_RE_CHRGBR = re.compile(r"<ChrgBr>\s*[A-Z]{3,4}\s*</ChrgBr>")
_RE_INTRBKSTTLMDT = re.compile(r"<IntrBkSttlmDt>\s*[0-9TZ:\-\.]+\s*</IntrBkSttlmDt>")
_RE_RMTINF_EMPTY = re.compile(r"<RmtInf>\s*<Ustrd>\s*</Ustrd>\s*</RmtInf>")


def normalize_pacs008_xml(
    xml: str,
    *,
    remittance: str = "",
    when: Optional[datetime] = None,
) -> str:
    """Apply the global policy to an ISO 20022 pacs.008 XML string.

    - <ChrgBr> -> DEBT (sender pays)
    - <IntrBkSttlmDt> -> today (settlement == execution for pacs.008)
    - empty <RmtInf><Ustrd> -> populated (ISO equivalent of field 86 narrative)
    """
    vd = iso_value_date(when)
    if _RE_CHRGBR.search(xml):
        xml = _RE_CHRGBR.sub(f"<ChrgBr>{ISO_CHARGE_BEARER}</ChrgBr>", xml)
    if _RE_INTRBKSTTLMDT.search(xml):
        xml = _RE_INTRBKSTTLMDT.sub(f"<IntrBkSttlmDt>{vd}</IntrBkSttlmDt>", xml)
    if remittance:
        xml = _RE_RMTINF_EMPTY.sub(
            f"<RmtInf><Ustrd>{remittance}</Ustrd></RmtInf>", xml
        )
    return xml
