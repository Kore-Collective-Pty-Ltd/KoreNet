#!/usr/bin/env python3
"""
Muntaha System Deposit Rail Integration for KoreNet
Provides programmatic M1 fund deposit into the Muntaha ledger-backed infrastructure.

Production Domain: https://muntaha-system.com
Ledger Lifecycle: Pending -> Verified -> Posted -> Completed
Authentication: JWT (Bearer Token) via Basic Auth token endpoint
Transport: HTTPS (TLS via NGINX reverse proxy)

All external integration traffic routes through: https://muntaha-system.com/api/
"""

import asyncio
import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, Optional

import aiohttp


class MuntahaLedgerState(Enum):
    """Ledger lifecycle states as defined by the Muntaha system."""

    PENDING = "pending"
    VERIFIED = "verified"
    POSTED = "posted"
    COMPLETED = "completed"


class MuntahaOperationType(Enum):
    """Types of operations supported by the Muntaha deposit rail."""

    RECORD_RECEIPT = "record_receipt"
    VERIFY_RECEIPT = "verify_receipt"
    POST_RECEIPT = "post_receipt"
    COMPLETE_RECEIPT = "complete_receipt"
    CHECK_BALANCE = "check_balance"
    FULL_LIFECYCLE = "full_lifecycle"


@dataclass
class MuntahaDepositRequest:
    """Inbound deposit request for M1 funds."""

    uetr: str
    amount: str
    currency: str = "EUR"
    to_account_number: str = "VAULT_EUR"


