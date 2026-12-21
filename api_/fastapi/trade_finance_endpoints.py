"""KoreNet Trade Finance endpoints for usance letters of credit."""

from __future__ import annotations

import html
import importlib
import logging
import os
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from korenet_infrastructure.services.payment_trade_finance_usance_lc_manager_r467 import (
    TradeFinanceUsanceLCManagerR467,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/trade-finance", tags=["Trade Finance"])
manager = TradeFinanceUsanceLCManagerR467()
security = HTTPBearer(auto_error=False)

TRADE_FINANCE_DEMO_TOKEN = os.getenv(
    "KORE_TRADE_FINANCE_DEMO_TOKEN", "trade-finance-demo-token"
)
TRADE_FINANCE_APPROVAL_CODE = os.getenv(
    "KORE_TRADE_FINANCE_APPROVAL_CODE", "trade-finance-approve"
)


class IssueUsanceLCRequest(BaseModel):
    applicant: str = Field(..., min_length=1, max_length=255)
    beneficiary: str = Field(..., min_length=1, max_length=255)
    issuing_bank: str = Field(..., min_length=1, max_length=255)
    advising_bank: str = Field("", max_length=255)
    amount: float = Field(..., gt=0)
    currency: str = Field("USD", pattern="^[A-Z]{3}$")
    tenor_days: int = Field(..., gt=0, le=3650)
    incoterm: str = Field("", max_length=64)
    goods_description: str = Field("", max_length=1000)
    latest_shipment_date: str = Field("", max_length=64)
    issue_date: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class AcceptDocumentsRequest(BaseModel):
    accepted_at: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class DiscrepancyRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=1000)


class MatureUsanceLCRequest(BaseModel):
    matured_at: Optional[str] = None


class SettleUsanceLCRequest(BaseModel):
    settled_at: Optional[str] = None
    settlement_reference: str = Field("", max_length=255)


def _get_user_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> Dict[str, Any]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer token required"
        )

    token = credentials.credentials
    if token == TRADE_FINANCE_DEMO_TOKEN:
        return {
            "username": "trade-finance-demo",
            "permissions": [
                "trade_finance:read",
                "trade_finance:write",
                "trade_finance:approve",
            ],
        }

    try:
        fastapi_main = importlib.import_module("main")
        auth_tokens = getattr(fastapi_main, "auth_tokens", {})
        if token in auth_tokens:
            return auth_tokens[token]
    except Exception as _e:
        logger.debug(
            "trade-finance fastapi_main auth-token fallback unavailable: %s", _e
        )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired trade finance token",
    )


def _require_permissions(user: Dict[str, Any], *permissions: str) -> None:
    granted = set(user.get("permissions", []))
    missing = [permission for permission in permissions if permission not in granted]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Missing required permissions: {', '.join(missing)}",
        )


def _require_approval(user: Dict[str, Any], approval_code: Optional[str]) -> None:
    _require_permissions(user, "trade_finance:approve")
    if approval_code != TRADE_FINANCE_APPROVAL_CODE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Valid X-Trade-Approval-Code required for this operation",
        )


def _serialize(record) -> Dict[str, Any]:
    return record.to_dict()


def _approval_audit_context(user: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "approved_by": user.get("username") or user.get("user_id") or "unknown",
        "approval_mode": "header_code",
    }


