"""Vector Zulu onboarding — runtime configuration.

Reads every tunable from environment variables so it can be customised
per environment without code changes. Defaults are sensible for local
development; the AKS deployment overrides ``KORENET_VECTOR_ZULU_DATA_DIR``
to point at the mounted ``vector-zulu-uploads`` PVC.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable

# Where tenant submissions, audit logs and generated letters live. In AKS
# this is backed by the ``vector-zulu-uploads`` PVC (see
# ``Infrastructure/k8s/korenet-portal/pvc-vector-zulu.yaml``).
DATA_DIR = Path(
    os.environ.get(
        "KORENET_VECTOR_ZULU_DATA_DIR",
        "/var/lib/korenet-portal/vector-zulu",
    )
).resolve()

INTAKE_DIR = DATA_DIR / "intake"
TOKENS_DIR = DATA_DIR / "tokens"
LETTERS_DIR = DATA_DIR / "letters"
ADMIN_USERS_FILE = Path(
    os.environ.get(
        "KORENET_VECTOR_ZULU_ADMIN_USERS_FILE",
        str(DATA_DIR / "admin-users.json"),
    )
)

# Word template used for the tenant letter. If set and the file exists,
# this overrides the bundled A4 template — operators can mount a Kore
# Collective branded template on the PVC and point the portal at it
# without rebuilding the image.
LETTER_TEMPLATE_PATH = os.environ.get("KORENET_VECTOR_ZULU_LETTER_TEMPLATE", "")

# Bootstrap admin — used the FIRST time the portal starts up and there is
# no ``admin-users.json``. The bootstrap admin can then create the real
# operator accounts via the UI. Set to empty to disable bootstrap.
BOOTSTRAP_ADMIN_USERNAME = os.environ.get(
    "KORENET_VECTOR_ZULU_BOOTSTRAP_USER", "vz-bootstrap"
)
BOOTSTRAP_ADMIN_PASSWORD = os.environ.get("KORENET_VECTOR_ZULU_BOOTSTRAP_PASSWORD", "")

# File-type allow-list for tenant uploads. Anything outside this list is
# rejected with HTTP 415 *before* we touch the filesystem.
#
# Two tiers:
#   * ``PUBLIC_EXTENSIONS``   — documents and public certs (safe to store
#     un-encrypted on the PVC).
#   * ``SENSITIVE_EXTENSIONS`` — private-key / credential bundles. These
#     are still stored on the PVC but every read is logged and only the
#     ``owner`` role can decrypt the matching wrapped payload.
PUBLIC_EXTENSIONS: frozenset[str] = frozenset(
    {".pdf", ".cer", ".crt", ".pem", ".txt", ".json"}
)
SENSITIVE_EXTENSIONS: frozenset[str] = frozenset(
    {".pfx", ".p12", ".key", ".jks", ".enc", ".asc"}
)
ALLOWED_EXTENSIONS: frozenset[str] = PUBLIC_EXTENSIONS | SENSITIVE_EXTENSIONS
# Maximum per-file size (bytes). The ingress also caps the request body at
# 10 MiB via ``proxy-body-size``; we enforce the same here so a misbehaving
# direct caller can't bypass the ingress.
MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024

# Submission sections (folders under each tenant). The order here is the
# order they appear in the UI and in the generated PDF instructions.
SECTIONS: tuple[tuple[str, str], ...] = (
    ("01-institution-id", "Institution Identification"),
    ("02-rails-connectivity", "Rails Connectivity"),
    ("03-settlement-alignment", "Settlement Alignment"),
    ("04-security-compliance", "Security & Compliance"),
    ("05-operational-contacts", "Operational Contacts"),
)
SECTION_KEYS: tuple[str, ...] = tuple(k for k, _ in SECTIONS)

ENVIRONMENTS: tuple[str, ...] = ("Production", "UAT", "Test")

# Default bank-side support contact shown in confirmations and on the
# generated PDF. Override per environment.
SUPPORT_CONTACT = os.environ.get(
    "KORENET_VECTOR_ZULU_SUPPORT_CONTACT",
    "rails-onboarding@korenet.cloud · +27 (0)10 590 7717",
)

# LICK HMAC key for signing audit events. Falls back to the portal session
# secret (same key the rotation workbench LICK-signs against) so a fresh
# deploy still gets cryptographic integrity even before
# ``LICK_HMAC_SECRET`` / ``KORE_LICK_HMAC_KEY`` are wired in.
LICK_SECRET = (
    os.environ.get("LICK_HMAC_SECRET")
    or os.environ.get("KORE_LICK_HMAC_KEY")
    or os.environ.get("KORENET_SESSION_SECRET")
    or "korenet-vector-zulu-dev-lick-key"
)

# Fernet key (urlsafe base64, 32 bytes after decode) for at-rest encryption
# of sensitive credential payloads (uploaded private-key files + pasted
# secret values). Sourced from Azure Key Vault (``koreconfigsa``) in AKS
# via the ``KORENET_VECTOR_ZULU_CREDENTIAL_KEY`` env var. If unset, a
# deterministic key is derived from the LICK secret so non-production
# deployments still encrypt at rest (not as strong as a rotated KV key,
# but never plain-text on disk).
CREDENTIAL_KEY = os.environ.get("KORENET_VECTOR_ZULU_CREDENTIAL_KEY", "")


def ensure_directories() -> None:
    """Create the on-disk layout if it does not already exist."""
    for d in (DATA_DIR, INTAKE_DIR, TOKENS_DIR, LETTERS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def section_label(key: str) -> str:
    for k, label in SECTIONS:
        if k == key:
            return label
    return key


def known_section_keys() -> Iterable[str]:
    return SECTION_KEYS
