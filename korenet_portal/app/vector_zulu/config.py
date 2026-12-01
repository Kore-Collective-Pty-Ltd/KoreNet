"""Tenant intake — runtime configuration.

Reads every tunable from environment variables so it can be customised
per environment without code changes. Defaults are sensible for local
development; the AKS deployment overrides ``KORENET_TENANT_INTAKE_DATA_DIR``
to point at the mounted ``korenet-portal-data`` PVC.

Historically this module was scoped to a single tenant ("vector-zulu")
and exposed module-level constants ``DATA_DIR`` / ``INTAKE_DIR`` /
``TOKENS_DIR`` / ``LETTERS_DIR`` / ``ADMIN_USERS_FILE``. Multi-tenant
intake (Len24, Stanbic Uganda, Absa, Investec, etc.) needs the same
storage layout per-tenant under a shared root, so the new shape is a
set of small ``*_dir(slug)`` functions. The legacy module-level
constants remain as aliases pinned to ``vector-zulu`` so external
callers and the existing on-disk PVC layout do not break.
"""

from __future__ import annotations

import contextvars
import os
from pathlib import Path
from typing import Iterable

# Where every tenant's submissions, audit logs and generated letters live.
# In AKS this is backed by the ``korenet-portal-data`` PVC mounted at
# ``/var/lib/korenet-portal``. Each tenant gets its own subdirectory under
# this root so filesystem isolation is a folder boundary, not a code
# boundary — a bug that mixes tenants would have to write outside its
# slug's resolved path, which the slugify + resolve() defence catches.
_base_env = os.environ.get("KORENET_TENANT_INTAKE_DATA_DIR")
if _base_env:
    BASE_DATA_DIR = Path(_base_env).resolve()
else:
    # Legacy: ``KORENET_VECTOR_ZULU_DATA_DIR`` used to be the *tenant-specific*
    # dir for the original single-tenant deployment. To preserve compatibility,
    # if it's set we treat its parent as the new base; otherwise we use the
    # production default. This keeps existing AKS deployments and the test
    # suite working without any env-var changes.
    _legacy_env = os.environ.get("KORENET_VECTOR_ZULU_DATA_DIR")
    if _legacy_env:
        BASE_DATA_DIR = Path(_legacy_env).resolve().parent
    else:
        BASE_DATA_DIR = Path("/var/lib/korenet-portal").resolve()

# Default tenant slug used by the legacy ``/vector-zulu/*`` routes and by
# the backwards-compat module-level constants below. Multi-tenant routes
# resolve the slug from the Host header instead of using this default.
DEFAULT_TENANT_SLUG = os.environ.get(
    "KORENET_TENANT_INTAKE_DEFAULT_SLUG", "vector-zulu"
)

# Per-tenant Word letter template override. If set and the file exists,
# this overrides the bundled A4 template — operators can mount a Kore
# Collective branded template on the PVC and point the portal at it
# without rebuilding the image.
LETTER_TEMPLATE_PATH = os.environ.get(
    "KORENET_TENANT_INTAKE_LETTER_TEMPLATE",
    os.environ.get("KORENET_VECTOR_ZULU_LETTER_TEMPLATE", ""),
)

# Bootstrap admin — used the FIRST time the portal starts up and a given
# tenant has no ``admin-users.json``. The bootstrap admin can then create
# the real operator accounts via the UI. Set the password to empty to
# disable bootstrap for a tenant.
BOOTSTRAP_ADMIN_USERNAME = os.environ.get(
    "KORENET_TENANT_INTAKE_BOOTSTRAP_USER",
    os.environ.get("KORENET_VECTOR_ZULU_BOOTSTRAP_USER", "vz-bootstrap"),
)
BOOTSTRAP_ADMIN_PASSWORD = os.environ.get(
    "KORENET_TENANT_INTAKE_BOOTSTRAP_PASSWORD",
    os.environ.get("KORENET_VECTOR_ZULU_BOOTSTRAP_PASSWORD", ""),
)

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
    "KORENET_TENANT_INTAKE_SUPPORT_CONTACT",
    os.environ.get(
        "KORENET_VECTOR_ZULU_SUPPORT_CONTACT",
        "rails-onboarding@korenet.cloud · +27 (0)10 590 7717",
    ),
)

# LICK HMAC key for signing audit events. Sourced from env / Key Vault —
# ``LICK_HMAC_SECRET`` / ``KORE_LICK_HMAC_KEY`` / ``KORENET_SESSION_SECRET``.
# W26 credential scrub: fail closed when none is provisioned — no literal
# dev-key fallback.
LICK_SECRET = (
    os.environ.get("LICK_HMAC_SECRET")
    or os.environ.get("KORE_LICK_HMAC_KEY")
    or os.environ.get("KORENET_SESSION_SECRET")
)
if not LICK_SECRET:
    raise RuntimeError(
        "LICK HMAC key not configured — set LICK_HMAC_SECRET / "
        "KORE_LICK_HMAC_KEY / KORENET_SESSION_SECRET. No literal fallback "
        "permitted (W26)."
    )

# Fernet key (urlsafe base64, 32 bytes after decode) for at-rest encryption
# of sensitive credential payloads (uploaded private-key files + pasted
# secret values). Sourced from Azure Key Vault (``koreconfigsa``) in AKS
# via the ``KORENET_TENANT_INTAKE_CREDENTIAL_KEY`` env var (legacy
# ``KORENET_VECTOR_ZULU_CREDENTIAL_KEY`` still honoured). If unset, a
# deterministic key is derived from the LICK secret so non-production
# deployments still encrypt at rest (not as strong as a rotated KV key,
# but never plain-text on disk).
CREDENTIAL_KEY = os.environ.get(
    "KORENET_TENANT_INTAKE_CREDENTIAL_KEY",
    os.environ.get("KORENET_VECTOR_ZULU_CREDENTIAL_KEY", ""),
)


