"""Committed rendered manifests must not carry live credentials.

`Infrastructure/helm/korenet-umbrella/helm-rendered.txt` carried a base64
`korenet-secrets` block containing a Service Bus connection string with a live
`SharedAccessKey=` for roughly five months. The repo-wide TruffleHog step could
not catch it: it runs on `workflow_dispatch` only, is `continue-on-error`, and
`--only-verified` restricts it to detectors with a live verifier, which excludes
Azure Service Bus SAS keys entirely.

This check is deterministic and needs no network: decode base64 scalars in
tracked manifests and fail on anything that decodes to a credential-bearing
shape.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

SCANNED_SUFFIXES = {".txt", ".yaml", ".yml", ".json"}
SCANNED_ROOTS = ("Infrastructure/", "deploy/", "config/", "charts/")

# Markers that only appear in a real credential, not in a placeholder.
CREDENTIAL_MARKERS = (
    "SharedAccessKey=",
    "AccountKey=",
    "-----BEGIN RSA PRIVATE KEY-----",
    "-----BEGIN PRIVATE KEY-----",
    "-----BEGIN OPENSSH PRIVATE KEY-----",
)

# Values that are obviously not live, so a match on them is not a finding.
# Compared case-insensitively: sentinels appear as both "PLACEHOLDER" and
# "placeholder" in this repo.
PLACEHOLDER_MARKERS = (
    "replace_with",
    "placeholder",
    "changeme",
    "example",
    "dummy",
    "xxxxx",
    "<",
    "${",
    "{{",
)


def _is_placeholder(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in PLACEHOLDER_MARKERS)


BASE64_SCALAR = re.compile(
    r"(?<![A-Za-z0-9+/=])([A-Za-z0-9+/]{40,}={0,2})(?![A-Za-z0-9+/=])"
)

# A raw secp256k1 private key is 32 bytes = 64 hex chars, with no PEM header to match
# on. 64 hex is equally the shape of a SHA-256 digest or a git object id, so the value
# alone proves nothing - the surrounding identifier is what distinguishes them.
HEX64_SCALAR = re.compile(r"(?<![0-9a-fA-F])(?:0[xX])?([0-9a-fA-F]{64})(?![0-9a-fA-F])")

PRIVATE_KEY_CONTEXT = (
    "privatekey",
    "privkey",
    "signerkey",
    "deployerkey",
    "secretkey",
    "keymaterial",
    "mnemonic",
    "seedphrase",
)

# Digests and object ids share the 64-hex shape and are not credentials.
DIGEST_CONTEXT = (
    "sha",
    "digest",
    "checksum",
    "hash",
    "commit",
    "revision",
    "integrity",
    "fingerprint",
    "merkle",
    "root",
    "thumbprint",
)


def _normalise_identifier(text: str) -> str:
    """Collapse snake/kebab/camel separators so KORECHAIN_SIGNER_KEY matches signerkey."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [p for p in out.split("\0") if p]


def _is_scanned(path: str) -> bool:
    if not path.startswith(SCANNED_ROOTS):
        return False
    return Path(path).suffix.lower() in SCANNED_SUFFIXES


def test_deployment_backup_receipts_are_ignored_without_hiding_release_evidence(
    tmp_path,
):
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_bytes((REPO_ROOT / ".gitignore").read_bytes())
    cases = {
        "Receipts/deploy-default-korenet-api.backup.yaml": True,
        "Receipts/deploy-example.backup.yml": True,
        "Receipts/rollout-verification.md": False,
        "Receipts/rollout.parameters.json": False,
        "deploy/k8s/example.yaml": False,
    }
    for path, ignored in cases.items():
        result = subprocess.run(
            ["git", "check-ignore", "--no-index", "--", path],
            cwd=tmp_path,
            capture_output=True,
            text=True,
        )
        assert result.returncode in (0, 1), result.stderr
        assert (result.returncode == 0) == ignored, path


