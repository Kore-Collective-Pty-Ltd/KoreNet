from __future__ import annotations

import importlib.util
import json
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import pytest
import requests

SERVICE_ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "nostro_reader_test", SERVICE_ROOT / "investec_nostro.py"
)
assert SPEC and SPEC.loader
reader = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reader)

TENANT = "00000000-0000-0000-0000-000000000001"
OTHER_TENANT = "00000000-0000-0000-0000-000000000002"
EMPLOYEE = "employee@example.test"
TREASURY = "treasury@example.test"
VERIFIED = {
    "verificationReference": "review-fixture",
    "verifiedAtUtc": "2026-01-01T00:00:00Z",
}
BANK_ROW = {
    "amount": "100.00",
    "type": "CREDIT",
    "currency": "ZAR",
    "postingDate": "2026-01-02",
    "description": "private institutional counterparty",
}


@pytest.fixture()
def source(monkeypatch, tmp_path):
    fingerprint = reader.transaction_fingerprint("A1", BANK_ROW)
    register = {
        "version": 1,
        "accounts": [
            {
                "tenantId": TENANT,
                "accountId": "A1",
                "displayName": "Test nostro",
                "currency": "ZAR",
                "treasuryReaders": [TREASURY],
                **VERIFIED,
            }
        ],
        "allocations": [
            {
                "tenantId": TENANT,
                "accountId": "A1",
                "allocationId": "ALLOC-1",
                "employeeEmail": EMPLOYEE,
                "subledgerId": "EMP-1",
                "transactionSha256": fingerprint,
                "bookingDate": "2026-01-02",
                "amount": "25.00",
                "currency": "ZAR",
                "description": "Own allocation",
                **VERIFIED,
            },
            {
                "tenantId": TENANT,
                "accountId": "A1",
                "allocationId": "ALLOC-2",
                "employeeEmail": "other@example.test",
                "subledgerId": "EMP-2",
                "transactionSha256": fingerprint,
                "bookingDate": "2026-01-02",
                "amount": "75.00",
                "currency": "ZAR",
                "description": "Other allocation",
                **VERIFIED,
            },
        ],
    }
    location = tmp_path / "scopes.json"

    def save():
        location.write_text(json.dumps(register), encoding="utf-8")

    save()
    monkeypatch.setenv("KOREBANK_INVESTEC_NOSTRO_REGISTER", str(location))
    monkeypatch.setenv("KOREBANK_INVESTEC_PB_URL", "http://investec.test")
    calls = []
    accounts = [{"accountId": "A1", "currency": "ZAR"}]
    rows = [
        deepcopy(BANK_ROW),
        {
            "amount": "50.00",
            "type": "DEBIT",
            "currency": "ZAR",
            "postingDate": "2026-01-01",
            "description": "Unallocated bank entry",
        },
    ]

    def get(url, **kwargs):
        calls.append((url, kwargs))
        response = requests.Response()
        response.status_code = 200
        if url.endswith("/accounts"):
            data = {"accounts": accounts}
        elif url.endswith("/balance"):
            data = {"currency": "ZAR"}
        else:
            data = {"transactions": rows}
        response._content = json.dumps({"data": {"data": data}}).encode()
        return response

    monkeypatch.setattr(reader.requests, "get", get)
    return register, rows, accounts, calls, save


def read(scope="customer", email=EMPLOYEE, tenant=TENANT, **kwargs):
    return reader.read_activity(
        scope=scope,
        email=email,
        claims={"tid": tenant},
        correlation_id="corr-source",
        from_date="2026-01-01",
        to_date="2026-01-02",
        **kwargs,
    )


