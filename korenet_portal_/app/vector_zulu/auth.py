"""Bank-side admin authentication for Vector Zulu onboarding.

Three roles, mirroring the brief's SharePoint groups:

* ``owner``     — VZ-Bank-Onboarding-Owners (Full Control)
* ``processor`` — VZ-Bank-Onboarding-Processors (Edit)
* ``auditor``   — VZ-Bank-ReadOnly-Audit (Read)

Users are persisted as bcrypt-hashed records in
``KORENET_VECTOR_ZULU_ADMIN_USERS_FILE`` (default
``<DATA_DIR>/admin-users.json``). A bootstrap account
(``KORENET_VECTOR_ZULU_BOOTSTRAP_USER`` / ``…_BOOTSTRAP_PASSWORD``) lets
the bank create the real operator accounts via the UI on first run.

The tenant submitter identity lives separately in
:mod:`app.vector_zulu.intake` (invitation tokens). A tenant submitter
session NEVER carries an admin role; an admin session NEVER carries a
tenant slug. Cross-leakage is impossible at the route layer.
"""

from __future__ import annotations

import hmac
import json
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import bcrypt
from app.vector_zulu import config

_LOCK = threading.Lock()

ROLES: tuple[str, ...] = ("owner", "processor", "auditor")

# Action → minimum role required. Roles are ordered owner > processor >
# auditor, so a user has access if their role index is <= the required
# role's index.
ROLE_INDEX = {r: i for i, r in enumerate(ROLES)}
ACTION_MIN_ROLE: dict[str, str] = {
    "view": "auditor",  # read-only audit/listings
    "invite": "processor",  # issue submission tokens
    "letter": "processor",  # generate PDF letters
    "upload_for_tenant": "processor",
    "delete": "owner",  # destructive ops are owner-only
    "manage_users": "owner",
}


@dataclass
class AdminUser:
    username: str
    role: str
    password_hash: str  # bcrypt hash
    created_at: str
    created_by: str = ""
    disabled: bool = False

    def to_record(self) -> dict:
        return {
            "username": self.username,
            "role": self.role,
            "password_hash": self.password_hash,
            "created_at": self.created_at,
            "created_by": self.created_by,
            "disabled": self.disabled,
        }


@dataclass
class _UserStore:
    users: dict[str, AdminUser] = field(default_factory=dict)


_STORE = _UserStore()
_LOADED = False

# Bootstrap hash is cached at first use so we don't run a fresh bcrypt
# round (~100ms) on every login attempt against the bootstrap account.
# That would be a small but real DoS amplification vector while the
# portal is in bootstrap mode (i.e. before any real operator exists).
_BOOTSTRAP_HASH: Optional[str] = None
_BOOTSTRAP_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _users_file() -> Path:
    return config.current_admin_users_file()


def _load_locked() -> None:
    global _LOADED
    path = _users_file()
    _STORE.users.clear()
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {"users": []}
        for rec in data.get("users", []):
            try:
                u = AdminUser(**rec)
            except TypeError:
                continue
            _STORE.users[u.username.lower()] = u
    _LOADED = True


def _save_locked() -> None:
    path = _users_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"users": [u.to_record() for u in _STORE.users.values()]}
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def _ensure_loaded() -> None:
    with _LOCK:
        if not _LOADED:
            _load_locked()


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("ascii"))
    except (ValueError, TypeError):
        return False


def _bootstrap_user() -> Optional[AdminUser]:
    if not config.BOOTSTRAP_ADMIN_PASSWORD:
        return None
    global _BOOTSTRAP_HASH
    with _BOOTSTRAP_LOCK:
        if _BOOTSTRAP_HASH is None:
            _BOOTSTRAP_HASH = hash_password(config.BOOTSTRAP_ADMIN_PASSWORD)
        cached_hash = _BOOTSTRAP_HASH
    return AdminUser(
        username=config.BOOTSTRAP_ADMIN_USERNAME,
        role="owner",
        password_hash=cached_hash,
        created_at=_now(),
        created_by="bootstrap",
    )


def is_bootstrap_session(username: str, role: str) -> bool:
    """Return True if ``(username, role)`` could only have come from the
    bootstrap account *and* bootstrap mode is still active (i.e. the user
    store is still empty). Used by the route layer so that a freshly
    signed-in bootstrap session is not invalidated the moment the first
    real operator is created during the same request cycle."""
    if not config.BOOTSTRAP_ADMIN_PASSWORD:
        return False
    if role != "owner":
        return False
    _ensure_loaded()
    with _LOCK:
        if _STORE.users:
            return False
    return hmac.compare_digest(
        (username or "").strip().lower(),
        config.BOOTSTRAP_ADMIN_USERNAME.lower(),
    )


def get_user(username: str) -> Optional[AdminUser]:
    """Return the persisted user record for ``username`` (or None).

    Used by the route layer to re-validate a session's role / disabled
    state on every request instead of trusting the session blob."""
    _ensure_loaded()
    key = (username or "").strip().lower()
    if not key:
        return None
    with _LOCK:
        return _STORE.users.get(key)


def authenticate(username: str, password: str) -> Optional[AdminUser]:
    _ensure_loaded()
    key = (username or "").strip().lower()
    with _LOCK:
        user = _STORE.users.get(key)
        if user and not user.disabled and verify_password(password, user.password_hash):
            return user
    # Bootstrap account (only honoured while no persisted users exist).
    if not _STORE.users:
        boot = _bootstrap_user()
        if (
            boot is not None
            and hmac.compare_digest(boot.username.lower(), key)
            and verify_password(password, boot.password_hash)
        ):
            return boot
    return None


def list_users() -> list[AdminUser]:
    _ensure_loaded()
    with _LOCK:
        return sorted(_STORE.users.values(), key=lambda u: u.username.lower())


def create_user(
    username: str,
    password: str,
    role: str,
    created_by: str,
) -> AdminUser:
    _ensure_loaded()
    if role not in ROLES:
        raise ValueError(f"role must be one of {ROLES}")
    if not username or not password:
        raise ValueError("username and password required")
    if len(password) < 12:
        raise ValueError("password must be at least 12 characters")
    key = username.strip().lower()
    with _LOCK:
        if key in _STORE.users:
            raise ValueError(f"user already exists: {username!r}")
        user = AdminUser(
            username=username.strip(),
            role=role,
            password_hash=hash_password(password),
            created_at=_now(),
            created_by=created_by,
        )
        _STORE.users[key] = user
        _save_locked()
    return user


def disable_user(username: str, actor: str) -> bool:
    _ensure_loaded()
    key = (username or "").strip().lower()
    with _LOCK:
        user = _STORE.users.get(key)
        if not user:
            return False
        user.disabled = True
        _save_locked()
    return True


def can(user: AdminUser, action: str) -> bool:
    needed = ACTION_MIN_ROLE.get(action)
    if not needed:
        return False
    return ROLE_INDEX.get(user.role, 99) <= ROLE_INDEX.get(needed, 0)


def reload_for_tests() -> None:
    """Test hook — forces a re-read from disk on next call."""
    global _LOADED
    with _LOCK:
        _LOADED = False
        _STORE.users.clear()
