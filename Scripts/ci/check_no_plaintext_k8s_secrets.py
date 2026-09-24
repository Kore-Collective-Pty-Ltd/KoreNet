#!/usr/bin/env python3
"""Block committing plaintext Kubernetes Secret material.

Production secrets must live in Azure Key Vault (koreconfigsa) and reach the
cluster via SecretProviderClass / ExternalSecret references — never as
plaintext (base64 is encoding, not encryption) committed to git.

This guard fails if any passed file is a core/v1 ``Secret`` (or a List/JSON
dump of them) that carries a populated ``data`` / ``stringData`` block.
Reference kinds (SealedSecret, ExternalSecret, SecretProviderClass) are
allowed because they contain pointers, not secret values.

Designed for pre-commit (receives changed files as argv). Exit 1 on a finding.
"""
from __future__ import annotations

import json
import re
import sys

ALLOWED_KINDS = {"SealedSecret", "ExternalSecret", "SecretProviderClass"}

# YAML fallback used when PyYAML is unavailable: a document declaring
# `kind: Secret` together with a populated `data:`/`stringData:` mapping.
_KIND_SECRET_RE = re.compile(r"^\s*kind:\s*[\"']?Secret[\"']?\s*$", re.MULTILINE)
_KIND_ALLOWED_RE = re.compile(
    r"^\s*kind:\s*[\"']?(?:SealedSecret|ExternalSecret|SecretProviderClass)[\"']?\s*$",
    re.MULTILINE,
)
# `data:` (or stringData:) followed by at least one indented `key: value`,
# tolerating interleaved comment / blank lines before the first real key.
_DATA_BLOCK_RE = re.compile(
    r"^[ \t]*(?:data|stringData):[ \t]*\n(?:[ \t]*(?:#.*)?\n)*[ \t]+[\w.\-]+:[ \t]*\S",
    re.MULTILINE,
)


def _yaml_regex_has_secret(text: str) -> bool:
    for doc in re.split(r"(?m)^---\s*$", text):
        if _KIND_ALLOWED_RE.search(doc):
            continue
        if _KIND_SECRET_RE.search(doc) and _DATA_BLOCK_RE.search(doc):
            return True
    return False


def _objects(text: str) -> list[dict]:
    """Yield candidate k8s objects from JSON or YAML-ish text (best effort)."""
    text = text.strip()
    if not text:
        return []
    # JSON (single object, or {items:[...]}, or a bare list)
    if text[0] in "[{":
        try:
            doc = json.loads(text)
        except json.JSONDecodeError:
            return []
        if isinstance(doc, dict):
            if isinstance(doc.get("items"), list):
                return [o for o in doc["items"] if isinstance(o, dict)]
            return [doc]
        if isinstance(doc, list):
            return [o for o in doc if isinstance(o, dict)]
        return []
    # YAML (optional dependency); split multi-doc
    try:
        import yaml  # type: ignore
    except Exception:
        return []
    try:
        return [d for d in yaml.safe_load_all(text) if isinstance(d, dict)]
    except Exception:
        return []


def _has_real_secret_data(obj: dict) -> bool:
    if obj.get("kind") != "Secret":
        return False
    if obj.get("kind") in ALLOWED_KINDS:  # defensive
        return False
    data = obj.get("data") or {}
    string_data = obj.get("stringData") or {}
    return bool(data) or bool(string_data)


def main(paths: list[str]) -> int:
    offenders: list[str] = []
    for path in paths:
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                text = fh.read()
        except (OSError, IsADirectoryError):
            continue
        if "Secret" not in text:
            continue
        objs = _objects(text)
        flagged = False
        for obj in objs:
            if obj.get("kind") in ALLOWED_KINDS:
                continue
            if _has_real_secret_data(obj):
                flagged = True
                break
        # Fallback for YAML when structured parsing found nothing (no PyYAML).
        if not flagged and not objs and _yaml_regex_has_secret(text):
            flagged = True
        if flagged:
            offenders.append(path)
    if offenders:
        sys.stderr.write(
            "ERROR: plaintext Kubernetes Secret material detected in:\n"
            + "".join(f"  - {p}\n" for p in sorted(set(offenders)))
            + "Move these values to Azure Key Vault (koreconfigsa) and reference "
            "them via SecretProviderClass / ExternalSecret. Do not commit "
            "Secret data/stringData to git.\n"
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
