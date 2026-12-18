"""Domain classification and competency mapping.

Routes each registry module to exactly one school (its home) plus zero or more
secondary schools, and derives competency keys.  Classification is a routing
decision over observed text (name, aliases, path, description), scored by
keyword hits with word-boundary-aware matching so that short keywords such as
``ai`` or ``ci`` do not fire inside unrelated words.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

from .discovery import ModuleRecord
from .schools import SCHOOLS

# Security / compliance requirement tags derived from doctrine keywords that
# appear in a module's own metadata.  These are *observed-mention* tags.
_SECURITY_TAGS = {
    "workload identity": "workload-identity",
    "key vault": "key-vault",
    "keyvault": "key-vault",
    "mtls": "mtls",
    "lick": "lick-signature",
    "hmac": "hmac-signing",
    "jwt": "jwt",
    "rbac": "rbac",
    "zero-trust": "zero-trust",
    "zero trust": "zero-trust",
    "oidc": "oidc",
    "non-root": "non-root-container",
    "readonlyrootfilesystem": "read-only-rootfs",
}
_COMPLIANCE_TAGS = {
    "pci": "PCI-DSS",
    "gdpr": "GDPR",
    "iso 20022": "ISO 20022",
    "iso20022": "ISO 20022",
    "fatf": "FATF",
    "aml": "AML",
    "kyc": "KYC",
    "sanction": "Sanctions",
    "basel": "Basel III",
    "mifid": "MiFID II",
    "popia": "POPIA",
    "psd2": "PSD2",
    "swift csp": "SWIFT CSP",
}


def _tokens(rec: ModuleRecord) -> str:
    parts = [
        rec.canonical_name,
        rec.source_location,
        rec.description,
        " ".join(rec.aliases),
        rec.parent_system or "",
        rec.owning_domain or "",
    ]
    text = " ".join(p for p in parts if p).lower()
    # normalise separators so "KoreVault.Module" and "kore-vault" both tokenise
    return re.sub(r"[._/\\\-]+", " ", text) + " " + text


def _hit(keyword: str, text: str) -> int:
    kw = keyword.lower()
    if len(kw) <= 3:
        return len(re.findall(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", text))
    return text.count(kw)


def score_schools(rec: ModuleRecord) -> List[Tuple[str, int]]:
    text = _tokens(rec)
    name_text = (
        re.sub(r"[._/\\\-]+", " ", rec.canonical_name.lower())
        + " "
        + rec.canonical_name.lower()
    )
    scored = []
    for school in SCHOOLS:
        score = 0
        for kw in school["keywords"]:
            hits = _hit(kw, text)
            if hits:
                score += min(hits, 3)
                if _hit(kw, name_text):
                    score += 3  # name hits are much stronger evidence than path/desc
        if score:
            scored.append((school["key"], score))
    scored.sort(key=lambda x: (-x[1], x[0]))
    return scored


def classify(rec: ModuleRecord) -> ModuleRecord:
    scored = score_schools(rec)
    home = None
    if scored and scored[0][1] >= 3:
        home = scored[0][0]
    if home is None:
        for school in SCHOOLS:
            if rec.category in school["default_for"]:
                home = school["key"]
                break
    if home is None:
        home = scored[0][0] if scored else "software-engineering"
    rec.school = home
    rec.domain = rec.owning_domain or home
    secondary = [k for k, s in scored[1:4] if s >= 3 and k != home]
    rec.competencies = [f"{home}:{rec.category}"] + [
        f"{k}:{rec.category}" for k in secondary
    ]

    text = _tokens(rec)
    rec.security_requirements = sorted(
        {tag for kw, tag in _SECURITY_TAGS.items() if kw in text}
    )
    rec.compliance_requirements = sorted(
        {tag for kw, tag in _COMPLIANCE_TAGS.items() if kw in text}
    )
    return rec


def classify_all(records: List[ModuleRecord]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for rec in records:
        classify(rec)
        counts[rec.school or "unclassified"] = (
            counts.get(rec.school or "unclassified", 0) + 1
        )
    return dict(sorted(counts.items()))
