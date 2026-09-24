"""Detect secret-hygiene defects in tracked Kubernetes/Helm manifests.

Read-only. Never prints a secret value: shared values are reported by SHA-256
prefix and length only.

Three defect classes, each taken from a real incident:

``plaintext_secret_env``
    A production JWT signing literal was carried as a plaintext ``value:`` on a
    secret-named env var across 15 workloads. ``kubectl get pod -o yaml`` was
    therefore sufficient to mint valid tokens - no cluster secret read, no Key
    Vault access, no audit trail. Any secret-shaped env name with an inline
    literal reproduces that.

``optional_secret_key_ref``
    ``optional: true`` on a ``secretKeyRef`` whose key does not exist resolves to
    an EMPTY STRING rather than failing the pod. A signing key that silently
    becomes "" does not crash - it validates every token against an empty
    secret. This is a silent-failure class, so it is reported even when the
    referenced key currently exists: the guarantee is what breaks, not today's
    value.

``shared_secret_value``
    One leaked 64-char token was reused verbatim across four logically distinct
    secret keys, so rotating one key left the value live in the other three.
    Distinct key names must carry distinct values or rotation is not atomic.

Helm templates are not valid YAML, so this walks the indentation structure
directly instead of parsing. That keeps `charts/*/templates/*.yaml` in scope.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import collections
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

MANIFEST_SUFFIXES = {".yaml", ".yml"}

# Substrings that mark a name as carrying secret material. Matched against the
# name with separators stripped, so CONNECTION_STRING, ConnectionStrings and
# connection-string all collapse to the same marker.
SECRET_MARKERS = (
    "secret",
    "token",
    "password",
    "passwd",
    "passphrase",
    "apikey",
    "privatekey",
    "clientsecret",
    "accesskey",
    "signingkey",
    "sharedaccesskey",
    "connectionstring",
    "credential",
    "hmac",
)

# Tokens that prove a "KEY"/"TOKEN" name is configuration, not key material.
# Without these, LICK_KEY_SIZE and JWT_TOKEN_TTL are indistinguishable from a
# signing key, and 900 config values drown the 100 real ones.
NON_SECRET_TOKENS = frozenset(
    """
    SIZE LENGTH BITS ROUNDS PATH FILE DIR NAME ENABLED DISABLED URL URI
    ENDPOINT ALGORITHM ALGO TTL EXPIRY EXPIRES TIMEOUT INTERVAL DAYS SECONDS
    MINUTES HOURS COUNT VERSION ISSUER AUDIENCE ROTATION POLICY MODE TYPE
    FORMAT PREFIX SUFFIX HEADER VAULT REQUIRED STRATEGY SOURCE PROVIDER REF
    LIMIT MAX MIN PORT HOST REGION SCOPE CACHE LEEWAY SKEW
    """.split()
)

# Sentinels that are not live values. Checked case-insensitively; `{{`, `${`
# and `$(` cover Helm, shell and pipeline interpolation respectively.
PLACEHOLDER_MARKERS = (
    "placeholder",
    "changeme",
    "change-me",
    "replace",
    "example",
    "dummy",
    "xxxx",
    "todo",
    "notset",
    "sample",
    "<",
    "{{",
    "${",
    "$(",
)

# Booleans, numbers, absolute paths and filenames are configuration whatever the
# variable is called.
INERT_VALUE = re.compile(
    r"^(true|false|null|none|yes|no|\d+(\.\d+)?|/[\w./-]*|[\w.-]+\.(json|ya?ml|pem|crt|txt|log))$",
    re.IGNORECASE,
)

# A value shorter than this cannot be meaningful key material and is almost
# always an enum ("RS256", "prod").
MIN_MEANINGFUL_VALUE = 8

LIST_ITEM_NAME = re.compile(
    r'^(\s*)-\s+name:\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s#].*?))\s*(?:#.*)?$'
)
SCALAR_FIELD = re.compile(
    r'^(\s*)([A-Za-z0-9_.\-]+):\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s#].*?))\s*$'
)
BLOCK_FIELD = re.compile(r"^(\s*)([A-Za-z0-9_.\-]+):\s*(?:#.*)?$")


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _scalar_value(match: re.Match[str]) -> str:
    return (match.group(3) or match.group(4) or match.group(5) or "").strip()


def _split_words(name: str) -> set[str]:
    """Upper-case word set, splitting camelCase as well as _ - . separators."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)
    return {word.upper() for word in re.split(r"[^A-Za-z0-9]+", spaced) if word}


def is_secret_name(name: str) -> bool:
    """True when the identifier claims to hold secret material."""
    if not name:
        return False
    words = _split_words(name)
    if words & NON_SECRET_TOKENS:
        return False
    collapsed = re.sub(r"[^a-z0-9]", "", name.lower())
    if any(marker in collapsed for marker in SECRET_MARKERS):
        return True
    return bool(words & {"KEY", "PWD", "PW"})


def is_inert_value(raw: str) -> bool:
    """True when the literal cannot itself be a live credential."""
    value = raw.strip().strip("\"'")
    if len(value) < MIN_MEANINGFUL_VALUE:
        return True
    lowered = value.lower()
    if any(marker in lowered for marker in PLACEHOLDER_MARKERS):
        return True
    if INERT_VALUE.match(value):
        return True
    # A bare URL carries no credential; one with userinfo (user:pass@host) does.
    if re.match(r"^[a-z][a-z0-9+.-]*://", lowered) and "@" not in value:
        return True
    return False


