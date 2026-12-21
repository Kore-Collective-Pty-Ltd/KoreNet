"""Detect tracked key material by CONTENT, not just by filename.

Read-only. A secret value is NEVER printed: every finding is reported as a
SHA-256 prefix plus a byte length, which is enough to compare two files or to
confirm a fix without ever putting the material in a log, a CI transcript or a
pull-request comment.

Extension rules alone do not hold. `.gitignore` blocks `*.pfx *.p12 *.key *.pem
*.keystore`, yet a `shaun.pfx.b64` was tracked for months: appending `.b64`
changes the suffix, so every one of those patterns misses, while the decoded
bytes are still a PKCS#12 bundle - certificate AND private key. Anything that
re-encodes key material under a benign extension defeats a suffix list, so this
looks at what the bytes actually are:

* PEM private-key armour, in the file or inside a base64 wrapper.
* PKCS#12/DER (``30 82`` SEQUENCE) with the PKCS#12 version marker, likewise
  through a wrapper.
* PuTTY and OpenSSH private-key formats, which carry no PEM header.
* Files whose extension alone marks them as key material.

The base64 wrapper is decoded one level; that is the class that was actually
exploited. Archives are decoded and their members inspected, because a `.zip`
is just another wrapper.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

# Suffixes that are key material by definition.
KEY_MATERIAL_SUFFIXES = {
    ".pfx",
    ".p12",
    ".key",
    ".keystore",
    ".jks",
    ".pk8",
    ".ppk",
}

# Wrappers that hide a suffix from `.gitignore`. `.b64` is the one that was
# actually used; the others are the same trick with a different coat.
WRAPPER_SUFFIXES = {".b64", ".base64", ".txt", ".enc"}

# Only these are opened for content inspection, so the scan does not read every
# binary in a 100k-file repository.
INSPECTED_SUFFIXES = (
    KEY_MATERIAL_SUFFIXES
    | WRAPPER_SUFFIXES
    | {".pem", ".crt", ".cer", ".der", ".json", ".yaml", ".yml", ".env", ".conf", ".config", ".zip"}
)

PEM_PRIVATE_KEY_HEADERS = (
    b"-----BEGIN RSA PRIVATE KEY-----",
    b"-----BEGIN DSA PRIVATE KEY-----",
    b"-----BEGIN EC PRIVATE KEY-----",
    b"-----BEGIN PRIVATE KEY-----",
    b"-----BEGIN ENCRYPTED PRIVATE KEY-----",
    b"-----BEGIN OPENSSH PRIVATE KEY-----",
    b"-----BEGIN PGP PRIVATE KEY BLOCK-----",
    b"PuTTY-User-Key-File-",
)

# Beyond this a file is an artefact, not a key; reading it costs more than it
# can ever find.
MAX_INSPECTED_BYTES = 8 * 1024 * 1024

BASE64_ONLY = re.compile(rb"^[A-Za-z0-9+/=\s]+$")


def digest(data: bytes) -> str:
    """Non-reversible handle. Enough to compare two blobs, useless to an attacker."""
    return hashlib.sha256(data).hexdigest()[:12]


def is_pkcs12(data: bytes) -> bool:
    """DER SEQUENCE carrying the PKCS#12 version marker.

    A bare ``30 82`` is every DER structure including plain certificates, so the
    integer-3 version field is what separates a PKCS#12 bundle (cert + private
    key) from a certificate on its own.
    """
    return data[:2] == b"\x30\x82" and b"\x02\x01\x03" in data[:32]


def is_key_material(data: bytes) -> str | None:
    """Class name when the bytes are key material, else None."""
    if any(header in data for header in PEM_PRIVATE_KEY_HEADERS):
        return "pem_private_key"
    if is_pkcs12(data):
        return "pkcs12_bundle"
    # Java keystores: JKS magic and the JCEKS variant.
    if data[:4] in (b"\xfe\xed\xfe\xed", b"\xce\xce\xce\xce"):
        return "java_keystore"
    return None


def decode_base64(data: bytes) -> bytes | None:
    """One level of base64 unwrap, or None when the bytes are not base64."""
    stripped = re.sub(rb"\s", b"", data)
    if len(stripped) < 64 or not BASE64_ONLY.match(stripped):
        return None
    try:
        return base64.b64decode(stripped, validate=True)
    except (binascii.Error, ValueError):
        return None


def _archive_members(data: bytes) -> list[tuple[str, bytes]]:
    if data[:4] != b"PK\x03\x04":
        return []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return [
                (info.filename, archive.read(info))
                for info in archive.infolist()
                if not info.is_dir() and info.file_size <= MAX_INSPECTED_BYTES
            ]
    except (zipfile.BadZipFile, RuntimeError, OSError):
        return []


def tracked_files(repo_root: Path, pattern: str | None = None) -> list[str]:
    argv = ["git", "-C", str(repo_root), "ls-files", "-z"]
    if pattern:
        argv += ["--", pattern]
    out = subprocess.run(argv, capture_output=True, text=True, check=True).stdout
    return sorted(path for path in out.split("\0") if path)


def scan(repo_root: Path) -> dict[str, list[str]]:
    """Findings by class. Paths and digests only - never a value."""
    findings: dict[str, list[str]] = {
        "pem_private_key": [],
        "pkcs12_bundle": [],
        "java_keystore": [],
        "key_material_extension": [],
        "unignored_base64_wrapper": [],
    }

    for path in tracked_files(repo_root):
        suffix = Path(path).suffix.lower()
        if suffix in KEY_MATERIAL_SUFFIXES:
            findings["key_material_extension"].append(path)
        if suffix not in INSPECTED_SUFFIXES:
            continue

        full = repo_root / path
        try:
            if full.stat().st_size > MAX_INSPECTED_BYTES:
                continue
            raw = full.read_bytes()
        except OSError:
            continue

        # The wrapper itself is a finding: it is invisible to every suffix-based
        # ignore rule regardless of what it currently contains.
        if suffix in {".b64", ".base64"}:
            findings["unignored_base64_wrapper"].append(
                f"{path} sha256={digest(raw)} bytes={len(raw)}"
            )

        candidates: list[tuple[str, bytes]] = [("", raw)]
        decoded = decode_base64(raw)
        if decoded is not None:
            candidates.append(("<base64>", decoded))
        for label, blob in list(candidates):
            for member, body in _archive_members(blob):
                candidates.append((f"{label}<zip>/{member}" if label else f"<zip>/{member}", body))

        for label, blob in candidates:
            found = is_key_material(blob)
            if not found:
                continue
            where = f"{path}{'!' + label if label else ''}"
            findings[found].append(f"{where} sha256={digest(blob)} bytes={len(blob)}")
            break

    return {name: sorted(set(items)) for name, items in findings.items()}


def gitignore_status(repo_root: Path) -> dict[str, object]:
    """Whether a blanket ``*.b64`` rule exists, and what is tracked despite it.

    An ignore rule never untracks an existing file, so a tracked count above
    zero here is a separate, owner-gated problem: purging committed key material
    rewrites history and is not an agent action.
    """
    gitignore = repo_root / ".gitignore"
    text = gitignore.read_text(encoding="utf-8", errors="ignore") if gitignore.exists() else ""
    patterns = {
        line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")
    }
    return {
        "blanket_b64_pattern_present": "*.b64" in patterns,
        "tracked_b64_files": tracked_files(repo_root, "*.b64"),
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
        help="Exit non-zero when key material is tracked.",
    )
    args = parser.parse_args(argv)

    findings = scan(args.repo_root)
    ignore = gitignore_status(args.repo_root)
    if args.json:
        print(json.dumps({"findings": findings, "gitignore": ignore}, indent=2, sort_keys=True))
    else:
        for name, items in sorted(findings.items()):
            print(f"{name}: {len(items)}")
            for item in items:
                print(f"  {item}")
        print(f"\nblanket *.b64 ignore rule: {ignore['blanket_b64_pattern_present']}")
        print(f"tracked .b64 files: {len(ignore['tracked_b64_files'])}")

    # The wrapper class is a hygiene signal, not proof of key material, so it
    # does not by itself fail the run.
    material = sum(
        len(items) for name, items in findings.items() if name != "unignored_base64_wrapper"
    )
    if args.strict and material:
        print(f"\n{material} tracked key-material finding(s).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
