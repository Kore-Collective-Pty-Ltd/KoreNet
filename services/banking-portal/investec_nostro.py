"""Read-only Investec activity scoped by an operator-reviewed allocation register."""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from urllib.parse import quote, urlsplit

import requests


class NostroReadError(RuntimeError):
    def __init__(self, code: str, status: int = 503) -> None:
        super().__init__(code)
        self.status = status


def _text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise NostroReadError("investec_scope_register_invalid")
    return value.strip()


def _tenant(value: object) -> str:
    try:
        return str(uuid.UUID(_text(value)))
    except ValueError:
        raise NostroReadError("investec_tenant_identity_unavailable") from None


def _money(value: object) -> Decimal:
    if isinstance(value, (bool, float)) or not isinstance(value, (str, int, Decimal)):
        raise NostroReadError("investec_amount_invalid")
    if isinstance(value, str) and value != value.strip():
        raise NostroReadError("investec_amount_invalid")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise NostroReadError("investec_amount_invalid") from None
    if (
        not amount.is_finite()
        or amount < 0
        or len(amount.as_tuple().digits) > 38
        or abs(amount.as_tuple().exponent) > 28
    ):
        raise NostroReadError("investec_amount_invalid")
    return amount


def _verified(record: dict) -> None:
    _text(record.get("verificationReference"))
    try:
        timestamp = datetime.fromisoformat(
            _text(record.get("verifiedAtUtc")).replace("Z", "+00:00")
        )
    except ValueError:
        raise NostroReadError("investec_verification_invalid") from None
    if timestamp.tzinfo is None or timestamp > datetime.now(timezone.utc):
        raise NostroReadError("investec_verification_invalid")


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise NostroReadError("investec_duplicate_json_fields")
        result[key] = value
    return result