def fingerprint(value: str) -> str:
    """Non-reversible handle for a value. Never return or log the value itself."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def tracked_manifests(repo_root: Path) -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "-z"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return sorted(
        path
        for path in out.split("\0")
        if path and Path(path).suffix.lower() in MANIFEST_SUFFIXES
    )


def _entries(lines: list[str]) -> list[tuple[int, str, list[str]]]:
    """Every ``- name:`` list item as (1-based line, name, indented block)."""
    found: list[tuple[int, str, list[str]]] = []
    index = 0
    while index < len(lines):
        match = LIST_ITEM_NAME.match(lines[index])
        if not match:
            index += 1
            continue
        indent = len(match.group(1))
        name = _scalar_value(match).strip("\"'")
        cursor = index + 1
        block: list[str] = []
        while cursor < len(lines):
            line = lines[cursor]
            if not line.strip():
                cursor += 1
                continue
            if _indent(line) <= indent:
                break
            block.append(line)
            cursor += 1
        found.append((index + 1, name, block))
        index = cursor
    return found


def _direct_children(block: list[str], indent: int) -> list[str]:
    return [line for line in block if _indent(line) == indent]


def _field_name(line: str) -> str | None:
    """Key of a ``key: value`` or ``key:`` line, whichever form it takes."""
    match = SCALAR_FIELD.match(line) or BLOCK_FIELD.match(line)
    return match.group(2) if match else None


def _subtree(block: list[str], start: int) -> list[str]:
    """Lines nested under block[start], stopping at the first shallower line."""
    base = _indent(block[start])
    out: list[str] = []
    for line in block[start + 1 :]:
        if _indent(line) <= base:
            break
        out.append(line)
    return out


def _scan_env_entries(
    path: str,
    lines: list[str],
    values: dict[str, set[str]],
) -> tuple[list[str], list[str]]:
    """Return (plaintext findings, optional-secretKeyRef findings) for one file."""
    plaintext: list[str] = []
    optional: list[str] = []
    for line_no, name, block in _entries(lines):
        if not block:
            continue
        children = _direct_children(block, _indent(block[0]))
        # A container also matches `- name:`; only an env var has value/valueFrom
        # as a direct child. Without this the whole container body is attributed
        # to the container's own name.
        if not any(_field_name(child) in {"value", "valueFrom"} for child in children):
            continue

        if is_secret_name(name):
            for child in children:
                field = SCALAR_FIELD.match(child)
                if not field or field.group(2) != "value":
                    continue
                raw = _scalar_value(field)
                if not is_inert_value(raw):
                    plaintext.append(f"{path}:{line_no} {name}")
                    values.setdefault(
                        fingerprint(raw.strip("\"'")), set()
                    ).add(name)
                break

        for offset, line in enumerate(block):
            field = BLOCK_FIELD.match(line)
            if not field or field.group(2) != "valueFrom":
                continue
            nested = _subtree(block, offset)
            if any("secretKeyRef" in n for n in nested) and any(
                re.match(r"^\s*optional:\s*true\s*$", n) for n in nested
            ):
                optional.append(f"{path}:{line_no} {name}")
            break
    return plaintext, optional


def _scan_secret_literals(path: str, lines: list[str], values: dict[str, set[str]]) -> None:
    """Record every literal under a Secret's data/stringData, keyed by fingerprint."""
    mode: str | None = None
    base = 0
    for line in lines:
        stripped = line.strip()
        block = BLOCK_FIELD.match(line)
        if block and block.group(2) in {"data", "stringData"}:
            mode, base = block.group(2), _indent(line)
            continue
        if mode and stripped and _indent(line) <= base:
            mode = None
        if not mode:
            continue
        field = SCALAR_FIELD.match(line)
        if not field:
            continue
        key, raw = field.group(2), _scalar_value(field)
        if not raw or any(m in raw for m in ("{{", "${", "$(")):
            continue
        if mode == "data":
            try:
                raw = base64.b64decode(raw, validate=True).decode("utf-8", "ignore")
            except (binascii.Error, ValueError):
                continue
        if is_inert_value(raw):
            continue
        values.setdefault(fingerprint(raw), set()).add(key)


def scan(repo_root: Path) -> dict[str, list[str]]:
    """Findings by class. Values never appear in the output."""
    plaintext: list[str] = []
    optional: list[str] = []
    values: dict[str, set[str]] = collections.defaultdict(set)

    for path in tracked_manifests(repo_root):
        try:
            text = (repo_root / path).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if "name:" not in text and "kind: Secret" not in text:
            continue
        lines = text.splitlines()
        file_plain, file_optional = _scan_env_entries(path, lines, values)
        plaintext.extend(file_plain)
        optional.extend(file_optional)
        if "kind: Secret" in text:
            _scan_secret_literals(path, lines, values)

    shared = [
        f"{digest} keys={len(names)} {','.join(sorted(names))}"
        for digest, names in values.items()
        if len(names) > 1
    ]
    return {
        "plaintext_secret_env": sorted(set(plaintext)),
        "optional_secret_key_ref": sorted(set(optional)),
        "shared_secret_value": sorted(shared),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository to scan (default: this repository).",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero when any finding is present.",
    )
    args = parser.parse_args(argv)

    findings = scan(args.repo_root)
    if args.json:
        print(json.dumps(findings, indent=2, sort_keys=True))
    else:
        for name, items in sorted(findings.items()):
            print(f"{name}: {len(items)}")
            for item in items:
                print(f"  {item}")
    total = sum(len(v) for v in findings.values())
    if args.strict and total:
        print(f"\n{total} secret-hygiene finding(s).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
