"""Rule-based transaction monitoring.

Deterministic AML-style rules over the transaction set, each producing an
explainable alert with a risk score in [0,1]:

  * THRESHOLD              — a single transaction at/above the reporting threshold.
  * STRUCTURING            — multiple sub-threshold transactions by one party
                             within the velocity window summing above the
                             threshold (classic smurfing signature).
  * VELOCITY               — a party exceeding the max transaction count in the window.
  * HIGH_RISK_JURISDICTION — a transaction touching a high-risk jurisdiction.
  * ROUND_AMOUNT           — a large, suspiciously round-number transaction.

ACM raises alerts only; it never blocks a transaction or files a report.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from typing import Dict, List

from .config import Settings
from .models import MonitoringAlert, MonitoringRule, Transaction


class TransactionMonitor:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._threshold = Decimal(str(settings.reporting_threshold))

    def monitor(self, transactions: List[Transaction]) -> List[MonitoringAlert]:
        alerts: List[MonitoringAlert] = []
        seq = 0

        def _aid() -> str:
            nonlocal seq
            seq += 1
            return f"ALRT-{seq:04d}"

        high_risk = self._settings.high_risk_set
        window = timedelta(minutes=self._settings.velocity_window_minutes)

        by_party: Dict[str, List[Transaction]] = defaultdict(list)
        for txn in transactions:
            by_party[txn.party_id].append(txn)

        # Per-transaction rules.
        for txn in transactions:
            if txn.amount >= self._threshold:
                over = (
                    float(txn.amount / self._threshold) if self._threshold > 0 else 1.0
                )
                alerts.append(
                    MonitoringAlert(
                        alertId=_aid(),
                        rule=MonitoringRule.THRESHOLD,
                        partyId=txn.party_id,
                        riskScore=round(min(1.0, 0.5 + 0.1 * over), 4),
                        detail=f"Transaction {txn.id} amount {txn.amount} {txn.currency} "
                        f"at/above reporting threshold {self._threshold}.",
                        transactionIds=[txn.id],
                    )
                )
            jurisdiction = (txn.counterparty_country or "").upper()
            corridor_parts = {
                p.upper()
                for p in (txn.corridor or "").replace("/", "-").split("-")
                if p
            }
            if jurisdiction in high_risk or (corridor_parts & high_risk):
                touched = (
                    jurisdiction
                    if jurisdiction in high_risk
                    else ",".join(sorted(corridor_parts & high_risk))
                )
                alerts.append(
                    MonitoringAlert(
                        alertId=_aid(),
                        rule=MonitoringRule.HIGH_RISK_JURISDICTION,
                        partyId=txn.party_id,
                        riskScore=0.8,
                        detail=f"Transaction {txn.id} touches high-risk jurisdiction(s): {touched}.",
                        transactionIds=[txn.id],
                    )
                )
            if txn.amount >= self._threshold and txn.amount % Decimal("10000") == 0:
                alerts.append(
                    MonitoringAlert(
                        alertId=_aid(),
                        rule=MonitoringRule.ROUND_AMOUNT,
                        partyId=txn.party_id,
                        riskScore=0.55,
                        detail=f"Transaction {txn.id} is a large round amount ({txn.amount}).",
                        transactionIds=[txn.id],
                    )
                )

        # Per-party windowed rules.
        for party_id, txns in by_party.items():
            txns_sorted = sorted(txns, key=lambda t: t.timestamp)

            # VELOCITY: sliding window over count.
            for i, anchor in enumerate(txns_sorted):
                window_txns = [
                    t
                    for t in txns_sorted[i:]
                    if t.timestamp - anchor.timestamp <= window
                ]
                if len(window_txns) > self._settings.velocity_max_txns:
                    alerts.append(
                        MonitoringAlert(
                            alertId=_aid(),
                            rule=MonitoringRule.VELOCITY,
                            partyId=party_id,
                            riskScore=0.7,
                            detail=f"{len(window_txns)} transactions within "
                            f"{self._settings.velocity_window_minutes}m exceeds max "
                            f"{self._settings.velocity_max_txns}.",
                            transactionIds=[t.id for t in window_txns],
                        )
                    )
                    break  # one velocity alert per party is enough

            # STRUCTURING: sub-threshold transactions summing above threshold in window.
            sub = [
                t
                for t in txns_sorted
                if Decimal("0") < t.amount < self._threshold
                and t.amount >= self._threshold / Decimal("2")
            ]
            if len(sub) >= 2:
                for i, anchor in enumerate(sub):
                    grp = [
                        t for t in sub[i:] if t.timestamp - anchor.timestamp <= window
                    ]
                    total = sum((t.amount for t in grp), Decimal("0"))
                    if len(grp) >= 2 and total >= self._threshold:
                        alerts.append(
                            MonitoringAlert(
                                alertId=_aid(),
                                rule=MonitoringRule.STRUCTURING,
                                partyId=party_id,
                                riskScore=0.9,
                                detail=f"{len(grp)} sub-threshold transactions totalling "
                                f"{total} within {self._settings.velocity_window_minutes}m "
                                "— possible structuring/smurfing.",
                                transactionIds=[t.id for t in grp],
                            )
                        )
                        break

        alerts.sort(key=lambda a: a.risk_score, reverse=True)
        return alerts