def transaction_fingerprint(account_id: str, transaction: dict) -> str:
    """Collection fingerprint, not a bank-issued transaction reference."""
    canonical = json.dumps(
        {"accountId": account_id, "transaction": transaction},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _window(from_date: str | None, to_date: str | None) -> tuple[date, date]:
    today = datetime.now(timezone.utc).date()
    try:
        start = (
            date.fromisoformat(from_date)
            if from_date is not None
            else today - timedelta(days=30)
        )
        end = date.fromisoformat(to_date) if to_date is not None else today
    except ValueError:
        raise NostroReadError("investec_date_window_invalid", 400) from None
    if start > end or end > today or (end - start).days > 93:
        raise NostroReadError("investec_date_window_invalid", 400)
    return start, end


def _load_register() -> tuple[list[dict], list[dict]]:
    location = os.getenv("KOREBANK_INVESTEC_NOSTRO_REGISTER", "").strip()
    if not location:
        raise NostroReadError("investec_scope_register_unavailable")
    try:
        document = json.loads(
            Path(location).read_text(encoding="utf-8"),
            object_pairs_hook=_unique_object,
        )
    except (OSError, ValueError):
        raise NostroReadError("investec_scope_register_unavailable") from None
    if (
        not isinstance(document, dict)
        or type(document.get("version")) is not int
        or document["version"] != 1
    ):
        raise NostroReadError("investec_scope_register_invalid")
    accounts, allocations = document.get("accounts"), document.get("allocations")
    if (
        not isinstance(accounts, list)
        or not accounts
        or not isinstance(allocations, list)
    ):
        raise NostroReadError("investec_scope_register_invalid")
    scopes = {}
    currencies = {}
    for account in accounts:
        if not isinstance(account, dict):
            raise NostroReadError("investec_scope_register_invalid")
        _verified(account)
        key = (_tenant(account.get("tenantId")), _text(account.get("accountId")))
        readers = account.get("treasuryReaders")
        currency = _text(account.get("currency"))
        _text(account.get("displayName"))
        if key in scopes or not re.fullmatch(r"[A-Z]{3}", currency):
            raise NostroReadError("investec_scope_register_invalid")
        if key[1] in currencies and currencies[key[1]] != currency:
            raise NostroReadError("investec_account_evidence_mismatch")
        if not isinstance(readers, list) or any(
            not isinstance(reader, str) or not reader.strip() for reader in readers
        ):
            raise NostroReadError("investec_scope_register_invalid")
        scopes[key] = account
        currencies[key[1]] = currency
    identifiers = set()
    owners = set()
    for allocation in allocations:
        if not isinstance(allocation, dict):
            raise NostroReadError("investec_scope_register_invalid")
        _verified(allocation)
        tenant = _tenant(allocation.get("tenantId"))
        key = (tenant, _text(allocation.get("accountId")))
        identifier = (tenant, _text(allocation.get("allocationId")))
        fingerprint = _text(allocation.get("transactionSha256"))
        employee = _text(allocation.get("employeeEmail")).lower()
        owner = (*key, fingerprint, employee)
        _text(allocation.get("subledgerId"))
        _text(allocation.get("description"))
        if key not in scopes or identifier in identifiers or owner in owners:
            raise NostroReadError("investec_allocation_ambiguous")
        if not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
            raise NostroReadError("investec_scope_register_invalid")
        if (
            _money(_text(allocation.get("amount"))) == 0
            or allocation.get("currency") != scopes[key]["currency"]
        ):
            raise NostroReadError("investec_allocation_invalid")
        try:
            date.fromisoformat(_text(allocation.get("bookingDate")))
        except ValueError:
            raise NostroReadError("investec_allocation_invalid") from None
        identifiers.add(identifier)
        owners.add(owner)
    return accounts, allocations


def _source_get(path: str, correlation_id: str, params: dict | None = None) -> dict:
    base = os.getenv("KOREBANK_INVESTEC_PB_URL", "").strip().rstrip("/")
    try:
        parsed = urlsplit(base)
    except ValueError:
        raise NostroReadError("investec_source_not_configured") from None
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise NostroReadError("investec_source_not_configured")
    try:
        response = requests.get(
            base + path,
            params=params,
            headers={"X-Correlation-ID": correlation_id, "Accept": "application/json"},
            timeout=15,
            allow_redirects=False,
        )
        if not 200 <= response.status_code < 300:
            raise NostroReadError("investec_source_unavailable", 502)
        body = response.json(parse_float=Decimal, object_pairs_hook=_unique_object)
    except (requests.RequestException, ValueError):
        raise NostroReadError("investec_source_unavailable", 502) from None
    if not isinstance(body, dict) or not isinstance(body.get("data"), dict):
        raise NostroReadError("investec_source_invalid", 502)
    upstream = body["data"].get("data")
    if not isinstance(upstream, dict):
        raise NostroReadError("investec_source_invalid", 502)
    links = body["data"].get("links", {})
    meta = body["data"].get("meta", {})
    if not isinstance(links, dict) or not isinstance(meta, dict):
        raise NostroReadError("investec_source_invalid", 502)
    if links.get("next") or meta.get("totalPages", 1) != 1:
        raise NostroReadError("investec_source_pagination_unavailable", 502)
    return upstream


def read_activity(
    *,
    scope: str,
    email: str,
    claims: dict,
    correlation_id: str,
    limit: int = 50,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    if (
        scope not in ("institutional", "customer")
        or type(limit) is not int
        or not 1 <= limit <= 100
    ):
        raise NostroReadError("investec_read_parameters_invalid", 400)
    start, end = _window(from_date, to_date)
    tenants = {
        _tenant(claims[key]) for key in ("tid", "tenant") if claims.get(key) is not None
    }
    if len(tenants) != 1:
        raise NostroReadError("investec_tenant_identity_unavailable")
    tenant = tenants.pop()
    email = _text(email).lower()
    accounts, allocations = _load_register()
    owned = [
        row
        for row in allocations
        if _tenant(row["tenantId"]) == tenant
        and row["employeeEmail"].strip().lower() == email
    ]
    if scope == "customer" and not owned:
        raise NostroReadError("customer_ledger_scope_unavailable")
    selected = [
        account
        for account in accounts
        if _tenant(account["tenantId"]) == tenant
        and (
            email in {reader.strip().lower() for reader in account["treasuryReaders"]}
            if scope == "institutional"
            else any(row["accountId"] == account["accountId"] for row in owned)
        )
    ]
    if not selected:
        raise NostroReadError("investec_nostro_scope_forbidden", 403)
    bank_accounts = _source_get("/api/v1/accounts", correlation_id).get("accounts")
    if not isinstance(bank_accounts, list) or any(
        not isinstance(row, dict) for row in bank_accounts
    ):
        raise NostroReadError("investec_source_invalid", 502)
    result = []
    for account in selected:
        account_id = account["accountId"]
        matches = [row for row in bank_accounts if row.get("accountId") == account_id]
        if len(matches) != 1:
            raise NostroReadError("investec_account_evidence_mismatch")
        currency = matches[0].get("currency")
        if currency is None:
            currency = _source_get(
                f"/api/v1/accounts/{quote(account_id, safe='')}/balance",
                correlation_id,
            ).get("currency")
        if currency != account["currency"]:
            raise NostroReadError("investec_account_evidence_mismatch")
        data = _source_get(
            f"/api/v1/accounts/{quote(account_id, safe='')}/transactions",
            correlation_id,
            {"fromDate": start.isoformat(), "toDate": end.isoformat()},
        )
        transactions = data.get("transactions")
        if not isinstance(transactions, list) or any(
            not isinstance(row, dict) for row in transactions
        ):
            raise NostroReadError("investec_source_invalid", 502)
        bank_rows = {}
        for row in transactions:
            amount = _money(row.get("amount"))
            if any(
                row.get(key) is not None and not isinstance(row[key], str)
                for key in ("description", "status")
            ):
                raise NostroReadError("investec_source_invalid", 502)
            posting_date = row.get("postingDate")
            try:
                booked = (
                    date.fromisoformat(posting_date[:10])
                    if isinstance(posting_date, str)
                    else None
                )
            except ValueError:
                raise NostroReadError("investec_source_invalid", 502) from None
            if (
                booked is None
                or not start <= booked <= end
                or row.get("type") not in ("CREDIT", "DEBIT")
            ):
                raise NostroReadError("investec_source_invalid", 502)
            if row.get("currency", account["currency"]) != account["currency"]:
                raise NostroReadError("investec_account_evidence_mismatch")
            fingerprint = transaction_fingerprint(account_id, row)
            if fingerprint in bank_rows:
                raise NostroReadError("investec_transaction_ambiguous")
            bank_rows[fingerprint] = row
            if scope == "institutional":
                result.append(
                    {
                        "reference": fingerprint,
                        "referenceType": "collection-fingerprint",
                        "date": posting_date,
                        "description": row.get("description"),
                        "direction": row["type"],
                        "amount": (
                            row["amount"]
                            if isinstance(row["amount"], str)
                            else str(amount)
                        ),
                        "currency": account["currency"],
                        "status": row.get("status"),
                        "account": account["displayName"],
                    }
                )
        if scope == "institutional":
            continue
        totals = defaultdict(Decimal)
        for allocation in allocations:
            if allocation["accountId"] != account_id:
                continue
            if not start <= date.fromisoformat(allocation["bookingDate"]) <= end:
                continue
            fingerprint = allocation["transactionSha256"]
            row = bank_rows.get(fingerprint)
            if row is None or row["postingDate"][:10] != allocation["bookingDate"]:
                raise NostroReadError("investec_allocation_evidence_missing")
            amount = _money(allocation["amount"])
            with localcontext() as context:
                current = totals[fingerprint]
                context.prec = (
                    max(current.adjusted(), amount.adjusted(), 0)
                    - min(current.as_tuple().exponent, amount.as_tuple().exponent, 0)
                    + 2
                )
                totals[fingerprint] += amount
            if totals[fingerprint] > _money(row["amount"]):
                raise NostroReadError("investec_allocation_exceeds_bank_amount")
            if (
                _tenant(allocation["tenantId"]) == tenant
                and allocation["employeeEmail"].strip().lower() == email
            ):
                result.append(
                    {
                        "reference": allocation["allocationId"],
                        "referenceType": "customer-allocation",
                        "date": row["postingDate"],
                        "description": allocation["description"],
                        "direction": row["type"],
                        "amount": allocation["amount"],
                        "currency": allocation["currency"],
                        "status": "allocated",
                        "subledgerId": allocation["subledgerId"],
                        "sourceTransactionSha256": fingerprint,
                        "verificationReference": allocation["verificationReference"],
                    }
                )
    result.sort(key=lambda row: (row["date"], row["reference"]), reverse=True)
    return {
        "transactions": result[:limit],
        "source": "investec-pb",
        "scope": scope,
        "fromDate": start.isoformat(),
        "toDate": end.isoformat(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "correlationId": correlation_id,
        "allocationSource": (
            "operator-reviewed-register" if scope == "customer" else None
        ),
        "historyCoverage": (
            "reviewed-allocations-only" if scope == "customer" else "bank-response"
        ),
        "availableCount": len(result),
        "truncated": len(result) > limit,
        "financialExecution": False,
    }
