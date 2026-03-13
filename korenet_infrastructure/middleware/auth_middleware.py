"""
KoreNet Auth Middleware

JWT authentication enforcement for FastAPI endpoints.

Features:
- Extracts Bearer token from Authorization header
- Validates JWT signature and expiration
- Enforces permission checks per endpoint
- Configurable public paths (no auth required)
- API key authentication support (X-API-Key header)

Public paths (no auth required):
- /api/v1/health
- /api/v1/auth/login
- /api/v1/auth/refresh
- /dashboard
- /dashboard/data
- /api/docs, /api/redoc, /openapi.json
"""

import logging
from typing import Any, Callable, Dict, Optional, Set

from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

logger = logging.getLogger("KoreNet.AuthMiddleware")

# Security scheme for Swagger UI
_bearer_scheme = HTTPBearer(auto_error=False)

# Paths that do not require authentication
PUBLIC_PATHS: Set[str] = {
    "/api/v1/health",
    "/api/v1/auth/login",
    "/api/v1/auth/refresh",
    "/dashboard",
    "/dashboard/data",
    "/api/docs",
    "/api/redoc",
    "/openapi.json",
    "/docs",
    "/redoc",
    "/",
}

# Paths that start with these prefixes are also public
PUBLIC_PREFIXES = (
    "/api/docs",
    "/api/redoc",
    "/openapi",
)


class AuthMiddleware:
    """
    JWT authentication middleware for KoreNet API.

    Usage:
        auth_mw = AuthMiddleware(auth_engine=auth_engine)

        # Apply to specific endpoints:
        @app.get("/api/v1/payments", dependencies=[Depends(auth_mw.require_auth)])
        def list_payments(): ...

        # With permission check:
        @app.post("/api/v1/payments", dependencies=[Depends(auth_mw.require_permission("payment:create"))])
        def create_payment(): ...
    """

    def __init__(self, auth_engine: Any) -> None:
        self._auth = auth_engine

    async def require_auth(
        self,
        request: Request,
        credentials: Optional[HTTPAuthorizationCredentials] = Security(_bearer_scheme),
    ) -> Dict[str, Any]:
        """
        Dependency that enforces JWT authentication.

        Extracts token from Authorization header or X-API-Key header.
        Returns the validated token payload as a dict.
        """
        from ..services.auth import AuthenticationError

        # Check for API key first
        api_key = request.headers.get("X-API-Key", "")
        if api_key:
            try:
                user = self._auth.authenticate_api_key(api_key)
                return {
                    "user_id": user.user_id,
                    "username": user.username,
                    "role": user.role.value,
                    "auth_method": "api_key",
                }
            except AuthenticationError as e:
                raise HTTPException(status_code=401, detail=str(e))

        # Check Bearer token
        if not credentials:
            raise HTTPException(
                status_code=401,
                detail="Authentication required. Provide Authorization: Bearer <token> or X-API-Key header.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            payload = self._auth.validate_token(credentials.credentials)
            return {
                "user_id": payload.sub,
                "username": payload.username,
                "role": payload.role,
                "permissions": payload.permissions,
                "auth_method": "jwt",
            }
        except AuthenticationError as e:
            raise HTTPException(
                status_code=401,
                detail=str(e),
                headers={"WWW-Authenticate": "Bearer"},
            )

    def require_permission(self, permission: str) -> Callable:
        """
        Create a dependency that enforces a specific permission.

        Usage:
            @app.post("/api/v1/payments",
                       dependencies=[Depends(auth_mw.require_permission("payment:create"))])
        """
        from ..services.auth import Permission, AuthorizationError

        async def _check_permission(
            request: Request,
            credentials: Optional[HTTPAuthorizationCredentials] = Security(_bearer_scheme),
        ) -> Dict[str, Any]:
            # First authenticate
            auth_result = await self.require_auth(request, credentials)

            # API key users get permission from their role
            if auth_result.get("auth_method") == "api_key":
                user = self._auth.get_user(auth_result["user_id"])
                if not user:
                    raise HTTPException(
                        status_code=403,
                        detail=f"Permission denied: {permission}",
                    )
                try:
                    perm = Permission(permission)
                    if not user.has_permission(perm):
                        raise HTTPException(
                            status_code=403,
                            detail=f"Permission denied: {permission}",
                        )
                except ValueError:
                    raise HTTPException(
                        status_code=403,
                        detail=f"Unknown permission: {permission}",
                    )
                return auth_result

            # JWT users: check permission from token
            perms = auth_result.get("permissions", [])
            if permission not in perms:
                # Double-check against role permissions
                user = self._auth.get_user(auth_result.get("user_id", ""))
                if user:
                    try:
                        perm = Permission(permission)
                        if not user.has_permission(perm):
                            raise HTTPException(
                                status_code=403,
                                detail=f"Permission denied: {permission}",
                            )
                    except ValueError:
                        raise HTTPException(
                            status_code=403,
                            detail=f"Unknown permission: {permission}",
                        )
                else:
                    raise HTTPException(
                        status_code=403,
                        detail=f"Permission denied: {permission}",
                    )

            return auth_result

        return _check_permission


def require_auth(auth_engine: Any) -> AuthMiddleware:
    """Factory to create an AuthMiddleware instance."""
    return AuthMiddleware(auth_engine)


def require_permission(auth_engine: Any, permission: str) -> Callable:
    """Factory to create a permission-checking dependency."""
    mw = AuthMiddleware(auth_engine)
    return mw.require_permission(permission)
