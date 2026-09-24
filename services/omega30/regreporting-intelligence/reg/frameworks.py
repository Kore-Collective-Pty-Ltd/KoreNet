"""Regulatory framework registry and report inventory / due-calendar helpers.

Static, deterministic domain knowledge for Regulatory Reporting Intelligence.
Provides the known framework catalogue (Basel III/IV, CRS, FATCA, MiFIR and a
generic fallback) and a read-only report-inventory / due-calendar projection
over a set of obligations. SHADOW-MODE: this module reads and labels; it submits
nothing.
"""

from __future__ import annotations

from typing import Dict, List

from .models import FilingStatus, Obligation

# Framework codes.
BASEL_III = "BASEL_III"
BASEL_IV = "BASEL_IV"
CRS = "CRS"
FATCA = "FATCA"
MIFIR = "MIFIR"
GENERIC = "GENERIC"

# Known framework code -> human-readable label. Unknown codes fall back to the
# GENERIC treatment; the service still scores them (generic regime support).
KNOWN_FRAMEWORKS: Dict[str, str] = {
    BASEL_III: "Basel III (capital / liquidity)",
    BASEL_IV: "Basel IV (revised capital framework)",
    CRS: "Common Reporting Standard (OECD AEOI)",
    FATCA: "Foreign Account Tax Compliance Act",
    MIFIR: "Markets in Financial Instruments Regulation",
    GENERIC: "Generic regulatory regime",
}


def is_known(code: str) -> bool:
    return code in KNOWN_FRAMEWORKS


def framework_label(code: str) -> str:
    return KNOWN_FRAMEWORKS.get(code, KNOWN_FRAMEWORKS[GENERIC])


def build_calendar(obligations: List[Obligation]) -> List[dict]:
    """Read-only report inventory & due-calendar.

    Flattens every filing across the supplied obligations into a due-vs-filed
    row with a deterministic ``late`` flag. Files nothing.
    """

    rows: List[dict] = []
    for o in obligations:
        for f in o.filings:
            late = (
                f.status == FilingStatus.FILED
                and f.filed_day is not None
                and f.filed_day > f.due_day
            )
            rows.append(
                {
                    "obligation": o.obligation,
                    "filingId": f.id,
                    "framework": f.framework,
                    "frameworkLabel": framework_label(f.framework),
                    "jurisdiction": f.jurisdiction,
                    "status": f.status.value,
                    "dueDay": f.due_day,
                    "filedDay": f.filed_day,
                    "late": late,
                    "missing": f.status == FilingStatus.MISSING,
                    "fieldsExpected": f.fields_expected,
                    "fieldsPresent": f.fields_present,
                }
            )
    rows.sort(
        key=lambda r: (0 if r["missing"] else (1 if r["late"] else 2), r["dueDay"])
    )
    return rows