@dataclass
class MuntahaLedgerEntry:
    """Represents a ledger entry in the Muntaha system."""

    uetr: str
    tx_id: str
    amount: str
    currency: str
    to_account_number: str
    state: MuntahaLedgerState
    created_at: Optional[str] = None
    verified_at: Optional[str] = None
    posted_at: Optional[str] = None
    completed_at: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class MuntahaDepositRailClient:
    """
    REST client for the Muntaha System deposit rail API.
    Handles JWT authentication and the full ledger lifecycle:
    Record Receipt -> Verify -> Post -> Complete

    Idempotency: UETR is enforced as UNIQUE; duplicate submissions return idempotent responses.
    State transitions are strictly validated server-side.
    Balance updates occur only during the 'post' stage.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.logger = logging.getLogger(__name__)
        self.config = config or {}

        # Production endpoints
        self.base_url = self.config.get(
            "base_url", os.getenv("MUNTAHA_BASE_URL", "https://muntaha-system.com")
        )
        self.api_base = f"{self.base_url}/api/v1"
        self.token_url = f"{self.base_url}/get-token"

        # Basic Auth credentials (provisioned separately)
        self.basic_auth_user = self.config.get(
            "basic_auth_user", os.getenv("MUNTAHA_BASIC_AUTH_USER")
        )
        self.basic_auth_pass = self.config.get(
            "basic_auth_pass", os.getenv("MUNTAHA_BASIC_AUTH_PASS")
        )

        # JWT token state
        self._jwt_token: Optional[str] = None
        self._token_expires_at: Optional[datetime] = None

        # HTTP session
        self._session: Optional[aiohttp.ClientSession] = None

        # Active ledger entries tracked locally
        self.active_entries: Dict[str, MuntahaLedgerEntry] = {}

    async def _ensure_session(self) -> aiohttp.ClientSession:
        """Ensure aiohttp session is initialized."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=60),
                headers={
                    "User-Agent": "KoreNet-Muntaha-DepositRail/1.0",
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
            )
        return self._session

    async def authenticate(self) -> Dict[str, Any]:
        """
        Obtain JWT token via Basic Auth.

        POST https://muntaha-system.com/get-token
        Authentication: Basic Auth

        Returns: { token, expires_in }
        """
        session = await self._ensure_session()

        auth = aiohttp.BasicAuth(self.basic_auth_user, self.basic_auth_pass)

        try:
            async with session.post(self.token_url, auth=auth) as response:
                if response.status == 200:
                    data = await response.json()
                    self._jwt_token = data.get("token")
                    expires_in = data.get("expires_in", 3600)
                    self._token_expires_at = datetime.now(timezone.utc) + timedelta(
                        seconds=expires_in - 60
                    )

                    self.logger.info(
                        "Muntaha JWT token obtained, expires_in=%s", expires_in
                    )

                    return {
                        "success": True,
                        "token_obtained": True,
                        "expires_in": expires_in,
                    }
                else:
                    error_text = await response.text()
                    self.logger.error(
                        "Muntaha authentication failed: %s - %s",
                        response.status,
                        error_text,
                    )
                    return {
                        "success": False,
                        "error": f"Authentication failed: {response.status} - {error_text}",
                    }
        except Exception as e:
            self.logger.error("Muntaha authentication error: %s", e)
            return {"success": False, "error": str(e)}

    def _get_auth_headers(self) -> Dict[str, str]:
        """Generate authorization headers with JWT bearer token."""
        headers = {}
        if self._jwt_token:
            headers["Authorization"] = f"Bearer {self._jwt_token}"
        return headers

    async def _ensure_authenticated(self) -> bool:
        """Ensure we have a valid JWT token, refreshing if needed."""
        if not self._jwt_token or (
            self._token_expires_at
            and datetime.now(timezone.utc) >= self._token_expires_at
        ):
            result = await self.authenticate()
            return result.get("success", False)
        return True

    async def record_receipt(self, deposit: MuntahaDepositRequest) -> Dict[str, Any]:
        """
        A) Record Receipt - Creates a Pending ledger entry.

        POST https://muntaha-system.com/api/v1/ledger/receipt

        Body: { uetr, amount, currency, to_account_number }
        Response: { status: 'recorded', tx_id, created_at }
        """
        if not await self._ensure_authenticated():
            return {"success": False, "error": "Authentication failed"}

        session = await self._ensure_session()
        url = f"{self.api_base}/ledger/receipt"

        payload = {
            "uetr": deposit.uetr,
            "amount": deposit.amount,
            "currency": deposit.currency,
            "to_account_number": deposit.to_account_number,
        }

        try:
            async with session.post(
                url, json=payload, headers=self._get_auth_headers()
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    # Track the ledger entry locally
                    entry = MuntahaLedgerEntry(
                        uetr=deposit.uetr,
                        tx_id=data.get("tx_id", ""),
                        amount=deposit.amount,
                        currency=deposit.currency,
                        to_account_number=deposit.to_account_number,
                        state=MuntahaLedgerState.PENDING,
                        created_at=data.get("created_at"),
                        metadata=data,
                    )
                    self.active_entries[deposit.uetr] = entry

                    self.logger.info(
                        "Muntaha receipt recorded: uetr=%s, tx_id=%s",
                        deposit.uetr,
                        data.get("tx_id"),
                    )

                    return {
                        "success": True,
                        "operation": "record_receipt",
                        "status": data.get("status", "recorded"),
                        "tx_id": data.get("tx_id"),
                        "created_at": data.get("created_at"),
                        "uetr": deposit.uetr,
                        "ledger_state": MuntahaLedgerState.PENDING.value,
                    }
                else:
                    error_text = await response.text()
                    self.logger.error(
                        "Muntaha record_receipt failed: %s - %s",
                        response.status,
                        error_text,
                    )
                    return {
                        "success": False,
                        "operation": "record_receipt",
                        "error": f"Record receipt failed: {response.status}",
                        "details": error_text,
                    }
        except Exception as e:
            self.logger.error("Muntaha record_receipt error: %s", e)
            return {"success": False, "operation": "record_receipt", "error": str(e)}

    async def verify_receipt(self, uetr: str) -> Dict[str, Any]:
        """
        B) Verify Receipt - Compliance confirmation.

        POST https://muntaha-system.com/api/v1/ledger/verify

        Body: { uetr }
        """
        if not await self._ensure_authenticated():
            return {"success": False, "error": "Authentication failed"}

        session = await self._ensure_session()
        url = f"{self.api_base}/ledger/verify"

        try:
            async with session.post(
                url, json={"uetr": uetr}, headers=self._get_auth_headers()
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    # Update local tracking
                    if uetr in self.active_entries:
                        self.active_entries[uetr].state = MuntahaLedgerState.VERIFIED
                        self.active_entries[uetr].verified_at = datetime.now(
                            timezone.utc
                        ).isoformat()

                    self.logger.info("Muntaha receipt verified: uetr=%s", uetr)

                    return {
                        "success": True,
                        "operation": "verify_receipt",
                        "uetr": uetr,
                        "ledger_state": MuntahaLedgerState.VERIFIED.value,
                        "data": data,
                    }
                else:
                    error_text = await response.text()
                    self.logger.error(
                        "Muntaha verify_receipt failed: %s - %s",
                        response.status,
                        error_text,
                    )
                    return {
                        "success": False,
                        "operation": "verify_receipt",
                        "error": f"Verify failed: {response.status}",
                        "details": error_text,
                    }
        except Exception as e:
            self.logger.error("Muntaha verify_receipt error: %s", e)
            return {"success": False, "operation": "verify_receipt", "error": str(e)}

    async def post_receipt(self, uetr: str) -> Dict[str, Any]:
        """
        C) Post Receipt - Balance update stage.

        POST https://muntaha-system.com/api/v1/ledger/post

        Body: { uetr }
        Note: This step updates the account balance.
        """
        if not await self._ensure_authenticated():
            return {"success": False, "error": "Authentication failed"}

        session = await self._ensure_session()
        url = f"{self.api_base}/ledger/post"

        try:
            async with session.post(
                url, json={"uetr": uetr}, headers=self._get_auth_headers()
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    # Update local tracking
                    if uetr in self.active_entries:
                        self.active_entries[uetr].state = MuntahaLedgerState.POSTED
                        self.active_entries[uetr].posted_at = datetime.now(
                            timezone.utc
                        ).isoformat()

                    self.logger.info(
                        "Muntaha receipt posted (balance updated): uetr=%s", uetr
                    )

                    return {
                        "success": True,
                        "operation": "post_receipt",
                        "uetr": uetr,
                        "ledger_state": MuntahaLedgerState.POSTED.value,
                        "balance_updated": True,
                        "data": data,
                    }
                else:
                    error_text = await response.text()
                    self.logger.error(
                        "Muntaha post_receipt failed: %s - %s",
                        response.status,
                        error_text,
                    )
                    return {
                        "success": False,
                        "operation": "post_receipt",
                        "error": f"Post failed: {response.status}",
                        "details": error_text,
                    }
        except Exception as e:
            self.logger.error("Muntaha post_receipt error: %s", e)
            return {"success": False, "operation": "post_receipt", "error": str(e)}

    async def complete_receipt(self, uetr: str) -> Dict[str, Any]:
        """
        D) Complete Receipt - Final settlement state.

        POST https://muntaha-system.com/api/v1/ledger/complete

        Body: { uetr }
        """
        if not await self._ensure_authenticated():
            return {"success": False, "error": "Authentication failed"}

        session = await self._ensure_session()
        url = f"{self.api_base}/ledger/complete"

        try:
            async with session.post(
                url, json={"uetr": uetr}, headers=self._get_auth_headers()
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    # Update local tracking
                    if uetr in self.active_entries:
                        self.active_entries[uetr].state = MuntahaLedgerState.COMPLETED
                        self.active_entries[uetr].completed_at = datetime.now(
                            timezone.utc
                        ).isoformat()

                    self.logger.info(
                        "Muntaha receipt completed (final settlement): uetr=%s", uetr
                    )

                    return {
                        "success": True,
                        "operation": "complete_receipt",
                        "uetr": uetr,
                        "ledger_state": MuntahaLedgerState.COMPLETED.value,
                        "settlement": "final",
                        "data": data,
                    }
                else:
                    error_text = await response.text()
                    self.logger.error(
                        "Muntaha complete_receipt failed: %s - %s",
                        response.status,
                        error_text,
                    )
                    return {
                        "success": False,
                        "operation": "complete_receipt",
                        "error": f"Complete failed: {response.status}",
                        "details": error_text,
                    }
        except Exception as e:
            self.logger.error("Muntaha complete_receipt error: %s", e)
            return {"success": False, "operation": "complete_receipt", "error": str(e)}

    async def check_balance(self) -> Dict[str, Any]:
        """
        Balance Verification - Confirm posted funds.

        GET https://muntaha-system.com/api/v1/balance

        Response: { balance, currency, account_reference, timestamp }
        """
        if not await self._ensure_authenticated():
            return {"success": False, "error": "Authentication failed"}

        session = await self._ensure_session()
        url = f"{self.api_base}/balance"

        try:
            async with session.get(url, headers=self._get_auth_headers()) as response:
                if response.status == 200:
                    data = await response.json()
                    self.logger.info(
                        "Muntaha balance check: %s %s",
                        data.get("balance"),
                        data.get("currency"),
                    )

                    return {
                        "success": True,
                        "operation": "check_balance",
                        "balance": data.get("balance"),
                        "currency": data.get("currency"),
                        "account_reference": data.get("account_reference"),
                        "timestamp": data.get("timestamp"),
                    }
                else:
                    error_text = await response.text()
                    self.logger.error(
                        "Muntaha balance check failed: %s - %s",
                        response.status,
                        error_text,
                    )
                    return {
                        "success": False,
                        "operation": "check_balance",
                        "error": f"Balance check failed: {response.status}",
                        "details": error_text,
                    }
        except Exception as e:
            self.logger.error("Muntaha balance check error: %s", e)
            return {"success": False, "operation": "check_balance", "error": str(e)}

    async def execute_full_deposit_lifecycle(
        self, deposit: MuntahaDepositRequest
    ) -> Dict[str, Any]:
        """
        Execute the complete deposit lifecycle:
        Record Receipt -> Verify -> Post -> Complete

        This is the convenience method that runs all four stages sequentially,
        returning the consolidated result with all stage outcomes.
        """
        lifecycle_id = f"MUNTAHA-LIFECYCLE-{uuid.uuid4().hex[:12].upper()}"
        results: Dict[str, Any] = {
            "lifecycle_id": lifecycle_id,
            "uetr": deposit.uetr,
            "stages": {},
            "final_state": None,
        }

        self.logger.info(
            "Starting Muntaha full deposit lifecycle: uetr=%s, lifecycle_id=%s",
            deposit.uetr,
            lifecycle_id,
        )

        # Stage 1: Record Receipt
        record_result = await self.record_receipt(deposit)
        results["stages"]["record_receipt"] = record_result
        if not record_result.get("success"):
            results["success"] = False
            results["failed_at"] = "record_receipt"
            results["error"] = record_result.get("error")
            return results

        # Stage 2: Verify Receipt
        verify_result = await self.verify_receipt(deposit.uetr)
        results["stages"]["verify_receipt"] = verify_result
        if not verify_result.get("success"):
            results["success"] = False
            results["failed_at"] = "verify_receipt"
            results["error"] = verify_result.get("error")
            return results

        # Stage 3: Post Receipt (balance update)
        post_result = await self.post_receipt(deposit.uetr)
        results["stages"]["post_receipt"] = post_result
        if not post_result.get("success"):
            results["success"] = False
            results["failed_at"] = "post_receipt"
            results["error"] = post_result.get("error")
            return results

        # Stage 4: Complete Receipt (final settlement)
        complete_result = await self.complete_receipt(deposit.uetr)
        results["stages"]["complete_receipt"] = complete_result
        if not complete_result.get("success"):
            results["success"] = False
            results["failed_at"] = "complete_receipt"
            results["error"] = complete_result.get("error")
            return results

        results["success"] = True
        results["final_state"] = MuntahaLedgerState.COMPLETED.value
        results["tx_id"] = record_result.get("tx_id")
        results["timestamp"] = datetime.now(timezone.utc).isoformat()

        self.logger.info(
            "Muntaha full deposit lifecycle completed: uetr=%s, tx_id=%s",
            deposit.uetr,
            results.get("tx_id"),
        )

        return results

    def get_entry_status(self, uetr: str) -> Dict[str, Any]:
        """Get the local tracking status of a ledger entry."""
        if uetr in self.active_entries:
            entry = self.active_entries[uetr]
            return {
                "uetr": entry.uetr,
                "tx_id": entry.tx_id,
                "amount": entry.amount,
                "currency": entry.currency,
                "to_account_number": entry.to_account_number,
                "state": entry.state.value,
                "created_at": entry.created_at,
                "verified_at": entry.verified_at,
                "posted_at": entry.posted_at,
                "completed_at": entry.completed_at,
            }
        return {"error": "Entry not found", "uetr": uetr}

    @staticmethod
    def generate_uetr() -> str:
        """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
        return str(uuid.uuid4())

    async def cleanup(self):
        """Cleanup HTTP session resources."""
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None
        self.logger.info("Muntaha deposit rail client cleanup completed")