# ---------------------------------------------------------------------------
# Tenant-scoped paths
# ---------------------------------------------------------------------------
def _safe_slug(slug: str) -> str:
    """Lightweight slug normalisation used by path-building helpers.

    The intake module's :func:`app.vector_zulu.intake.slugify` is the
    authoritative slug normaliser for user-supplied legal names, but
    importing it here would create a circular import. The slug values
    that reach this module are already either filename-derived
    (``meta_dir.name``) or come from the tenant registry, so this
    minimal sanitiser is sufficient: it forbids path traversal and
    NUL bytes.
    """
    if not slug:
        raise ValueError("tenant slug must not be empty")
    if "/" in slug or "\\" in slug or ".." in slug or "\x00" in slug:
        raise ValueError(f"unsafe tenant slug: {slug!r}")
    return slug


def data_dir(slug: str = DEFAULT_TENANT_SLUG) -> Path:
    """Root directory for a tenant's intake data on the PVC."""
    return BASE_DATA_DIR / _safe_slug(slug)


def intake_dir(slug: str = DEFAULT_TENANT_SLUG) -> Path:
    return data_dir(slug) / "intake"


def tokens_dir(slug: str = DEFAULT_TENANT_SLUG) -> Path:
    return data_dir(slug) / "tokens"


def letters_dir(slug: str = DEFAULT_TENANT_SLUG) -> Path:
    return data_dir(slug) / "letters"


def admin_users_file(slug: str = DEFAULT_TENANT_SLUG) -> Path:
    """Admin user table for ``slug``. Overridable per tenant via the
    ``KORENET_TENANT_INTAKE_ADMIN_USERS_FILE_<SLUG>`` env var (slug
    uppercased, ``-`` → ``_``); falls back to the per-tenant default
    under the data dir. The legacy single-tenant override
    ``KORENET_VECTOR_ZULU_ADMIN_USERS_FILE`` is still honoured for the
    default (``vector-zulu``) tenant so existing AKS Secrets continue
    to point at the right file.
    """
    env_key = "KORENET_TENANT_INTAKE_ADMIN_USERS_FILE_" + _safe_slug(
        slug
    ).upper().replace("-", "_")
    explicit = os.environ.get(env_key)
    if explicit:
        return Path(explicit)
    if slug == DEFAULT_TENANT_SLUG:
        legacy = os.environ.get("KORENET_VECTOR_ZULU_ADMIN_USERS_FILE")
        if legacy:
            return Path(legacy)
    return data_dir(slug) / "admin-users.json"


def ensure_directories(slug: str = DEFAULT_TENANT_SLUG) -> None:
    """Create the on-disk layout for ``slug`` if it does not already exist."""
    for d in (data_dir(slug), intake_dir(slug), tokens_dir(slug), letters_dir(slug)):
        d.mkdir(parents=True, exist_ok=True)


def section_label(key: str) -> str:
    for k, label in SECTIONS:
        if k == key:
            return label
    return key


def known_section_keys() -> Iterable[str]:
    return SECTION_KEYS


# ---------------------------------------------------------------------------
# Backwards-compatible module-level constants
#
# These pin to ``DEFAULT_TENANT_SLUG`` (= ``vector-zulu`` by default) so all
# code paths that still reference ``config.INTAKE_DIR`` continue to behave
# exactly as they did before the multi-tenant refactor. New code should
# call ``intake_dir(slug)`` / ``tokens_dir(slug)`` / etc. with an explicit
# tenant slug instead.
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Request-scoped portal tenant
#
# Multi-tenant routing resolves the portal tenant slug from the request's
# Host header (e.g. ``len24.korenet.cloud`` → ``len24``) and stashes it in
# this ContextVar via the ``portal_tenant_middleware``. The intake /
# credentials / letter modules read it through the ``current_*`` helpers
# below so their function signatures don't need to change — every storage
# path becomes tenant-scoped just by virtue of being looked up at use time
# instead of at import time.
# ---------------------------------------------------------------------------
PORTAL_TENANT: contextvars.ContextVar[str] = contextvars.ContextVar(
    "portal_tenant", default=DEFAULT_TENANT_SLUG
)


def current_portal_tenant() -> str:
    return PORTAL_TENANT.get()


def current_data_dir() -> Path:
    return data_dir(current_portal_tenant())


def current_intake_dir() -> Path:
    return intake_dir(current_portal_tenant())


def current_tokens_dir() -> Path:
    return tokens_dir(current_portal_tenant())


def current_letters_dir() -> Path:
    return letters_dir(current_portal_tenant())


def current_admin_users_file() -> Path:
    return admin_users_file(current_portal_tenant())


# ---------------------------------------------------------------------------
# Backwards-compatible module-level constants (PINNED to DEFAULT_TENANT_SLUG)
#
# These are kept so existing tests and external callers that still read
# ``config.INTAKE_DIR`` keep working. Production code paths that need
# per-tenant isolation MUST use the ``current_*`` helpers above — which
# read the request-scoped PORTAL_TENANT ContextVar — instead.
# ---------------------------------------------------------------------------
DATA_DIR: Path = data_dir(DEFAULT_TENANT_SLUG)
INTAKE_DIR: Path = intake_dir(DEFAULT_TENANT_SLUG)
TOKENS_DIR: Path = tokens_dir(DEFAULT_TENANT_SLUG)
LETTERS_DIR: Path = letters_dir(DEFAULT_TENANT_SLUG)
ADMIN_USERS_FILE: Path = admin_users_file(DEFAULT_TENANT_SLUG)
