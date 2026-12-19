<<<<<<< origin/main
"""Authentication router - dev mode with local JWT."""

from __future__ import annotations

import uuid
from typing import Any

import bcrypt
from essl_common.auth import create_access_token, get_current_user
from essl_common.database import get_db
from essl_common.logging import get_logger
from essl_common.models import Tenant, User
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = get_logger("auth")
router = APIRouter()


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    tenant_id: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    tenant_name: str = "default"


@router.post("/login", response_model=LoginResponse)
async def login(
    body: LoginRequest, db: AsyncSession = Depends(get_db)
) -> LoginResponse:
    result = await db.execute(select(User).where(User.username == body.username))
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
        )

    if not bcrypt.checkpw(body.password.encode(), user.hashed_password.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
        )

    roles = (
        user.roles.get("roles", ["user"]) if isinstance(user.roles, dict) else ["user"]
    )
    token = create_access_token(
        subject=str(user.id),
        tenant_id=str(user.tenant_id),
        roles=roles,
    )
    logger.info("User logged in", user_id=str(user.id))
    return LoginResponse(
        access_token=token,
        user_id=str(user.id),
        tenant_id=str(user.tenant_id),
    )


@router.post(
    "/register", response_model=LoginResponse, status_code=status.HTTP_201_CREATED
)
async def register(
    body: RegisterRequest, db: AsyncSession = Depends(get_db)
) -> LoginResponse:
    existing = await db.execute(select(User).where(User.username == body.username))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Username already exists"
        )

    result = await db.execute(select(Tenant).where(Tenant.name == body.tenant_name))
    tenant = result.scalar_one_or_none()
    if tenant is None:
        tenant = Tenant(id=uuid.uuid4(), name=body.tenant_name)
        db.add(tenant)
        await db.flush()

    hashed = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()
    user = User(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        username=body.username,
        email=body.email,
        hashed_password=hashed,
        roles={"roles": ["admin"]},
    )
    db.add(user)
    await db.flush()

    token = create_access_token(
        subject=str(user.id),
        tenant_id=str(tenant.id),
        roles=["admin"],
    )
    logger.info("User registered", user_id=str(user.id), tenant_id=str(tenant.id))
    return LoginResponse(
        access_token=token,
        user_id=str(user.id),
        tenant_id=str(tenant.id),
    )


@router.get("/me")
async def get_me(
    current_user: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    return {
        "user_id": current_user.get("sub"),
        "tenant_id": current_user.get("tenant_id"),
        "roles": current_user.get("roles"),
    }
=======
"""Authentication router - dev mode with local JWT."""

from __future__ import annotations

import uuid
from typing import Any

import bcrypt
from essl_common.auth import create_access_token, get_current_user
from essl_common.database import get_db
from essl_common.logging import get_logger
from essl_common.models import Tenant, User
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = get_logger("auth")
router = APIRouter()


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    tenant_id: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    tenant_name: str = "default"


@router.post("/login", response_model=LoginResponse)
async def login(
    body: LoginRequest, db: AsyncSession = Depends(get_db)
) -> LoginResponse:
    result = await db.execute(select(User).where(User.username == body.username))
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
        )

    if not bcrypt.checkpw(body.password.encode(), user.hashed_password.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
        )

    roles = (
        user.roles.get("roles", ["user"]) if isinstance(user.roles, dict) else ["user"]
    )
    token = create_access_token(
        subject=str(user.id),
        tenant_id=str(user.tenant_id),
        roles=roles,
    )
    logger.info("User logged in", user_id=str(user.id))
    return LoginResponse(
        access_token=token,
        user_id=str(user.id),
        tenant_id=str(user.tenant_id),
    )


@router.post(
    "/register", response_model=LoginResponse, status_code=status.HTTP_201_CREATED
)
async def register(
    body: RegisterRequest, db: AsyncSession = Depends(get_db)
) -> LoginResponse:
    existing = await db.execute(select(User).where(User.username == body.username))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Username already exists"
        )

    result = await db.execute(select(Tenant).where(Tenant.name == body.tenant_name))
    tenant = result.scalar_one_or_none()
    if tenant is None:
        tenant = Tenant(id=uuid.uuid4(), name=body.tenant_name)
        db.add(tenant)
        await db.flush()

    hashed = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()
    user = User(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        username=body.username,
        email=body.email,
        hashed_password=hashed,
        roles={"roles": ["admin"]},
    )
    db.add(user)
    await db.flush()

    token = create_access_token(
        subject=str(user.id),
        tenant_id=str(tenant.id),
        roles=["admin"],
    )
    logger.info("User registered", user_id=str(user.id), tenant_id=str(tenant.id))
    return LoginResponse(
        access_token=token,
        user_id=str(user.id),
        tenant_id=str(tenant.id),
    )


@router.get("/me")
async def get_me(
    current_user: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    return {
        "user_id": current_user.get("sub"),
        "tenant_id": current_user.get("tenant_id"),
        "roles": current_user.get("roles"),
    }
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