def _decoded_credential(blob: str) -> str | None:
    try:
        decoded = base64.b64decode(blob, validate=True).decode("utf-8", "ignore")
    except (binascii.Error, ValueError):
        return None
    if _is_placeholder(decoded):
        return None
    for marker in CREDENTIAL_MARKERS:
        if marker in decoded:
            return marker
    return None


def test_no_base64_credentials_in_tracked_manifests():
    findings: list[str] = []
    for rel in _tracked_files():
        if not _is_scanned(rel):
            continue
        path = REPO_ROOT / rel
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line_number, line in enumerate(content.splitlines(), start=1):
            for match in BASE64_SCALAR.finditer(line):
                marker = _decoded_credential(match.group(1))
                if marker:
                    # Report location and credential CLASS only, never the value.
                    findings.append(
                        f"{rel}:{line_number} decodes to a value containing {marker!r}"
                    )

    assert not findings, (
        "Live credentials are committed in rendered manifests. Remove the file, "
        "rotate the credential, and render to an untracked path:\n  "
        + "\n  ".join(sorted(set(findings))[:20])
    )


def _raw_private_keys_in_manifests(in_scope) -> list[str]:
    """``path:line`` for every 32-byte key literal under a private-key field."""
    findings: list[str] = []
    for rel in _tracked_files():
        if not in_scope(rel):
            continue
        path = REPO_ROOT / rel
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        lines = content.splitlines()
        for index, line in enumerate(lines):
            match = HEX64_SCALAR.search(line)
            if not match or _is_placeholder(line):
                continue
            # An all-zero or all-same value is a sentinel, not a key.
            if len(set(match.group(1).lower())) <= 1:
                continue
            # YAML splits the identifier from the value ("- name: X" / "value: Y"),
            # so the naming context can be on a preceding line.
            context = _normalise_identifier(
                " ".join(lines[max(0, index - 2) : index] + [line[: match.start()]])
            )
            if not any(marker in context for marker in PRIVATE_KEY_CONTEXT):
                continue
            if any(marker in context for marker in DIGEST_CONTEXT):
                continue
            # Location only, never the value.
            findings.append(f"{rel}:{index + 1}")
    return sorted(set(findings))


def test_no_raw_private_keys_in_tracked_manifests():
    """Catch bare 64-hex private keys, which carry no PEM header to match on.

    A committed KORECHAIN_SIGNER_KEY_OVERRIDE slipped past the other checks for
    exactly this reason.
    """
    findings = [
        f"{hit} assigns a raw 32-byte key to a private-key field"
        for hit in _raw_private_keys_in_manifests(_is_scanned)
    ]

    assert not findings, (
        "Raw private keys are committed in tracked manifests. Remove the value, "
        "rotate the key, and source it from Key Vault:\n  "
        + "\n  ".join(sorted(set(findings))[:20])
    )


def test_plaintext_credentials_are_not_committed_in_manifests():
    findings: list[str] = []
    for rel in _tracked_files():
        if not _is_scanned(rel):
            continue
        path = REPO_ROOT / rel
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line_number, line in enumerate(content.splitlines(), start=1):
            if "SharedAccessKey=" not in line and "AccountKey=" not in line:
                continue
            if _is_placeholder(line):
                continue
            # A key name without a value is the keyless form and is not a secret.
            if re.search(r"(SharedAccessKey|AccountKey)=\s*($|[\"'])", line):
                continue
            findings.append(f"{rel}:{line_number}")

    assert (
        not findings
    ), "Plaintext connection-string credentials are committed:\n  " + "\n  ".join(
        sorted(set(findings))[:20]
    )


# Source files, every root — the manifest scan above deliberately looks only at
# rendered output under four directories, which is why a production admin
# password sat in ops_commands/ unnoticed.
SOURCE_SUFFIXES = {".py", ".ts", ".js", ".cs", ".sh", ".ps1"}

# Environment variable names whose default value, if present, is a credential.
SECRET_NAME = re.compile(
    r"(PASSWORD|PASSWD|PWD|SECRET|TOKEN|API_?KEY|ACCESS_?KEY|PRIVATE_?KEY"
    r"|CONNECTION_?STRING|CONNSTR|CREDENTIAL)",
    re.IGNORECASE,
)

