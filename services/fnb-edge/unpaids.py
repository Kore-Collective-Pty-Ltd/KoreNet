"""Typed read of FNB's EFT unpaids status report.

The edge already forwards arbitrary paths, but a caller that wants to RECONCILE
needs rows, not bytes. This turns the documented response into one row per
transaction keyed by the endToEndId we submitted — the inbound signal the ledger
pipeline has never received.

It is a PULL, so it needs no callback registered against us; an entitlement on the
read scope is enough.

SCOPE — only retrieveFilteredUnpaids is implemented. In FNB's issued
KORE_COLLECTIVE.yaml it is the sole payment operation that documents a 200 body.
retrieveStatement and retrieveReport declare `'200': description: ''`, so a parser
for either would be invented rather than derived. They stay unimplemented until
FNB supplies samples.

DOCTRINE — inherited from FnbClient: a conduit, not a simulator. A refusal is
never returned as an empty result.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence

from fnb_client import FnbClient, FnbUpstreamError

UNPAIDS_PATH = "/paymentExecution/retrieveFilteredUnpaids/v1"


@dataclass(frozen=True)
class UnpaidTransaction:
    """One reject, flattened out of the nested report."""

    instruction_id: Optional[str]
    group_status: Optional[str]
    debtor_account: Optional[str]
    creditor_account: Optional[str]
    original_end_to_end_id: Optional[str]
    transaction_status: Optional[str]
    reasons: Sequence[Mapping[str, Any]] = field(default_factory=tuple)


@dataclass(frozen=True)
class UnpaidsPage:
    raw: bytes
    parsed: Mapping[str, Any]
    transactions: Sequence[UnpaidTransaction]
    last_page: bool


def _as_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


def _as_map(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def flatten_unpaids(payload: Mapping[str, Any]) -> List[UnpaidTransaction]:
    rows: List[UnpaidTransaction] = []
    for report in _as_list(payload.get("customerUnpaidsPaymentStatusReportList")):
        report = _as_map(report)
        for payment in _as_list(report.get("originalPaymentInformation")):
            payment = _as_map(payment)
            for txn in _as_list(payment.get("transactionInfoAndStatus")):
                txn = _as_map(txn)
                rows.append(
                    UnpaidTransaction(
                        instruction_id=report.get("instructionId"),
                        group_status=report.get("groupStatus"),
                        debtor_account=payment.get("debtorAccount"),
                        creditor_account=txn.get("creditorAccount"),
                        original_end_to_end_id=txn.get("originalEndToEndId"),
                        transaction_status=txn.get("transactionStatus"),
                        reasons=tuple(
                            _as_map(r) for r in _as_list(txn.get("statusReasonInformation"))
                        ),
                    )
                )
    return rows


def is_last_page(payload: Mapping[str, Any]) -> bool:
    """True only when FNB positively says so; absent means keep paging."""
    pagination = _as_map(_as_map(payload.get("groupHeader")).get("messagePagination"))
    indicator = pagination.get("lastPageIndicator")
    if isinstance(indicator, bool):
        return indicator
    if isinstance(indicator, str):
        return indicator.strip().lower() == "true"
    return False


def retrieve_filtered_unpaids(
    client: FnbClient,
    body: Mapping[str, Any],
    *,
    correlation_id: str,
) -> UnpaidsPage:
    """Read one page of the unpaids report. Raises rather than inventing a result."""
    status, _headers, content = client.forward(
        "POST",
        UNPAIDS_PATH,
        correlation_id=correlation_id,
        body=json.dumps(dict(body)).encode("utf-8"),
        content_type="application/json",
    )

    if status < 200 or status >= 300:
        # 400/403/500 carry {code,text}; surface both so an AG01 never reads as a bare 403.
        detail = ""
        try:
            error = _as_map(json.loads(content.decode("utf-8")))
            parts = [str(error[k]) for k in ("code", "text") if error.get(k)]
            if parts:
                detail = f" ({' '.join(parts)})"
        except (ValueError, UnicodeDecodeError):
            detail = ""
        raise FnbUpstreamError(
            f"FNB unpaids retrieval failed: HTTP {status}{detail}", status=status
        )

    try:
        payload = json.loads(content.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise FnbUpstreamError("FNB unpaids response was not JSON") from exc
    if not isinstance(payload, dict):
        raise FnbUpstreamError("FNB unpaids response was not a JSON object")

    return UnpaidsPage(
        raw=content,
        parsed=payload,
        transactions=tuple(flatten_unpaids(payload)),
        last_page=is_last_page(payload),
    )
