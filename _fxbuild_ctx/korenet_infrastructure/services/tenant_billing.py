"""
Tenant Billing & Metering - Round 11 Feature 3.
Usage tracking, billing cycle management, invoice generation.
"""
from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

class BillingCycle(Enum):
    MONTHLY = "MONTHLY"
    QUARTERLY = "QUARTERLY"
    ANNUAL = "ANNUAL"

class InvoiceStatus(Enum):
    DRAFT = "DRAFT"
    ISSUED = "ISSUED"
    PAID = "PAID"
    OVERDUE = "OVERDUE"
    CANCELLED = "CANCELLED"

class MeterType(Enum):
    API_CALLS = "API_CALLS"
    PAYMENTS_PROCESSED = "PAYMENTS_PROCESSED"
    DATA_TRANSFER_MB = "DATA_TRANSFER_MB"
    ACTIVE_USERS = "ACTIVE_USERS"
    STORAGE_GB = "STORAGE_GB"

@dataclass
class UsageRecord:
    record_id: str = field(default_factory=lambda: f"USG-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    meter_type: MeterType = MeterType.API_CALLS
    quantity: float = 0.0
    unit_price_zar: float = 0.0
    total_zar: float = 0.0
    period_start: str = ""
    period_end: str = ""
    recorded_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"record_id": self.record_id, "tenant_id": self.tenant_id, "meter_type": self.meter_type.value, "quantity": self.quantity, "unit_price_zar": self.unit_price_zar, "total_zar": round(self.total_zar, 2), "period_start": self.period_start, "period_end": self.period_end, "recorded_at": self.recorded_at}

@dataclass
class Invoice:
    invoice_id: str = field(default_factory=lambda: f"INV-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    status: InvoiceStatus = InvoiceStatus.DRAFT
    cycle: BillingCycle = BillingCycle.MONTHLY
    line_items: List[UsageRecord] = field(default_factory=list)
    subtotal_zar: float = 0.0
    vat_zar: float = 0.0
    total_zar: float = 0.0
    period_start: str = ""
    period_end: str = ""
    due_date: str = ""
    issued_at: str = ""
    paid_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"invoice_id": self.invoice_id, "tenant_id": self.tenant_id, "status": self.status.value, "cycle": self.cycle.value, "line_items": len(self.line_items), "subtotal_zar": round(self.subtotal_zar, 2), "vat_zar": round(self.vat_zar, 2), "total_zar": round(self.total_zar, 2), "period_start": self.period_start, "period_end": self.period_end, "due_date": self.due_date, "issued_at": self.issued_at, "paid_at": self.paid_at, "created_at": self.created_at}

DEFAULT_PRICING = {MeterType.API_CALLS: 0.005, MeterType.PAYMENTS_PROCESSED: 2.50, MeterType.DATA_TRANSFER_MB: 0.10, MeterType.ACTIVE_USERS: 50.0, MeterType.STORAGE_GB: 5.0}
VAT_RATE = 0.15

