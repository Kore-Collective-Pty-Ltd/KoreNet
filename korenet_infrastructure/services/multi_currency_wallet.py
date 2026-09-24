"""
Multi-Currency Wallet - Round 12 Feature 2.
Per-tenant multi-currency wallet with balance tracking and transfers.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class WalletTxnType(Enum):
    CREDIT = "CREDIT"
    DEBIT = "DEBIT"
    TRANSFER = "TRANSFER"
    FX_CONVERSION = "FX_CONVERSION"

@dataclass
class WalletTransaction:
    txn_id: str = field(default_factory=lambda: f"WTX-{uuid.uuid4().hex[:10]}")
    wallet_id: str = ""
    txn_type: WalletTxnType = WalletTxnType.CREDIT
    currency: str = "ZAR"
    amount: float = 0.0
    balance_after: float = 0.0
    description: str = ""
    reference: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"txn_id": self.txn_id, "wallet_id": self.wallet_id, "txn_type": self.txn_type.value, "currency": self.currency, "amount": round(self.amount, 2), "balance_after": round(self.balance_after, 2), "description": self.description, "reference": self.reference, "created_at": self.created_at}

@dataclass
class Wallet:
    wallet_id: str = field(default_factory=lambda: f"WAL-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    balances: Dict[str, float] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"wallet_id": self.wallet_id, "tenant_id": self.tenant_id, "balances": {k: round(v, 2) for k, v in self.balances.items()}, "created_at": self.created_at}

class MultiCurrencyWalletManager:
    """Per-tenant multi-currency wallet management."""
    def __init__(self) -> None:
        self._wallets: Dict[str, Wallet] = {}
        self._transactions: List[WalletTransaction] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_wallet(self, tenant_id: str) -> Wallet:
        for w in self._wallets.values():
            if w.tenant_id == tenant_id: raise ValueError(f"Wallet already exists for tenant {tenant_id}")
        wallet = Wallet(tenant_id=tenant_id, balances={"ZAR": 0.0})
        self._wallets[wallet.wallet_id] = wallet
        return wallet

    def credit(self, wallet_id: str, currency: str, amount: float, description: str = "", reference: str = "") -> WalletTransaction:
        if wallet_id not in self._wallets: raise ValueError(f"Wallet {wallet_id} not found")
        if amount <= 0: raise ValueError("Amount must be positive")
        wallet = self._wallets[wallet_id]
        wallet.balances[currency] = wallet.balances.get(currency, 0.0) + amount
        txn = WalletTransaction(wallet_id=wallet_id, txn_type=WalletTxnType.CREDIT, currency=currency, amount=amount, balance_after=wallet.balances[currency], description=description, reference=reference)
        self._transactions.append(txn)
        return txn

    def debit(self, wallet_id: str, currency: str, amount: float, description: str = "", reference: str = "") -> WalletTransaction:
        if wallet_id not in self._wallets: raise ValueError(f"Wallet {wallet_id} not found")
        if amount <= 0: raise ValueError("Amount must be positive")
        wallet = self._wallets[wallet_id]
        balance = wallet.balances.get(currency, 0.0)
        if balance < amount: raise ValueError(f"Insufficient {currency} balance: {balance} < {amount}")
        wallet.balances[currency] = balance - amount
        txn = WalletTransaction(wallet_id=wallet_id, txn_type=WalletTxnType.DEBIT, currency=currency, amount=amount, balance_after=wallet.balances[currency], description=description, reference=reference)
        self._transactions.append(txn)
        return txn

    def transfer(self, from_wallet_id: str, to_wallet_id: str, currency: str, amount: float, description: str = "") -> List[WalletTransaction]:
        self.debit(from_wallet_id, currency, amount, description=f"Transfer out: {description}")
        credit_txn = self.credit(to_wallet_id, currency, amount, description=f"Transfer in: {description}")
        return self._transactions[-2:]

    def get_wallet(self, wallet_id: str) -> Optional[Wallet]:
        return self._wallets.get(wallet_id)

    def get_wallet_by_tenant(self, tenant_id: str) -> Optional[Wallet]:
        return next((w for w in self._wallets.values() if w.tenant_id == tenant_id), None)

    def get_balance(self, wallet_id: str, currency: str = "ZAR") -> float:
        wallet = self._wallets.get(wallet_id)
        return wallet.balances.get(currency, 0.0) if wallet else 0.0

    def list_transactions(self, wallet_id: Optional[str] = None, limit: int = 100) -> List[WalletTransaction]:
        txns = self._transactions
        if wallet_id: txns = [t for t in txns if t.wallet_id == wallet_id]
        return txns[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_wallets": len(self._wallets), "total_transactions": len(self._transactions), "total_currencies": len(set(t.currency for t in self._transactions)), "initialized_at": self._initialized_at}