@router.get("/usance-lcs/portal", response_class=HTMLResponse)
async def usance_lc_portal(
    token: Optional[str] = Query(None, description="Bearer token for workflow actions"),
):
    records = manager.list_all()
    audit_log = list(reversed(manager.get_audit_log()))
    rows = "".join(
        (
            "<tr>"
            f"<td>{html.escape(record.lc_number)}</td>"
            f"<td>{html.escape(record.applicant)}</td>"
            f"<td>{html.escape(record.beneficiary)}</td>"
            f"<td>{html.escape(record.currency)} {record.amount:,.2f}</td>"
            f"<td><span class='status-chip'>{html.escape(record.status)}</span></td>"
            f"<td>{html.escape(record.maturity_date)}</td>"
            "</tr>"
        )
        for record in records
    )
    if not rows:
        rows = "<tr><td colspan='6'>No usance LCs have been issued yet.</td></tr>"

    approval_actions = {"DISCREPANCY", "MATURED", "SETTLED"}
    approval_count = sum(
        1 for entry in audit_log if entry.get("action") in approval_actions
    )
    approval_rows = "".join(
        (
            "<tr>"
            f"<td>{html.escape(str(entry.get('ts', '')))}</td>"
            f"<td>{html.escape(str(entry.get('action', '')))}</td>"
            f"<td>{html.escape(str(entry.get('lc_number', '')))}</td>"
            f"<td>{html.escape(str(entry.get('approved_by', 'system')))}</td>"
            f"<td>{html.escape(str(entry.get('reason', entry.get('status', ''))))}</td>"
            "</tr>"
        )
        for entry in audit_log[:12]
    )
    if not approval_rows:
        approval_rows = "<tr><td colspan='5'>No approval events recorded yet.</td></tr>"

    bearer = token or TRADE_FINANCE_DEMO_TOKEN
    page_html = f"""
        <html>
            <head>
                <title>KoreNet Usance LC Portal</title>
                <style>
                    :root {{ --ink: #10233b; --paper: #f4f7fb; --accent: #0c6d62; --gold: #d3a93b; --panel: #ffffff; --line: #d7e1ec; --muted: #4d647d; }}
                    body {{ font-family: 'Segoe UI', sans-serif; margin: 2rem; background: radial-gradient(circle at top left, #ffffff 0%, var(--paper) 55%, #e8eef7 100%); color: var(--ink); }}
                    .shell {{ max-width: 1480px; margin: 0 auto; }}
                    .hero {{ display: flex; justify-content: space-between; align-items: end; gap: 1rem; margin-bottom: 1.5rem; }}
                    .hero-copy h1 {{ margin: 0; font-size: 2.25rem; letter-spacing: 0.02em; }}
                    .hero-copy p {{ margin: 0.45rem 0 0; color: var(--muted); max-width: 56rem; }}
                    .portal-nav {{ display: flex; gap: 0.75rem; flex-wrap: wrap; }}
                    .portal-nav a {{ text-decoration: none; padding: 0.7rem 1rem; border-radius: 999px; background: rgba(12,109,98,0.08); color: var(--ink); font-weight: 600; }}
                    .portal-nav a:hover {{ background: rgba(12,109,98,0.16); }}
                    .layout {{ display: grid; grid-template-columns: 1.15fr 1fr; gap: 1.5rem; }}
                    .summary-grid {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1rem; margin-bottom: 1.5rem; }}
                    .card {{ background: white; border-radius: 16px; padding: 1.25rem; box-shadow: 0 10px 30px rgba(16,35,59,0.08); }}
                    .metric-value {{ font-size: 1.9rem; font-weight: 700; color: var(--accent); }}
                    .metric-label {{ color: var(--muted); font-size: 0.9rem; text-transform: uppercase; letter-spacing: 0.08em; }}
                    h1, h2 {{ margin-top: 0; }}
                    form {{ display: grid; gap: 0.75rem; }}
                    input, textarea {{ padding: 0.75rem; border: 1px solid #c8d4e3; border-radius: 10px; }}
                    button {{ padding: 0.85rem 1rem; border: 0; border-radius: 999px; background: var(--accent); color: white; font-weight: 600; cursor: pointer; }}
                    table {{ width: 100%; border-collapse: collapse; }}
                    th, td {{ text-align: left; padding: 0.65rem; border-bottom: 1px solid #e2e8f0; font-size: 0.95rem; }}
                    .muted {{ color: var(--muted); font-size: 0.95rem; }}
                    .status-chip {{ display: inline-block; padding: 0.2rem 0.55rem; border-radius: 999px; background: rgba(12,109,98,0.12); color: var(--accent); font-size: 0.78rem; font-weight: 700; letter-spacing: 0.04em; }}
                    #result {{ white-space: pre-wrap; background: #0f172a; color: #dbeafe; padding: 1rem; border-radius: 12px; min-height: 6rem; }}
                    .history-layout {{ display: grid; grid-template-columns: 1fr; gap: 1.5rem; margin-top: 1.5rem; }}
                    .approval-note {{ border-left: 4px solid var(--gold); padding-left: 0.9rem; color: var(--muted); font-size: 0.94rem; }}
                    @media (max-width: 980px) {{ .layout, .summary-grid {{ grid-template-columns: 1fr; }} .hero {{ flex-direction: column; align-items: start; }} }}
                </style>
            </head>
            <body>
                <div class="shell">
                <section class="hero">
                    <div class="hero-copy">
                        <h1>Usance Letter of Credit Workflow</h1>
                        <p>Issue a usance LC, review current cases, and track every approval-gated discrepancy, maturity, and settlement action from a single tenant-facing workflow.</p>
                    </div>
                    <nav class="portal-nav">
                        <a href="/dashboard">Tenant Dashboard</a>
                        <a href="/trade-finance">Trade Finance Shell</a>
                        <a href="/api/v1/trade-finance/usance-lcs" target="_blank" rel="noreferrer">Case API</a>
                    </nav>
                </section>
                <section class="summary-grid">
                    <article class="card"><div class="metric-label">Open Cases</div><div class="metric-value">{len(records)}</div></article>
                    <article class="card"><div class="metric-label">Approval Events</div><div class="metric-value">{approval_count}</div></article>
                    <article class="card"><div class="metric-label">Audit Trail</div><div class="metric-value">{len(audit_log)}</div></article>
                </section>
                <div class="layout">
                    <section class="card">
                        <h2>Issue New Usance LC</h2>
                        <form id="lc-form">
                            <input name="applicant" placeholder="Applicant" required />
                            <input name="beneficiary" placeholder="Beneficiary" required />
                            <input name="issuing_bank" placeholder="Issuing bank" required value="KoreNet Trade Bank" />
                            <input name="advising_bank" placeholder="Advising bank" />
                            <input name="amount" type="number" min="0.01" step="0.01" placeholder="Amount" required />
                            <input name="currency" placeholder="Currency" value="USD" maxlength="3" required />
                            <input name="tenor_days" type="number" min="1" step="1" placeholder="Tenor days" required />
                            <input name="incoterm" placeholder="Incoterm" />
                            <textarea name="goods_description" placeholder="Goods description"></textarea>
                            <button type="submit">Issue Usance LC</button>
                        </form>
                        <h2>API Result</h2>
                        <div id="result">Submit the form to issue a protected usance LC request.</div>
                        <p class="approval-note">Discrepancy, maturity, and settlement remain dual-control operations. Use the protected API with a bearer token plus <code>X-Trade-Approval-Code</code> for those actions.</p>
                    </section>
                    <section class="card">
                        <h2>Current Cases</h2>
                        <table>
                            <thead>
                                <tr><th>LC Number</th><th>Applicant</th><th>Beneficiary</th><th>Amount</th><th>Status</th><th>Maturity</th></tr>
                            </thead>
                            <tbody>{rows}</tbody>
                        </table>
                    </section>
                </div>
                <section class="history-layout">
                    <article class="card">
                        <h2>Approval History</h2>
                        <p class="muted">Latest discrepancy, maturity, and settlement actions, including who approved them.</p>
                        <table>
                            <thead>
                                <tr><th>Timestamp</th><th>Action</th><th>LC Number</th><th>Approved By</th><th>Detail</th></tr>
                            </thead>
                            <tbody>{approval_rows}</tbody>
                        </table>
                    </article>
                </section>
                </div>
                <script>
                    const form = document.getElementById('lc-form');
                    const result = document.getElementById('result');
                    const bearerToken = {bearer!r};
                    form.addEventListener('submit', async (event) => {{
                        event.preventDefault();
                        const data = Object.fromEntries(new FormData(form).entries());
                        data.amount = Number(data.amount);
                        data.tenor_days = Number(data.tenor_days);
                        try {{
                            const response = await fetch('/api/v1/trade-finance/usance-lcs', {{
                                method: 'POST',
                                headers: {{
                                    'Content-Type': 'application/json',
                                    'Authorization': `Bearer ${{bearerToken}}`,
                                }},
                                body: JSON.stringify(data),
                            }});
                            const payload = await response.json();
                            result.textContent = JSON.stringify(payload, null, 2);
                            if (response.ok) {{
                                window.location.reload();
                            }}
                        }} catch (error) {{
                            result.textContent = String(error);
                        }}
                    }});
                </script>
            </body>
        </html>
        """
    return HTMLResponse(content=page_html)