class TenantBillingManager:
    """Manages tenant billing, metering, and invoice generation."""
    def __init__(self) -> None:
        self._usage: List[UsageRecord] = []
        self._invoices: Dict[str, Invoice] = {}
        self._tenant_pricing: Dict[str, Dict[MeterType, float]] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def set_pricing(self, tenant_id: str, meter_type: str, unit_price_zar: float) -> None:
        if tenant_id not in self._tenant_pricing:
            self._tenant_pricing[tenant_id] = {}
        self._tenant_pricing[tenant_id][MeterType(meter_type)] = unit_price_zar

    def _get_unit_price(self, tenant_id: str, meter_type: MeterType) -> float:
        return self._tenant_pricing.get(tenant_id, {}).get(meter_type, DEFAULT_PRICING.get(meter_type, 0.0))

    def record_usage(self, tenant_id: str, meter_type: str = "API_CALLS", quantity: float = 1.0) -> UsageRecord:
        mt = MeterType(meter_type)
        unit_price = self._get_unit_price(tenant_id, mt)
        now = datetime.now(timezone.utc)
        record = UsageRecord(tenant_id=tenant_id, meter_type=mt, quantity=quantity, unit_price_zar=unit_price, total_zar=quantity * unit_price, period_start=now.replace(day=1).isoformat(), period_end=now.isoformat())
        self._usage.append(record)
        return record

    def generate_invoice(self, tenant_id: str, cycle: str = "MONTHLY") -> Invoice:
        bc = BillingCycle(cycle)
        now = datetime.now(timezone.utc)
        tenant_usage = [u for u in self._usage if u.tenant_id == tenant_id]
        subtotal = sum(u.total_zar for u in tenant_usage)
        vat = round(subtotal * VAT_RATE, 2)
        total = round(subtotal + vat, 2)
        days_map = {BillingCycle.MONTHLY: 30, BillingCycle.QUARTERLY: 90, BillingCycle.ANNUAL: 365}
        due = now + timedelta(days=days_map.get(bc, 30))
        invoice = Invoice(tenant_id=tenant_id, cycle=bc, line_items=tenant_usage, subtotal_zar=subtotal, vat_zar=vat, total_zar=total, period_start=tenant_usage[0].period_start if tenant_usage else now.isoformat(), period_end=now.isoformat(), due_date=due.isoformat())
        self._invoices[invoice.invoice_id] = invoice
        return invoice

    def issue_invoice(self, invoice_id: str) -> Invoice:
        if invoice_id not in self._invoices: raise ValueError(f"Invoice {invoice_id} not found")
        inv = self._invoices[invoice_id]
        inv.status = InvoiceStatus.ISSUED
        inv.issued_at = datetime.now(timezone.utc).isoformat()
        return inv

    def pay_invoice(self, invoice_id: str) -> Invoice:
        if invoice_id not in self._invoices: raise ValueError(f"Invoice {invoice_id} not found")
        inv = self._invoices[invoice_id]
        inv.status = InvoiceStatus.PAID
        inv.paid_at = datetime.now(timezone.utc).isoformat()
        return inv

    def get_invoice(self, invoice_id: str) -> Optional[Invoice]:
        return self._invoices.get(invoice_id)

    def list_invoices(self, tenant_id: Optional[str] = None, status: Optional[str] = None) -> List[Invoice]:
        invoices = list(self._invoices.values())
        if tenant_id: invoices = [i for i in invoices if i.tenant_id == tenant_id]
        if status:
            try:
                s = InvoiceStatus(status)
                invoices = [i for i in invoices if i.status == s]
            except ValueError: pass
        return sorted(invoices, key=lambda i: i.created_at, reverse=True)

    def get_usage(self, tenant_id: str, meter_type: Optional[str] = None) -> List[UsageRecord]:
        records = [u for u in self._usage if u.tenant_id == tenant_id]
        if meter_type:
            try:
                mt = MeterType(meter_type)
                records = [u for u in records if u.meter_type == mt]
            except ValueError: pass
        return records

    def get_dashboard(self) -> Dict[str, Any]:
        all_inv = list(self._invoices.values())
        return {"total_usage_records": len(self._usage), "total_invoices": len(all_inv), "draft": sum(1 for i in all_inv if i.status == InvoiceStatus.DRAFT), "issued": sum(1 for i in all_inv if i.status == InvoiceStatus.ISSUED), "paid": sum(1 for i in all_inv if i.status == InvoiceStatus.PAID), "overdue": sum(1 for i in all_inv if i.status == InvoiceStatus.OVERDUE), "total_revenue_zar": round(sum(i.total_zar for i in all_inv if i.status == InvoiceStatus.PAID), 2), "total_outstanding_zar": round(sum(i.total_zar for i in all_inv if i.status in (InvoiceStatus.ISSUED, InvoiceStatus.OVERDUE)), 2), "unique_tenants": len(set(u.tenant_id for u in self._usage)), "initialized_at": self._initialized_at}