def test_both_views_share_bank_evidence_but_not_customer_visibility(source):
    institutional = read("institutional", TREASURY, limit=1)
    assert institutional["transactions"][0]["amount"] == "100.00"
    assert institutional["availableCount"] == 2
    assert institutional["truncated"] is True
    assert institutional["transactions"][0]["status"] is None
    personal = read()
    assert personal["transactions"][0]["amount"] == "25.00"
    assert personal["transactions"][0]["direction"] == "CREDIT"
    assert personal["transactions"][0]["status"] == "allocated"
    assert personal["transactions"][0]["referenceType"] == "customer-allocation"
    assert personal["availableCount"] == 1
    assert "private institutional" not in json.dumps(personal)
    assert "Other allocation" not in json.dumps(personal)
    assert "A1" not in json.dumps(personal)
    assert personal["financialExecution"] is False
    for url, kwargs in source[3]:
        assert url.startswith("http://investec.test/api/v1/accounts")
        assert kwargs["headers"]["X-Correlation-ID"] == "corr-source"
        assert kwargs["allow_redirects"] is False
        assert kwargs["timeout"] == 15


@pytest.mark.parametrize(
    "scope,email,tenant",
    [
        ("institutional", EMPLOYEE, TENANT),
        ("institutional", TREASURY, OTHER_TENANT),
        ("customer", EMPLOYEE, OTHER_TENANT),
        ("customer", "unmapped@example.test", TENANT),
    ],
)
def test_unmapped_identity_never_calls_the_bank(source, scope, email, tenant):
    with pytest.raises(reader.NostroReadError):
        read(scope, email, tenant)
    assert source[3] == []


@pytest.mark.parametrize("tenant", [None, "", "not-a-tenant"])
def test_missing_or_invalid_tenant_is_not_inferred(source, tenant):
    with pytest.raises(reader.NostroReadError):
        read(tenant=tenant)
    assert source[3] == []


def test_m365_session_tenant_is_supported_and_conflicting_claims_are_rejected(source):
    result = reader.read_activity(
        scope="customer",
        email=EMPLOYEE,
        claims={"tenant": TENANT},
        correlation_id="corr-session",
        from_date="2026-01-01",
        to_date="2026-01-02",
    )
    assert result["transactions"][0]["reference"] == "ALLOC-1"
    with pytest.raises(reader.NostroReadError, match="tenant_identity_unavailable"):
        reader.read_activity(
            scope="customer",
            email=EMPLOYEE,
            claims={"tenant": TENANT, "tid": OTHER_TENANT},
            correlation_id="corr",
            from_date="2026-01-01",
            to_date="2026-01-02",
        )


def test_missing_or_corrupt_register_is_not_empty_history(
    source, monkeypatch, tmp_path
):
    monkeypatch.delenv("KOREBANK_INVESTEC_NOSTRO_REGISTER")
    with pytest.raises(reader.NostroReadError, match="register_unavailable"):
        read()
    location = tmp_path / "bad.json"
    location.write_text("private-invalid-record", encoding="utf-8")
    monkeypatch.setenv("KOREBANK_INVESTEC_NOSTRO_REGISTER", str(location))
    with pytest.raises(reader.NostroReadError, match="register_unavailable") as error:
        read()
    assert "private-" not in str(error.value)
    assert source[3] == []


@pytest.mark.parametrize(
    "mutation",
    [
        "duplicate-account",
        "duplicate-allocation",
        "duplicate-owner",
        "currency",
        "zero-amount",
        "future-verification",
        "missing-review",
    ],
)
def test_invalid_or_ambiguous_register_fails_before_source_access(source, mutation):
    register, _, _, calls, save = source
    if mutation == "duplicate-account":
        register["accounts"].append(deepcopy(register["accounts"][0]))
    elif mutation == "duplicate-allocation":
        register["allocations"][1]["allocationId"] = "ALLOC-1"
    elif mutation == "duplicate-owner":
        register["allocations"][1]["employeeEmail"] = EMPLOYEE
    elif mutation == "currency":
        register["allocations"][0]["currency"] = "USD"
    elif mutation == "zero-amount":
        register["allocations"][0]["amount"] = "0"
    elif mutation == "future-verification":
        register["allocations"][0]["verifiedAtUtc"] = "2099-01-01T00:00:00Z"
    else:
        register["allocations"][0].pop("verificationReference")
    save()
    with pytest.raises(reader.NostroReadError):
        read()
    assert calls == []


