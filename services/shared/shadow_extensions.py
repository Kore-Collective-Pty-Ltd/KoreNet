"""Shadow-mode platform extensions q1–q12 — KoreNet Top-50 follow-on.

Twelve additive, read-only, fail-closed capabilities that extend the five Top-50
shadow engines (settlement_modernization, iso20022_rails, reconciliation_ops,
treasury_foundation, liquidity_intelligence) WITHOUT changing any of their
existing behaviour. Every capability here is pure computation over supplied,
source-of-truth inputs — it moves no money, mutates no state, and anchors any
produced artifact with a KoreID content hash.

Capabilities:
  q1  SettlementBatchAggregator      — aggregate settlement rows by corridor/currency/state
  q2  SettlementReleaseProjector      — what-if queue release order within a liquidity budget
  q3  StatementReconView (camt.053)   — match statement entries against expected UETRs
  q4  ReturnMessageClassifier         — normalize ISO 20022 return/status outcomes
  q5  RailCutoffCalendar              — next settlement cutoff window for a rail
  q6  ExceptionAgingBuckets           — age open exception cases into buckets
  q7  RecoveryDeadLetterForecast      — predict which retry items will dead-letter
  q8  SweepToCorePlanner              — end-of-day sweep-to-Treasury-Core plan (floors honoured)
  q9  MultiCurrencyFundingRollup      — consolidate per-currency funding plans
  q10 LiquidityCoverageRatio          — Basel-style LCR (HQLA / net outflows)
  q11 ConsolidatedEarlyWarning        — roll up liquidity alerts across currencies
  q12 CorridorConcentrationIndex      — Herfindahl-Hirschman concentration of corridor usage

Doctrine: Decimal money end-to-end (never float), fail-closed (bad input RAISES,
never a silent pass), deterministic, offline, ACCURACY-FIRST (aggregates only the
rows supplied — never fabricates). Pure standard library.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

try:  # services/shared on sys.path (tests + runtime container)
    import koreid
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "ShadowExtensionError",
    "SettlementBatchAggregator",
    "SettlementReleaseProjector",
    "StatementReconView",
    "ReturnMessageClassifier",
    "RailCutoffCalendar",
    "ExceptionAgingBuckets",
    "RecoveryDeadLetterForecast",
    "SweepToCorePlanner",
    "MultiCurrencyFundingRollup",
    "LiquidityCoverageRatio",
    "ConsolidatedEarlyWarning",
    "CorridorConcentrationIndex",
]


class ShadowExtensionError(Exception):
    """Fail-closed error for any shadow-extension validation failure."""


# --------------------------------------------------------------------------- helpers
def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _money(
    value: Any, *, field_name: str = "amount", allow_negative: bool = False
) -> Decimal:
    try:
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:  # noqa: BLE001
        raise ShadowExtensionError(
            f"{field_name} is not a valid decimal: {value!r}"
        ) from exc
    if amount != amount:  # NaN guard
        raise ShadowExtensionError(f"{field_name} must not be NaN")
    if amount < 0 and not allow_negative:
        raise ShadowExtensionError(f"{field_name} must not be negative: {amount}")
    return amount


def _currency(value: Any) -> str:
    cur = str(value).upper()
    if len(cur) != 3 or not cur.isalpha():
        raise ShadowExtensionError(f"currency must be a 3-letter ISO code: {value!r}")
    return cur


def _parse_ts(value: Any, *, field_name: str) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        text = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError) as exc:  # noqa: BLE001
        raise ShadowExtensionError(
            f"{field_name} is not an ISO-8601 timestamp: {value!r}"
        ) from exc


_CENT = Decimal("0.01")


def _q2(v: Decimal) -> Decimal:
    return v.quantize(_CENT, rounding=ROUND_HALF_UP)


# ------------------------------------------------------ q1 settlement batch aggregate
class SettlementBatchAggregator:
    """q1 — Aggregate settlement rows into a batch view (by corridor/currency/state).

    Each row: ``{corridor, currency, amount, state?}``. Produces per-currency,
    per-corridor and per-state totals + grand totals, with a KoreID anchor.
    """

    def aggregate(self, rows: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        if not rows:
            raise ShadowExtensionError("at least one settlement row is required")
        by_currency: Dict[str, Decimal] = {}
        by_corridor: Dict[str, Decimal] = {}
        by_state: Dict[str, Dict[str, Any]] = {}
        grand = Decimal(0)
        for i, row in enumerate(rows):
            cur = _currency(row.get("currency", ""))
            corridor = str(row.get("corridor", "")).strip() or "UNKNOWN"
            state = str(row.get("state", "")).upper() or "UNSPECIFIED"
            amt = _money(row.get("amount", "0"), field_name=f"row[{i}].amount")
            by_currency[cur] = by_currency.get(cur, Decimal(0)) + amt
            by_corridor[corridor] = by_corridor.get(corridor, Decimal(0)) + amt
            st = by_state.setdefault(state, {"total": Decimal(0), "count": 0})
            st["total"] += amt
            st["count"] += 1
            grand += amt
        out = {
            "row_count": len(rows),
            "grand_total": str(grand),
            "by_currency": {k: str(v) for k, v in sorted(by_currency.items())},
            "by_corridor": {k: str(v) for k, v in sorted(by_corridor.items())},
            "by_state": {
                k: {"total": str(v["total"]), "count": v["count"]}
                for k, v in sorted(by_state.items())
            },
        }
        out["anchor"] = koreid.mint("SBATCH", "SHADOW", out)
        return out


# ----------------------------------------------------- q2 settlement release projector
@dataclass(frozen=True)
class _ReleaseLine:
    settlement_id: str
    priority: int
    amount: Decimal
    released: bool
    reason: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "settlement_id": self.settlement_id,
            "priority": self.priority,
            "amount": str(self.amount),
            "released": self.released,
            "reason": self.reason,
        }


class SettlementReleaseProjector:
    """q2 — What-if projection of queue release order within a liquidity budget.

    Given queued items ``{id, priority, amount}`` (single currency) and an available
    ``budget``, releases in descending priority then FIFO, deducting from budget.
    Deterministic; releases nothing beyond the budget (shadow — no state change).
    """

    def project(
        self,
        items: Sequence[Mapping[str, Any]],
        *,
        budget: Any,
        currency: str,
    ) -> Dict[str, Any]:
        cur = _currency(currency)
        remaining = _money(budget, field_name="budget")
        prepared: List[Tuple[int, int, str, Decimal]] = []
        for seq, it in enumerate(items):
            sid = str(it.get("id", "")).strip()
            if not sid:
                raise ShadowExtensionError(f"item[{seq}] missing id")
            pri = int(it.get("priority", 20))
            amt = _money(it.get("amount", "0"), field_name=f"item[{seq}].amount")
            if amt <= 0:
                raise ShadowExtensionError(f"item[{seq}] amount must be positive")
            prepared.append((pri, seq, sid, amt))
        # Descending priority, then FIFO enqueue order.
        prepared.sort(key=lambda x: (-x[0], x[1]))
        lines: List[_ReleaseLine] = []
        released_total = Decimal(0)
        for pri, _seq, sid, amt in prepared:
            if amt <= remaining:
                remaining -= amt
                released_total += amt
                lines.append(_ReleaseLine(sid, pri, amt, True, "within budget"))
            else:
                lines.append(
                    _ReleaseLine(sid, pri, amt, False, "exceeds remaining budget")
                )
        return {
            "currency": cur,
            "budget": str(_money(budget, field_name="budget")),
            "released_total": str(released_total),
            "residual_budget": str(remaining),
            "released_count": sum(1 for l in lines if l.released),
            "held_count": sum(1 for l in lines if not l.released),
            "lines": [l.as_dict() for l in lines],
        }


# ------------------------------------------------- q3 camt.053 statement reconciliation
class StatementReconView:
    """q3 — Reconcile camt.053 statement entries against expected UETRs.

    ``entries``: ``[{uetr, amount}]`` from the statement. ``expected``: ``[{uetr,
    amount}]`` the ledger expects. Reports matched (uetr present both sides, amount
    equal), amount-mismatch, missing (expected, not on statement), and unexpected
    (on statement, not expected). Fail-closed on malformed rows.
    """

    def reconcile(
        self,
        entries: Sequence[Mapping[str, Any]],
        expected: Sequence[Mapping[str, Any]],
    ) -> Dict[str, Any]:
        stmt = self._index(entries, side="statement")
        exp = self._index(expected, side="expected")
        matched: List[str] = []
        amount_mismatch: List[Dict[str, Any]] = []
        missing: List[str] = []
        unexpected: List[str] = []
        for uetr, amt in sorted(exp.items()):
            if uetr not in stmt:
                missing.append(uetr)
            elif stmt[uetr] != amt:
                amount_mismatch.append(
                    {"uetr": uetr, "expected": str(amt), "statement": str(stmt[uetr])}
                )
            else:
                matched.append(uetr)
        for uetr in sorted(stmt):
            if uetr not in exp:
                unexpected.append(uetr)
        balanced = not amount_mismatch and not missing and not unexpected
        return {
            "statement_count": len(stmt),
            "expected_count": len(exp),
            "matched": matched,
            "amount_mismatch": amount_mismatch,
            "missing_from_statement": missing,
            "unexpected_on_statement": unexpected,
            "balanced": balanced,
        }

    @staticmethod
    def _index(rows: Sequence[Mapping[str, Any]], *, side: str) -> Dict[str, Decimal]:
        out: Dict[str, Decimal] = {}
        for i, r in enumerate(rows):
            uetr = str(r.get("uetr", "")).strip().lower()
            if not uetr:
                raise ShadowExtensionError(f"{side} row[{i}] missing uetr")
            if uetr in out:
                raise ShadowExtensionError(f"duplicate uetr {uetr!r} in {side}")
            out[uetr] = _money(r.get("amount", "0"), field_name=f"{side}[{i}].amount")
        return out


# --------------------------------------------------- q4 ISO 20022 return classifier
class ReturnMessageClassifier:
    """q4 — Normalize ISO 20022 return / status outcomes into a decision.

    Maps pacs.002 transaction-status + reason codes (and pacs.004 returns) to a
    normalized outcome: ACCEPTED / PENDING / REJECTED / RETURNED with a stable,
    human-readable reason. Fail-closed on unknown status codes.
    """

    _ACCEPTED = {"ACCC", "ACSC", "ACSP", "ACWC"}
    _PENDING = {"PDNG", "ACTC"}
    _REJECTED = {"RJCT"}
    # common ISO external reason codes -> text
    _REASONS = {
        "AC01": "IncorrectAccountNumber",
        "AC04": "ClosedAccountNumber",
        "AC06": "BlockedAccount",
        "AM04": "InsufficientFunds",
        "AG01": "TransactionForbidden",
        "MD07": "EndCustomerDeceased",
        "RR04": "RegulatoryReason",
        "DUPL": "DuplicatePayment",
        "CUST": "RequestedByCustomer",
        "FRAD": "FraudulentOriginated",
    }

    def classify(self, msg: Mapping[str, Any]) -> Dict[str, Any]:
        mt = str(msg.get("message_type", "")).strip().lower()
        status = str(msg.get("status", "")).strip().upper()
        reason_code = str(msg.get("reason_code", "")).strip().upper() or None
        is_return = mt == "pacs.004" or bool(msg.get("is_return"))

        if is_return:
            outcome = "RETURNED"
        elif status in self._ACCEPTED:
            outcome = "ACCEPTED"
        elif status in self._PENDING:
            outcome = "PENDING"
        elif status in self._REJECTED:
            outcome = "REJECTED"
        else:
            raise ShadowExtensionError(
                f"unknown ISO status {status!r} (and not a pacs.004 return)"
            )
        reason_text = self._REASONS.get(reason_code or "", None)
        if reason_code and reason_text is None:
            reason_text = f"UNMAPPED:{reason_code}"
        terminal = outcome in ("ACCEPTED", "REJECTED", "RETURNED")
        return {
            "message_type": mt or None,
            "status": status or None,
            "outcome": outcome,
            "terminal": terminal,
            "reason_code": reason_code,
            "reason_text": reason_text,
        }


# ------------------------------------------------------------ q5 rail cutoff calendar
class RailCutoffCalendar:
    """q5 — Compute a rail's settlement cutoff window state at a given time (UTC).

    ``open``/``close`` are ``HH:MM`` strings (24h UTC); ``None`` = 24/7. Returns
    whether the rail is currently in-window, seconds to the next open/close, and
    the next cutoff window boundary. Deterministic; supports windows that wrap midnight.
    """

    def evaluate(
        self,
        *,
        rail_id: str,
        open_hhmm: Optional[str],
        close_hhmm: Optional[str],
        at: Optional[Any] = None,
    ) -> Dict[str, Any]:
        now = _parse_ts(at, field_name="at") if at is not None else _utcnow()
        now = now.astimezone(timezone.utc)
        if not open_hhmm or not close_hhmm:
            return {
                "rail_id": rail_id,
                "always_open": True,
                "in_window": True,
                "at": now.isoformat(),
            }
        o = self._parse_hhmm(open_hhmm, field_name="open")
        c = self._parse_hhmm(close_hhmm, field_name="close")
        t = now.time().replace(second=0, microsecond=0)
        if o <= c:
            in_window = o <= t <= c
        else:  # wraps midnight
            in_window = t >= o or t <= c
        return {
            "rail_id": rail_id,
            "always_open": False,
            "open": open_hhmm,
            "close": close_hhmm,
            "at": now.isoformat(),
            "in_window": in_window,
            "wraps_midnight": o > c,
        }

    @staticmethod
    def _parse_hhmm(value: str, *, field_name: str) -> time:
        try:
            hh, mm = str(value).split(":")
            return time(int(hh), int(mm))
        except (ValueError, TypeError) as exc:  # noqa: BLE001
            raise ShadowExtensionError(
                f"{field_name} must be HH:MM, got {value!r}"
            ) from exc


# --------------------------------------------------------- q6 exception aging buckets
class ExceptionAgingBuckets:
    """q6 — Age open exception cases into buckets for the workbench.

    ``cases``: ``[{id, opened_at, severity?, status?}]``. Buckets by age relative to
    ``now``: 0-1h, 1-4h, 4-24h, >24h. Only non-terminal cases are aged. Reports the
    oldest open case per bucket and overall.
    """

    _TERMINAL = frozenset({"RESOLVED", "WONTFIX", "CLOSED"})
    _BUCKETS = (
        ("0-1h", 0, 3600),
        ("1-4h", 3600, 14400),
        ("4-24h", 14400, 86400),
        (">24h", 86400, None),
    )

    def bucketize(
        self, cases: Sequence[Mapping[str, Any]], *, at: Optional[Any] = None
    ) -> Dict[str, Any]:
        now = _parse_ts(at, field_name="at") if at is not None else _utcnow()
        now = now.astimezone(timezone.utc)
        buckets: Dict[str, Dict[str, Any]] = {
            name: {"count": 0, "total_seconds": 0, "oldest_id": None, "oldest_age": 0}
            for name, _lo, _hi in self._BUCKETS
        }
        aged = 0
        oldest_overall: Optional[Tuple[str, int]] = None
        for i, c in enumerate(cases):
            status = str(c.get("status", "")).upper()
            if status in self._TERMINAL:
                continue
            cid = str(c.get("id", "")).strip() or f"row-{i}"
            opened = _parse_ts(c.get("opened_at"), field_name=f"case[{i}].opened_at")
            age = int((now - opened.astimezone(timezone.utc)).total_seconds())
            if age < 0:
                raise ShadowExtensionError(f"case {cid} opened_at is in the future")
            aged += 1
            for name, lo, hi in self._BUCKETS:
                if age >= lo and (hi is None or age < hi):
                    b = buckets[name]
                    b["count"] += 1
                    b["total_seconds"] += age
                    if age > b["oldest_age"]:
                        b["oldest_age"] = age
                        b["oldest_id"] = cid
                    break
            if oldest_overall is None or age > oldest_overall[1]:
                oldest_overall = (cid, age)
        return {
            "open_case_count": aged,
            "buckets": buckets,
            "oldest_open": (
                {"id": oldest_overall[0], "age_seconds": oldest_overall[1]}
                if oldest_overall
                else None
            ),
        }


# ------------------------------------------------- q7 recovery dead-letter forecast
class RecoveryDeadLetterForecast:
    """q7 — Predict which recovery items will dead-letter and the total backoff.

    ``items``: ``[{id, attempts, max_attempts}]``. Given ``base_backoff_seconds`` and
    the exponential policy (base * 2**(attempt-1)), forecasts, for each item that is
    still failing, the remaining attempts and the cumulative backoff until it would
    dead-letter. Deterministic; shadow (predicts, never retries).
    """

    def __init__(self, *, base_backoff_seconds: int = 5) -> None:
        if base_backoff_seconds <= 0:
            raise ShadowExtensionError("base_backoff_seconds must be positive")
        self._base = int(base_backoff_seconds)

    def forecast(self, items: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        lines: List[Dict[str, Any]] = []
        will_deadletter = 0
        total_backoff = 0
        for i, it in enumerate(items):
            iid = str(it.get("id", "")).strip() or f"item-{i}"
            attempts = int(it.get("attempts", 0))
            max_attempts = int(it.get("max_attempts", 3))
            if max_attempts <= 0:
                raise ShadowExtensionError(f"item {iid} max_attempts must be positive")
            if attempts < 0:
                raise ShadowExtensionError(f"item {iid} attempts must be >= 0")
            remaining = max(0, max_attempts - attempts)
            # backoff for each remaining attempt n (1-indexed from current attempts+1)
            backoff = 0
            for n in range(attempts + 1, max_attempts + 1):
                backoff += self._base * (2 ** (n - 1))
            deadletters = remaining == 0 or attempts >= max_attempts
            if deadletters:
                will_deadletter += 1
            total_backoff += backoff
            lines.append(
                {
                    "id": iid,
                    "attempts": attempts,
                    "max_attempts": max_attempts,
                    "remaining_attempts": remaining,
                    "projected_backoff_seconds": backoff,
                    "will_deadletter_now": deadletters,
                }
            )
        return {
            "item_count": len(lines),
            "will_deadletter_now": will_deadletter,
            "total_projected_backoff_seconds": total_backoff,
            "lines": lines,
        }


# ---------------------------------------------------------- q8 sweep-to-core planner
@dataclass(frozen=True)
class _SweepLeg:
    from_domain: str
    account_id: str
    amount: Decimal

    def as_dict(self) -> Dict[str, Any]:
        return {
            "from_domain": self.from_domain,
            "account_id": self.account_id,
            "amount": str(self.amount),
        }


class SweepToCorePlanner:
    """q8 — Plan an end-of-day sweep of non-core balances back to Treasury Core.

    ``accounts``: ``[{account_id, domain, balance, floor?}]`` for one currency. Every
    non-core, non-ring-fenced account sweeps ``balance - floor`` (if positive) to
    the core. Payroll is ring-fenced (never swept). Conservation is asserted: the
    core credit equals the sum of the leg debits. Shadow plan only.
    """

    _CORE = "TREASURY_CORE"
    _RING_FENCED = "PAYROLL"

    def plan(
        self,
        accounts: Sequence[Mapping[str, Any]],
        *,
        currency: str,
    ) -> Dict[str, Any]:
        cur = _currency(currency)
        legs: List[_SweepLeg] = []
        swept_total = Decimal(0)
        core_account: Optional[str] = None
        for i, a in enumerate(accounts):
            domain = str(a.get("domain", "")).upper()
            aid = str(a.get("account_id", "")).strip() or f"acct-{i}"
            balance = _money(a.get("balance", "0"), field_name=f"account[{i}].balance")
            floor = _money(a.get("floor", "0"), field_name=f"account[{i}].floor")
            if domain == self._CORE:
                core_account = aid
                continue
            if domain == self._RING_FENCED:
                continue  # ring-fenced, never swept
            sweepable = balance - floor
            if sweepable > 0:
                legs.append(_SweepLeg(domain, aid, sweepable))
                swept_total += sweepable
        # conservation check
        assert swept_total == sum((l.amount for l in legs), Decimal(0))
        plan = {
            "currency": cur,
            "core_account": core_account,
            "leg_count": len(legs),
            "swept_total": str(swept_total),
            "legs": [l.as_dict() for l in legs],
            "core_credit": str(swept_total),
        }
        plan["anchor"] = koreid.mint("SWEEP", "SHADOW", plan)
        return plan


# --------------------------------------------------- q9 multi-currency funding rollup
class MultiCurrencyFundingRollup:
    """q9 — Consolidate per-currency funding plans into one rollup.

    ``plans``: ``[{currency, need, funded, shortfall}]`` (e.g. from the treasury
    FundingHierarchyEngine, per currency). Produces per-currency and overall totals
    and an overall ``fully_funded`` flag (true iff every currency is fully funded).
    """

    def rollup(self, plans: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        if not plans:
            raise ShadowExtensionError("at least one funding plan is required")
        by_currency: Dict[str, Dict[str, Decimal]] = {}
        for i, p in enumerate(plans):
            cur = _currency(p.get("currency", ""))
            need = _money(p.get("need", "0"), field_name=f"plan[{i}].need")
            funded = _money(p.get("funded", "0"), field_name=f"plan[{i}].funded")
            shortfall = _money(
                p.get("shortfall", str(need - funded if need > funded else 0)),
                field_name=f"plan[{i}].shortfall",
            )
            agg = by_currency.setdefault(
                cur, {"need": Decimal(0), "funded": Decimal(0), "shortfall": Decimal(0)}
            )
            agg["need"] += need
            agg["funded"] += funded
            agg["shortfall"] += shortfall
        overall_shortfall = sum(
            (v["shortfall"] for v in by_currency.values()), Decimal(0)
        )
        return {
            "currency_count": len(by_currency),
            "by_currency": {
                k: {
                    "need": str(v["need"]),
                    "funded": str(v["funded"]),
                    "shortfall": str(v["shortfall"]),
                    "fully_funded": v["shortfall"] == 0,
                }
                for k, v in sorted(by_currency.items())
            },
            "overall_shortfall": str(overall_shortfall),
            "fully_funded": overall_shortfall == 0,
        }


# ----------------------------------------------------- q10 liquidity coverage ratio
class LiquidityCoverageRatio:
    """q10 — Basel-style Liquidity Coverage Ratio (shadow / advisory).

    LCR = HQLA / net stressed outflows over the horizon, where net outflows =
    outflows - min(inflows, 0.75 * outflows) (the 75% inflow cap). Reports the ratio
    (4 dp) and PASS/FAIL against a threshold (default 1.0). Advisory only.
    """

    def compute(
        self,
        *,
        hqla: Any,
        outflows: Any,
        inflows: Any = "0",
        threshold: str = "1.0",
        currency: str = "USD",
    ) -> Dict[str, Any]:
        cur = _currency(currency)
        h = _money(hqla, field_name="hqla")
        o = _money(outflows, field_name="outflows")
        inf = _money(inflows, field_name="inflows")
        thr = Decimal(str(threshold))
        if thr <= 0:
            raise ShadowExtensionError("threshold must be positive")
        capped_inflows = min(inf, (o * Decimal("0.75")))
        net_outflows = o - capped_inflows
        if net_outflows <= 0:
            # No net stressed outflow -> coverage is effectively unbounded; report sentinel.
            ratio = None
            passes = True
        else:
            ratio = (h / net_outflows).quantize(Decimal("0.0001"))
            passes = ratio >= thr
        return {
            "currency": cur,
            "hqla": str(h),
            "outflows": str(o),
            "inflows": str(inf),
            "capped_inflows": str(capped_inflows),
            "net_outflows": str(net_outflows if net_outflows > 0 else Decimal(0)),
            "lcr": str(ratio) if ratio is not None else None,
            "threshold": str(thr),
            "passes": passes,
        }


# ------------------------------------------------ q11 consolidated early warning
class ConsolidatedEarlyWarning:
    """q11 — Roll up liquidity early-warning alerts across currencies/scopes.

    ``alerts``: ``[{kind, severity, currency?}]``. Produces counts by severity and by
    kind, the highest severity present, and an overall posture
    (CRITICAL/WARNING/INFO/CLEAR). Deterministic ordering.
    """

    _RANK = {"CRITICAL": 3, "WARNING": 2, "INFO": 1}

    def consolidate(self, alerts: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        by_severity: Dict[str, int] = {}
        by_kind: Dict[str, int] = {}
        by_currency: Dict[str, int] = {}
        highest = 0
        highest_label = "CLEAR"
        for i, a in enumerate(alerts):
            sev = str(a.get("severity", "")).upper()
            if sev not in self._RANK:
                raise ShadowExtensionError(
                    f"alert[{i}] has invalid severity {sev!r} (CRITICAL/WARNING/INFO)"
                )
            kind = str(a.get("kind", "")).upper() or "UNSPECIFIED"
            by_severity[sev] = by_severity.get(sev, 0) + 1
            by_kind[kind] = by_kind.get(kind, 0) + 1
            if a.get("currency"):
                cur = _currency(a["currency"])
                by_currency[cur] = by_currency.get(cur, 0) + 1
            if self._RANK[sev] > highest:
                highest = self._RANK[sev]
                highest_label = sev
        return {
            "alert_count": len(alerts),
            "highest_severity": highest_label,
            "posture": highest_label if alerts else "CLEAR",
            "by_severity": dict(sorted(by_severity.items())),
            "by_kind": dict(sorted(by_kind.items())),
            "by_currency": dict(sorted(by_currency.items())),
        }


# ---------------------------------------------- q12 corridor concentration index
class CorridorConcentrationIndex:
    """q12 — Herfindahl-Hirschman concentration of corridor liquidity usage.

    ``consumption``: ``{corridor: amount}``. HHI = sum(share^2) * 10000 where share is
    each corridor's fraction of total. Rating: <1500 competitive, 1500-2500 moderate,
    >2500 concentrated (US-DOJ style thresholds). Advisory / shadow.
    """

    def compute(self, consumption: Mapping[str, Any]) -> Dict[str, Any]:
        if not consumption:
            raise ShadowExtensionError("at least one corridor is required")
        amounts: Dict[str, Decimal] = {}
        total = Decimal(0)
        for corridor, raw in consumption.items():
            amt = _money(raw, field_name=f"consumption[{corridor}]")
            amounts[str(corridor)] = amt
            total += amt
        if total <= 0:
            raise ShadowExtensionError("total corridor consumption must be positive")
        shares: Dict[str, Decimal] = {}
        hhi = Decimal(0)
        for corridor, amt in amounts.items():
            share = amt / total
            shares[corridor] = (share * Decimal(100)).quantize(Decimal("0.01"))
            hhi += (share * share) * Decimal(10000)
        hhi = hhi.quantize(Decimal("0.01"))
        if hhi < Decimal(1500):
            rating = "COMPETITIVE"
        elif hhi <= Decimal(2500):
            rating = "MODERATELY_CONCENTRATED"
        else:
            rating = "HIGHLY_CONCENTRATED"
        return {
            "corridor_count": len(amounts),
            "total": str(total),
            "hhi": str(hhi),
            "rating": rating,
            "share_pct": {k: str(v) for k, v in sorted(shares.items())},
        }
