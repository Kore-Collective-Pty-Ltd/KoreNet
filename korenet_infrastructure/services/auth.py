"""
KoreNet Authentication & Authorization

JWT/OAuth2-based API security for the KoreNet platform.

Features:
- JWT token generation and validation
- Role-based access control (RBAC)
- API key authentication
- OAuth2 password and client_credentials flows
- Token refresh with rotation
- Permission scoping per endpoint
- Audit logging of auth events

Roles:
- ADMIN: Full access to all endpoints
- OPERATOR: Payment processing, monitoring, onboarding
- VIEWER: Read-only access to dashboards and reports
- API_CLIENT: Programmatic access with scoped permissions
- AUDITOR: Read-only access including audit trails
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger("KoreNet.Auth")

JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"


def resolve_jwt_secret() -> str:
    """Match Common.Fabric.Auth.JwtValidationOptions.ResolveSecret / KoreNet.API."""
    for env_name in (
        "KORENET_JWT_SECRET",
        "JWT__SecretKey",
        "JwtValidation__SecretKey",
        "JWT_SECRET",
        "JWT_SECRET_KEY",
    ):
        val = (os.environ.get(env_name) or "").strip()
        if val:
            return val
    if (os.environ.get("KORE_ENVIRONMENT") or "").lower() == "production":
        raise RuntimeError(
            "[JWT_SECRET_MISSING] Set KORENET_JWT_SECRET or JWT__SecretKey "
            "(korenet-secrets/jwt-secret-key) before starting FastAPI in production."
        )
    return "dev-jwt-secret"


def jwt_secret_key_bytes(secret: str) -> bytes:
    """Match JwtValidationOptions.GetKeyBytes (UTF-8 default; opt-in base64: prefix)."""
    import base64 as _b64

    if secret.startswith("base64:"):
        return _b64.b64decode(secret[7:])
    return secret.encode("utf-8")


class Role(Enum):
    """User roles for RBAC."""
    ADMIN = "ADMIN"
    OPERATOR = "OPERATOR"
    VIEWER = "VIEWER"
    API_CLIENT = "API_CLIENT"
    AUDITOR = "AUDITOR"


class Permission(Enum):
    """Granular permissions."""
    # Payment operations
    PAYMENT_CREATE = "payment:create"
    PAYMENT_READ = "payment:read"
    PAYMENT_CANCEL = "payment:cancel"

    # Monitoring
    MONITOR_READ = "monitor:read"
    MONITOR_CONFIGURE = "monitor:configure"
    ALERT_ACKNOWLEDGE = "alert:acknowledge"
    ALERT_RESOLVE = "alert:resolve"

    # Onboarding
    ONBOARD_CREATE = "onboard:create"
    ONBOARD_READ = "onboard:read"
    ONBOARD_APPROVE = "onboard:approve"

    # Topology
    TOPOLOGY_READ = "topology:read"
    TOPOLOGY_MANAGE = "topology:manage"

    # SWIFT
    SWIFT_READ = "swift:read"
    SWIFT_MANAGE = "swift:manage"

    # Settlement
    SETTLEMENT_READ = "settlement:read"
    SETTLEMENT_EXECUTE = "settlement:execute"

    # Admin
    USER_MANAGE = "user:manage"
    SYSTEM_CONFIG = "system:config"
    AUDIT_READ = "audit:read"
    AUDIT_EXPORT = "audit:export"

    # Compliance
    COMPLIANCE_READ = "compliance:read"
    COMPLIANCE_MANAGE = "compliance:manage"

    # Webhook
    WEBHOOK_MANAGE = "webhook:manage"

    # Payment scheduling
    PAYMENT_INITIATE = "payment:initiate"

    # Deployment
    DEPLOY_MANAGE = "deploy:manage"

    # Dashboard
    DASHBOARD_READ = "dashboard:read"

    # NEXUS sovereign mesh control plane
    NEXUS_ADMIN = "nexus:admin"


# Role-to-permission mapping
ROLE_PERMISSIONS: Dict[Role, Set[Permission]] = {
    Role.ADMIN: set(Permission),  # All permissions
    Role.OPERATOR: {
        Permission.PAYMENT_CREATE,
        Permission.PAYMENT_READ,
        Permission.PAYMENT_CANCEL,
        Permission.MONITOR_READ,
        Permission.ALERT_ACKNOWLEDGE,
        Permission.ALERT_RESOLVE,
        Permission.ONBOARD_CREATE,
        Permission.ONBOARD_READ,
        Permission.SWIFT_READ,
        Permission.SETTLEMENT_READ,
        Permission.SETTLEMENT_EXECUTE,
        Permission.TOPOLOGY_READ,
        Permission.COMPLIANCE_READ,
        Permission.COMPLIANCE_MANAGE,
        Permission.DASHBOARD_READ,
    },
    Role.VIEWER: {
        Permission.PAYMENT_READ,
        Permission.MONITOR_READ,
        Permission.ONBOARD_READ,
        Permission.TOPOLOGY_READ,
        Permission.SWIFT_READ,
        Permission.SETTLEMENT_READ,
        Permission.DASHBOARD_READ,
    },
    Role.API_CLIENT: {
        Permission.PAYMENT_CREATE,
        Permission.PAYMENT_READ,
        Permission.SWIFT_READ,
        Permission.SETTLEMENT_READ,
        Permission.SETTLEMENT_EXECUTE,
        Permission.DASHBOARD_READ,
    },
    Role.AUDITOR: {
        Permission.PAYMENT_READ,
        Permission.MONITOR_READ,
        Permission.ONBOARD_READ,
        Permission.TOPOLOGY_READ,
        Permission.SWIFT_READ,
        Permission.SETTLEMENT_READ,
        Permission.AUDIT_READ,
        Permission.AUDIT_EXPORT,
        Permission.COMPLIANCE_READ,
        Permission.DASHBOARD_READ,
    },
}


def _hash_password(password: str, salt: str) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256."""
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations=100_000,
    ).hex()


