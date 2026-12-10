"""Maker-checker authorization with change invalidation.

An authorization binds to a fingerprint of every field listed in
spec.authorization.invalidationRules. Any change to route, rail, amount,
currency, asset, network, beneficiary, beneficiary account, wallet or smart
contract invalidates it. Maker and checker must be different principals and
authorizations expire.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

INVALIDATION_FIELDS = [
    "route",
    "rail",
    "amount",
    "currency",
    "asset",
    "network",
    "beneficiary",
    "beneficiary_account",
    "wallet",
    "smart_contract",
]


def fingerprint(fields: Dict[str, Any]) -> str:
    canonical = "|".join(
        f"{k}={fields.get(k, '')}" for k in sorted(INVALIDATION_FIELDS)
    )
    if fields.get("bank_route"):
        import json

        on_us = ("bank_route", "debit_account", "payment_reference", "payment_purpose")
        canonical += "|" + json.dumps([fields[k] for k in on_us])
    return hashlib.sha256(canonical.encode()).hexdigest()


@dataclass
class Authorization:
    authorization_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    payment_id: str = ""
    maker: str = ""
    checker: str = ""
    fingerprint: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: Optional[datetime] = None
    consumed: bool = False

    def is_valid(
        self, current_fields: Dict[str, Any], *, now: Optional[datetime] = None
    ) -> tuple[bool, str]:
        now = now or datetime.now(timezone.utc)
        if self.consumed:
            return False, "authorization already consumed"
        if self.expires_at and now > self.expires_at:
            return False, "authorization expired"
        if self.maker and self.checker and self.maker == self.checker:
            return False, "maker cannot be checker"
        if not self.checker:
            return False, "checker approval missing"
        current = fingerprint(current_fields)
        if current != self.fingerprint:
            return False, "authorization invalidated by field change"
        return True, "valid"


class AuthorizationService:
    """Issues and validates maker-checker authorizations."""

    def __init__(self, default_ttl: timedelta = timedelta(hours=4)):
        self._default_ttl = default_ttl
        self._issued: Dict[str, Authorization] = {}

    def authorize(
        self,
        payment_id: str,
        fields: Dict[str, Any],
        *,
        maker: str,
        checker: str,
        ttl: Optional[timedelta] = None,
    ) -> Authorization:
        auth = Authorization(
            payment_id=payment_id,
            maker=maker,
            checker=checker,
            fingerprint=fingerprint(fields),
            expires_at=datetime.now(timezone.utc) + (ttl or self._default_ttl),
        )
        self._issued[auth.authorization_id] = auth
        return auth

    def get(self, authorization_id: str) -> Optional[Authorization]:
        return self._issued.get(authorization_id)

    def validate(
        self,
        authorization_id: str,
        current_fields: Dict[str, Any],
        *,
        now: Optional[datetime] = None,
    ) -> tuple[bool, str]:
        auth = self._issued.get(authorization_id)
        if auth is None:
            return False, "unknown authorization"
        return auth.is_valid(current_fields, now=now)

    def consume(self, authorization_id: str) -> None:
        auth = self._issued.get(authorization_id)
        if auth is not None:
            auth.consumed = True