# Names that hold a REFERENCE to a secret — a Key Vault entry name, a prefix, a
# namespace — rather than the secret itself. Flagging these is noise, and a noisy
# gate gets switched off, which is how the credential this check exists for
# survived in the first place.
SECRET_REFERENCE_NAME = re.compile(
    r"_(NAME|NAMES|PREFIX|SUFFIX|NAMESPACE|PATH|DIR|FILE|URI|URL|ID|KEYVAULT|VAULT|ENV|VAR|HEADER|FIELD)$",
    re.IGNORECASE,
)

# os.getenv("NAME", "default") / os.environ.get('NAME', 'default')
PY_FALLBACK = re.compile(
    r"""(?:os\.getenv|os\.environ\.get)\(\s*['"]([A-Za-z0-9_]+)['"]\s*,\s*['"]([^'"]*)['"]"""
)

# process.env.NAME || 'default'  /  process.env['NAME'] ?? "default"
JS_FALLBACK = re.compile(
    r"""process\.env(?:\.([A-Za-z0-9_]+)|\[\s*['"]([A-Za-z0-9_]+)['"]\s*\])"""
    r"""\s*(?:\|\||\?\?)\s*['"]([^'"]+)['"]"""
)


def _is_inert_default(value: str) -> bool:
    """True when a default plainly is not a live credential."""
    if not value or len(value) < 6:
        return True
    if _is_placeholder(value):
        return True
    # Config values that happen to live under a matching name.
    return value.lower() in {"true", "false", "none", "null", "require", "disable"}


def _is_credential_name(name: str) -> bool:
    return bool(SECRET_NAME.search(name)) and not SECRET_REFERENCE_NAME.search(name)


def _hardcoded_credential_fallbacks() -> list[str]:
    """``path:line name`` for every credential baked in as a getenv default."""
    findings: list[str] = []
    for rel in _tracked_files():
        if Path(rel).suffix.lower() not in SOURCE_SUFFIXES:
            continue
        try:
            content = (REPO_ROOT / rel).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line_number, line in enumerate(content.splitlines(), start=1):
            for match in PY_FALLBACK.finditer(line):
                name, default = match.group(1), match.group(2)
                if _is_credential_name(name) and not _is_inert_default(default):
                    # Location and variable NAME only, never the value.
                    findings.append(f"{rel} {name}")
            for match in JS_FALLBACK.finditer(line):
                name = match.group(1) or match.group(2)
                default = match.group(3)
                if _is_credential_name(name) and not _is_inert_default(default):
                    findings.append(f"{rel} {name}")
    return sorted(set(findings))


CREDENTIAL_BASELINE = Path(__file__).with_name("hardcoded_credential_baseline.txt")


