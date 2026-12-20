"""SECURITY drift detector.

Three signatures, all derived from source and manifest bytes:

``ANON_FINANCIAL_CONTROLLER``
    A class-level ``[AllowAnonymous]`` on a controller that handles money.
    79 controllers in this estate already carry class-level ``[AllowAnonymous]``;
    the purpose of this rule is that there is never an eightieth. Note the
    authorization probe uses ``\\[Authorize`` rather than the literal
    ``[Authorize]``, because the latter misses
    ``[Authorize(AuthenticationSchemes = ...)]`` and reads as a false negative.

``PLAINTEXT_SECRET_IN_MANIFEST``
    A credential-shaped literal committed into a Kubernetes or Helm manifest.
    Secrets come from Key Vault through Workload Identity; a literal in a
    manifest is a credential that cannot be rotated without a deploy.

``HARDCODED_CREDENTIAL_LITERAL``
    A credential-shaped literal in source. Matching is on the *value* shape —
    connection strings, PEM blocks, JWTs, provider-issued tokens — rather than
    on the variable name, so it is complementary to the name-based gate in
    ``tests/test_no_rendered_secrets_committed.py`` instead of a duplicate of it.

No finding ever carries the secret value. Reporting a leak by reprinting it is
how a scan becomes the second copy.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (  # noqa: E402
    DriftReport,
    is_self_excluded,
    iter_files,
    read_text,
    relpath,
    run_cli,
)

DETECTOR = "security"

# --------------------------------------------------------------------------
# ANON_FINANCIAL_CONTROLLER
# --------------------------------------------------------------------------

FINANCIAL_VOCABULARY = re.compile(
    r"payment|payout|payroll|settle|transfer|remit|wire|swift|iso20022|treasury"
    r"|vault|custod|ledger|escrow|balance|nostro|disburse|withdraw|deposit"
    r"|mint|burn|liquidity|funding|invoice|card|account|instrument|bond|ncd"
    r"|reconcil|clearing|rtgs|fedwire|sepa|ach",
    re.IGNORECASE,
)

_ALLOW_ANON = re.compile(r"\[\s*AllowAnonymous\s*(?:\]|\()")
# Deliberately not the literal "[Authorize]" — see the module docstring.
_AUTHORIZE = re.compile(r"\[\s*Authorize")
_CLASS_DECL = re.compile(
    r"\b(?:public|internal|sealed|abstract|partial|static|\s)*class\s+(\w+)"
)
_ATTRIBUTE_LINE = re.compile(r"^\s*\[")
_ROUTE_ATTR = re.compile(r"\[\s*Route\s*\(\s*\"([^\"]*)\"")


def _anon_financial_controllers(root: Path, report: DriftReport) -> None:
    for path in iter_files(root, report=report, suffixes=(".cs",)):
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        text = read_text(path, report, rel)
        if text is None or "AllowAnonymous" not in text:
            continue
        lines = text.splitlines()
        for index, raw_line in enumerate(lines):
            # Strip line comments first: documentation that *mentions*
            # [AllowAnonymous] (e.g. "// used to be [AllowAnonymous]") is not an
            # attribute and must not produce a finding.
            line = raw_line.split("//", 1)[0]
            if not _ALLOW_ANON.search(line):
                continue
            # Walk forward past further attributes and comments to the next real
            # declaration. Class-level only: a method-level exemption is a
            # narrower, separately reviewable decision.
            context: list[str] = [line]
            decl = None
            for follow in lines[index + 1 : index + 12]:
                stripped = follow.strip()
                if (
                    not stripped
                    or stripped.startswith("//")
                    or stripped.startswith("///")
                ):
                    continue
                context.append(follow)
                m = _CLASS_DECL.search(follow)
                if m:
                    decl = m.group(1)
                    break
                if not _ATTRIBUTE_LINE.match(follow):
                    break
            if not decl:
                continue
            route = _ROUTE_ATTR.search("\n".join(context))
            surface = decl + " " + (route.group(1) if route else "")
            if not FINANCIAL_VOCABULARY.search(surface):
                continue
            authorized = any(_AUTHORIZE.search(c) for c in context)
            report.add(
                "ANON_FINANCIAL_CONTROLLER",
                rel,
                decl,
                detail=(
                    "class-level [AllowAnonymous] on a financial surface"
                    + ("; also carries [Authorize" if authorized else "")
                ),
            )


# --------------------------------------------------------------------------
# Credential value shapes
# --------------------------------------------------------------------------

# Matched on the value, not the name. Each of these is issued by a system and
# cannot plausibly be a placeholder someone typed.
CREDENTIAL_SHAPES: list[tuple[str, re.Pattern[str]]] = [
    (
        "pem-private-key",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"),
    ),
    ("azure-storage-key", re.compile(r"AccountKey=[A-Za-z0-9+/]{40,}={0,2}")),
    ("servicebus-sas-key", re.compile(r"SharedAccessKey=[A-Za-z0-9+/]{20,}={0,2}")),
    (
        "postgres-url-password",
        re.compile(r"postgres(?:ql)?://[^\s:@/\"']+:[^\s:@/\"']{8,}@"),
    ),
    (
        "mongodb-url-password",
        re.compile(r"mongodb(?:\+srv)?://[^\s:@/\"']+:[^\s:@/\"']{8,}@"),
    ),
    ("amqp-url-password", re.compile(r"amqps?://[^\s:@/\"']+:[^\s:@/\"']{8,}@")),
    (
        "jwt",
        re.compile(
            r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"
        ),
    ),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("slack-token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("openai-key", re.compile(r"\bsk-[A-Za-z0-9]{32,}")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("stripe-live-key", re.compile(r"\b[sr]k_live_[A-Za-z0-9]{20,}")),
]

# A value that is obviously an example. Checked against the matched line so a
# redacted or templated sample does not become a permanent baseline entry.
_INERT_LINE = re.compile(
    r"REDACTED|EXAMPLE|PLACEHOLDER|CHANGEME|CHANGE_ME|YOUR[_-]|DUMMY|SAMPLE"
    r"|\bFAKE\b|\bTEST[_-]?ONLY\b|XXXXXX|\*\*\*\*|\{\{|\$\{|\$\(|<[A-Za-z_]+>",
    re.IGNORECASE,
)

SOURCE_SUFFIXES = (
    ".py",
    ".cs",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".ps1",
    ".sh",
    ".go",
    ".java",
    ".rb",
    ".json",
    ".env",
    ".ini",
    ".conf",
    ".toml",
)
MANIFEST_SUFFIXES = (".yaml", ".yml")


def _shape_hits(text: str) -> list[tuple[str, int]]:
    """``(shape, line)`` for each credential-shaped value. Values never leave."""
    hits: list[tuple[str, int]] = []
    lines = text.splitlines()
    for number, line in enumerate(lines, start=1):
        for shape, pattern in CREDENTIAL_SHAPES:
            if pattern.search(line):
                if not _INERT_LINE.search(line):
                    hits.append((shape, number))
                break
    return hits


def _hardcoded_literals(root: Path, report: DriftReport) -> None:
    for path in iter_files(root, report=report, suffixes=SOURCE_SUFFIXES):
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        text = read_text(path, report, rel)
        if text is None:
            continue
        seen: dict[str, int] = {}
        for shape, _line in _shape_hits(text):
            ordinal = seen.get(shape, 0)
            seen[shape] = ordinal + 1
            report.add(
                "HARDCODED_CREDENTIAL_LITERAL",
                rel,
                shape,
                ordinal,
                detail="credential-shaped literal in source; move to Key Vault",
            )


# --------------------------------------------------------------------------
# PLAINTEXT_SECRET_IN_MANIFEST
# --------------------------------------------------------------------------

_SECRET_KEY_NAME = re.compile(
    r"(password|passwd|secret|token|apikey|api_key|accesskey|access_key"
    r"|private_key|privatekey|connectionstring|connection_string|clientsecret"
    r"|client_secret|credential|sas|bearer)",
    re.IGNORECASE,
)
_ENV_NAME = re.compile(r"^\s*-?\s*name:\s*[\"']?([A-Za-z0-9_.\-]+)[\"']?\s*$")
_ENV_VALUE = re.compile(r"^\s*value:\s*(.+?)\s*$")
_INERT_VALUE = re.compile(
    r"^$|^[\"']{0,2}$|^(true|false|none|null|require|disable|prefer|verify-full)$"
    # a bare filesystem path (e.g. BANK_SECRETS_DIR=/mnt/kv-secrets) is a
    # location, not a credential — it cannot be rotated or leaked as a secret
    r"|^/[A-Za-z0-9_./-]+$|^[A-Za-z]:[\\/][A-Za-z0-9_./\\-]+$",
    re.IGNORECASE,
)


def _manifest_secrets(root: Path, report: DriftReport) -> None:
    for path in iter_files(root, report=report, suffixes=MANIFEST_SUFFIXES):
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        text = read_text(path, report, rel)
        if text is None:
            continue

        seen: dict[str, int] = {}

        def emit(symbol: str, detail: str) -> None:
            ordinal = seen.get(symbol, 0)
            seen[symbol] = ordinal + 1
            report.add(
                "PLAINTEXT_SECRET_IN_MANIFEST", rel, symbol, ordinal, detail=detail
            )

        for shape, _line in _shape_hits(text):
            emit(shape, "credential-shaped literal committed in a manifest")

        # env: - name: DB_PASSWORD / value: <literal>. An inline value is a
        # credential with no rotation path; valueFrom/secretKeyRef is the
        # supported form and is not flagged.
        pending_name: str | None = None
        for line in text.splitlines():
            name_match = _ENV_NAME.match(line)
            if name_match:
                pending_name = name_match.group(1)
                continue
            value_match = _ENV_VALUE.match(line)
            if not value_match:
                # An env entry's value follows its name directly. Any other
                # content (valueFrom, metadata, imagePullSecrets) ends the
                # pairing, so a later unrelated ``value:`` (e.g. a toleration)
                # is never attributed to it.
                if line.strip() and not line.lstrip().startswith("#"):
                    pending_name = None
                continue
            if not pending_name or not _SECRET_KEY_NAME.search(pending_name):
                pending_name = None
                continue
            value = value_match.group(1).strip().strip("'\"")
            name = pending_name
            pending_name = None
            if _INERT_VALUE.match(value) or _INERT_LINE.search(value) or len(value) < 8:
                continue
            emit(name, "inline env value for a credential-named key; use secretKeyRef")


def scan(root: Path) -> DriftReport:
    report = DriftReport(DETECTOR, str(root))
    _anon_financial_controllers(root, report)
    _hardcoded_literals(root, report)
    _manifest_secrets(root, report)
    return report


if __name__ == "__main__":
    raise SystemExit(run_cli(DETECTOR, scan))
