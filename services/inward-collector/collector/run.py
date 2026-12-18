"""Collection run: pull from the bank, normalise, deliver to the ICI.

A run reports exactly what happened per account. A failure on one account does
not silently vanish and does not abort the others - it is recorded against that
account and surfaced in the result, so a partial collection can never be mistaken
for a complete one.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from .config import Settings
from .investec_source import CollectorSourceError, InvestecSource
from .normalise import NormalisationError, normalise_investec_transactions
from .sink import IciSink, SinkError

logger = logging.getLogger("collector.run")


@dataclass
class AccountResult:
    account: str
    collected: int = 0
    delivered: bool = False
    is_new: Optional[bool] = None
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "account": self.account,
            "transactionsCollected": self.collected,
            "delivered": self.delivered,
        }
        if self.is_new is not None:
            out["isNew"] = self.is_new
        if self.error:
            out["error"] = self.error
        return out


@dataclass
class RunResult:
    correlation_id: str
    from_date: str
    to_date: str
    accounts: List[AccountResult] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return bool(self.accounts) and all(a.error is None for a in self.accounts)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "correlationId": self.correlation_id,
            "fromDate": self.from_date,
            "toDate": self.to_date,
            "accountsProcessed": len(self.accounts),
            "accountsFailed": sum(1 for a in self.accounts if a.error),
            "ok": self.ok,
            "results": [a.to_dict() for a in self.accounts],
        }


def _window(settings: Settings) -> tuple[str, str]:
    today = date.today()
    return (
        (today - timedelta(days=settings.lookback_days)).isoformat(),
        today.isoformat(),
    )


def run_collection(
    settings: Settings,
    source: InvestecSource,
    sink: IciSink,
    *,
    correlation_id: str,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
) -> RunResult:
    default_from, default_to = _window(settings)
    result = RunResult(
        correlation_id=correlation_id,
        from_date=from_date or default_from,
        to_date=to_date or default_to,
    )

    accounts = source.list_accounts()
    wanted = set(settings.investec_accounts)
    for acct in accounts:
        account_id = str(acct.get("accountId") or "").strip()
        if not account_id:
            continue
        account_number = str(acct.get("accountNumber") or account_id).strip()
        if wanted and account_id not in wanted and account_number not in wanted:
            continue

        ar = AccountResult(account=account_number)
        result.accounts.append(ar)
        # Investec does not return a currency on the transaction; take it from
        # the account, and refuse to invent one if it is absent.
        currency = str(acct.get("currency") or "").strip()
        try:
            if not currency:
                raise NormalisationError(
                    f"account {account_number} has no currency; refusing to assume one"
                )
            txns = source.get_transactions(account_id, result.from_date, result.to_date)
            ar.collected = len(txns)
            statement = normalise_investec_transactions(
                account_id=account_number,
                currency=currency,
                from_date=result.from_date,
                to_date=result.to_date,
                transactions=txns,
            )
            if not statement["entries"]:
                # nothing to record is a valid outcome, not an empty statement
                ar.delivered = False
                continue
            response = sink.deliver(statement, correlation_id=correlation_id)
            ar.delivered = True
            ar.is_new = bool(response.get("isNew"))
        except (CollectorSourceError, NormalisationError, SinkError) as exc:
            ar.error = f"{type(exc).__name__}: {exc}"
            logger.error("collection failed for account %s: %s", account_number, exc)
    return result
