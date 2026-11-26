"""UK local payments — sort code / account number modulus validation.

Implements the Vocalink "Validating account numbers" modulus checking
procedure for the wise.korenet.cloud omega-777 surface:

  * Algorithms: MOD10, MOD11, DBLAL (double-alternate).
  * Exception rules 1-14, including the exception 2/9 weight
    substitution (Lloyds euro accounts), exception 4 remainder-vs-gh
    check, exception 5 sort-code substitution + check-digit handling,
    exceptions 7/10 weight zeroing, exception 14 retry.
  * Sort code canonicalisation: display ``NN-NN-NN``, canonical ``NNNNNN``.
  * Account number standardisation per institution rules:
        6 digits -> left-pad ``00``; 7 -> left-pad ``0``; 8 -> unchanged;
        9 -> Santander ranges only (documented institution rule), else
        UNCHECKED; 10 -> NatWest (01*) last-8 / Co-op (08*) first-8,
        else UNCHECKED. Institution-specific lengths are never guessed.
  * Results: PASS | FAIL | UNCHECKED (per the omega-777 spec).
    UNCHECKED is returned when no weight-table range covers the sort
    code, when no signed rule-set snapshot is loaded, or when the
    institution-specific standardisation cannot be resolved. Per
    Vocalink, a sort code with no covering range is *presumed* valid
    for payment routing, but this surface reports it honestly as
    UNCHECKED so the caller can apply Confirmation-of-Payee or manual
    review separately (``confirmationOfPayeeSeparate: true``).

Rule-set governance (omega-777 spec):
  ``ruleSetVersionRequired`` + ``ruleSetHashRequired`` — the engine never
  embeds Vocalink weight data. It loads a signed snapshot JSON:

      {
        "ruleSetVersion": "v9.20",
        "generatedAt": "2026-11-04T00:00:00Z",
        "sourceHash": "sha256:<hash of upstream valacdos+scsubtab>",
        "signatureRef": "<key-vault or artifact signature reference>",
        "weights": [
          {"start": "000000", "end": "999999", "algorithm": "MOD10",
           "weights": [u,v,w,x,y,z,a,b,c,d,e,f,g,h], "exception": null}
        ],
        "sortCodeSubstitutions": {"089987": "089986"}
      }

  loaded from ``UK_MODULUS_RULESET_PATH`` (default: ``uk_modulus_ruleset.json``
  beside this module). The cache policy ("retain last successful signed
  snapshot; display timestamp and source hash") is honoured by keeping the
  last good snapshot in memory and surfacing its version + sourceHash on
  every response.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from flask import Flask, jsonify, request  # type: ignore

# ── positions in the 14-digit combined string u v w x y z a b c d e f g h ──
# indices 0..5 are the six sort-code digits, 6..13 the eight account digits.
POS = dict(u=0, v=1, w=2, x=3, y=4, z=5, a=6, b=7, c=8, d=9, e=10, f=11, g=12, h=13)

ALGO_MOD10 = "MOD10"
ALGO_MOD11 = "MOD11"
ALGO_DBLAL = "DBLAL"

_MOD_VALUE = {ALGO_MOD10: 10, ALGO_MOD11: 11, ALGO_DBLAL: 10}
_VALID_ALGOS = frozenset(_MOD_VALUE)

RESULT_PASS = "PASS"
RESULT_FAIL = "FAIL"
RESULT_UNCHECKED = "UNCHECKED"

_SORT_CODE_PATTERN = re.compile(r"^\d{6}$")

# Exceptions that let a passed first check skip the second check, and let a
# failed first check be redeemed by the second (Vocalink flowchart).
_EITHER_CHECK_EXCEPTIONS = frozenset({2, 9, 10, 11, 12, 13, 14})

# Exception 2 & 9 substitution weights (Lloyds euro accounts).
_EX2_WEIGHTS_NON9 = [0, 0, 1, 2, 5, 3, 6, 4, 8, 7, 10, 9, 3, 1]
_EX2_WEIGHTS_G9 = [0, 0, 0, 0, 0, 0, 0, 0, 8, 7, 10, 9, 3, 1]

# Institution rules for non-standard account lengths (documented; we never
# guess outside these per the omega-777 spec).
_NATWEST_SORT_PREFIX = "01"  # 10-digit NatWest: use last 8
_COOP_SORT_PREFIX = "08"  # 10-digit Co-op: use first 8
_SANTANDER_RANGES = (
    ("090000", "091900"),
    ("720000", "729999"),
    ("890000", "892999"),
    ("165710", "165710"),
)

_LOCK = threading.Lock()


@dataclass(frozen=True)
class WeightRule:
    start: str  # inclusive, canonical 6-digit
    end: str  # inclusive, canonical 6-digit
    algorithm: str
    weights: tuple  # 14 ints
    exception: Optional[int] = None

    def covers(self, sort_code: str) -> bool:
        return self.start <= sort_code <= self.end


@dataclass
class RuleSet:
    version: str
    generated_at: str
    source_hash: str
    signature_ref: str
    weights: List[WeightRule] = field(default_factory=list)
    sort_code_substitutions: Dict[str, str] = field(default_factory=dict)
    loaded_at: str = ""
    snapshot_hash: str = ""

    def meta(self) -> Dict[str, Any]:
        return {
            "loaded": bool(self.version),
            "ruleSetVersion": self.version or None,
            "generatedAt": self.generated_at or None,
            "sourceHash": self.source_hash or None,
            "signatureRef": self.signature_ref or None,
            "snapshotHash": self.snapshot_hash or None,
            "loadedAt": self.loaded_at or None,
            "ruleCount": len(self.weights),
            "substitutionCount": len(self.sort_code_substitutions),
        }


_RULESET = RuleSet(version="", generated_at="", source_hash="", signature_ref="")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_ruleset_doc(doc: Dict[str, Any]) -> RuleSet:
    """Validate + materialise a rule-set snapshot document."""
    version = str(doc.get("ruleSetVersion") or "").strip()
    source_hash = str(doc.get("sourceHash") or "").strip()
    if not version:
        raise ValueError("ruleSetVersion required")
    if not source_hash:
        raise ValueError("sourceHash required")
    rules: List[WeightRule] = []
    for i, r in enumerate(doc.get("weights") or []):
        algo = str(r.get("algorithm") or "").upper()
        if algo not in _VALID_ALGOS:
            raise ValueError(f"weights[{i}]: unknown algorithm {algo!r}")
        weights = r.get("weights")
        if not isinstance(weights, list) or len(weights) != 14:
            raise ValueError(f"weights[{i}]: expected 14 weight entries")
        start, end = str(r.get("start") or ""), str(r.get("end") or "")
        if not (_SORT_CODE_PATTERN.match(start) and _SORT_CODE_PATTERN.match(end)):
            raise ValueError(f"weights[{i}]: start/end must be 6-digit sort codes")
        exc = r.get("exception")
        exc = int(exc) if exc is not None else None
        if exc is not None and not (1 <= exc <= 14):
            raise ValueError(f"weights[{i}]: exception must be 1..14")
        rules.append(WeightRule(start, end, algo, tuple(int(w) for w in weights), exc))
    subs = {}
    for k, v in (doc.get("sortCodeSubstitutions") or {}).items():
        k, v = str(k), str(v)
        if not (_SORT_CODE_PATTERN.match(k) and _SORT_CODE_PATTERN.match(v)):
            raise ValueError("sortCodeSubstitutions must map 6-digit -> 6-digit")
        subs[k] = v
    return RuleSet(
        version=version,
        generated_at=str(doc.get("generatedAt") or ""),
        source_hash=source_hash,
        signature_ref=str(doc.get("signatureRef") or ""),
        weights=rules,
        sort_code_substitutions=subs,
        loaded_at=_utcnow(),
    )


def load_ruleset(path: Optional[str] = None) -> RuleSet:
    """Load the signed snapshot from disk. Retains the last good snapshot on
    failure (cachePolicy: retain last successful signed snapshot)."""
    path = (
        path
        or os.environ.get("UK_MODULUS_RULESET_PATH")
        or os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "uk_modulus_ruleset.json"
        )
    )
    global _RULESET
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            raw = fh.read()
        doc = json.loads(raw)
        rs = _parse_ruleset_doc(doc)
        rs.snapshot_hash = "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()
        with _LOCK:
            _RULESET = rs
    except (OSError, ValueError, json.JSONDecodeError):
        # retain last successful snapshot; if none, _RULESET stays unloaded
        pass
    return current_ruleset()


def current_ruleset() -> RuleSet:
    with _LOCK:
        return _RULESET


def canonicalise_sort_code(value: Any) -> Optional[str]:
    """Display ``NN-NN-NN`` -> canonical ``NNNNNN`` (jsonSchemaPattern ^\\d{6}$)."""
    digits = re.sub(r"[^0-9]", "", str(value or ""))
    return digits if _SORT_CODE_PATTERN.match(digits) else None


def display_sort_code(canonical: str) -> str:
    return f"{canonical[0:2]}-{canonical[2:4]}-{canonical[4:6]}"


def standardise_account(sort_code: str, account: Any) -> Dict[str, Any]:
    """Apply the documented institution standardisation rules.

    Returns {"account": 8-digit str, "sortCode": str, "note": str|None} or
    {"error": "UNCHECKED", "reason": str} when the institution rule is unknown
    (9/10-digit non-documented cases — never guess).
    """
    digits = re.sub(r"[^0-9]", "", str(account or ""))
    ln = len(digits)
    if ln == 8:
        return {"account": digits, "sortCode": sort_code, "note": None}
    if ln == 7:
        return {"account": "0" + digits, "sortCode": sort_code, "note": "left-pad-0"}
    if ln == 6:
        return {"account": "00" + digits, "sortCode": sort_code, "note": "left-pad-00"}
    if ln == 9:
        santander = any(lo <= sort_code <= hi for lo, hi in _SANTANDER_RANGES)
        if santander:
            # Santander: first account digit replaces the last sort-code digit,
            # remaining 8 digits are the account.
            return {
                "account": digits[1:],
                "sortCode": sort_code[:5] + digits[0],
                "note": "santander-9-digit",
            }
        return {
            "error": RESULT_UNCHECKED,
            "reason": "9-digit account numbers are institution-specific; "
            "only documented Santander sort-code ranges are standardised",
        }
    if ln == 10:
        if sort_code.startswith(_NATWEST_SORT_PREFIX):
            return {
                "account": digits[-8:],
                "sortCode": sort_code,
                "note": "natwest-10-digit-last8",
            }
        if sort_code.startswith(_COOP_SORT_PREFIX):
            return {
                "account": digits[:8],
                "sortCode": sort_code,
                "note": "coop-10-digit-first8",
            }
        return {
            "error": RESULT_UNCHECKED,
            "reason": "10-digit account numbers are institution-specific; "
            "only documented NatWest/Co-op rules are standardised",
        }
    return {"error": "INVALID", "reason": "accountNumber must be 6-10 digits"}


# ── core modulus checks ────────────────────────────────────────────────────


def _combined(
    sort_code: str, account: str, rule: WeightRule, subs: Dict[str, str]
) -> str:
    if rule.exception == 5 and sort_code in subs:
        sort_code = subs[sort_code]
    elif rule.exception == 8:
        sort_code = "090126"
    elif rule.exception == 9:
        sort_code = "309634"
    return sort_code + account


def _skip_check(rule: WeightRule, combined: str) -> bool:
    if rule.exception == 3:
        return combined[POS["c"]] in "69"
    if rule.exception == 6:
        return (
            combined[POS["a"]] in "45678" and combined[POS["g"]] == combined[POS["h"]]
        )
    return False


def _weights_for(rule: WeightRule, combined: str) -> tuple:
    w = rule.weights
    if rule.exception == 2:
        if combined[POS["a"]] != "0":
            return tuple(
                _EX2_WEIGHTS_G9 if combined[POS["g"]] == "9" else _EX2_WEIGHTS_NON9
            )
    elif rule.exception in (7, 10):
        zero = rule.exception == 7 and combined[POS["g"]] == "9"
        if rule.exception == 10:
            ab = combined[POS["a"]] + combined[POS["b"]]
            zero = ab in ("09", "99") and combined[POS["g"]] == "9"
        if zero:
            return (0,) * (POS["b"] + 1) + w[POS["b"] + 1 :]
    return w


def _exception5_pass(rule: WeightRule, combined: str, remainder: int) -> bool:
    if rule.algorithm == ALGO_DBLAL:
        if remainder == 0 and combined[POS["h"]] == "0":
            return True
        return (10 - remainder) % 10 == int(combined[POS["h"]])
    if remainder == 1:
        return False
    if remainder == 0 and combined[POS["g"]] == "0":
        return True
    return 11 - remainder == int(combined[POS["g"]])


def _run_single_check(
    sort_code: str, account: str, rule: WeightRule, subs: Dict[str, str]
) -> Dict[str, Any]:
    combined = _combined(sort_code, account, rule, subs)
    detail: Dict[str, Any] = {
        "algorithm": rule.algorithm,
        "exception": rule.exception,
        "sortCodeUsed": combined[:6],
        "sortCodeSubstituted": combined[:6] != sort_code,
    }
    if _skip_check(rule, combined):
        detail.update(skipped=True, passed=True)
        return detail
    weights = _weights_for(rule, combined)
    total = 0
    for i, ch in enumerate(combined):
        value = int(ch) * weights[i]
        if rule.algorithm == ALGO_DBLAL:
            total += sum(int(x) for x in str(value))
        else:
            total += value
    if rule.exception == 1:
        total += 27
    remainder = total % _MOD_VALUE[rule.algorithm]
    if rule.exception == 5:
        passed = _exception5_pass(rule, combined, remainder)
    elif rule.exception == 4:
        passed = remainder == int(combined[POS["g"]] + combined[POS["h"]])
    else:
        passed = remainder == 0
    detail.update(total=total, remainder=remainder, passed=passed)
    return detail


def modulus_check(
    sort_code_input: Any, account_input: Any, ruleset: Optional[RuleSet] = None
) -> Dict[str, Any]:
    """Run the full Vocalink procedure. Always returns a result dict —
    validation problems are reported, never raised — fail-closed."""
    rs = ruleset if ruleset is not None else current_ruleset()
    base: Dict[str, Any] = {"ruleSet": rs.meta()}
    canonical = canonicalise_sort_code(sort_code_input)
    if canonical is None:
        return {
            **base,
            "result": "INVALID",
            "reason": "sortCode must canonicalise to 6 digits "
            "(display format NN-NN-NN)",
        }
    if not str(account_input or "").strip() or not re.sub(
        r"[^0-9]", "", str(account_input)
    ):
        return {**base, "result": "INVALID", "reason": "accountNumber required"}

    std = standardise_account(canonical, account_input)
    if "error" in std:
        result = {
            **base,
            "result": std["error"],
            "reason": std.get("reason"),
            "sortCode": canonical,
            "sortCodeDisplay": display_sort_code(canonical),
        }
        return result
    account, effective_sort = std["account"], std["sortCode"]

    covering = [r for r in rs.weights if r.covers(effective_sort)]
    out = {
        **base,
        "sortCode": canonical,
        "sortCodeDisplay": display_sort_code(canonical),
        "effectiveSortCode": effective_sort,
        "standardisation": std.get("note"),
        "checks": [],
    }
    if not covering:
        return {
            **out,
            "result": RESULT_UNCHECKED,
            "reason": (
                "no modulus weight range covers this sort code"
                if rs.weights
                else "no signed modulus rule-set snapshot is loaded"
            ),
        }

    first = covering[0]
    d1 = _run_single_check(effective_sort, account, first, rs.sort_code_substitutions)
    out["checks"].append(d1)
    if d1["passed"]:
        if len(covering) == 1 or (first.exception or 0) in _EITHER_CHECK_EXCEPTIONS:
            return {**out, "result": RESULT_PASS}
        d2 = _run_single_check(
            effective_sort, account, covering[1], rs.sort_code_substitutions
        )
        out["checks"].append(d2)
        return {**out, "result": RESULT_PASS if d2["passed"] else RESULT_FAIL}

    if first.exception == 14:
        if account[7] not in "019":
            return {
                **out,
                "result": RESULT_FAIL,
                "reason": "exception-14: h not in {0,1,9}, no retry permitted",
            }
        account = ("0" + account)[:8]
        out["standardisation"] = "exception-14-retry"
        d1r = _run_single_check(
            effective_sort, account, first, rs.sort_code_substitutions
        )
        out["checks"].append(d1r)
        return {**out, "result": RESULT_PASS if d1r["passed"] else RESULT_FAIL}

    if len(covering) > 1 and (first.exception or 0) in _EITHER_CHECK_EXCEPTIONS:
        d2 = _run_single_check(
            effective_sort, account, covering[1], rs.sort_code_substitutions
        )
        out["checks"].append(d2)
        return {**out, "result": RESULT_PASS if d2["passed"] else RESULT_FAIL}
    return {**out, "result": RESULT_FAIL}


# ── flask registration ─────────────────────────────────────────────────────

UK_LOCAL_FIELDS = [
    "accountHolderName",
    "sortCode",
    "accountNumber",
    "iban",
    "bic",
    "bankName",
    "paymentReference",
]

UK_ACCOUNT_SPEC = {
    "currency": "GBP",
    "fields": UK_LOCAL_FIELDS,
    "sortCode": {
        "displayFormat": "NN-NN-NN",
        "canonicalFormat": "NNNNNN",
        "jsonSchemaPattern": "^\\d{6}$",
    },
    "accountNumber": {
        "canonical": "digits only",
        "acceptedInputLengths": [6, 7, 8, 9, 10],
        "standardisation": {
            "6": "left pad with 00",
            "7": "left pad with 0",
            "8": "unchanged",
            "9": "institution-specific; do not guess",
            "10": "institution-specific; do not guess",
        },
    },
    "modulusValidation": {
        "algorithms": [ALGO_MOD10, ALGO_MOD11, ALGO_DBLAL],
        "exceptionRules": "1-14",
        "sortCodeSubstitution": True,
        "ruleSetVersionRequired": True,
        "ruleSetHashRequired": True,
        "results": [RESULT_PASS, RESULT_FAIL, RESULT_UNCHECKED],
        "confirmationOfPayeeSeparate": True,
    },
    "eligibleRails": ["WISE_LOCAL_GBP", "FASTER_PAYMENTS", "CHAPS", "SWIFT_CBPR_PLUS"],
    "certificationTest": "WISE-T13",
}


def _correlation_id() -> str:
    return request.headers.get("X-Correlation-Id") or str(uuid.uuid4())


def register_uk_modulus(app: Flask, url_prefix: str = "/api/wise/portal") -> None:
    """Register UK local-payment modulus validation endpoints (read-only,
    non-executing: validation only — no payment is created or executed)."""
    if getattr(app, "_uk_modulus_registered", False):
        return
    app._uk_modulus_registered = True  # type: ignore[attr-defined]
    if not current_ruleset().version:
        load_ruleset()

    @app.route(f"{url_prefix}/uk/spec")
    def _uk_spec():
        return jsonify(
            {
                **UK_ACCOUNT_SPEC,
                "ruleSet": current_ruleset().meta(),
                "correlationId": _correlation_id(),
            }
        )

    @app.route(f"{url_prefix}/uk/ruleset")
    def _uk_ruleset():
        return jsonify(
            {"ruleSet": current_ruleset().meta(), "correlationId": _correlation_id()}
        )

    @app.route(f"{url_prefix}/uk/ruleset/reload", methods=["POST"])
    def _uk_ruleset_reload():
        rs = load_ruleset()
        return jsonify({"ruleSet": rs.meta(), "correlationId": _correlation_id()})

    @app.route(f"{url_prefix}/uk/modulus-check", methods=["POST"])
    def _uk_modulus_check():
        body = request.get_json(silent=True) or {}
        correlation_id = _correlation_id()
        res = modulus_check(body.get("sortCode"), body.get("accountNumber"))
        evidence = {
            "correlationId": correlation_id,
            "checkedAt": _utcnow(),
            "actor": "wise-portal/uk-modulus",
            "confirmationOfPayee": "SEPARATE_FLOW",
        }
        status = 200 if res.get("result") != "INVALID" else 400
        return jsonify({**res, "evidence": evidence}), status


load_ruleset()
