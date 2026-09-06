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

BASE64_SCALAR = re.compile(r"(?<![A-Za-z0-9+/=])([A-Za-z0-9+/]{40,}={0,2})(?![A-Za-z0-9+/=])")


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
                    findings.append(f"{rel}:{line_number} decodes to a value containing {marker!r}")

    assert not findings, (
        "Live credentials are committed in rendered manifests. Remove the file, "
        "rotate the credential, and render to an untracked path:\n  "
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

    assert not findings, (
        "Plaintext connection-string credentials are committed:\n  "
        + "\n  ".join(sorted(set(findings))[:20])
    )