def _b64url_encode(data: bytes) -> str:
    """Base64url encode without padding."""
    import base64
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    """Base64url decode with padding restoration."""
    import base64
    padding = 4 - len(s) % 4
    if padding != 4:
        s += "=" * padding
    return base64.urlsafe_b64decode(s)


# Roles a mobile-client principal may hold. Mobile users are least-privilege
# by construction: ADMIN, API_CLIENT and AUDITOR can never be provisioned as
# mobile principals through create_mobile_user.
MOBILE_ALLOWED_ROLES: Set[Role] = {Role.VIEWER, Role.OPERATOR}

# Principal types recorded on User.principal_type
PRINCIPAL_HUMAN = "human"
PRINCIPAL_MOBILE = "mobile"
PRINCIPAL_SYSTEM = "system"


@dataclass
class User:
    """Authenticated user."""
    user_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    username: str = ""
    email: str = ""
    role: Role = Role.VIEWER
    permissions: Set[Permission] = field(default_factory=set)
    password_hash: str = ""
    password_salt: str = ""
    api_key: str = ""
    is_active: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    last_login: str = ""
    # Linked-identity fields. A mobile principal must always resolve to an
    # authoritative system user record; the link is explicit, never inferred
    # from username or email.
    principal_type: str = PRINCIPAL_HUMAN
    linked_system_user_id: str = ""
    tenant_id: str = ""
    allowed_entities: List[str] = field(default_factory=list)
    device_enrollment_required: bool = False
    created_by: str = ""
    expires_at: str = ""
    last_device_id: str = ""
    revoked_at: str = ""
    # Device enrolment records (device_id, platform, public_key, integrity
    # signals, enrolled_at) and push registrations (device_id, platform,
    # token, registered_at). Persisted but never serialised into to_dict —
    # exposed only via the caller-scoped enrolment/status endpoints.
    enrolled_devices: List[Dict[str, Any]] = field(default_factory=list)
    push_registrations: List[Dict[str, Any]] = field(default_factory=list)
    # Single-use nonces for device-bound LICK signature verification.
    # Persisted so a replay cannot hop to a sibling worker/replica —
    # verified live that an in-memory-only set lets a replay through.
    used_lick_nonces: List[str] = field(default_factory=list)

    def has_permission(self, perm: Permission) -> bool:
        """Check if user has a specific permission."""
        # Direct permissions override role permissions
        if self.permissions:
            return perm in self.permissions
        return perm in ROLE_PERMISSIONS.get(self.role, set())

    def is_expired(self, now: Optional[datetime] = None) -> bool:
        """True when expires_at is set and has passed. Unparseable expiry is
        treated as expired (fail-closed)."""
        if not self.expires_at:
            return False
        try:
            expiry = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
        except ValueError:
            return True
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        return (now or datetime.now(timezone.utc)) > expiry

    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "username": self.username,
            "email": self.email,
            "role": self.role.value,
            "is_active": self.is_active,
            "created_at": self.created_at,
            "last_login": self.last_login,
            "principal_type": self.principal_type,
            "linked_system_user_id": self.linked_system_user_id,
            "tenant_id": self.tenant_id,
            "allowed_entities": list(self.allowed_entities),
            "device_enrollment_required": self.device_enrollment_required,
            "created_by": self.created_by,
            "expires_at": self.expires_at,
            "last_device_id": self.last_device_id,
            "revoked_at": self.revoked_at,
        }

    def to_record(self) -> Dict[str, Any]:
        """Full serialization for auth_users.data — includes credential fields.
        Never returned from an API surface."""
        return {
            "user_id": self.user_id,
            "username": self.username,
            "email": self.email,
            "role": self.role.value,
            "permissions": sorted(p.value for p in self.permissions),
            "password_hash": self.password_hash,
            "password_salt": self.password_salt,
            "api_key": self.api_key,
            "is_active": self.is_active,
            "created_at": self.created_at,
            "last_login": self.last_login,
            "principal_type": self.principal_type,
            "linked_system_user_id": self.linked_system_user_id,
            "tenant_id": self.tenant_id,
            "allowed_entities": list(self.allowed_entities),
            "device_enrollment_required": self.device_enrollment_required,
            "created_by": self.created_by,
            "expires_at": self.expires_at,
            "last_device_id": self.last_device_id,
            "revoked_at": self.revoked_at,
            "enrolled_devices": list(self.enrolled_devices),
            "push_registrations": list(self.push_registrations),
            "used_lick_nonces": list(self.used_lick_nonces),
        }

    @classmethod
    def from_record(cls, record: Dict[str, Any]) -> "User":
        """Rehydrate a User from an auth_users.data record."""
        try:
            role = Role(record.get("role") or "VIEWER")
        except ValueError:
            role = Role.VIEWER
        perms: Set[Permission] = set()
        for p in record.get("permissions") or []:
            try:
                perms.add(Permission(p))
            except ValueError:
                continue
        entities = record.get("allowed_entities") or []
        return cls(
            user_id=record.get("user_id") or str(uuid.uuid4()),
            username=record.get("username", ""),
            email=record.get("email", ""),
            role=role,
            permissions=perms,
            password_hash=record.get("password_hash", ""),
            password_salt=record.get("password_salt", ""),
            api_key=record.get("api_key", ""),
            is_active=bool(record.get("is_active", True)),
            created_at=record.get("created_at", ""),
            last_login=record.get("last_login", ""),
            principal_type=record.get("principal_type") or PRINCIPAL_HUMAN,
            linked_system_user_id=record.get("linked_system_user_id", ""),
            tenant_id=record.get("tenant_id", ""),
            allowed_entities=list(entities),
            device_enrollment_required=bool(
                record.get("device_enrollment_required", False)
            ),
            created_by=record.get("created_by", ""),
            expires_at=record.get("expires_at", ""),
            last_device_id=record.get("last_device_id", ""),
            revoked_at=record.get("revoked_at", ""),
            enrolled_devices=list(record.get("enrolled_devices") or []),
            push_registrations=list(record.get("push_registrations") or []),
            used_lick_nonces=list(record.get("used_lick_nonces") or []),
        )


