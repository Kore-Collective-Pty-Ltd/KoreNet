"""Finance module - budgets, invoices, expenses, cashflow and financial KPIs.

Invoices and expenses are event-sourced; budget consumption, AR/AP positions,
DSO and cashflow are projected live from the streams. Every mutation is sealed
and fanned out to the Service Bus.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .core import EntityStore, module_health, numeric_insights, status_breakdown
from ..business_module_base import utc_now

router = APIRouter(prefix="/api/v1/finance", tags=["Business Suite - Finance"])

_BUDGETS = EntityStore(
    "fin_budget", id_prefix="BUD", entity_key="budget_id",
    created_action="BUDGET_CREATED", updated_action="BUDGET_UPDATED",
)
_INVOICES = EntityStore(
    "fin_invoice", id_prefix="INV", entity_key="invoice_id",
    created_action="INVOICE_ISSUED", updated_action="INVOICE_UPDATED",
)
_EXPENSES = EntityStore(
    "fin_expense", id_prefix="EXP", entity_key="expense_id",
    created_action="EXPENSE_RECORDED", updated_action="EXPENSE_UPDATED",
)


class BudgetCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    period: str = Field(..., max_length=32)
    department_id: Optional[str] = None
    amount: float = Field(..., gt=0)
    currency: str = Field(default="ZAR", max_length=8)


class InvoiceCreate(BaseModel):
    counterparty: str = Field(..., min_length=2, max_length=200)
    direction: str = Field(default="receivable", description="receivable|payable")
    amount: float = Field(..., gt=0)
    currency: str = Field(default="ZAR", max_length=8)
    issue_date: str
    due_date: str
    description: str = Field(default="", max_length=1000)


class ExpenseCreate(BaseModel):
    budget_id: Optional[str] = None
    category: str = Field(..., min_length=2, max_length=80)
    amount: float = Field(..., gt=0)
    currency: str = Field(default="ZAR", max_length=8)
    incurred_by: str = Field(..., min_length=2, max_length=160)
    date: str
    memo: str = Field(default="", max_length=500)


@router.get("/health")
def finance_health() -> Dict[str, Any]:
    return module_health("fin_invoice", "finance", _INVOICES.count())


# ?? Budgets ???????????????????????????????????????????????????????????????????
@router.post("/budgets")
def create_budget(req: BudgetCreate) -> Dict[str, Any]:
    return _BUDGETS.create(req.model_dump())


@router.get("/budgets")
def list_budgets() -> Dict[str, Any]:
    budgets = _BUDGETS.list()
    expenses = _EXPENSES.list()
    spend: Dict[str, float] = {}
    for e in expenses:
        bid = e.get("budget_id")
        if bid:
            spend[bid] = round(spend.get(bid, 0.0) + float(e.get("amount", 0)), 2)
    for b in budgets:
        consumed = spend.get(b["budget_id"], 0.0)
        b["consumed"] = consumed
        b["remaining"] = round(float(b.get("amount", 0)) - consumed, 2)
        b["utilisation_pct"] = round(consumed / float(b["amount"]) * 100, 2) if b.get("amount") else 0.0
    return {"total": len(budgets), "budgets": budgets}


# ?? Invoices ??????????????????????????????????????????????????????????????????
@router.post("/invoices")
def create_invoice(req: InvoiceCreate) -> Dict[str, Any]:
    if req.direction not in ("receivable", "payable"):
        raise HTTPException(status_code=422, detail="direction must be receivable|payable")
    data = req.model_dump()
    data["status"] = "open"
    return _INVOICES.create(data, alert=req.amount >= 100000)


@router.get("/invoices")
def list_invoices(status: Optional[str] = Query(default=None),
                  direction: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _INVOICES.list(filters={"status": status, "direction": direction})
    return {"total": len(items), "invoices": items}


@router.post("/invoices/{invoice_id}/pay")
def pay_invoice(invoice_id: str) -> Dict[str, Any]:
    return _INVOICES.update(invoice_id, {"status": "paid", "paid_at": utc_now()}, alert=True)


# ?? Expenses ??????????????????????????????????????????????????????????????????
@router.post("/expenses")
def record_expense(req: ExpenseCreate) -> Dict[str, Any]:
    if req.budget_id:
        _BUDGETS.get(req.budget_id)
    data = req.model_dump()
    data["status"] = "recorded"
    return _EXPENSES.create(data)


@router.get("/expenses")
def list_expenses(budget_id: Optional[str] = Query(default=None),
                  category: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _EXPENSES.list(filters={"budget_id": budget_id, "category": category})
    return {"total": len(items), "expenses": items}


# ?? KPIs / cashflow ?????????????????????????????????????????????????????????????
@router.get("/dashboard")
def finance_dashboard() -> Dict[str, Any]:
    invoices = _INVOICES.list()
    expenses = _EXPENSES.list()
    receivables = [i for i in invoices if i.get("direction") == "receivable"]
    payables = [i for i in invoices if i.get("direction") == "payable"]

    def _open_sum(items: List[Dict[str, Any]]) -> float:
        return round(sum(float(i.get("amount", 0)) for i in items if i.get("status") == "open"), 2)

    ar_open = _open_sum(receivables)
    ap_open = _open_sum(payables)
    total_expense = round(sum(float(e.get("amount", 0)) for e in expenses), 2)
    revenue_collected = round(
        sum(float(i.get("amount", 0)) for i in receivables if i.get("status") == "paid"), 2
    )
    return {
        "accounts_receivable_open": ar_open,
        "accounts_payable_open": ap_open,
        "net_working_position": round(ar_open - ap_open, 2),
        "revenue_collected": revenue_collected,
        "total_expense": total_expense,
        "net_cashflow": round(revenue_collected - total_expense, 2),
        "invoices_by_status": status_breakdown(invoices),
        "expense_by_category": status_breakdown(expenses, "category"),
        "expense_analytics": numeric_insights([float(e.get("amount", 0)) for e in expenses]),
        "budgets_total": _BUDGETS.count(),
        "timestamp": utc_now(),
    }