def _credential_baseline() -> set[str]:
    if not CREDENTIAL_BASELINE.exists():
        return set()
    return {
        line.strip()
        for line in CREDENTIAL_BASELINE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


def test_no_new_hardcoded_credential_fallbacks_in_source():
    """A credential as a getenv default is worse than a missing one.

    ``os.getenv("DB_PASSWORD", "<literal>")`` means the script runs correctly
    with no configuration at all, so nothing ever surfaces that a secret is baked
    in. That is how a production admin password sat in ops_commands/ unnoticed.

    113 already exist, so this is a ratchet rather than a wall: new ones fail,
    and removing one requires deleting its baseline line. Keyed on file and
    variable name, not line number, so unrelated edits do not fake a violation.
    """
    new = sorted(set(_hardcoded_credential_fallbacks()) - _credential_baseline())
    assert not new, (
        f"{len(new)} new hardcoded credential default(s). Read from Key Vault or "
        "the environment and fail when absent:\n  " + "\n  ".join(new)
    )


def test_credential_baseline_has_no_stale_entries():
    stale = sorted(_credential_baseline() - set(_hardcoded_credential_fallbacks()))
    assert not stale, (
        f"{len(stale)} baseline entr(ies) are fixed or gone. Remove them — the "
        "ratchet only holds if it shrinks:\n  " + "\n  ".join(stale)
    )


# A bare `admin_pk = "0x<64 hex>"` is neither a rendered manifest nor a getenv
# default, so both checks above missed the published Hardhat account[0] key that
# turned out to own twelve tokens on chain 7777.
KEY_ASSIGNMENT = re.compile(
    r"""(?:^|[\s({\[,])(?:const |let |var |\$)?([A-Za-z_][A-Za-z0-9_]*)"""
    r"""\s*[:=]\s*['"]?(?:0[xX])?[0-9a-fA-F]{64}['"]?"""
)

# setenv("KORE_RELAYER_SUBMITTER_KEY", "0x<64 hex>") — name and value are siblings.
KEY_NAME_VALUE_PAIR = re.compile(
    r"""['"]([A-Za-z0-9_.\-]+)['"]\s*[,:]\s*['"](?:0[xX])?[0-9a-fA-F]{64}['"]"""
)

# Public keys and digests share the 64-hex shape; neither is a credential.
NON_SECRET_CONTEXT = DIGEST_CONTEXT + ("public", "pub")


def _names_bound_to_hex64(line: str) -> list[str]:
    return [m.group(1) for m in KEY_ASSIGNMENT.finditer(line)] + [
        m.group(1) for m in KEY_NAME_VALUE_PAIR.finditer(line)
    ]


def _is_key_identifier(name: str) -> bool:
    normalised = _normalise_identifier(name)
    if any(marker in normalised for marker in NON_SECRET_CONTEXT):
        return False
    if any(marker in normalised for marker in PRIVATE_KEY_CONTEXT):
        return True
    return normalised.endswith("pk") or normalised.endswith("key")


def _raw_private_keys_in_source() -> list[str]:
    """``path:line`` for every 32-byte key literal bound to a key-shaped name."""
    findings: list[str] = []
    for rel in _tracked_files():
        if Path(rel).suffix.lower() not in SOURCE_SUFFIXES:
            continue
        try:
            content = (REPO_ROOT / rel).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line_number, line in enumerate(content.splitlines(), start=1):
            match = HEX64_SCALAR.search(line)
            if not match or _is_placeholder(line):
                continue
            # An all-zero or all-same value is a sentinel, not a key.
            if len(set(match.group(1).lower())) <= 1:
                continue
            if any(_is_key_identifier(n) for n in _names_bound_to_hex64(line)):
                # Location only, never the value.
                findings.append(f"{rel}:{line_number}")
    return sorted(set(findings))


RAW_KEY_BASELINE = Path(__file__).with_name("raw_private_key_baseline.txt")


def _raw_key_baseline() -> set[str]:
    if not RAW_KEY_BASELINE.exists():
        return set()
    return {
        line.split("#", 1)[0].strip()
        for line in RAW_KEY_BASELINE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    } - {""}


def test_no_new_raw_private_keys_in_source():
    """A 32-byte key literal in source is a live credential until rotated.

    Keyed on file and line, because these are static one-off scripts; a moved
    line is cheap to re-baseline and a wrong baseline is worse than a noisy one.
    """
    new = sorted(set(_raw_private_keys_in_source()) - _raw_key_baseline())
    assert not new, (
        f"{len(new)} new raw private key(s) in source. Read from Key Vault or the "
        "environment and fail when absent:\n  " + "\n  ".join(new)
    )


def test_raw_key_baseline_has_no_stale_entries():
    stale = sorted(_raw_key_baseline() - set(_raw_private_keys_in_source()))
    assert not stale, (
        f"{len(stale)} baseline entr(ies) are fixed or gone. Remove them — the "
        "ratchet only holds if it shrinks:\n  " + "\n  ".join(stale)
    )


# The manifest check above walks four directories. k8s-ledger-watcher-simple.yaml
# sits at the repo root, and the kore_usdt_vault_creation_*.json exports beside it
# carry twelve more "private_key" fields, so a Tron key that also signs pacs.008
# messages was committed in plain text and never flagged.
MANIFEST_SUFFIXES = {".yaml", ".yml", ".json"}


def _is_unscanned_manifest(path: str) -> bool:
    return Path(path).suffix.lower() in MANIFEST_SUFFIXES and not _is_scanned(path)


ROOT_MANIFEST_KEY_BASELINE = Path(__file__).with_name("root_manifest_key_baseline.txt")


def _read_baseline(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {
        line.split("#", 1)[0].strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    } - {""}


def test_no_new_raw_private_keys_in_manifests_outside_scanned_roots():
    new = sorted(
        set(_raw_private_keys_in_manifests(_is_unscanned_manifest))
        - _read_baseline(ROOT_MANIFEST_KEY_BASELINE)
    )
    assert not new, (
        f"{len(new)} new raw private key(s) in manifests outside the scanned roots. "
        "Remove the value, rotate the key, and source it from Key Vault:\n  "
        + "\n  ".join(new)
    )


def test_root_manifest_key_baseline_has_no_stale_entries():
    stale = sorted(
        _read_baseline(ROOT_MANIFEST_KEY_BASELINE)
        - set(_raw_private_keys_in_manifests(_is_unscanned_manifest))
    )
    assert not stale, (
        f"{len(stale)} baseline entr(ies) are fixed or gone. Remove them — the "
        "ratchet only holds if it shrinks:\n  " + "\n  ".join(stale)
    )


# A Bitcoin private key in Wallet Import Format is base58, not hex, so no check
# above can see it. Its embedded double-SHA256 checksum means a match is proof,
# not a guess, which is why this one needs no identifier context at all.
BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
WIF_CANDIDATE = re.compile(
    r"(?<![1-9A-HJ-NP-Za-km-z])([5KLc9][1-9A-HJ-NP-Za-km-z]{50,51})(?![1-9A-HJ-NP-Za-km-z])"
)


def _base58_decode(text: str) -> bytes:
    number = 0
    for char in text:
        number = number * 58 + BASE58_ALPHABET.index(char)
    body = number.to_bytes((number.bit_length() + 7) // 8, "big")
    return b"\x00" * (len(text) - len(text.lstrip("1"))) + body


def _is_wif_private_key(text: str) -> bool:
    try:
        raw = _base58_decode(text)
    except ValueError:
        return False
    if len(raw) not in (37, 38):
        return False
    body, checksum = raw[:-4], raw[-4:]
    if hashlib.sha256(hashlib.sha256(body).digest()).digest()[:4] != checksum:
        return False
    # Version 0x80 mainnet / 0xEF testnet; 33 bytes, or 34 with the 0x01 compression flag.
    return body[0] in (0x80, 0xEF) and (
        len(body) == 33 or (len(body) == 34 and body[-1] == 1)
    )


def _wif_private_keys_in_tree() -> list[str]:
    findings: list[str] = []
    for rel in _tracked_files():
        path = REPO_ROOT / rel
        try:
            if path.stat().st_size > 5_000_000:
                continue
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line_number, line in enumerate(content.splitlines(), start=1):
            if any(
                _is_wif_private_key(m.group(1)) for m in WIF_CANDIDATE.finditer(line)
            ):
                # Location only, never the value.
                findings.append(f"{rel}:{line_number}")
    return sorted(set(findings))


WIF_KEY_BASELINE = Path(__file__).with_name("wif_private_key_baseline.txt")


def test_no_new_wif_private_keys_in_tree():
    new = sorted(set(_wif_private_keys_in_tree()) - _read_baseline(WIF_KEY_BASELINE))
    assert not new, (
        f"{len(new)} new Bitcoin WIF private key(s) committed. Remove the value, "
        "sweep the funds to a fresh key, and source it from Key Vault:\n  "
        + "\n  ".join(new)
    )


def test_wif_key_baseline_has_no_stale_entries():
    stale = sorted(_read_baseline(WIF_KEY_BASELINE) - set(_wif_private_keys_in_tree()))
    assert not stale, (
        f"{len(stale)} baseline entr(ies) are fixed or gone. Remove them — the "
        "ratchet only holds if it shrinks:\n  " + "\n  ".join(stale)
    )
