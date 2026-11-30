"""Domain rules from the 7.7.7 manifest: data protection, mirrors, finality, cards.

Every function here is pure: it evaluates supplied evidence and never moves
value, mutates a ledger or calls an external system.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Mapping, Sequence

from korenet_infrastructure.release777.canonical import (
    MoneyFormatError,
    parse_decimal_string,
)

ZERO = Decimal("0")
ZERO_VARIANCE_TOKEN = "reconciliationVariance0.00"
USETTLE_INTERNAL = "USETTLE_INTERNAL"

# Field-name token sequences that may never appear in a general-surface payload:
# security.prohibitedGeneralSurfaceData plus aliases. A key is prohibited when
# its camelCase/snake_case tokens contain any of these sequences, so
# ``cvvCode`` and ``signingPrivateKeyPem`` are caught as well as ``cvv``.
_PROHIBITED_TOKENS = (
    (("pan",), "fullPAN"),
    (("fullpan",), "fullPAN"),
    (("primary", "account", "number"), "fullPAN"),
    (("card", "number"), "fullPAN"),
    (("cardnumber",), "fullPAN"),
    (("cvv",), "CVV"),
    (("cvv2",), "CVV"),
    (("cvc",), "CVC"),
    (("cvc2",), "CVC"),
    (("pin",), "PIN"),
    (("pinblock",), "PIN"),
    (("pin", "block"), "PIN"),
    (("track", "data"), "trackData"),
    (("trackdata",), "trackData"),
    (("track1",), "trackData"),
    (("track2",), "trackData"),
    (("chip", "authentication", "data"), "chipAuthenticationData"),
    (("private", "key"), "privateKey"),
    (("privatekey",), "privateKey"),
    (("seed", "phrase"), "seedPhrase"),
    (("seedphrase",), "seedPhrase"),
    (("mnemonic",), "seedPhrase"),
)
# Keys whose value is an exact monetary DECIMAL_STRING; a large amount is not a PAN.
MONETARY_KEYS = frozenset({"amount", "reconciliationVariance"})
_DIGIT_GROUPS = re.compile(r"(?<![\dA-Za-z])\d+(?:[ .-]\d+)*(?![\dA-Za-z])")
_PEM_PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
# Only an amount with minor units is exempt; a bare 13-19 digit "amount" is
# indistinguishable from a PAN and is rejected (fail-closed).
_MONEY_VALUE = re.compile(r"-?(0|[1-9]\d*)\.\d+")


def _key_tokens(key: str) -> List[str]:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", key)
    return [t for t in re.split(r"[^A-Za-z0-9]+", spaced.lower()) if t]


def _prohibited_key(key: str) -> str | None:
    tokens = _key_tokens(key)
    for sequence, category in _PROHIBITED_TOKENS:
        size = len(sequence)
        if any(
            tuple(tokens[i : i + size]) == sequence
            for i in range(len(tokens) - size + 1)
        ):
            return category
    return None


def _contains_pan(text: str) -> bool:
    # Card numbers may be grouped ("4111 1111 1111 1111") and followed by more
    # digits (e.g. a CVV); every run of consecutive groups totalling 13-19 digits
    # is checked, not only the longest match.
    for match in _DIGIT_GROUPS.finditer(text):
        groups = re.split(r"[ .-]", match.group(0))
        for start in range(len(groups)):
            digits = ""
            for group in groups[start:]:
                digits += group
                if len(digits) > 19:
                    break
                if len(digits) >= 13 and _looks_like_pan(digits):
                    return True
    return False


def luhn_valid(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _looks_like_pan(digits: str) -> bool:
    # Issuer-prefix + length + Luhn keeps timestamps and build IDs from matching.
    length = len(digits)
    issuer_match = (
        (digits.startswith("4") and length in (13, 16, 19))
        or (51 <= int(digits[:2]) <= 55 and length == 16)
        or (2221 <= int(digits[:4]) <= 2720 and length == 16)
        or (digits[:2] in ("34", "37") and length == 15)
        or (
            (digits.startswith("6011") or digits.startswith("65"))
            and 16 <= length <= 19
        )
        or (644 <= int(digits[:3]) <= 649 and 16 <= length <= 19)
    )
    return issuer_match and luhn_valid(digits)


def scan_prohibited(value: Any, path: str = "$", key: str | None = None) -> List[str]:
    """Return JSON paths that carry prohibited card / key material."""
    hits: List[str] = []
    if isinstance(value, Mapping):
        for child_key, child in value.items():
            name = str(child_key)
            child_path = f"{path}.{name}"
            category = _prohibited_key(name)
            if category is not None and child not in (None, "", [], {}):
                hits.append(f"{child_path} ({category})")
            if _contains_pan(name):
                hits.append(f"{child_path} (fullPAN in key)")
            hits.extend(scan_prohibited(child, child_path, name))
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            hits.extend(scan_prohibited(child, f"{path}[{index}]", key))
    elif isinstance(value, bool) or value is None:
        pass
    elif isinstance(value, float):
        # repr keeps every digit of an integral float PAN (e.g. 4111111111111111.0).
        if _contains_pan(format(value, "f")):
            hits.append(f"{path} (fullPAN)")
    elif isinstance(value, (str, int)):
        text = str(value)
        if (
            key in MONETARY_KEYS
            and isinstance(value, str)
            and _MONEY_VALUE.fullmatch(text)
        ):
            return hits
        if _contains_pan(text):
            hits.append(f"{path} (fullPAN)")
        if isinstance(value, str) and _PEM_PRIVATE_KEY.search(text):
            hits.append(f"{path} (privateKey)")
    return hits


def mask_pan(pan: str) -> str:
    """First six / last four masking for presentation surfaces."""
    digits = re.sub(r"\D", "", pan)
    if not 13 <= len(digits) <= 19:
        raise ValueError("PAN must contain 13-19 digits")
    return digits[:6] + "*" * (len(digits) - 10) + digits[-4:]


# --------------------------------------------------------------------------- #
# Treasury mirror rule: ONE_ECONOMIC_VALUE_NO_DOUBLE_COUNTING
# --------------------------------------------------------------------------- #
@dataclass
class MirrorCheckResult:
    passed: bool
    totals: Dict[str, str] = field(default_factory=dict)
    violations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "totals": dict(self.totals),
            "violations": list(self.violations),
        }


def check_mirror_no_double_count(
    positions: Sequence[Mapping[str, Any]]
) -> MirrorCheckResult:
    """Count each economic value exactly once; mirrors must match their primary exactly."""
    if not positions:
        return MirrorCheckResult(passed=False, violations=["NO_POSITIONS"])

    violations: List[str] = []
    by_id: Dict[str, Mapping[str, Any]] = {}
    primaries_by_value: Dict[str, str] = {}
    amounts: Dict[str, Decimal] = {}

    for position in positions:
        pid = position.get("positionId")
        if not isinstance(pid, str) or not pid:
            violations.append("POSITION_ID_MISSING")
            continue
        if pid in by_id:
            violations.append(f"DUPLICATE_POSITION:{pid}")
            continue
        by_id[pid] = position
        try:
            amounts[pid] = parse_decimal_string(position.get("amount"))
        except MoneyFormatError as exc:
            violations.append(f"AMOUNT_INVALID:{pid}:{exc}")
        if not position.get("currency") or not position.get("economicValueId"):
            violations.append(f"POSITION_INCOMPLETE:{pid}")
        kind = position.get("kind")
        if kind == "PRIMARY":
            value_id = str(position.get("economicValueId"))
            if value_id in primaries_by_value:
                violations.append(
                    f"DOUBLE_COUNT:{value_id}:{primaries_by_value[value_id]},{pid}"
                )
            else:
                primaries_by_value[value_id] = pid
        elif kind != "MIRROR":
            violations.append(f"POSITION_KIND_INVALID:{pid}")

    for pid, position in by_id.items():
        if position.get("kind") != "MIRROR":
            continue
        primary = by_id.get(str(position.get("mirrorOf")))
        if primary is None or primary.get("kind") != "PRIMARY":
            violations.append(f"ORPHAN_MIRROR:{pid}")
            continue
        if (
            primary.get("economicValueId") != position.get("economicValueId")
            or primary.get("currency") != position.get("currency")
            or amounts.get(pid) != amounts.get(str(primary.get("positionId")))
        ):
            violations.append(f"MIRROR_MISMATCH:{pid}")

    totals: Dict[str, Decimal] = {}
    for pid in primaries_by_value.values():
        if pid in amounts:
            currency = str(by_id[pid].get("currency"))
            totals[currency] = totals.get(currency, ZERO) + amounts[pid]

    return MirrorCheckResult(
        passed=not violations,
        totals={currency: str(total) for currency, total in sorted(totals.items())},
        violations=violations,
    )


# --------------------------------------------------------------------------- #
# Finality
# --------------------------------------------------------------------------- #
@dataclass
class FinalityResult:
    final: bool
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {"final": self.final, "reasons": list(self.reasons)}


def _zero_variance(evidence: Mapping[str, Any]) -> List[str]:
    try:
        variance = parse_decimal_string(evidence.get("reconciliationVariance"))
    except MoneyFormatError as exc:
        return [f"RECONCILIATION_VARIANCE_INVALID:{exc}"]
    if variance == ZERO:
        return []
    return [f"RECONCILIATION_VARIANCE_NONZERO:{evidence.get('reconciliationVariance')}"]


def evaluate_financial_finality(evidence: Mapping[str, Any]) -> FinalityResult:
    """externalFinalityVerified && ledgerPostingVerified && reconciliationVariance == 0.00."""
    reasons: List[str] = []
    if evidence.get("finalitySource") == USETTLE_INTERNAL:
        reasons.append("USETTLE_INTERNAL_FINALITY_IS_NOT_EXTERNAL_BANK_CREDIT")
    elif evidence.get("externalFinalityVerified") is not True:
        reasons.append("EXTERNAL_FINALITY_NOT_VERIFIED")
    if evidence.get("ledgerPostingVerified") is not True:
        reasons.append("LEDGER_POSTING_NOT_VERIFIED")
    reasons.extend(_zero_variance(evidence))
    return FinalityResult(final=not reasons, reasons=reasons)


def missing_requirements(
    required: Iterable[str], evidence: Mapping[str, Any]
) -> List[str]:
    """Each requirement must be literally ``True``; the zero-variance token is checked exactly."""
    missing: List[str] = []
    for name in required:
        if name == ZERO_VARIANCE_TOKEN:
            missing.extend(_zero_variance(evidence))
        elif evidence.get(name) is not True:
            missing.append(name)
    return missing


def evaluate_settlement(
    route: str, evidence: Mapping[str, Any], manifest: Mapping[str, Any]
) -> FinalityResult:
    """Route-specific finality. An ISO 20022 message that was only sent is never final."""
    dlt_iso = manifest["dltIso"]
    if route == "DLT_TO_WALLET":
        reasons = missing_requirements(dlt_iso["dltToWalletRequires"], evidence)
    elif route == "DLT_TO_BANK":
        reasons = missing_requirements(dlt_iso["dltToBankRequires"], evidence)
        reasons.extend(
            r for r in evaluate_financial_finality(evidence).reasons if r not in reasons
        )
    elif route == "ISO20022":
        reasons = [
            f"ISO_TRACKING_MISSING:{key}"
            for key in manifest["crmAddOn"]["iso20022Tracking"]
            if not evidence.get(key)
        ]
        if dlt_iso.get("isoSentIsNotFinal") and evidence.get("isoStatus") == "SENT":
            reasons.append("ISO_SENT_IS_NOT_FINAL")
        reasons.extend(evaluate_financial_finality(evidence).reasons)
    else:
        raise ValueError(f"unknown settlement route {route!r}")
    return FinalityResult(final=not reasons, reasons=reasons)


def self_settle_eligible(evidence: Mapping[str, Any]) -> bool:
    return (
        evidence.get("verified") is True and evaluate_financial_finality(evidence).final
    )


# --------------------------------------------------------------------------- #
# Cards
# --------------------------------------------------------------------------- #
CARD_EVIDENCE_FIELDS = (
    ("programAuthorityRequired", "programAuthorityEvidence"),
    ("binSponsorshipEvidenceRequired", "binSponsorshipEvidence"),
    ("networkCertificationRequired", "networkCertificationEvidence"),
    ("issuerProcessorEvidenceRequired", "issuerProcessorEvidence"),
)


def evaluate_card_issuance(
    request: Mapping[str, Any], manifest: Mapping[str, Any]
) -> List[str]:
    """Return blocking reasons for a card issuance request (empty list = eligible)."""
    cards = manifest["cards"]
    reasons: List[str] = []
    if request.get("network") not in cards["networks"]:
        reasons.append(f"NETWORK_NOT_SUPPORTED:{request.get('network')}")
    if request.get("cardType") not in cards["cardTypes"]:
        reasons.append(f"CARD_TYPE_NOT_SUPPORTED:{request.get('cardType')}")
    for flag, evidence_key in CARD_EVIDENCE_FIELDS:
        if cards.get(flag) and not request.get(evidence_key):
            reasons.append(f"EVIDENCE_MISSING:{evidence_key}")
    reasons.extend(f"PROHIBITED_DATA:{hit}" for hit in scan_prohibited(request))
    return reasons


def processor_outcome_disposition(outcome: Any, manifest: Mapping[str, Any]) -> str:
    """Only explicit APPROVED/DECLINED are terminal; anything else reconciles, never retries blindly."""
    if outcome in ("APPROVED", "DECLINED"):
        return str(outcome)
    return str(manifest["cards"]["unknownProcessorOutcome"])
