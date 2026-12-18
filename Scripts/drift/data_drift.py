"""DATA drift detector.

Three data-integrity invariants:

``SELF_ASSERTED_RECONCILIATION``
    A reconciliation, confirmation or verification flag set to a literal truth
    inside a function that performs no verification. The flag then asserts that
    money was matched against a counterparty record when nothing was matched
    against anything. This is the shape behind every fabricated-acknowledgement
    finding in this estate.

``FLOAT_MONEY_FIELD``
    A monetary field typed as binary floating point. ``0.1 + 0.2`` is not
    ``0.3``; a ledger that stores money in a double will not reconcile and the
    break appears months later as an unexplained cent. Money is ``decimal`` /
    ``numeric``.

``PLACEHOLDER_ACCOUNT_IDENTIFIER``
    An account, IBAN, BIC or UETR whose value is a placeholder shape —
    ``000000000``, ``XXXXXXXX``, ``1234567890``. A placeholder identifier that
    reaches a payment file is an instruction addressed to nobody, and it looks
    exactly like a real one in every dashboard between here and the bank.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (  # noqa: E402
    DriftReport,
    is_self_excluded,
    iter_files,
    own_nodes,
    parse_python,
    read_text,
    relpath,
    run_cli,
)

DETECTOR = "data"

# --------------------------------------------------------------------------
# SELF_ASSERTED_RECONCILIATION
# --------------------------------------------------------------------------

# Deliberately narrow. Each of these names asserts that an external record was
# consulted, so setting one without consulting anything is a lie by assignment.
RECONCILIATION_FLAGS = {
    "reconciled",
    "is_reconciled",
    "reconciliation_verified",
    "reconciliation_confirmed",
    "bank_confirmed",
    "bank_acknowledged",
    "settlement_confirmed",
    "settlement_verified",
    "custody_confirmed",
    "funds_verified",
    "funds_confirmed",
    "proof_verified",
    "credit_confirmed",
    "debit_confirmed",
    "payment_confirmed",
    "balance_verified",
    "anchor_verified",
    "signature_verified",
    "counterparty_confirmed",
}

TRUTHY_LITERALS = {
    True,
    "CONFIRMED",
    "RECONCILED",
    "MATCHED",
    "VERIFIED",
    "SETTLED",
    "confirmed",
    "reconciled",
    "matched",
    "verified",
    "settled",
}

# Calls that constitute actually checking something. Anything outside this set
# still counts as work — the rule only fires when the function calls nothing at
# all that could have reached a counterparty, a ledger or a store.
INERT_CALLS = {
    "dict",
    "list",
    "str",
    "int",
    "float",
    "bool",
    "len",
    "sorted",
    "append",
    "get",
    "items",
    "keys",
    "values",
    "update",
    "format",
    "join",
    "split",
    "isoformat",
    "now",
    "utcnow",
    "uuid4",
    "strip",
    "lower",
    "upper",
    "replace",
    "print",
    "isinstance",
    "getattr",
    "setattr",
    "Decimal",
    "round",
    "abs",
    "startswith",
    "endswith",
    "json",
    "dumps",
    "loads",
    "model_dump",
    "copy",
    "range",
    "enumerate",
    "zip",
    "any",
    "all",
    "min",
    "max",
    "sum",
    "type",
    "hexdigest",
    "sha256",
    "encode",
    "decode",
    "timedelta",
    "strftime",
}


def _sets_flag_literally(fn: ast.AST) -> list[str]:
    """Reconciliation flags assigned a literal truth inside ``fn`` itself."""
    found: list[str] = []
    for node in own_nodes(fn):
        targets: list[str] = []
        value: ast.AST | None = None
        if isinstance(node, ast.Assign):
            value = node.value
            for target in node.targets:
                if isinstance(target, ast.Name):
                    targets.append(target.id)
                elif isinstance(target, ast.Attribute):
                    targets.append(target.attr)
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            value = node.value
            if isinstance(node.target, ast.Name):
                targets.append(node.target.id)
            elif isinstance(node.target, ast.Attribute):
                targets.append(node.target.attr)
        elif isinstance(node, ast.Dict):
            for key, val in zip(node.keys, node.values):
                if (
                    isinstance(key, ast.Constant)
                    and isinstance(key.value, str)
                    and key.value.lower() in RECONCILIATION_FLAGS
                    and isinstance(val, ast.Constant)
                    and val.value in TRUTHY_LITERALS
                ):
                    found.append(key.value.lower())
            continue
        elif isinstance(node, ast.keyword) and node.arg:
            if (
                node.arg.lower() in RECONCILIATION_FLAGS
                and isinstance(node.value, ast.Constant)
                and node.value.value in TRUTHY_LITERALS
            ):
                found.append(node.arg.lower())
            continue
        else:
            continue

        if not isinstance(value, ast.Constant) or value.value not in TRUTHY_LITERALS:
            continue
        for target in targets:
            if target.lower() in RECONCILIATION_FLAGS:
                found.append(target.lower())
    return found


def _verifies_anything(fn: ast.AST) -> bool:
    for node in own_nodes(fn):
        if isinstance(node, (ast.Await, ast.AsyncWith, ast.With)):
            return True
        if isinstance(node, ast.Call):
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if name and name not in INERT_CALLS:
                return True
    return False


def _self_asserted_reconciliation(root: Path, report: DriftReport) -> None:
    for path in iter_files(root, report=report, suffixes=(".py",)):
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        text = read_text(path, report, rel)
        if text is None:
            continue
        lowered = text.lower()
        if not any(flag in lowered for flag in RECONCILIATION_FLAGS):
            continue
        tree = parse_python(text, path, report, rel)
        if tree is None:
            continue

        seen: dict[str, int] = {}
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            flags = _sets_flag_literally(node)
            if not flags or _verifies_anything(node):
                continue
            ordinal = seen.get(node.name, 0)
            seen[node.name] = ordinal + 1
            report.add(
                "SELF_ASSERTED_RECONCILIATION",
                rel,
                node.name,
                ordinal,
                detail=f"sets {sorted(set(flags))} with no verification call",
            )


# --------------------------------------------------------------------------
# FLOAT_MONEY_FIELD
# --------------------------------------------------------------------------

MONEY_WORDS = (
    r"amount|balance|price|total|subtotal|fee|charge|principal|interest|notional"
    r"|payment|salary|wage|gross|nett?|debit|credit|value|cost|premium|coupon"
    r"|payout|refund|commission|funding|limit|quantity"
)

_CS_FLOAT_MONEY = re.compile(
    r"\b(?:public|private|protected|internal)\s+(?:virtual\s+|override\s+|required\s+)?"
    rf"(?:double|float)\??\s+(\w*(?:{MONEY_WORDS})\w*)\b",
    re.IGNORECASE,
)
_PY_FLOAT_MONEY = re.compile(
    rf"^\s*(\w*(?:{MONEY_WORDS})\w*)\s*:\s*float\b", re.IGNORECASE | re.MULTILINE
)
_SQL_FLOAT_MONEY = re.compile(
    rf"^\s*\"?(\w*(?:{MONEY_WORDS})\w*)\"?\s+(double\s+precision|real|float\d*)\b",
    re.IGNORECASE | re.MULTILINE,
)

# ``float`` on a rate, a ratio or a score is correct; only stored money is wrong.
_NOT_MONEY = re.compile(
    r"rate|ratio|score|percent|pct|factor|weight|confidence"
    r"|latency|duration|seconds|ms\b|threshold|temperature"
    r"|time|elapsed",
    re.IGNORECASE,
)

# Bare generic identifiers match a money word but carry no evidence of holding
# money: ``double Value`` is as likely a metric or a config reading. Flagging
# them asserts a monetary meaning the source does not establish, so a qualifier
# is required — ``fundValue`` and ``current_value`` still match.
_UNQUALIFIED = frozenset({"value", "total", "limit", "quantity", "credit", "debit"})


def _float_money(root: Path, report: DriftReport) -> None:
    for path in iter_files(root, report=report, suffixes=(".cs", ".py", ".sql")):
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        text = read_text(path, report, rel)
        if text is None:
            continue
        suffix = path.suffix.lower()
        if suffix == ".cs":
            matches = [m.group(1) for m in _CS_FLOAT_MONEY.finditer(text)]
        elif suffix == ".py":
            matches = [m.group(1) for m in _PY_FLOAT_MONEY.finditer(text)]
        else:
            matches = [m.group(1) for m in _SQL_FLOAT_MONEY.finditer(text)]
        seen: dict[str, int] = {}
        for field_name in matches:
            if _NOT_MONEY.search(field_name):
                continue
            if field_name.lower() in _UNQUALIFIED:
                continue
            ordinal = seen.get(field_name.lower(), 0)
            seen[field_name.lower()] = ordinal + 1
            report.add(
                "FLOAT_MONEY_FIELD",
                rel,
                field_name.lower(),
                ordinal,
                detail="monetary field typed as binary float; use decimal/numeric",
            )


# --------------------------------------------------------------------------
# PLACEHOLDER_ACCOUNT_IDENTIFIER
# --------------------------------------------------------------------------

_IDENTIFIER_KEY = re.compile(
    r"\b(account_?number|accountno|accountnumber|iban|bic|swift_?code|swiftbic"
    r"|uetr|beneficiary_?account|creditor_?account|debtor_?account|nostro_?account"
    r"|sort_?code|routing_?number|aba|msisdn_?account|vault_?account)\b",
    re.IGNORECASE,
)
_IDENTIFIER_CANDIDATE = re.compile(
    _IDENTIFIER_KEY.pattern.replace(r"\b", ""), _IDENTIFIER_KEY.flags
)
_PLACEHOLDER_VALUE = re.compile(
    r"^(?:"
    r"[0Xx\-]{6,}"  # 000000, XXXXXX, ------
    r"|(\d)\1{5,}"  # 111111...
    r"|1234567\d*"  # 1234567890
    r"|(?:ACCT|ACC|IBAN|BIC|UETR)[-_]?(?:PLACEHOLDER|TBD|PENDING|UNKNOWN|NA|NONE)"
    r"|TBD|PENDING|UNKNOWN|N/?A|NONE|NULL"
    r")$",
    re.IGNORECASE,
)
_ASSIGNMENT = re.compile(
    r"""["']?([A-Za-z_][A-Za-z0-9_]*)["']?\s*[:=]\s*["']([^"']{4,64})["']"""
)


def _placeholder_identifiers(root: Path, report: DriftReport) -> None:
    for path in iter_files(
        root,
        report=report,
        suffixes=(".py", ".cs", ".ts", ".js", ".json", ".yaml", ".yml", ".sql"),
    ):
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        text = read_text(path, report, rel)
        if text is None:
            continue
        if not _IDENTIFIER_KEY.search(text):
            continue
        seen: dict[str, int] = {}
        for line in text.splitlines():
            if not _IDENTIFIER_CANDIDATE.search(line):
                continue
            for match in _ASSIGNMENT.finditer(line):
                name, value = match.group(1), match.group(2).strip()
                if not _IDENTIFIER_KEY.fullmatch(name) and not _IDENTIFIER_KEY.search(
                    name
                ):
                    continue
                if not _PLACEHOLDER_VALUE.match(value):
                    continue
                ordinal = seen.get(name.lower(), 0)
                seen[name.lower()] = ordinal + 1
                report.add(
                    "PLACEHOLDER_ACCOUNT_IDENTIFIER",
                    rel,
                    name.lower(),
                    ordinal,
                    detail="placeholder-shaped value on a settlement identifier",
                )


def scan(root: Path) -> DriftReport:
    report = DriftReport(DETECTOR, str(root))
    _self_asserted_reconciliation(root, report)
    _float_money(root, report)
    _placeholder_identifiers(root, report)
    return report


if __name__ == "__main__":
    raise SystemExit(run_cli(DETECTOR, scan))
