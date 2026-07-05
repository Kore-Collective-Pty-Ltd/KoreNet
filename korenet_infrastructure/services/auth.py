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

    def has_permission(self, perm: Permission) -> bool:
        """Check if user has a specific permission."""
        # Direct permissions override role permissions
        if self.permissions:
            return perm in self.permissions
        return perm in ROLE_PERMISSIONS.get(self.role, set())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "username": self.username,
            "email": self.email,
            "role": self.role.value,
            "is_active": self.is_active,
            "created_at": self.created_at,
            "last_login": self.last_login,
        }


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
    ) -> None:
        self._secret_key = (secret_key or "").strip() or resolve_jwt_secret()
        self._secret_key_bytes = jwt_secret_key_bytes(self._secret_key)
        self._access_token_ttl = access_token_ttl
        self._refresh_token_ttl = refresh_token_ttl
        self._users: Dict[str, User] = {}
        self._api_keys: Dict[str, str] = {}  # api_key -> user_id
        self._revoked_tokens: Set[str] = set()
        self._refresh_tokens: Dict[str, str] = {}  # jti -> user_id
        self._events: List[AuthEvent] = []
        logger.info("KoreNetAuth initialized")

    # --- User management ---

    def create_user(
        self,
        username: str,
        password: str,
        email: str = "",
        role: Role = Role.VIEWER,
    ) -> User:
        """Create a new user."""
        # Check for duplicate username
        for u in self._users.values():
            if u.username == username:
                raise AuthenticationError(f"Username '{username}' already exists")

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
        )
        self._users[user.user_id] = user
        self._api_keys[api_key] = user.user_id

        self._log_event("USER_CREATED", user.user_id, username, True)
        logger.info("User created: %s (role=%s)", username, role.value)
        return user

    def get_user(self, user_id: str) -> Optional[User]:
        """Get user by ID."""
        return self._users.get(user_id)

    def get_user_by_username(self, username: str) -> Optional[User]:
        """Get user by username."""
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

        pw_hash = _hash_password(password, user.password_salt)
        if not hmac.compare_digest(pw_hash, user.password_hash):
            self._log_event("AUTH_FAIL", user.user_id, username, False, "Wrong password")
            raise AuthenticationError("Invalid credentials")

        user.last_login = datetime.now(timezone.utc).isoformat()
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
        )

        if token_type == "refresh":
            self._refresh_tokens[jti] = user.user_id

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

        # Check revocation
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
            raise AuthenticationError("Refresh token not recognized")

        user = self._users.get(user_id)
        if not user or not user.is_active:
            raise AuthenticationError("Account is disabled")

        # Revoke old refresh token (rotation)
        self._revoked_tokens.add(payload.jti)
        del self._refresh_tokens[payload.jti]

        # Generate new token pair
        self._log_event("TOKEN_REFRESH", user.user_id, user.username, True)
        return self.generate_token_pair(user)

    def revoke_token(self, token: str) -> bool:
        """Revoke a token."""
        try:
            payload = self._decode_jwt(token)
            self._revoked_tokens.add(payload.jti)
            if payload.jti in self._refresh_tokens:
                del self._refresh_tokens[payload.jti]
            return True
        except Exception:
            return False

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
            "sub": payload.sub,
            "username": payload.username,
            "role": payload.role,
            "permissions": payload.permissions,
            "iat": payload.iat,
            "exp": payload.exp,
            "jti": payload.jti,
            "token_type": payload.token_type,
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