def test_allocations_cannot_exceed_bank_amount_across_customers(source):
    source[0]["allocations"][1]["amount"] = "75.000000000000000000000000001"
    source[4]()
    with pytest.raises(reader.NostroReadError, match="exceeds_bank_amount"):
        read()


def test_shared_nostro_allocations_are_bounded_across_tenants(source):
    register = source[0]
    other_account = deepcopy(register["accounts"][0])
    other_account["tenantId"] = OTHER_TENANT
    other_account["treasuryReaders"] = []
    register["accounts"].append(other_account)
    register["allocations"][1]["tenantId"] = OTHER_TENANT
    source[4]()
    result = read()
    assert len(result["transactions"]) == 1
    assert result["transactions"][0]["amount"] == "25.00"
    assert "Other allocation" not in json.dumps(result)
    register["allocations"][1]["amount"] = "75.01"
    source[4]()
    with pytest.raises(reader.NostroReadError, match="exceeds_bank_amount"):
        read()


def test_shared_bank_account_cannot_be_registered_in_conflicting_currencies(source):
    other = deepcopy(source[0]["accounts"][0])
    other.update(tenantId=OTHER_TENANT, currency="USD", treasuryReaders=[])
    source[0]["accounts"].append(other)
    source[4]()
    with pytest.raises(reader.NostroReadError, match="account_evidence_mismatch"):
        read()
    assert source[3] == []


def test_empty_window_means_no_reviewed_allocations_not_unavailable_source(source):
    for allocation in source[0]["allocations"]:
        allocation["bookingDate"] = "2025-12-31"
    source[1].clear()
    source[4]()
    result = read()
    assert result["transactions"] == []
    assert result["availableCount"] == 0
    assert result["historyCoverage"] == "reviewed-allocations-only"
    assert len(source[3]) == 2


def test_extreme_supported_decimal_scales_do_not_hide_overallocation(source):
    large = "10000000000000000000000000000000000000E+28"
    source[1][0]["amount"] = large
    fingerprint = reader.transaction_fingerprint("A1", source[1][0])
    for allocation in source[0]["allocations"]:
        allocation["transactionSha256"] = fingerprint
    source[0]["allocations"][0]["amount"] = large
    source[0]["allocations"][1]["amount"] = "0.0000000000000000000000000001"
    source[4]()
    with pytest.raises(reader.NostroReadError, match="exceeds_bank_amount"):
        read()


@pytest.mark.parametrize("difference,valid", [(93, True), (94, False)])
def test_date_window_threshold_is_exact(difference, valid):
    from datetime import date, timedelta

    start = date(2026, 1, 1)
    end = start + timedelta(days=difference)
    if valid:
        assert reader._window(start.isoformat(), end.isoformat()) == (start, end)
    else:
        with pytest.raises(reader.NostroReadError, match="date_window_invalid"):
            reader._window(start.isoformat(), end.isoformat())


def test_duplicate_json_keys_are_rejected_not_overwritten(
    source, monkeypatch, tmp_path
):
    location = tmp_path / "ambiguous.json"
    location.write_text('{"version":1,"version":2}', encoding="utf-8")
    monkeypatch.setenv("KOREBANK_INVESTEC_NOSTRO_REGISTER", str(location))
    with pytest.raises(reader.NostroReadError, match="duplicate_json_fields"):
        read()
    assert source[3] == []


def test_missing_allocation_evidence_blocks_only_customer_view(source):
    source[1].pop(0)
    assert read("institutional", TREASURY)["availableCount"] == 1
    with pytest.raises(reader.NostroReadError, match="evidence_missing"):
        read()