@router.get("/usance-lcs/dashboard")
async def get_usance_lc_dashboard(user: Dict[str, Any] = Depends(_get_user_context)):
    _require_permissions(user, "trade_finance:read")
    return {"status": "success", "dashboard": manager.get_dashboard()}


@router.post("/usance-lcs")
async def issue_usance_lc(
    request: IssueUsanceLCRequest, user: Dict[str, Any] = Depends(_get_user_context)
):
    _require_permissions(user, "trade_finance:write")
    try:
        record = manager.issue_lc(**request.model_dump())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    logger.info(
        "Issued usance LC %s for applicant %s", record.record_id, record.applicant
    )
    return {"status": "success", "record": _serialize(record)}


@router.get("/usance-lcs/{record_id}")
async def get_usance_lc(
    record_id: str, user: Dict[str, Any] = Depends(_get_user_context)
):
    _require_permissions(user, "trade_finance:read")
    record = manager.get(record_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Usance LC {record_id} not found",
        )
    return {"status": "success", "record": _serialize(record)}


@router.get("/usance-lcs")
async def list_usance_lcs(user: Dict[str, Any] = Depends(_get_user_context)):
    _require_permissions(user, "trade_finance:read")
    records = manager.list_all()
    return {
        "status": "success",
        "records": [_serialize(record) for record in records],
        "count": len(records),
    }


