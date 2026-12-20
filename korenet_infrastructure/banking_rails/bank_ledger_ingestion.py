"""Bank ledger & settlement event ingestion — all banks, globally, in parallel.

Every bank connector in the fleet (``RailDispatcher._connectors``) can ingest a
normalised bank statement (camt.053 / MT950 equivalent) and emit the canonical
settlement-observability events onto the ``banking-rail-events`` topic:

    * ``StatementIngested``      — one per statement
    * ``BankCreditObserved``     — one per credit entry
    * ``BankDebitObserved``      — one per debit entry

These feed the existing reconciliation pipeline (ReconciliationMatched /
ReconciliationMismatch). Ingestion is **observability only** — it never mutates
ledger or settlement state.

Doctrine enforced here:
    * Exact decimal arithmetic (``Decimal`` + ``ROUND_HALF_UP``) — never float.
    * FAIL CLOSED on a statement balance mismatch — never auto-correct money.
    * Fail-gated publish — a publish failure is logged + surfaced, never silently
      swallowed (mirrors the connectors' ``event_bus_singleton`` FAIL-GATE pattern).
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Callable, Mapping, Sequence

logger = logging.getLogger("korenet.banking_rails.ledger_ingestion")

BANKING_RAIL_EVENTS_TOPIC = "banking-rail-events"

# Per-bank agent intake endpoints — JSON map of BIC -> POST url
# (``BANK_AGENT_INTAKE_URLS``). When a BIC is mapped, each observed statement
# entry is forwarded to that bank's agent-node ledger-event intake, which
# canonicalises it into the shadow ledger, feeds the ledger-sync worker, and
# invokes the inward-confirmation callback. Unmapped banks only publish events.
try:
    BANK_AGENT_INTAKE_URLS: dict[str, str] = json.loads(
        os.environ.get("BANK_AGENT_INTAKE_URLS", "") or "{}"
    )
except json.JSONDecodeError:
    BANK_AGENT_INTAKE_URLS = {}

# Optional BIC -> canonical bankId overrides (``BANK_ID_BY_BIC`` JSON map).
# bankId is stamped on every published + forwarded payload so consumers can
# scope-match without parsing names. Resolution order: env map -> ledger-sync
# profile -> BIC itself (always unique, always bank-issued — never anonymous).
try:
    BANK_ID_BY_BIC: dict[str, str] = {
        k.upper(): v
        for k, v in json.loads(os.environ.get("BANK_ID_BY_BIC", "") or "{}").items()
    }
except json.JSONDecodeError:
    BANK_ID_BY_BIC = {}


def _resolve_bank_id(bic: str) -> str:
    bic_key = (bic or "").upper()
    override = BANK_ID_BY_BIC.get(bic_key)
    if override:
        return override
    try:
        from .bank_profiles import profile_for

        return profile_for(bic_key).bank_id
    except Exception:  # noqa: BLE001 - unprofiled banks fall back to the BIC
        return bic_key

# Two-decimal money quantum (minor units). Instruments requiring more precision
# must raise rather than silently truncate.
_CENTS = Decimal("0.01")


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _money(value: Any) -> Decimal:
    """Coerce to an exact 2dp Decimal, raising on anything lossy.

    Accepts str / int / Decimal. Rejects float to avoid IEEE-754 drift entering
    the ledger ingestion path.
    """
    if isinstance(value, float):
        raise TypeError("monetary values must not be float; pass str/Decimal")
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"invalid monetary value: {value!r}") from exc
    quantised = dec.quantize(_CENTS, rounding=ROUND_HALF_UP)
    if quantised != dec:
        raise ValueError(
            f"monetary value {value!r} exceeds 2dp precision; refusing to truncate"
        )
    return quantised


@dataclass(frozen=True, slots=True)
class LedgerEntry:
    """A single statement line (one credit or debit booking)."""

    entry_ref: str
    side: str  # "CREDIT" or "DEBIT"
    amount: Decimal
    currency: str
    value_date: str
    counterparty: str = ""
    remittance: str = ""
    uetr: str | None = None

    def __post_init__(self) -> None:
        side = self.side.upper()
        if side not in ("CREDIT", "DEBIT"):
            raise ValueError(f"entry side must be CREDIT or DEBIT, got {self.side!r}")
        object.__setattr__(self, "side", side)
        object.__setattr__(self, "amount", _money(self.amount))
        if self.amount <= Decimal("0"):
            raise ValueError(f"entry amount must be positive: {self.amount}")
        if len(self.currency) != 3:
            raise ValueError(f"currency must be ISO-4217 alpha-3: {self.currency!r}")
        object.__setattr__(self, "currency", self.currency.upper())

    @property
    def is_credit(self) -> bool:
        return self.side == "CREDIT"


@dataclass(frozen=True, slots=True)
class BankStatement:
    """A normalised bank statement for one account over one period."""

    statement_id: str
    account: str
    currency: str
    opening_balance: Decimal
    closing_balance: Decimal
    entries: Sequence[LedgerEntry]
    as_of: str = field(default_factory=_utcnow_iso)

    def __post_init__(self) -> None:
        object.__setattr__(self, "opening_balance", _money(self.opening_balance))
        object.__setattr__(self, "closing_balance", _money(self.closing_balance))
        object.__setattr__(self, "currency", self.currency.upper())
        object.__setattr__(self, "entries", tuple(self.entries))

    def credit_total(self) -> Decimal:
        return sum((e.amount for e in self.entries if e.is_credit), Decimal("0.00"))

    def debit_total(self) -> Decimal:
        return sum((e.amount for e in self.entries if not e.is_credit), Decimal("0.00"))

    def expected_closing(self) -> Decimal:
        return (
            self.opening_balance + self.credit_total() - self.debit_total()
        ).quantize(_CENTS, rounding=ROUND_HALF_UP)

    def is_balanced(self) -> bool:
        """Exact balance check: opening + credits - debits == closing."""
        return self.expected_closing() == self.closing_balance


def _money_str(value: Any) -> str:
    """Render a JSON amount as an exact decimal string (never float repr drift)."""
    if isinstance(value, float):
        # JSON numbers parse as float; convert via Decimal(str(...)) which is the
        # shortest round-trippable representation, then to a plain decimal string.
        return format(Decimal(str(value)), "f")
    return str(value).strip()


def _pick(d: Mapping[str, Any], *keys: str) -> Any:
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return None


def _extract_balance(body: Mapping[str, Any], keys: tuple[str, ...]) -> Any:
    """Pull a balance amount from a top-level field or a camt-style balances[]."""
    val = _pick(body, *keys)
    if val is not None and not isinstance(val, list):
        if isinstance(val, Mapping):
            return _pick(val, "amount", "value")
        return val
    balances = body.get("balances")
    if not isinstance(balances, list):
        # FNB-issued shape: "balance" is itself the camt-style list.
        balances = body.get("balance")
    if isinstance(balances, list):
        # Heuristic: OPBD/PRCD == opening, CLBD/CLAV == closing.
        opening_codes = {"OPBD", "PRCD", "OPENING"}
        closing_codes = {"CLBD", "CLAV", "CLOSING", "ITBD"}
        want_opening = any(k.lower().startswith("open") for k in keys)
        for bal in balances:
            if not isinstance(bal, Mapping):
                continue
            code = str(
                _pick(bal, "typeCode", "type", "code", "creditLine") or ""
            ).upper()
            amt = _pick(bal, "amountValue", "amount", "value")
            if isinstance(amt, Mapping):
                amt = _pick(amt, "amount", "value")
            if want_opening and code in opening_codes:
                return amt
            if not want_opening and code in closing_codes:
                return amt
    return None


def statement_from_api(
    account: str,
    body: Any,
    *,
    default_currency: str = "ZAR",
    statement_id: str | None = None,
) -> "BankStatement":
    """Map an Open Banking / camt.053-style statement JSON to a BankStatement.

    Defensive across common field-name variants (FNB Open Banking, Capitec, and
    generic camt.053). Raises ``ValueError`` on a body that cannot yield the
    required opening/closing balances or a parseable entry list (fail-closed —
    a malformed statement is never silently turned into an empty one).
    """
    if isinstance(body, (bytes, bytearray)):
        body = body.decode("utf-8", "replace")
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError(f"statement body is not valid JSON: {exc}") from exc
    if not isinstance(body, Mapping):
        raise ValueError("statement body must be a JSON object")

    # Some gateways wrap the statement in an envelope
    # (FNB: {"groupHeader": ..., "statement": {...}}).
    inner = body.get("statement")
    if isinstance(inner, Mapping):
        body = inner

    currency = str(_pick(body, "currency", "ccy") or default_currency).upper()
    opening = _extract_balance(
        body, ("openingBalance", "opening_balance", "openingAvailableBalance")
    )
    closing = _extract_balance(
        body,
        (
            "closingBalance",
            "closing_balance",
            "closingAvailableBalance",
            "availableBalance",
            "balance",
        ),
    )
    if opening is None or closing is None:
        raise ValueError("statement missing opening/closing balance")

    raw_entries = (
        _pick(
            body, "transactions", "entries", "entry", "statementEntries", "Ntry", "transaction"
        )
        or []
    )
    if not isinstance(raw_entries, list):
        raise ValueError("statement entries must be a list")

    entries: list[LedgerEntry] = []
    for i, t in enumerate(raw_entries):
        if not isinstance(t, Mapping):
            continue
        amount = _pick(
            t, "amount", "amountValue", "value", "Amt", "amt", "TransactionAmount"
        )
        if isinstance(amount, Mapping):
            ccy = _pick(amount, "currency", "ccy", "Currency")
            amount = _pick(amount, "amount", "amountValue", "value", "Amount")
        else:
            ccy = _pick(t, "currency", "amountCurrency", "ccy", "Currency")
        if amount is None:
            continue
        ind = str(
            _pick(
                t,
                "creditDebitIndicator",
                "CreditDebitIndicator",
                "CdtDbtInd",
                "side",
                "type",
                "direction",
                "transactionType",
            )
            or ""
        ).upper()
        side = "CREDIT" if ind in ("CRDT", "CREDIT", "C", "CR", "INFLOW") else "DEBIT"
        value_date = str(
            _pick(
                t,
                "valueDate",
                "value_date",
                "bookingDate",
                "BookingDateTime",
                "ValueDateTime",
                "ValDt",
                "date",
            )
            or ""
        )
        entries.append(
            LedgerEntry(
                entry_ref=str(
                    _pick(
                        t,
                        "servicerReference",
                        "reference",
                        "entryRef",
                        "id",
                        "AcctSvcrRef",
                        "ref",
                        "TransactionReference",
                        "TransactionId",
                    )
                    or f"ENTRY-{i}"
                ),
                side=side,
                amount=_money_str(amount),
                currency=str(ccy or currency).upper(),
                value_date=value_date,
                counterparty=str(
                    _pick(
                        t,
                        "counterparty",
                        "creditorName",
                        "debtorName",
                        "payee",
                        "MerchantName",
                    )
                    or ""
                ),
                remittance=str(
                    _pick(
                        t,
                        "remittance",
                        "description",
                        "narrative",
                        "RmtInf",
                        "TransactionInformation",
                    )
                    or ""
                ),
                uetr=_pick(t, "uetr", "UETR", "endToEndId"),
            )
        )

    return BankStatement(
        statement_id=statement_id
        or str(
            _pick(body, "statementId", "id")
            # Deterministic fallback: the same statement content must produce
            # the same id on every pull — downstream agent intakes hash it into
            # the canonical identity, so a random uuid4 here fabricates a
            # REFERENCE_MISMATCH conflict on every redelivery.
            or "STMT-%s-%s"
            % (
                account,
                hashlib.sha256(
                    json.dumps(
                        {
                            "account": account,
                            "opening": opening,
                            "closing": closing,
                            "entries": [
                                (e.entry_ref, e.side, e.amount, e.value_date)
                                for e in entries
                            ],
                        },
                        sort_keys=True,
                        default=str,
                    ).encode("utf-8")
                ).hexdigest()[:8],
            )
        ),
        account=account,
        currency=currency,
        opening_balance=_money_str(opening),
        closing_balance=_money_str(closing),
        entries=entries,
    )


@dataclass(frozen=True, slots=True)
class IngestionResult:
    bank_name: str
    bic: str
    statement_id: str
    entries_ingested: int
    credits: int
    debits: int
    balanced: bool
    correlation_id: str
    error: str | None = None
    entries_forwarded: int = 0

    @property
    def ok(self) -> bool:
        return self.error is None


# A publish callable: (topic, payload) -> None. Defaults to the EventBus singleton.
PublishFn = Callable[[str, Mapping[str, Any]], None]


def _default_publish(topic: str, payload: Mapping[str, Any]) -> None:
    from korenet_infrastructure.middleware.event_bus_singleton import get_event_bus

    bus = get_event_bus()
    if bus is None:
        raise RuntimeError("Statement event publisher is unavailable")
    acknowledgement = bus.publish(topic, dict(payload))
    if not isinstance(acknowledgement, dict) or acknowledgement.get("status") != "OK":
        raise RuntimeError("Statement event publication was not acknowledged")


def _forward_to_bank_agent(
    url: str, payload: Mapping[str, Any], correlation_id: str
) -> bool:
    """POST a raw bank-observed entry to a bank agent's ledger-event intake.

    The agent canonicalises the event into its shadow ledger, feeds the
    ledger-sync worker, and invokes the inward-confirmation callback. Returns
    False on refusal or transport failure — never raises; the caller reports.
    """
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode(
        "utf-8"
    )
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Correlation-Id": correlation_id,
        },
    )
    try:
        # 60s, not the usual 10: the agent node persists + publishes, then
        # synchronously awaits its inward-confirmation and RTN callbacks before
        # returning 202. A short timeout makes the puller misreport stored
        # events as failed (idempotency_key dedup makes the retry safe anyway).
        with urllib.request.urlopen(request, timeout=60) as resp:
            if not 200 <= resp.status < 300:
                logger.warning(
                    "bank-agent forward refused | url=%s status=%s corr=%s",
                    url,
                    resp.status,
                    correlation_id,
                )
                return False
            return True
    except urllib.error.HTTPError as exc:
        if exc.code == 409:
            # Intake dedupe: the entry's deterministic identity already exists
            # in the agent shadow ledger. The observation is stored — this is
            # idempotent success, not a failure.
            logger.info(
                "bank-agent forward dedupe | url=%s status=409 corr=%s",
                url,
                correlation_id,
            )
            return True
        logger.warning(
            "bank-agent forward refused | url=%s status=%s corr=%s",
            url,
            exc.code,
            correlation_id,
        )
        return False
    except Exception as exc:  # noqa: BLE001 - transport failure reported, not raised
        logger.warning(
            "bank-agent forward failed | url=%s error=%s corr=%s",
            url,
            exc,
            correlation_id,
        )
        return False


class BankLedgerIngestor:
    """Ingests a :class:`BankStatement` for a given bank and emits events.

    The connector is used only for its identity (``bank_name`` / ``bic``); no
    payment or state-changing method is invoked.
    """

    def __init__(self, publish: PublishFn | None = None) -> None:
        self._publish = publish or _default_publish

    def ingest(
        self,
        *,
        bank_name: str,
        bic: str,
        statement: BankStatement,
        correlation_id: str | None = None,
    ) -> IngestionResult:
        correlation_id = correlation_id or str(uuid.uuid4())
        bank_id = _resolve_bank_id(bic)

        # FAIL CLOSED on a balance mismatch — never ingest an unbalanced ledger.
        if not statement.is_balanced():
            error = (
                f"statement {statement.statement_id} unbalanced: expected closing "
                f"{statement.expected_closing()} != stated {statement.closing_balance}"
            )
            logger.error("FAIL-CLOSED [ledger-ingest] %s | bic=%s", error, bic)
            self._safe_publish(
                BANKING_RAIL_EVENTS_TOPIC,
                {
                    "eventType": "ReconciliationMismatch",
                    "bankId": bank_id,
                    "bic": bic,
                    "bankName": bank_name,
                    "statementId": statement.statement_id,
                    "reason": "STATEMENT_UNBALANCED",
                    "expectedClosing": str(statement.expected_closing()),
                    "statedClosing": str(statement.closing_balance),
                    "correlationId": correlation_id,
                    "severity": "HIGH",
                    "source": "bank-ledger-ingestion",
                    "timestamp": _utcnow_iso(),
                },
            )
            return IngestionResult(
                bank_name=bank_name,
                bic=bic,
                statement_id=statement.statement_id,
                entries_ingested=0,
                credits=0,
                debits=0,
                balanced=False,
                correlation_id=correlation_id,
                error=error,
            )

        credits = debits = forwarded = 0
        agent_url = BANK_AGENT_INTAKE_URLS.get(bic)
        # correlation_id carries a ":BIC" tag for per-bank log tracing; agent
        # intakes persist it in a uuid-typed column, so the forward header
        # carries a uuid5. The canonical hash covers the body's correlationId
        # and eventTimestamp, so both must be deterministic per entry — the
        # same bank event must produce the same canonical on every pull or the
        # intake reports a false IDENTITY_CONFLICT.
        agent_correlation_id = str(uuid.uuid5(uuid.NAMESPACE_URL, correlation_id))
        for entry in statement.entries:
            event_type = (
                "BankCreditObserved" if entry.is_credit else "BankDebitObserved"
            )
            if entry.is_credit:
                credits += 1
            else:
                debits += 1
            self._safe_publish(
                BANKING_RAIL_EVENTS_TOPIC,
                {
                    "eventType": event_type,
                    "bankId": bank_id,
                    "bic": bic,
                    "bankName": bank_name,
                    "statementId": statement.statement_id,
                    "account": statement.account,
                    "entryRef": entry.entry_ref,
                    "amount": str(entry.amount),
                    "currency": entry.currency,
                    "valueDate": entry.value_date,
                    "counterparty": entry.counterparty,
                    "uetr": entry.uetr,
                    "correlationId": correlation_id,
                    "severity": "LOW",
                    "source": "bank-ledger-ingestion",
                    "timestamp": _utcnow_iso(),
                },
            )
            if agent_url and not _forward_to_bank_agent(
                agent_url,
                {
                    "direction": "CREDIT" if entry.is_credit else "DEBIT",
                    "accountId": statement.account,
                    "amount": str(entry.amount),
                    "currency": entry.currency,
                    "valueDate": entry.value_date,
                    "bankTransactionId": entry.entry_ref,
                    "endToEndId": entry.uetr,
                    "uetr": entry.uetr,
                    "externalReference": statement.statement_id,
                    "bankState": "BOOK",
                    "bankBic": bic,
                    "bankId": bank_id,
                    # Deterministic per-entry values — the intake hashes these
                    # into the canonical identity. A fresh uuid/timestamp each
                    # pull turns a benign redelivery into an identity conflict.
                    "eventTimestamp": (
                        f"{entry.value_date}T00:00:00Z"
                        if entry.value_date
                        else _utcnow_iso()
                    ),
                    "correlationId": str(
                        uuid.uuid5(
                            uuid.NAMESPACE_URL,
                            f"{bic}|{statement.account}|{entry.entry_ref}"
                            f"|{entry.side}|{entry.amount}|{entry.value_date}",
                        )
                    ),
                    "runCorrelationId": agent_correlation_id,
                },
                agent_correlation_id,
            ):
                self._safe_publish(
                    BANKING_RAIL_EVENTS_TOPIC,
                    {
                        "eventType": "BankAgentForwardFailed",
                        "bankId": bank_id,
                        "bic": bic,
                        "bankName": bank_name,
                        "statementId": statement.statement_id,
                        "entryRef": entry.entry_ref,
                        "reason": "AGENT_LEDGER_EVENT_INTAKE_REFUSED",
                        "correlationId": correlation_id,
                        "severity": "HIGH",
                        "source": "bank-ledger-ingestion",
                        "timestamp": _utcnow_iso(),
                    },
                )
            elif agent_url:
                forwarded += 1

        # Statement-level summary event last (after entries are observed).
        self._safe_publish(
            BANKING_RAIL_EVENTS_TOPIC,
            {
                "eventType": "StatementIngested",
                "bankId": bank_id,
                "bic": bic,
                "bankName": bank_name,
                "statementId": statement.statement_id,
                "account": statement.account,
                "currency": statement.currency,
                "openingBalance": str(statement.opening_balance),
                "closingBalance": str(statement.closing_balance),
                "creditTotal": str(statement.credit_total()),
                "debitTotal": str(statement.debit_total()),
                "entryCount": len(statement.entries),
                "correlationId": correlation_id,
                "severity": "LOW",
                "source": "bank-ledger-ingestion",
                "timestamp": _utcnow_iso(),
            },
        )

        logger.info(
            "ledger ingested | bank=%s bic=%s statement=%s entries=%d (C%d/D%d) agentFwd=%d corr=%s",
            bank_name,
            bic,
            statement.statement_id,
            len(statement.entries),
            credits,
            debits,
            forwarded,
            correlation_id,
        )
        return IngestionResult(
            bank_name=bank_name,
            bic=bic,
            statement_id=statement.statement_id,
            entries_ingested=len(statement.entries),
            credits=credits,
            debits=debits,
            balanced=True,
            correlation_id=correlation_id,
            entries_forwarded=forwarded,
        )

    def _safe_publish(self, topic: str, payload: Mapping[str, Any]) -> None:
        """Publish, surfacing failures (fail-gated) — never silently swallow."""
        try:
            self._publish(topic, payload)
        except Exception as exc:  # noqa: BLE001 - bus transport failure
            logger.error(
                "FAIL-GATE [ledger-ingest] publish dropped topic=%s eventType=%s: %s",
                topic,
                payload.get("eventType"),
                exc,
            )
            raise


def ingest_ledgers_parallel(
    connectors: Mapping[str, Any],
    statements_by_bic: Mapping[str, BankStatement],
    *,
    ingestor: BankLedgerIngestor | None = None,
    max_workers: int = 16,
    correlation_id: str | None = None,
) -> list[IngestionResult]:
    """Ingest statements for many banks **in parallel**.

    Parameters
    ----------
    connectors:
        BIC -> connector (provides ``bank_name`` / ``bic`` identity). Typically
        ``RailDispatcher._connectors``.
    statements_by_bic:
        BIC -> :class:`BankStatement` to ingest for that bank.
    """
    ingestor = ingestor or BankLedgerIngestor()
    batch_corr = correlation_id or str(uuid.uuid4())
    results: list[IngestionResult] = []

    def _one(bic: str, statement: BankStatement) -> IngestionResult:
        connector = connectors.get(bic)
        bank_name = getattr(connector, "bank_name", bic) if connector else bic
        resolved_bic = getattr(connector, "bic", bic) if connector else bic
        try:
            return ingestor.ingest(
                bank_name=bank_name,
                bic=resolved_bic,
                statement=statement,
                correlation_id=f"{batch_corr}:{bic}",
            )
        except Exception as exc:  # noqa: BLE001 - isolate one bank's failure
            logger.error("ledger ingest failed for bic=%s: %s", bic, exc)
            return IngestionResult(
                bank_name=bank_name,
                bic=resolved_bic,
                statement_id=getattr(statement, "statement_id", "?"),
                entries_ingested=0,
                credits=0,
                debits=0,
                balanced=False,
                correlation_id=f"{batch_corr}:{bic}",
                error=str(exc),
            )

    if not statements_by_bic:
        return results

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {
            pool.submit(_one, bic, stmt): bic for bic, stmt in statements_by_bic.items()
        }
        for fut in as_completed(futures):
            results.append(fut.result())

    logger.info(
        "parallel ledger ingestion complete | banks=%d ok=%d failed=%d corr=%s",
        len(results),
        sum(1 for r in results if r.ok),
        sum(1 for r in results if not r.ok),
        batch_corr,
    )
    return results