@pytest.mark.parametrize(
    "mutation", ["duplicate", "boolean", "negative", "direction", "date", "currency"]
)
def test_invalid_bank_evidence_is_never_silently_corrected(source, mutation):
    if mutation == "duplicate":
        source[1].append(deepcopy(source[1][0]))
    elif mutation == "boolean":
        source[1][0]["amount"] = True
    elif mutation == "negative":
        source[1][0]["amount"] = "-1.00"
    elif mutation == "direction":
        source[1][0]["type"] = "UNKNOWN"
    elif mutation == "date":
        source[1][0]["postingDate"] = "invalid"
    else:
        source[1][0]["currency"] = "USD"
    with pytest.raises(reader.NostroReadError):
        read("institutional", TREASURY)


def test_bank_account_and_currency_must_match_registered_scope(source):
    source[2][0]["accountId"] = "OTHER"
    with pytest.raises(reader.NostroReadError, match="account_evidence_mismatch"):
        read()


def test_currency_comes_from_bank_balance_when_not_in_account_listing(source):
    source[2][0].pop("currency")
    result = read()
    assert result["transactions"][0]["currency"] == "ZAR"
    assert any(url.endswith("/A1/balance") for url, _ in source[3])


@pytest.mark.parametrize("status", [302, 401, 403, 429, 500])
def test_http_failure_is_explicit_and_contains_no_upstream_secrets(
    source, monkeypatch, status
):
    def get(*args, **kwargs):
        response = requests.Response()
        response.status_code = status
        response._content = b"private-bank-response"
        return response

    monkeypatch.setattr(reader.requests, "get", get)
    with pytest.raises(reader.NostroReadError, match="source_unavailable") as error:
        read()
    assert error.value.status == 502
    assert "private-" not in str(error.value)


def test_transport_timeout_is_not_empty_history(source, monkeypatch):
    def get(*args, **kwargs):
        raise requests.Timeout("private-transport-details")

    monkeypatch.setattr(reader.requests, "get", get)
    with pytest.raises(reader.NostroReadError, match="source_unavailable"):
        read()


def test_numeric_json_money_preserves_all_supplied_decimal_digits(monkeypatch):
    monkeypatch.setenv("KOREBANK_INVESTEC_PB_URL", "http://investec.test")
    response = requests.Response()
    response.status_code = 200
    response._content = (
        b'{"data":{"data":{"amount":12345678901234567890.123456789012345678}}}'
    )
    monkeypatch.setattr(reader.requests, "get", lambda *args, **kwargs: response)
    assert reader._source_get("/read", "corr")["amount"] == Decimal(
        "12345678901234567890.123456789012345678"
    )
    with pytest.raises(reader.NostroReadError, match="amount_invalid"):
        reader._money(1.23)


def test_incomplete_source_page_is_not_reported_as_complete(monkeypatch):
    monkeypatch.setenv("KOREBANK_INVESTEC_PB_URL", "http://investec.test")
    response = requests.Response()
    response.status_code = 200
    response._content = (
        b'{"data":{"data":{},"links":{"next":"https://untrusted.invalid"}}}'
    )
    monkeypatch.setattr(reader.requests, "get", lambda *args, **kwargs: response)
    with pytest.raises(reader.NostroReadError, match="pagination_unavailable"):
        reader._source_get("/read", "corr")


@pytest.mark.parametrize(
    "from_date,to_date",
    [
        ("not-a-date", "2026-01-02"),
        ("2026-01-02", "2026-01-01"),
        ("2026-01-01", "2099-01-01"),
        ("2026-01-01", "2026-05-01"),
    ],
)
def test_invalid_date_window_is_rejected_before_bank_access(source, from_date, to_date):
    with pytest.raises(reader.NostroReadError, match="date_window_invalid"):
        reader.read_activity(
            scope="customer",
            email=EMPLOYEE,
            claims={"tid": TENANT},
            correlation_id="corr",
            from_date=from_date,
            to_date=to_date,
        )
    assert source[3] == []
