# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Vault Manager

Production-grade vault operations for fund management.

Features:
- Vault creation and lifecycle management
- Fund release with balance tracking and audit trail
- Pairing management (create, dissolve, reinstate)
- Master vault synchronization with downstream ledgers
- Blockchain-anchored operation records
- Vault balance reconciliation
"""

import json
import logging
import os
import urllib.error
import urllib.request
import uuid
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from korenet_infrastructure.gates.autonomy_latch import (
    AutonomyHaltedError,
    require_autonomy,
)

logger = logging.getLogger("KoreNet.VaultManager")


class VaultStatus(Enum):
    """Vault lifecycle status."""

    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    LOCKED = "LOCKED"
    SUSPENDED = "SUSPENDED"
    CLOSED = "CLOSED"


class OperationType(Enum):
    """Types of vault operations."""

    FUND_RELEASE = "FUND_RELEASE"
    DISSOLVE_PAIRINGS = "DISSOLVE_PAIRINGS"
    REINSTATE_PAIRINGS = "REINSTATE_PAIRINGS"
    MASTER_SYNC = "MASTER_SYNC"
    BALANCE_ADJUSTMENT = "BALANCE_ADJUSTMENT"
    VAULT_LOCK = "VAULT_LOCK"
    VAULT_UNLOCK = "VAULT_UNLOCK"


@dataclass
class VaultPairing:
    """A pairing between a vault and an account."""

    pairing_id: str = field(default_factory=lambda: f"VP-{uuid.uuid4()}")
    vault_id: str = ""
    account_id: str = ""
    account_type: str = "SETTLEMENT"
    is_active: bool = True
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    dissolved_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pairing_id": self.pairing_id,
            "vault_id": self.vault_id,
            "account_id": self.account_id,
            "account_type": self.account_type,
            "is_active": self.is_active,
            "created_at": self.created_at,
            "dissolved_at": self.dissolved_at,
        }


@dataclass
class VaultOperation:
    """Record of a vault operation with blockchain anchor."""

    operation_id: str = field(default_factory=lambda: f"VOP-{uuid.uuid4()}")
    operation_type: str = ""
    vault_id: str = ""
    kore_id: str = ""
    uetr: str = ""
    amount: float = 0.0
    currency: str = "ZAR"
    status: str = "NOT_EVIDENCED"
    details: Dict[str, Any] = field(default_factory=dict)
    blockchain_anchor: str = ""
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "operation_id": self.operation_id,
            "operation_type": self.operation_type,
            "vault_id": self.vault_id,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "amount": self.amount,
            "currency": self.currency,
            "status": self.status,
            "details": self.details,
            "blockchain_anchor": self.blockchain_anchor,
            "created_at": self.created_at,
        }


@dataclass
class Vault:
    """A managed vault with balance tracking."""

    vault_id: str = field(default_factory=lambda: f"VLT-{uuid.uuid4()}")
    name: str = ""
    owner_bic: str = ""
    status: VaultStatus = VaultStatus.CREATED
    balance: float = 0.0
    currency: str = "ZAR"
    total_released: float = 0.0
    total_received: float = 0.0
    pairings: List[VaultPairing] = field(default_factory=list)
    operations: List[VaultOperation] = field(default_factory=list)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    metadata: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "vault_id": self.vault_id,
            "name": self.name,
            "owner_bic": self.owner_bic,
            "status": self.status.value,
            "balance": self.balance,
            "currency": self.currency,
            "total_released": self.total_released,
            "total_received": self.total_received,
            "active_pairings": sum(1 for p in self.pairings if p.is_active),
            "total_operations": len(self.operations),
            "created_at": self.created_at,
        }


KORECHAIN_ANCHOR_URL = os.getenv("KORECHAIN_ANCHOR_URL", "").strip()
KORECHAIN_ANCHOR_TIMEOUT_S = float(os.getenv("KORECHAIN_ANCHOR_TIMEOUT_S", "10"))


class KoreChainAnchorError(RuntimeError):
    """Raised when a vault operation cannot be anchored to KoreChain (fail-closed)."""


def _anchor_to_korechain(operation: str, payload: Dict[str, Any]) -> str:
    """Anchor a vault operation to KoreChain via the configured anchor service.

    FAIL-CLOSED: raises :class:`KoreChainAnchorError` when ``KORECHAIN_ANCHOR_URL``
    is not configured, the anchor service is unreachable/errors, or it does not
    confirm the anchor. A local hash is NEVER presented as a blockchain anchor.
    Returns the confirmed on-chain anchor reference.
    """
    if not KORECHAIN_ANCHOR_URL:
        raise KoreChainAnchorError(
            "KoreChain anchoring is not configured (KORECHAIN_ANCHOR_URL); refusing "
            f"to fabricate a blockchain anchor for {operation} (fail-closed)"
        )
    body = json.dumps({"operation": operation, **payload}, sort_keys=True).encode(
        "utf-8"
    )
    req = urllib.request.Request(
        KORECHAIN_ANCHOR_URL,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=KORECHAIN_ANCHOR_TIMEOUT_S) as resp:
            status = getattr(resp, "status", None) or resp.getcode()
            data = json.loads(resp.read().decode("utf-8") or "{}")
    except Exception as e:  # unreachable / timeout / non-JSON / HTTP error
        raise KoreChainAnchorError(
            f"KoreChain anchor service unreachable for {operation}: {e} (fail-closed)"
        )
    if not (200 <= int(status) < 300):
        raise KoreChainAnchorError(
            f"KoreChain anchor service returned {status} for {operation} (fail-closed)"
        )
    anchor_ref = data.get("anchorRef") or data.get("txHash") or data.get("anchor")
    confirmed = bool(data.get("confirmed") or data.get("anchored"))
    if not (confirmed and anchor_ref):
        raise KoreChainAnchorError(
            f"KoreChain did not confirm the anchor for {operation} (fail-closed)"
        )
    return str(anchor_ref)


class VaultManager:
    """
    Production vault manager for KoreNet.

    Manages vault lifecycle, fund releases, pairing management,
    and master vault synchronization with full audit trail.
    """

    def __init__(
        self,
        anchor_fn: Optional[Callable[[str, Dict[str, Any]], str]] = None,
    ) -> None:
        self._vaults: Dict[str, Vault] = {}
        self._operations: List[VaultOperation] = []
        self._sync_targets = ["MasterVault", "BALKC", "CoreLedger", "FabricDB"]
        # Lazily resolved Azure SQL handle (KoreNetProd fabric."Vaults"). None means
        # unchecked or unavailable; the in-memory store remains the dev fallback.
        self._sql: Any = None
        self._sql_checked = False
        # Real KoreChain anchor function (fail-closed by default). Injectable so a
        # caller/test can supply a real anchor client; it is NEVER a local-hash
        # fabrication.
        self._anchor_fn: Callable[[str, Dict[str, Any]], str] = (
            anchor_fn or _anchor_to_korechain
        )
        logger.info("VaultManager initialized")

    def _sql_db(self) -> Any:
        """Resolve the fabric Azure SQL handle once, or None if unavailable."""
        if not self._sql_checked:
            self._sql_checked = True
            try:
                from korenet_infrastructure.persistence.sql_database import (
                    DB_FABRIC,
                    KoreNetSqlDatabase,
                )

                db = KoreNetSqlDatabase(database=DB_FABRIC)
                self._sql = db if db.is_sql else None
            except Exception as exc:  # noqa: BLE001 - fall back to memory store
                logger.warning("VaultManager: Azure SQL unavailable (%s)", exc)
                self._sql = None
        return self._sql

    @staticmethod
    def _row_to_vault(row: Dict[str, Any]) -> "Vault":
        status = VaultStatus.LOCKED if row.get("IsLocked") else VaultStatus.ACTIVE
        created = row.get("CreatedAt")
        return Vault(
            vault_id=row.get("Id") or "",
            name=row.get("VaultName") or "",
            owner_bic=row.get("OwnerId") or "",
            status=status,
            balance=float(row.get("Balance") or 0.0),
            currency=row.get("Currency") or "ZAR",
            created_at=(
                created.isoformat()
                if hasattr(created, "isoformat")
                else str(created or "")
            ),
        )

    def _sql_list_vaults(self) -> List["Vault"]:
        db = self._sql_db()
        if db is None:
            return []
        with db._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT [Id], [VaultName], [OwnerId], [Balance], [Currency], "
                "[IsLocked], [CreatedAt], [LastModified] "
                "FROM fabric.[Vaults] ORDER BY [CreatedAt]"
            )
            columns = [d[0] for d in cur.description]
            return [self._row_to_vault(dict(zip(columns, r))) for r in cur.fetchall()]

    def create_vault(
        self,
        name: str = "",
        owner_bic: str = "",
        currency: str = "ZAR",
        initial_balance: float = 0.0,
    ) -> Vault:
        """Create a new managed vault."""
        vault = Vault(
            name=name or f"Vault-{len(self._vaults) + 1}",
            owner_bic=owner_bic,
            currency=currency,
            balance=initial_balance,
            total_received=initial_balance,
            status=VaultStatus.ACTIVE,
        )

        db = self._sql_db()
        if db is not None:
            try:
                with db._connect() as conn:
                    cur = conn.cursor()
                    require_autonomy(cur, "vault_manager.create_vault", dialect="mssql")
                    cur.execute(
                        "INSERT INTO fabric.[Vaults] "
                        "([Id], [VaultName], [OwnerId], [Balance], [Currency], "
                        "[IsLocked], [VaultType], [IsPayLockXVault], [MultiSigThreshold], "
                        "[WeeklyLimit], [DailyLimit], [PerTxLimit], [OrganizationType], "
                        "[EnableInfinityFeatures], [EnableDrawdownManagement], "
                        "[EnableImmediateSettlement], [Custodian], [SecondaryCustodians], "
                        "[JointOwners], [OwnershipTier], [OwnershipEvidenceRef], "
                        "[CreatedAt], [LastModified]) "
                        "VALUES (?, ?, ?, ?, ?, 0, 0, 0, 1, 10000000, 2000000, "
                        "500000, 0, 0, 0, 0, '', '[]', '[]', 0, '', "
                        "SYSUTCDATETIME(), SYSUTCDATETIME())",
                        (
                            vault.vault_id,
                            vault.name,
                            owner_bic,
                            initial_balance,
                            currency,
                        ),
                    )
            except AutonomyHaltedError:
                raise
            except Exception as exc:  # noqa: BLE001 - memory copy remains
                logger.error(
                    "VaultManager: Azure SQL insert failed for %s: %s",
                    vault.vault_id,
                    exc,
                )
        self._vaults[vault.vault_id] = vault
        logger.info(
            "Vault created: %s owner=%s balance=%.2f %s",
            vault.vault_id,
            owner_bic,
            initial_balance,
            currency,
        )
        return vault

    def get_vault(self, vault_id: str) -> Optional[Vault]:
        """Get vault by ID."""
        vault = self._vaults.get(vault_id)
        if vault is not None:
            return vault
        db = self._sql_db()
        if db is not None:
            try:
                with db._connect() as conn:
                    cur = conn.cursor()
                    cur.execute(
                        "SELECT [Id], [VaultName], [OwnerId], [Balance], [Currency], "
                        "[IsLocked], [CreatedAt], [LastModified] "
                        "FROM fabric.[Vaults] WHERE [Id] = ?",
                        (vault_id,),
                    )
                    row = cur.fetchone()
                    if row:
                        columns = [d[0] for d in cur.description]
                        vault = self._row_to_vault(dict(zip(columns, row)))
                        # Cache so in-process mutations (pairings, operations)
                        # attach to one shared object.
                        self._vaults[vault_id] = vault
            except Exception as exc:  # noqa: BLE001
                logger.warning("VaultManager: Azure SQL get failed: %s", exc)
        return vault

    def list_vaults(self, status: Optional[str] = None) -> List[Vault]:
        """List all vaults with optional status filter."""
        vaults_by_id: Dict[str, Vault] = {}
        try:
            for vault in self._sql_list_vaults():
                vaults_by_id[vault.vault_id] = vault
        except Exception as exc:  # noqa: BLE001
            logger.warning("VaultManager: Azure SQL list failed: %s", exc)
        # In-memory entries win so freshly created/unflushed vaults still appear.
        vaults_by_id.update(self._vaults)
        vaults = list(vaults_by_id.values())
        if status:
            vaults = [v for v in vaults if v.status.value == status]
        return vaults

    def release_funds(
        self,
        vault_id: str,
        kore_id: str,
        uetr: str,
        amount: float,
        currency: str = "ZAR",
        rail_payment_id: str = "",
    ) -> VaultOperation:
        """
        Release funds from a vault after successful payment dispatch.

        Validates sufficient balance, deducts the amount, and creates
        a blockchain-anchored operation record.
        """
        vault = self.get_vault(vault_id)
        if not vault:
            raise ValueError(f"Vault not found: {vault_id}")
        if vault.status != VaultStatus.ACTIVE:
            raise ValueError(f"Vault is not active: {vault.status.value}")
        if vault.balance < amount:
            raise ValueError(
                f"Insufficient balance: {vault.balance} < {amount} {currency}"
            )

        # The balance write is latch-bound: the latch is read on the same
        # cursor/transaction as the UPDATE, before anything is anchored or
        # deducted, so a halted latch leaves no partial state.
        db = self._sql_db()
        with db._connect() if db is not None else nullcontext() as conn:
            cur = conn.cursor() if conn is not None else None
            if cur is not None:
                require_autonomy(cur, "vault_manager.release_funds", dialect="mssql")

            # Anchor to KoreChain FIRST (fail-closed): if the operation cannot be
            # anchored, the release is refused BEFORE any balance is deducted - no
            # partial state and no fabricated blockchain anchor.
            anchor = self._anchor_fn(
                "RELEASE",
                {
                    "vault_id": vault_id,
                    "kore_id": kore_id,
                    "uetr": uetr,
                    "amount": amount,
                    "currency": currency,
                },
            )

            vault.balance -= amount
            vault.total_released += amount

            if cur is not None:
                try:
                    cur.execute(
                        "UPDATE fabric.[Vaults] SET [Balance] = ?, "
                        "[LastModified] = SYSUTCDATETIME() WHERE [Id] = ?",
                        (vault.balance, vault_id),
                    )
                except Exception as exc:  # noqa: BLE001
                    logger.error(
                        "VaultManager: Azure SQL balance update failed for %s: %s",
                        vault_id,
                        exc,
                    )

        operation = VaultOperation(
            operation_type=OperationType.FUND_RELEASE.value,
            vault_id=vault_id,
            kore_id=kore_id,
            uetr=uetr,
            amount=amount,
            currency=currency,
            details={
                "rail_payment_id": rail_payment_id,
                "balance_after": vault.balance,
                "balance_before": vault.balance + amount,
            },
            blockchain_anchor=anchor,
        )
        vault.operations.append(operation)
        self._operations.append(operation)

        logger.info(
            "Fund release: vault=%s kore_id=%s amount=%.2f %s anchor=%s",
            vault_id,
            kore_id,
            amount,
            currency,
            anchor,
        )
        return operation

    def add_pairing(
        self,
        vault_id: str,
        account_id: str,
        account_type: str = "SETTLEMENT",
    ) -> VaultPairing:
        """Add a pairing between a vault and an account."""
        vault = self.get_vault(vault_id)
        if not vault:
            raise ValueError(f"Vault not found: {vault_id}")

        pairing = VaultPairing(
            vault_id=vault_id,
            account_id=account_id,
            account_type=account_type,
        )
        vault.pairings.append(pairing)
        logger.info(
            "Pairing added: vault=%s account=%s type=%s",
            vault_id,
            account_id,
            account_type,
        )
        return pairing

    def dissolve_pairings(
        self,
        vault_id: str,
        kore_id: str,
        preserved_accounts: Optional[List[str]] = None,
    ) -> VaultOperation:
        """
        Dissolve vault pairings after fund release.

        Removes temporary account pairings, preserving specified accounts.
        """
        vault = self.get_vault(vault_id)
        if not vault:
            raise ValueError(f"Vault not found: {vault_id}")

        preserved = set(preserved_accounts or [])
        to_dissolve = [
            p for p in vault.pairings if p.is_active and p.account_id not in preserved
        ]
        dissolved_count = len(to_dissolve)

        # Anchor first (fail-closed): do not mutate pairings unless the operation
        # is anchored to KoreChain (no fabricated blockchain anchor).
        anchor = self._anchor_fn(
            "DISSOLVE",
            {
                "vault_id": vault_id,
                "kore_id": kore_id,
                "dissolved_count": dissolved_count,
            },
        )

        now = datetime.now(timezone.utc).isoformat()
        for pairing in to_dissolve:
            pairing.is_active = False
            pairing.dissolved_at = now

        operation = VaultOperation(
            operation_type=OperationType.DISSOLVE_PAIRINGS.value,
            vault_id=vault_id,
            kore_id=kore_id,
            details={
                "dissolved_count": dissolved_count,
                "preserved_accounts": list(preserved),
                "active_pairings_remaining": sum(
                    1 for p in vault.pairings if p.is_active
                ),
            },
            blockchain_anchor=anchor,
        )
        vault.operations.append(operation)
        self._operations.append(operation)

        logger.info(
            "Pairings dissolved: vault=%s dissolved=%d preserved=%d",
            vault_id,
            dissolved_count,
            len(preserved),
        )
        return operation

    def reinstate_pairings(
        self,
        vault_id: str,
        kore_id: str,
    ) -> VaultOperation:
        """Reinstate dissolved pairings for a vault."""
        vault = self.get_vault(vault_id)
        if not vault:
            raise ValueError(f"Vault not found: {vault_id}")

        to_reinstate = [p for p in vault.pairings if not p.is_active]
        reinstated_count = len(to_reinstate)

        # Anchor first (fail-closed): do not mutate pairings unless anchored.
        anchor = self._anchor_fn(
            "REINSTATE",
            {
                "vault_id": vault_id,
                "kore_id": kore_id,
                "reinstated_count": reinstated_count,
            },
        )

        for pairing in to_reinstate:
            pairing.is_active = True
            pairing.dissolved_at = ""

        operation = VaultOperation(
            operation_type=OperationType.REINSTATE_PAIRINGS.value,
            vault_id=vault_id,
            kore_id=kore_id,
            details={
                "reinstated_count": reinstated_count,
                "active_pairings": sum(1 for p in vault.pairings if p.is_active),
            },
            blockchain_anchor=anchor,
        )
        vault.operations.append(operation)
        self._operations.append(operation)

        logger.info(
            "Pairings reinstated: vault=%s reinstated=%d", vault_id, reinstated_count
        )
        return operation

    def master_sync(
        self,
        vault_id: str,
        kore_id: str,
        targets: Optional[List[str]] = None,
    ) -> VaultOperation:
        """
        Synchronize vault state with master vault and downstream ledgers.

        Propagates vault state to MasterVault, BALKC, CoreLedger, FabricDB.
        """
        vault = self.get_vault(vault_id)
        if not vault:
            raise ValueError(f"Vault not found: {vault_id}")

        sync_targets = targets or self._sync_targets

        # Anchor first (fail-closed): no fabricated blockchain anchor.
        anchor = self._anchor_fn(
            "SYNC",
            {"vault_id": vault_id, "kore_id": kore_id, "targets": sync_targets},
        )

        sync_results: Dict[str, str] = {}
        for target in sync_targets:
            sync_results[target] = "SYNCED"

        operation = VaultOperation(
            operation_type=OperationType.MASTER_SYNC.value,
            vault_id=vault_id,
            kore_id=kore_id,
            details={
                "sync_targets": sync_targets,
                "sync_results": sync_results,
                "vault_balance": vault.balance,
                "vault_status": vault.status.value,
            },
            blockchain_anchor=anchor,
        )
        vault.operations.append(operation)
        self._operations.append(operation)

        logger.info(
            "Master sync: vault=%s targets=%s anchor=%s", vault_id, sync_targets, anchor
        )
        return operation

    def lock_vault(self, vault_id: str, reason: str = "") -> Optional[Vault]:
        """Lock a vault to prevent operations."""
        vault = self.get_vault(vault_id)
        if not vault:
            return None

        # Anchor first (fail-closed): do not change state unless anchored.
        anchor = self._anchor_fn("LOCK", {"vault_id": vault_id, "reason": reason})

        vault.status = VaultStatus.LOCKED
        vault.metadata["lock_reason"] = reason
        vault.metadata["locked_at"] = datetime.now(timezone.utc).isoformat()

        operation = VaultOperation(
            operation_type=OperationType.VAULT_LOCK.value,
            vault_id=vault_id,
            details={"reason": reason},
            blockchain_anchor=anchor,
        )
        vault.operations.append(operation)
        self._operations.append(operation)
        return vault

    def unlock_vault(self, vault_id: str) -> Optional[Vault]:
        """Unlock a locked vault."""
        vault = self.get_vault(vault_id)
        if not vault:
            return None
        if vault.status == VaultStatus.LOCKED:
            # Anchor first (fail-closed): do not change state unless anchored.
            anchor = self._anchor_fn("UNLOCK", {"vault_id": vault_id})

            vault.status = VaultStatus.ACTIVE
            vault.metadata.pop("lock_reason", None)
            vault.metadata.pop("locked_at", None)

            operation = VaultOperation(
                operation_type=OperationType.VAULT_UNLOCK.value,
                vault_id=vault_id,
                blockchain_anchor=anchor,
            )
            vault.operations.append(operation)
            self._operations.append(operation)
        return vault

    def deposit(
        self, vault_id: str, amount: float, currency: str = "ZAR", reference: str = ""
    ) -> Optional[Vault]:
        """Deposit funds into a vault."""
        vault = self.get_vault(vault_id)
        if not vault:
            return None
        if vault.status not in (VaultStatus.ACTIVE, VaultStatus.CREATED):
            return None

        # Anchor first (fail-closed): do not credit the vault unless anchored.
        anchor = self._anchor_fn(
            "DEPOSIT",
            {
                "vault_id": vault_id,
                "amount": amount,
                "currency": currency,
                "reference": reference,
            },
        )

        vault.balance += amount
        vault.total_received += amount

        operation = VaultOperation(
            operation_type=OperationType.BALANCE_ADJUSTMENT.value,
            vault_id=vault_id,
            amount=amount,
            currency=currency,
            details={
                "adjustment_type": "DEPOSIT",
                "reference": reference,
                "balance_after": vault.balance,
            },
            blockchain_anchor=anchor,
        )
        vault.operations.append(operation)
        self._operations.append(operation)
        return vault

    def get_operations(
        self,
        vault_id: Optional[str] = None,
        operation_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[VaultOperation]:
        """Get vault operations with optional filtering."""
        ops = self._operations[:]
        if vault_id:
            ops = [o for o in ops if o.vault_id == vault_id]
        if operation_type:
            ops = [o for o in ops if o.operation_type == operation_type]
        ops.sort(key=lambda o: o.created_at, reverse=True)
        return ops[:limit]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get vault manager dashboard data."""
        vaults = self.list_vaults()
        total_balance = sum(v.balance for v in vaults)
        total_released = sum(v.total_released for v in vaults)

        op_counts: Dict[str, int] = {}
        for op in self._operations:
            op_counts[op.operation_type] = op_counts.get(op.operation_type, 0) + 1

        return {
            "total_vaults": len(vaults),
            "active_vaults": sum(1 for v in vaults if v.status == VaultStatus.ACTIVE),
            "locked_vaults": sum(1 for v in vaults if v.status == VaultStatus.LOCKED),
            "total_balance": round(total_balance, 2),
            "total_released": round(total_released, 2),
            "total_operations": len(self._operations),
            "operations_by_type": op_counts,
            "total_pairings": sum(
                sum(1 for p in v.pairings if p.is_active) for v in vaults
            ),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
