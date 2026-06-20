"""
Real-Time Balance Monitor - Round 15 Feature 5.
Live balance tracking across all accounts with threshold alerts.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class AlertSeverity(Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"

@dataclass
class BalanceAccount:
    account_id: str = ""
    account_name: str = ""
    bic: str = ""
    currency: str = "ZAR"
    current_balance: float = 0.0
    available_balance: float = 0.0
    low_threshold: float = 10000.0
    critical_threshold: float = 1000.0
    last_updated_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"account_id": self.account_id, "account_name": self.account_name, "bic": self.bic, "currency": self.currency, "current_balance": round(self.current_balance, 2), "available_balance": round(self.available_balance, 2), "low_threshold": self.low_threshold, "critical_threshold": self.critical_threshold, "last_updated_at": self.last_updated_at}

@dataclass
class BalanceAlert:
    alert_id: str = field(default_factory=lambda: f"BAL-{uuid.uuid4().hex[:10]}")
    account_id: str = ""
    severity: AlertSeverity = AlertSeverity.WARNING
    message: str = ""
    balance: float = 0.0
    threshold: float = 0.0
    acknowledged: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"alert_id": self.alert_id, "account_id": self.account_id, "severity": self.severity.value, "message": self.message, "balance": round(self.balance, 2), "threshold": self.threshold, "acknowledged": self.acknowledged, "created_at": self.created_at}

class RealTimeBalanceMonitor:
    """Live balance tracking with threshold alerts."""
    def __init__(self) -> None:
        self._accounts: Dict[str, BalanceAccount] = {}
        self._alerts: List[BalanceAlert] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def register_account(self, account_id: str, account_name: str = "", bic: str = "", currency: str = "ZAR", low_threshold: float = 10000.0, critical_threshold: float = 1000.0) -> BalanceAccount:
        acct = BalanceAccount(account_id=account_id, account_name=account_name, bic=bic, currency=currency, low_threshold=low_threshold, critical_threshold=critical_threshold)
        self._accounts[account_id] = acct
        return acct

    def update_balance(self, account_id: str, current_balance: float, available_balance: Optional[float] = None) -> BalanceAccount:
        if account_id not in self._accounts: raise ValueError(f"Account {account_id} not found")
        acct = self._accounts[account_id]
        acct.current_balance = current_balance
        acct.available_balance = available_balance if available_balance is not None else current_balance
        acct.last_updated_at = datetime.now(timezone.utc).isoformat()
        if acct.available_balance <= acct.critical_threshold:
            self._alerts.append(BalanceAlert(account_id=account_id, severity=AlertSeverity.CRITICAL, message=f"Critical balance: R{acct.available_balance:.2f}", balance=acct.available_balance, threshold=acct.critical_threshold))
        elif acct.available_balance <= acct.low_threshold:
            self._alerts.append(BalanceAlert(account_id=account_id, severity=AlertSeverity.WARNING, message=f"Low balance: R{acct.available_balance:.2f}", balance=acct.available_balance, threshold=acct.low_threshold))
        return acct

    def get_account(self, account_id: str) -> Optional[BalanceAccount]:
        return self._accounts.get(account_id)

    def list_accounts(self) -> List[BalanceAccount]:
        return list(self._accounts.values())

    def list_alerts(self, severity: Optional[str] = None, acknowledged: Optional[bool] = None, limit: int = 100) -> List[BalanceAlert]:
        alerts = self._alerts
        if severity:
            try:
                s = AlertSeverity(severity)
                alerts = [a for a in alerts if a.severity == s]
            except ValueError: pass
        if acknowledged is not None: alerts = [a for a in alerts if a.acknowledged == acknowledged]
        return alerts[-limit:]

    def acknowledge_alert(self, alert_id: str) -> BalanceAlert:
        alert = next((a for a in self._alerts if a.alert_id == alert_id), None)
        if not alert: raise ValueError(f"Alert {alert_id} not found")
        alert.acknowledged = True
        return alert

    def get_dashboard(self) -> Dict[str, Any]:
        all_a = list(self._accounts.values())
        return {"total_accounts": len(all_a), "total_balance_zar": round(sum(a.current_balance for a in all_a), 2), "total_available_zar": round(sum(a.available_balance for a in all_a), 2), "total_alerts": len(self._alerts), "unacknowledged_alerts": sum(1 for a in self._alerts if not a.acknowledged), "critical_alerts": sum(1 for a in self._alerts if a.severity == AlertSeverity.CRITICAL), "initialized_at": self._initialized_at}