@dataclass
class TokenPayload:
    """JWT token payload."""
    sub: str = ""          # user_id
    username: str = ""
    role: str = ""
    permissions: List[str] = field(default_factory=list)
    iat: int = 0           # issued at (epoch)
    exp: int = 0           # expiration (epoch)
    jti: str = ""          # token ID
    token_type: str = "access"  # access or refresh
    principal_type: str = ""        # human | mobile | system
    linked_sub: str = ""            # linked system user_id (mobile principals)
    tenant_id: str = ""             # tenant scope
    device_enrollment_required: bool = False


@dataclass
class AuthEvent:
    """Audit event for authentication actions."""
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str = ""   # LOGIN, LOGOUT, TOKEN_REFRESH, AUTH_FAIL, etc.
    user_id: str = ""
    username: str = ""
    ip_address: str = ""
    success: bool = True
    details: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "user_id": self.user_id,
            "username": self.username,
            "ip_address": self.ip_address,
            "success": self.success,
            "details": self.details,
            "timestamp": self.timestamp,
        }


class AuthenticationError(Exception):
    """Raised when authentication fails."""
    pass


class AuthorizationError(Exception):
    """Raised when authorization (permission check) fails."""
    pass


class KoreNetAuth:
    """
    Authentication and authorization engine for KoreNet.

    Provides JWT token generation/validation, user management,
    RBAC, and audit logging.
    """

    def __init__(
        self,
        secret_key: str = "",
        access_token_ttl: int = 3600,
        refresh_token_ttl: int = 86400,
        database: Any = None,
    ) -> None:
        self._secret_key = (secret_key or "").strip() or resolve_jwt_secret()
        self._secret_key_bytes = jwt_secret_key_bytes(self._secret_key)
        self._access_token_ttl = access_token_ttl
        self._refresh_token_ttl = refresh_token_ttl
        self._db = database
        self._users: Dict[str, User] = {}
        self._api_keys: Dict[str, str] = {}  # api_key -> user_id
        self._revoked_tokens: Set[str] = set()
        self._refresh_tokens: Dict[str, str] = {}  # jti -> user_id
        self._events: List[AuthEvent] = []
        self._last_state_load: float = 0.0
        self._load_users()
        logger.info("KoreNetAuth initialized")

    # --- Persistence (auth_users / auth_events) ---

    def _load_users(self) -> None:
        """Rehydrate users from the auth_users table at boot."""
        if self._db is None:
            return
        try:
            rows = self._db.get_auth_users(limit=10000)
        except Exception as exc:
            logger.warning("auth_users load failed (in-memory only): %s", exc)
            return
        for row in rows:
            raw = row.get("data")
            if isinstance(raw, str):
                try:
                    record = json.loads(raw)
                except (json.JSONDecodeError, TypeError):
                    record = {}
            elif isinstance(raw, dict):
                record = raw
            else:
                record = {}
            # In-memory dev store merges user_data into the row directly.
            merged = {**row, **record}
            user = User.from_record(merged)
            if not user.user_id:
                continue
            self._users[user.user_id] = user
            if user.api_key:
                self._api_keys[user.api_key] = user.user_id
        if self._users:
            logger.info("Loaded %d auth user(s) from persistence", len(self._users))
        # Rehydrate unrevoked refresh tokens so refresh works across replicas
        # and survives pod restarts.
        try:
            now = datetime.now(timezone.utc).isoformat()
            for t in self._db.get_auth_tokens(limit=10000):
                tid = str(t["token_id"])
                if t.get("revoked"):
                    # Revocation must converge across workers/replicas: a token
                    # revoked on another process is rejected here too, and a
                    # locally-cached refresh jti is dropped.
                    self._revoked_tokens.add(tid)
                    self._refresh_tokens.pop(tid, None)
                    continue
                if t.get("token_type", "refresh") != "refresh":
                    continue
                expires = t.get("expires_at") or ""
                if expires and expires < now:
                    continue
                user_id = t.get("user_id") or ""
                if user_id:
                    self._refresh_tokens[tid] = user_id
        except Exception as exc:
            logger.warning("auth_tokens load failed (refresh is per-replica): %s", exc)
        self._last_state_load = time.time()

    def _maybe_refresh_state(self) -> None:
        """Reload users + refresh tokens from the DB on a lookup miss.

        Multiple replicas AND multiple uvicorn workers each hold in-memory
        state; without this, a principal created on worker A is invisible to
        worker B until restart. Throttled so a miss costs at most one DB read
        every few seconds per process.
        """
        if self._db is None:
            return
        now = time.time()
        if now - self._last_state_load < 5.0:
            return
        self._last_state_load = now
        self._load_users()

    def _persist_user(self, user: User) -> None:
        if self._db is None:
            return
        try:
            self._db.save_auth_user(user.user_id, user.to_record())
        except Exception as exc:
            logger.warning("auth user persist failed for %s: %s", user.username, exc)

    def _persist_event(self, event: AuthEvent) -> None:
        if self._db is None:
            return
        try:
            self._db.save_auth_event(event.to_dict())
        except Exception as exc:
            logger.warning("auth event persist failed: %s", exc)

    # --- User management ---

    def create_user(
        self,
        username: str,
        password: str,
        email: str = "",
        role: Role = Role.VIEWER,
        principal_type: str = PRINCIPAL_HUMAN,
        linked_system_user_id: str = "",
        tenant_id: str = "",
        allowed_entities: Optional[List[str]] = None,
        device_enrollment_required: bool = False,
        created_by: str = "",
        expires_at: str = "",
    ) -> User:
        """Create a new user."""
        username = (username or "").strip()
        if not username:
            raise AuthenticationError("Username is required")
        if not password:
            raise AuthenticationError("Password is required")
        # Check for duplicate username
        for u in self._users.values():
            if u.username == username:
                raise AuthenticationError(f"Username '{username}' already exists")
        # Check for duplicate email when one is supplied
        if email:
            for u in self._users.values():
                if u.email and u.email == email:
                    raise AuthenticationError(f"Email '{email}' already in use")

        salt = secrets.token_hex(16)
        pw_hash = _hash_password(password, salt)
        api_key = f"kn_{secrets.token_hex(24)}"

        user = User(
            username=username,
            email=email,
            role=role,
            password_hash=pw_hash,
            password_salt=salt,
            api_key=api_key,
            principal_type=principal_type,
            linked_system_user_id=linked_system_user_id,
            tenant_id=(tenant_id or "").strip(),
            allowed_entities=list(allowed_entities or []),
            device_enrollment_required=device_enrollment_required,
            created_by=(created_by or "").strip(),
            expires_at=(expires_at or "").strip(),
        )
        self._users[user.user_id] = user
        self._api_keys[api_key] = user.user_id
        self._persist_user(user)

        self._log_event(
            "USER_CREATED",
            user.user_id,
            username,
            True,
            f"role={role.value}; principal_type={principal_type}; created_by={created_by}",
        )
        logger.info("User created: %s (role=%s)", username, role.value)
        return user

    def create_mobile_user(
        self,
        username: str,
        password: str,
        linked_system_user_id: str,
        email: str = "",
        role: Role = Role.VIEWER,
        tenant_id: str = "",
        allowed_entities: Optional[List[str]] = None,
        device_enrollment_required: bool = True,
        expires_at: str = "",
        created_by: str = "",
    ) -> User:
        """Provision a mobile principal linked to an existing system user.

        A mobile user is never a standalone identity — it must resolve to an
        active system principal (``linked_system_user_id``), is restricted to
        least-privilege roles, and defaults to requiring device enrollment.
        """
        if role not in MOBILE_ALLOWED_ROLES:
            raise AuthenticationError(
                f"Role {role.value} is not permitted for mobile users. "
                f"Allowed: {sorted(r.value for r in MOBILE_ALLOWED_ROLES)}"
            )
        linked_ref = (linked_system_user_id or "").strip()
        if not linked_ref:
            raise AuthenticationError(
                "linked_system_user_id is required for mobile users"
            )
        linked_user = self.get_user(linked_ref) or self.get_user_by_username(linked_ref)
        if linked_user is None:
            self._log_event(
                "MOBILE_USER_DENIED", "", username, False,
                f"linked system user '{linked_ref}' not found",
            )
            raise AuthenticationError(
                f"Linked system user '{linked_ref}' not found"
            )
        if not linked_user.is_active:
            self._log_event(
                "MOBILE_USER_DENIED", "", username, False,
                f"linked system user '{linked_ref}' inactive",
            )
            raise AuthenticationError(
                f"Linked system user '{linked_ref}' is inactive"
            )
        user = self.create_user(
            username=username,
            password=password,
            email=email,
            role=role,
            principal_type=PRINCIPAL_MOBILE,
            linked_system_user_id=linked_user.user_id,
            tenant_id=tenant_id,
            allowed_entities=allowed_entities,
            device_enrollment_required=device_enrollment_required,
            created_by=created_by,
            expires_at=expires_at,
        )
        self._log_event(
            "MOBILE_USER_CREATED", user.user_id, username, True,
            f"linked_system_user_id={linked_user.user_id}; created_by={created_by}",
        )
        return user

    def get_user(self, user_id: str) -> Optional[User]:
        """Get user by ID."""
        user = self._users.get(user_id)
        if user is None:
            self._maybe_refresh_state()
            user = self._users.get(user_id)
        return user

    def get_user_by_username(self, username: str) -> Optional[User]:
        """Get user by username."""
        for user in self._users.values():
            if user.username == username:
                return user
        self._maybe_refresh_state()
        for user in self._users.values():
            if user.username == username:
                return user
        return None

    def list_users(self) -> List[User]:
        """List all users."""
        return list(self._users.values())

    def deactivate_user(self, user_id: str) -> bool:
        """Deactivate a user account."""
        user = self._users.get(user_id)
        if not user:
            return False
        user.is_active = False
        user.revoked_at = datetime.now(timezone.utc).isoformat()
        self._persist_user(user)
        self._log_event("USER_DEACTIVATED", user_id, user.username, True)
        return True

    # --- Authentication ---

    def authenticate(self, username: str, password: str) -> User:
        """Authenticate a user with username/password."""
        user = self.get_user_by_username(username)
        if not user:
            self._log_event("AUTH_FAIL", "", username, False, "User not found")
            raise AuthenticationError("Invalid credentials")

        if not user.is_active:
            self._log_event("AUTH_FAIL", user.user_id, username, False, "Account disabled")
            raise AuthenticationError("Account is disabled")

        if user.is_expired():
            self._log_event("AUTH_FAIL", user.user_id, username, False, "Account expired")
            raise AuthenticationError("Account has expired")

        pw_hash = _hash_password(password, user.password_salt)
        if not hmac.compare_digest(pw_hash, user.password_hash):
            self._log_event("AUTH_FAIL", user.user_id, username, False, "Wrong password")
            raise AuthenticationError("Invalid credentials")

        user.last_login = datetime.now(timezone.utc).isoformat()
        self._persist_user(user)
        self._log_event("LOGIN", user.user_id, username, True)
        return user

    def authenticate_api_key(self, api_key: str) -> User:
        """Authenticate using an API key."""
        user_id = self._api_keys.get(api_key)
        if not user_id:
            self._log_event("AUTH_FAIL", "", "", False, "Invalid API key")
            raise AuthenticationError("Invalid API key")

        user = self._users.get(user_id)
        if not user or not user.is_active:
            raise AuthenticationError("Account is disabled")

        self._log_event("API_KEY_AUTH", user.user_id, user.username, True)
        return user

    # --- JWT Token management ---

    def generate_token(self, user: User, token_type: str = "access") -> str:
        """Generate a JWT token for a user."""
        now = int(time.time())
        ttl = self._access_token_ttl if token_type == "access" else self._refresh_token_ttl
        jti = str(uuid.uuid4())

        # Get permissions from role
        role_perms = ROLE_PERMISSIONS.get(user.role, set())
        perm_list = [p.value for p in (user.permissions or role_perms)]

        payload = TokenPayload(
            sub=user.user_id,
            username=user.username,
            role=user.role.value,
            permissions=perm_list,
            iat=now,
            exp=now + ttl,
            jti=jti,
            token_type=token_type,
            principal_type=user.principal_type,
            linked_sub=user.linked_system_user_id,
            tenant_id=user.tenant_id,
            device_enrollment_required=user.device_enrollment_required,
        )

        if token_type == "refresh":
            self._refresh_tokens[jti] = user.user_id
            if self._db is not None:
                try:
                    self._db.save_auth_token(
                        jti,
                        {
                            "user_id": user.user_id,
                            "token_type": "refresh",
                            "expires_at": datetime.fromtimestamp(
                                payload.exp, timezone.utc
                            ).isoformat(),
                            "revoked": False,
                        },
                    )
                except Exception as exc:
                    logger.warning("refresh token persist failed: %s", exc)

        return self._encode_jwt(payload)

    def generate_token_pair(self, user: User) -> Dict[str, str]:
        """Generate access + refresh token pair."""
        return {
            "access_token": self.generate_token(user, "access"),
            "refresh_token": self.generate_token(user, "refresh"),
            "token_type": "bearer",
            "expires_in": self._access_token_ttl,
        }

    def validate_token(self, token: str) -> TokenPayload:
        """Validate a JWT token and return its payload."""
        payload = self._decode_jwt_standard(token)
        if payload is None:
            payload = self._decode_jwt(token)

        # Check expiration
        now = int(time.time())
        if payload.exp < now:
            raise AuthenticationError("Token has expired")

        # Check revocation — pull persisted revocations from other
        # workers/replicas first (throttled reload).
        self._maybe_refresh_state()
        if payload.jti in self._revoked_tokens:
            raise AuthenticationError("Token has been revoked")

        return payload

    def refresh_access_token(self, refresh_token: str) -> Dict[str, str]:
        """Refresh an access token using a refresh token."""
        payload = self.validate_token(refresh_token)

        if payload.token_type != "refresh":
            raise AuthenticationError("Not a refresh token")

        user_id = self._refresh_tokens.get(payload.jti)
        if not user_id:
            # The issuing worker/replica may differ — check persisted state.
            self._maybe_refresh_state()
            user_id = self._refresh_tokens.get(payload.jti)
        if not user_id:
            raise AuthenticationError("Refresh token not recognized")

        user = self._users.get(user_id)
        if not user or not user.is_active:
            raise AuthenticationError("Account is disabled")
        if user.is_expired():
            raise AuthenticationError("Account has expired")

        # Revoke old refresh token (rotation)
        self._revoked_tokens.add(payload.jti)
        del self._refresh_tokens[payload.jti]
        if self._db is not None:
            try:
                self._db.revoke_auth_token(payload.jti)
            except Exception as exc:
                logger.warning("refresh token revoke persist failed: %s", exc)

        # Generate new token pair
        self._log_event("TOKEN_REFRESH", user.user_id, user.username, True)
        return self.generate_token_pair(user)

    def revoke_token(self, token: str) -> bool:
        """Revoke a token (access or refresh) and persist the revocation.

        Access tokens have no auth_tokens row at issue time, so a revoked
        marker row is upserted for them; for refresh tokens the existing row
        is flipped to revoked via the same upsert. Other workers/replicas
        pick the revocation up on their next state refresh.
        """
        try:
            payload = self._decode_jwt_standard(token)
            if payload is None:
                payload = self._decode_jwt(token)
        except Exception:
            return False
        self._revoked_tokens.add(payload.jti)
        self._refresh_tokens.pop(payload.jti, None)
        if self._db is not None:
            try:
                self._db.save_auth_token(
                    payload.jti,
                    {
                        "user_id": payload.sub,
                        "token_type": payload.token_type,
                        "expires_at": datetime.fromtimestamp(
                            payload.exp, timezone.utc
                        ).isoformat()
                        if payload.exp
                        else "",
                        "revoked": True,
                    },
                )
            except Exception:
                pass
        return True

    def logout(self, access_token: str, refresh_token: str = "") -> bool:
        """Revoke the caller's access token and, when supplied, refresh token.

        The access token must be signature-verifiable (expired is fine —
        revocation still matters for an unexpired replay window). Returns
        False when the access token cannot be decoded.
        """
        try:
            payload = self._decode_jwt_standard(access_token)
            if payload is None:
                payload = self._decode_jwt(access_token)
        except Exception:
            return False
        revoked = self.revoke_token(access_token)
        if refresh_token:
            revoked = self.revoke_token(refresh_token) or revoked
        self._log_event("LOGOUT", payload.sub, payload.username, True)
        return revoked

    # --- Device enrolment / push registration ---

    _MAX_DEVICES_PER_USER = 10
    _MAX_PUSH_REGISTRATIONS_PER_USER = 10

    @staticmethod
    def _valid_device_id(device_id: str) -> bool:
        return (
            bool(device_id)
            and len(device_id) <= 128
            and all(c.isalnum() or c in "-_." for c in device_id)
        )

    def _resolve_active_user(self, user_id: str) -> User:
        user = self._users.get(user_id)
        if not user:
            self._maybe_refresh_state()
            user = self._users.get(user_id)
        if not user:
            raise AuthenticationError("User not found")
        if not user.is_active:
            raise AuthenticationError("Account is disabled")
        return user

    def enroll_device(
        self,
        user_id: str,
        device_id: str,
        platform: str = "",
        public_key: str = "",
        integrity_signals: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Record a device enrolment on the caller's own user record.

        The device public key is stored so device-bound verification can
        happen later; no LICK key material is provisioned here — callers
        must not treat enrolment as proof that device signing is live.
        """
        if not self._valid_device_id(device_id):
            raise ValueError("Invalid device_id")

        user = self._resolve_active_user(user_id)
        # Re-enrolment of the same device rotates its LICK key — the old key
        # is discarded with the old record.
        lick_key = secrets.token_hex(32)
        record = {
            "device_id": device_id,
            "platform": (platform or "").strip()[:32],
            "public_key": (public_key or "").strip()[:4096],
            "integrity_signals": dict(integrity_signals or {}),
            "enrolled_at": datetime.now(timezone.utc).isoformat(),
            "lick_key_id": f"lick-{user.user_id[:8]}-{device_id}",
            "lick_key": lick_key,
        }
        devices = [d for d in user.enrolled_devices
                   if d.get("device_id") != device_id]
        devices.append(record)
        user.enrolled_devices = devices[-self._MAX_DEVICES_PER_USER:]
        user.last_device_id = device_id
        self._persist_user(user)
        self._log_event(
            "DEVICE_ENROLLED", user.user_id, user.username, True,
            f"device={device_id} platform={record['platform']} "
            f"lick_key_id={record['lick_key_id']}",
        )
        return record

    def enrollment_status(self, user_id: str) -> Dict[str, Any]:
        """Caller-scoped enrolment status — device ids and key ids only;
        key material is never returned."""
        user = self._resolve_active_user(user_id)
        return {
            "enrolled": bool(user.enrolled_devices),
            "device_enrollment_required": user.device_enrollment_required,
            "last_device_id": user.last_device_id,
            "devices": [
                {
                    "device_id": d.get("device_id", ""),
                    "platform": d.get("platform", ""),
                    "enrolled_at": d.get("enrolled_at", ""),
                    "lick_key_id": d.get("lick_key_id", ""),
                    "has_lick_key": bool(d.get("lick_key")),
                }
                for d in user.enrolled_devices
            ],
        }

    _LICK_TIMESTAMP_WINDOW_SECONDS = 300
    _MAX_LICK_NONCES_PER_USER = 200

    def verify_device_signature(
        self,
        user_id: str,
        method: str,
        path: str,
        correlation_id: str,
        timestamp: str,
        nonce: str,
        signature_b64: str,
    ) -> bool:
        """Verify a device-bound LICK signature for a JWT-authenticated call.

        Canonical payload:
            {METHOD}:{path}:{correlation_id}:{timestamp}:{nonce}

        - ``path`` is the normalized request path (no leading slash, no
          ``api/v1`` prefix) — identical on client and server.
        - The timestamp must be within ±300s of now.
        - ``nonce`` is single-use per user — recorded and persisted so a
          replay cannot hop to a sibling worker or replica.
        - The signature is the Base64 HMAC-SHA256 of the payload under the
          device's enrolled ``lick_key``.
        """
        try:
            ts = int(timestamp)
        except (TypeError, ValueError):
            return False
        if abs(time.time() - ts) > self._LICK_TIMESTAMP_WINDOW_SECONDS:
            return False

        # Pull state first — another worker may already have consumed this
        # nonce for this user. Unthrottled: the nonce check must be
        # authoritative, not bounded by the lookup-miss refresh window.
        if self._db is not None:
            self._load_users()
        user = self._users.get(user_id)
        if not user or not user.is_active:
            return False
        if not nonce or nonce in user.used_lick_nonces:
            return False

        payload = f"{method.upper()}:{path}:{correlation_id}:{ts}:{nonce}"
        try:
            supplied = base64.b64decode(signature_b64, validate=True)
        except Exception:
            return False

        matched = False
        for device in user.enrolled_devices:
            key = device.get("lick_key", "")
            if not key:
                continue
            expected = hmac.new(
                key.encode(), payload.encode(), hashlib.sha256
            ).digest()
            if hmac.compare_digest(expected, supplied):
                matched = True
                break
        if not matched:
            return False

        user.used_lick_nonces.append(nonce)
        del user.used_lick_nonces[:-self._MAX_LICK_NONCES_PER_USER]
        self._persist_user(user)
        return True

    # Fleet LICK replay window. Entries must outlive the full validity
    # lifetime of a captured signature: a signature is accepted while its
    # timestamp is within +/- _LICK_TIMESTAMP_WINDOW_SECONDS of now, so
    # once an entry is older than that window it can never validate again.
    # Two windows of TTL gives margin for clock skew across replicas.
    _FLEET_LICK_REPLAY_TTL_SECONDS = 2 * _LICK_TIMESTAMP_WINDOW_SECONDS

    def consume_fleet_lick_signature(self, signature: str) -> bool:
        """Single-use enforcement for fleet LICK HMAC signatures.

        The fleet signing scheme signs only canonical_json(body) + timestamp
        — the x-lick-nonce header is NOT part of the signed message, so an
        attacker replaying a captured request could rewrite or strip the
        nonce header at will. The only value the attacker cannot forge is
        the signature itself, which is therefore the correct replay key:
        any exact re-presentation of a previously accepted signature is a
        replay by construction (a legitimate client re-signing generates a
        fresh timestamp and hence a fresh signature).

        Returns True when the signature is fresh (and now consumed), False
        when it was already consumed within the replay window.

        Persistence: when the shared SQL database handle is configured the
        dedupe set is fleet-wide (all replicas share the store); without it
        the check falls back to a per-process in-memory window, which is
        best-effort only — a replay landing on a sibling replica would not
        be detected. Configure the shared store for multi-replica fleets.
        """
        if not signature:
            return False
        sig_hash = hashlib.sha256(signature.encode("utf-8")).hexdigest()
        if self._db is not None and hasattr(self._db, "consume_fleet_lick_sig"):
            try:
                return bool(
                    self._db.consume_fleet_lick_sig(
                        sig_hash, ttl_seconds=self._FLEET_LICK_REPLAY_TTL_SECONDS
                    )
                )
            except Exception:
                # Fail closed on the replay check would break the fleet on a
                # transient store outage; fail open here matches the rest of
                # the fleet path (e.g. no-key fallthrough) and keeps the
                # timestamp+HMAC checks as the floor.
                logger.exception(
                    "fleet LICK replay store unavailable; allowing request"
                )
                return True
        # In-memory fallback (no database handle): per-process window.
        now = time.time()
        cache = getattr(self, "_fleet_lick_seen", None)
        if cache is None:
            cache = {}
            self._fleet_lick_seen = cache
        for key, seen in list(cache.items()):
            if now - seen > self._FLEET_LICK_REPLAY_TTL_SECONDS:
                del cache[key]
        if sig_hash in cache:
            return False
        cache[sig_hash] = now
        return True

    def register_push_token(
        self,
        user_id: str,
        device_id: str,
        token: str,
        platform: str = "",
    ) -> Dict[str, Any]:
        """Persist a push-token registration on the caller's record.

        Registration is stored state only — no delivery channel is
        provisioned and no delivery guarantee is implied.
        """
        token = (token or "").strip()
        if not token or len(token) > 4096:
            raise ValueError("Invalid push token")
        if device_id and not self._valid_device_id(device_id):
            raise ValueError("Invalid device_id")

        user = self._resolve_active_user(user_id)
        regs = [r for r in user.push_registrations if r.get("token") != token]
        regs.append({
            "device_id": device_id,
            "platform": (platform or "").strip()[:32],
            "token": token,
            "registered_at": datetime.now(timezone.utc).isoformat(),
        })
        user.push_registrations = regs[-self._MAX_PUSH_REGISTRATIONS_PER_USER:]
        self._persist_user(user)
        self._log_event(
            "PUSH_TOKEN_REGISTERED", user.user_id, user.username, True,
            f"device={device_id} platform={platform}",
        )
        return {"registered": True, "device_id": device_id}

    # --- Authorization ---

    def authorize(self, token: str, required_permission: Permission) -> TokenPayload:
        """Validate token and check permission."""
        payload = self.validate_token(token)

        user = self._users.get(payload.sub)
        if not user:
            raise AuthorizationError("User not found")

        if not user.has_permission(required_permission):
            self._log_event(
                "AUTH_DENIED",
                user.user_id,
                user.username,
                False,
                f"Missing permission: {required_permission.value}",
            )
            raise AuthorizationError(
                f"Permission denied: {required_permission.value}"
            )

        return payload

    # --- JWT encoding/decoding (HMAC-SHA256) ---

    def _encode_jwt(self, payload: TokenPayload) -> str:
        """Encode a JWT token using HMAC-SHA256."""
        header = {"alg": "HS256", "typ": "JWT"}
        header_b64 = _b64url_encode(json.dumps(header).encode())
        payload_dict = {
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "sub": payload.sub,
            "username": payload.username,
            "role": payload.role,
            "permissions": payload.permissions,
            "iat": payload.iat,
            "exp": payload.exp,
            # Session-freshness claim required by the .NET ZeroTrust
            # continuous-auth gate (rejects tokens without a recent auth_time).
            "auth_time": str(payload.iat),
            "jti": payload.jti,
            "token_type": payload.token_type,
            "principal_type": payload.principal_type,
            "linked_sub": payload.linked_sub,
            "tenant_id": payload.tenant_id,
            "device_enrollment_required": payload.device_enrollment_required,
        }
        payload_b64 = _b64url_encode(json.dumps(payload_dict).encode())
        signing_input = f"{header_b64}.{payload_b64}"
        signature = hmac.new(
            self._secret_key_bytes,
            signing_input.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        sig_b64 = _b64url_encode(signature)
        return f"{header_b64}.{payload_b64}.{sig_b64}"

    def _decode_jwt_standard(self, token: str) -> Optional[TokenPayload]:
        """Decode KoreNet.API / PyJWT HS256 tokens (iss/aud optional)."""
        try:
            import jwt as pyjwt
        except ImportError:
            return None

        key = self._secret_key_bytes
        decode_opts = {"verify_signature": True, "verify_exp": False}
        last_err: Optional[Exception] = None
        for kwargs in (
            {
                "algorithms": ["HS256"],
                "issuer": JWT_ISSUER,
                "audience": JWT_AUDIENCE,
                "options": {**decode_opts, "verify_iss": True, "verify_aud": True},
            },
            {
                "algorithms": ["HS256"],
                "options": {
                    **decode_opts,
                    "verify_iss": False,
                    "verify_aud": False,
                },
            },
        ):
            try:
                decoded = pyjwt.decode(token, key, **kwargs)
                perms = decoded.get("permissions", [])
                if isinstance(perms, str):
                    perms = [p.strip() for p in perms.split(",") if p.strip()]
                username = (
                    decoded.get("username")
                    or decoded.get("email")
                    or decoded.get("preferred_username")
                    or decoded.get("sub", "")
                )
                role = decoded.get("role") or "VIEWER"
                if isinstance(role, list):
                    role = role[0] if role else "VIEWER"
                exp = decoded.get("exp", 0)
                if isinstance(exp, float):
                    exp = int(exp)
                iat = decoded.get("iat", 0)
                if isinstance(iat, float):
                    iat = int(iat)
                return TokenPayload(
                    sub=str(decoded.get("sub", "")),
                    username=str(username),
                    role=str(role),
                    permissions=list(perms) if isinstance(perms, list) else [],
                    iat=iat,
                    exp=exp,
                    jti=str(decoded.get("jti", "")),
                    token_type=decoded.get("token_type", "access"),
                    principal_type=str(decoded.get("principal_type", "")),
                    linked_sub=str(decoded.get("linked_sub", "")),
                    tenant_id=str(decoded.get("tenant_id", "")),
                    device_enrollment_required=bool(
                        decoded.get("device_enrollment_required", False)
                    ),
                )
            except Exception as ex:
                last_err = ex
                continue
        if last_err is not None:
            logger.debug("Standard JWT decode failed: %s", last_err)
        return None

    def _decode_jwt(self, token: str) -> TokenPayload:
        """Decode and verify legacy KoreNetAuth custom JWT tokens."""
        parts = token.split(".")
        if len(parts) != 3:
            raise AuthenticationError("Invalid token format")

        header_b64, payload_b64, sig_b64 = parts

        signing_input = f"{header_b64}.{payload_b64}"
        expected_sig = hmac.new(
            self._secret_key_bytes,
            signing_input.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        actual_sig = _b64url_decode(sig_b64)

        if not hmac.compare_digest(expected_sig, actual_sig):
            raise AuthenticationError("Invalid token signature")

        payload_bytes = _b64url_decode(payload_b64)
        try:
            payload_dict = json.loads(payload_bytes)
        except json.JSONDecodeError as exc:
            raise AuthenticationError("Invalid token payload") from exc

        return TokenPayload(
            sub=payload_dict.get("sub", ""),
            username=payload_dict.get("username", ""),
            role=payload_dict.get("role", ""),
            permissions=payload_dict.get("permissions", []),
            iat=payload_dict.get("iat", 0),
            exp=payload_dict.get("exp", 0),
            jti=payload_dict.get("jti", ""),
            token_type=payload_dict.get("token_type", "access"),
            principal_type=payload_dict.get("principal_type", ""),
            linked_sub=payload_dict.get("linked_sub", ""),
            tenant_id=payload_dict.get("tenant_id", ""),
            device_enrollment_required=bool(
                payload_dict.get("device_enrollment_required", False)
            ),
        )

    # --- Audit logging ---

    def _log_event(
        self,
        event_type: str,
        user_id: str,
        username: str,
        success: bool,
        details: str = "",
    ) -> None:
        """Log an authentication/authorization event."""
        event = AuthEvent(
            event_type=event_type,
            user_id=user_id,
            username=username,
            success=success,
            details=details,
        )
        self._events.append(event)
        self._persist_event(event)

    def get_events(self, limit: int = 100) -> List[AuthEvent]:
        """Get recent auth events."""
        return sorted(
            self._events,
            key=lambda e: e.timestamp,
            reverse=True,
        )[:limit]

    # --- Dashboard ---

    def get_dashboard(self) -> Dict[str, Any]:
        """Get auth dashboard data."""
        active_users = sum(1 for u in self._users.values() if u.is_active)
        recent_failures = sum(
            1 for e in self._events[-100:]
            if not e.success
        )

        return {
            "total_users": len(self._users),
            "active_users": active_users,
            "total_api_keys": len(self._api_keys),
            "revoked_tokens": len(self._revoked_tokens),
            "active_refresh_tokens": len(self._refresh_tokens),
            "total_events": len(self._events),
            "recent_failures": recent_failures,
            "roles": {r.value: sum(1 for u in self._users.values() if u.role == r) for r in Role},
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