@router.post("/usance-lcs/{record_id}/documents/accept")
async def accept_usance_lc_documents(
    record_id: str,
    request: AcceptDocumentsRequest,
    user: Dict[str, Any] = Depends(_get_user_context),
):
    _require_permissions(user, "trade_finance:write")
    try:
        record = manager.accept_documents(record_id, **request.model_dump())
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    return {"status": "success", "record": _serialize(record)}


@router.post("/usance-lcs/{record_id}/discrepancies")
async def mark_usance_lc_discrepancy(
    record_id: str,
    request: DiscrepancyRequest,
    x_trade_approval_code: Optional[str] = Header(None),
    user: Dict[str, Any] = Depends(_get_user_context),
):
    _require_approval(user, x_trade_approval_code)
    try:
        record = manager.mark_discrepancy(
            record_id, request.reason, audit_context=_approval_audit_context(user)
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    return {"status": "success", "record": _serialize(record)}


@router.post("/usance-lcs/{record_id}/mature")
async def mature_usance_lc(
    record_id: str,
    request: MatureUsanceLCRequest,
    x_trade_approval_code: Optional[str] = Header(None),
    user: Dict[str, Any] = Depends(_get_user_context),
):
    _require_approval(user, x_trade_approval_code)
    try:
        record = manager.mark_matured(
            record_id,
            audit_context=_approval_audit_context(user),
            **request.model_dump(),
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    return {"status": "success", "record": _serialize(record)}


@router.post("/usance-lcs/{record_id}/settle")
async def settle_usance_lc(
    record_id: str,
    request: SettleUsanceLCRequest,
    x_trade_approval_code: Optional[str] = Header(None),
    user: Dict[str, Any] = Depends(_get_user_context),
):
    _require_approval(user, x_trade_approval_code)
    try:
        record = manager.settle(
            record_id,
            audit_context=_approval_audit_context(user),
            **request.model_dump(),
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    return {"status": "success", "record": _serialize(record)}
