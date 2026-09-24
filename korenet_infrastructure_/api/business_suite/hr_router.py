"""HR module - employees, departments, leave, attendance, payroll, performance.

Event-sourced on the shared sovereign fabric; every mutation is fail-gated,
Omega777-sealed, persisted to the audit-trail event store and fanned out to the
Service Bus. No stubs, no in-memory-only state.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .core import EntityStore, module_health, numeric_insights, status_breakdown
from ..business_module_base import utc_now

router = APIRouter(prefix="/api/v1/hr", tags=["Business Suite - HR"])

_EMPLOYEES = EntityStore(
    "hr_employee", id_prefix="EMP", entity_key="employee_id",
    created_action="EMPLOYEE_CREATED", updated_action="EMPLOYEE_UPDATED",
    deleted_action="EMPLOYEE_TERMINATED",
)
_DEPARTMENTS = EntityStore(
    "hr_department", id_prefix="DEPT", entity_key="department_id",
    created_action="DEPARTMENT_CREATED", updated_action="DEPARTMENT_UPDATED",
)
_LEAVE = EntityStore(
    "hr_leave_request", id_prefix="LV", entity_key="request_id",
    created_action="LEAVE_REQUEST_CREATED", updated_action="LEAVE_REQUEST_UPDATED",
)
_ATTENDANCE = EntityStore(
    "hr_attendance", id_prefix="ATT", entity_key="record_id",
    created_action="ATTENDANCE_CLOCK_IN", updated_action="ATTENDANCE_CLOCK_OUT",
)
_PAYROLL = EntityStore(
    "hr_payroll_run", id_prefix="PAY", entity_key="run_id",
    created_action="PAYROLL_RUN_CREATED", updated_action="PAYROLL_RUN_FINALIZED",
)
_PERFORMANCE = EntityStore(
    "hr_performance", id_prefix="PERF", entity_key="review_id",
    created_action="PERFORMANCE_REVIEW_CREATED", updated_action="PERFORMANCE_REVIEW_UPDATED",
)


# ?? Models ????????????????????????????????????????????????????????????????????
class EmployeeCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=160)
    email: str = Field(..., min_length=5, max_length=254)
    department_id: Optional[str] = None
    title: str = Field(default="", max_length=160)
    employment_type: str = Field(default="full_time", description="full_time|part_time|contract")
    base_salary: float = Field(default=0.0, ge=0)
    currency: str = Field(default="ZAR", max_length=8)
    start_date: Optional[str] = None
    manager_id: Optional[str] = None


class EmployeeUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=160)
    department_id: Optional[str] = None
    title: Optional[str] = Field(default=None, max_length=160)
    base_salary: Optional[float] = Field(default=None, ge=0)
    manager_id: Optional[str] = None
    status: Optional[str] = None


class DepartmentCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    cost_centre: str = Field(default="", max_length=64)
    head_employee_id: Optional[str] = None


class LeaveRequestCreate(BaseModel):
    employee_id: str = Field(..., min_length=2)
    leave_type: str = Field(default="annual", description="annual|sick|parental|unpaid|study")
    start_date: str
    end_date: str
    days: float = Field(..., gt=0)
    reason: str = Field(default="", max_length=500)


class LeaveDecision(BaseModel):
    decision: str = Field(..., description="approved|rejected")
    approver: str = Field(..., min_length=2)
    note: str = Field(default="", max_length=500)


class ClockIn(BaseModel):
    employee_id: str
    location: str = Field(default="", max_length=160)


class ClockOut(BaseModel):
    hours: float = Field(..., gt=0, le=24)


class PayrollRunCreate(BaseModel):
    period: str = Field(..., description="e.g. 2026-06")
    currency: str = Field(default="ZAR", max_length=8)
    notes: str = Field(default="", max_length=500)


class PerformanceReviewCreate(BaseModel):
    employee_id: str = Field(..., min_length=2)
    reviewer: str = Field(..., min_length=2)
    period: str = Field(..., max_length=32)
    rating: float = Field(..., ge=1, le=5)
    summary: str = Field(default="", max_length=2000)


# ?? Employees ??????????????????????????????????????????????????????????????????
@router.get("/health")
def hr_health() -> Dict[str, Any]:
    return module_health("hr_employee", "hr", _EMPLOYEES.count())


@router.post("/employees")
def create_employee(req: EmployeeCreate) -> Dict[str, Any]:
    return _EMPLOYEES.create(req.model_dump())


@router.get("/employees")
def list_employees(department_id: Optional[str] = Query(default=None),
                   status: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _EMPLOYEES.list(filters={"department_id": department_id, "status": status})
    return {"total": len(items), "employees": items}


@router.get("/employees/{employee_id}")
def get_employee(employee_id: str) -> Dict[str, Any]:
    return _EMPLOYEES.get(employee_id)


@router.patch("/employees/{employee_id}")
def update_employee(employee_id: str, req: EmployeeUpdate) -> Dict[str, Any]:
    return _EMPLOYEES.update(employee_id, req.model_dump(exclude_none=True))


@router.delete("/employees/{employee_id}")
def terminate_employee(employee_id: str) -> Dict[str, Any]:
    return _EMPLOYEES.delete(employee_id)


# ?? Departments ?????????????????????????????????????????????????????????????????
@router.post("/departments")
def create_department(req: DepartmentCreate) -> Dict[str, Any]:
    return _DEPARTMENTS.create(req.model_dump())


@router.get("/departments")
def list_departments() -> Dict[str, Any]:
    items = _DEPARTMENTS.list()
    return {"total": len(items), "departments": items}


# ?? Leave ???????????????????????????????????????????????????????????????????????
@router.post("/leave")
def create_leave(req: LeaveRequestCreate) -> Dict[str, Any]:
    _EMPLOYEES.get(req.employee_id)
    data = req.model_dump()
    data["status"] = "pending"
    return _LEAVE.create(data, alert=True)


@router.get("/leave")
def list_leave(employee_id: Optional[str] = Query(default=None),
               status: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _LEAVE.list(filters={"employee_id": employee_id, "status": status})
    return {"total": len(items), "leave_requests": items}


@router.post("/leave/{request_id}/decision")
def decide_leave(request_id: str, req: LeaveDecision) -> Dict[str, Any]:
    if req.decision not in ("approved", "rejected"):
        raise HTTPException(status_code=422, detail="decision must be approved|rejected")
    return _LEAVE.update(request_id, {
        "status": req.decision, "approver": req.approver,
        "decision_note": req.note, "decided_at": utc_now(),
    }, alert=True)


# ?? Attendance ????????????????????????????????????????????????????????????????????
@router.post("/attendance/clock-in")
def clock_in(req: ClockIn) -> Dict[str, Any]:
    _EMPLOYEES.get(req.employee_id)
    data = req.model_dump()
    data.update({"status": "open", "clock_in_at": utc_now()})
    return _ATTENDANCE.create(data)


@router.post("/attendance/{record_id}/clock-out")
def clock_out(record_id: str, req: ClockOut) -> Dict[str, Any]:
    return _ATTENDANCE.update(record_id, {
        "status": "closed", "hours": req.hours, "clock_out_at": utc_now(),
    })


@router.get("/attendance")
def list_attendance(employee_id: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _ATTENDANCE.list(filters={"employee_id": employee_id})
    return {"total": len(items), "attendance": items}


# ?? Payroll ????????????????????????????????????????????????????????????????????????
@router.post("/payroll/runs")
def create_payroll_run(req: PayrollRunCreate) -> Dict[str, Any]:
    employees = _EMPLOYEES.list(filters={"status": "active"})
    lines = [{
        "employee_id": e["employee_id"], "full_name": e.get("full_name", ""),
        "gross": float(e.get("base_salary", 0.0)),
    } for e in employees]
    total = round(sum(line["gross"] for line in lines), 2)
    data = req.model_dump()
    data.update({"status": "draft", "lines": lines, "headcount": len(lines), "gross_total": total})
    return _PAYROLL.create(data, alert=True)


@router.get("/payroll/runs")
def list_payroll_runs() -> Dict[str, Any]:
    items = _PAYROLL.list()
    return {"total": len(items), "runs": items}


@router.post("/payroll/runs/{run_id}/finalize")
def finalize_payroll(run_id: str) -> Dict[str, Any]:
    return _PAYROLL.update(run_id, {"status": "finalized", "finalized_at": utc_now()}, alert=True)


# ?? Performance ???????????????????????????????????????????????????????????????????
@router.post("/performance")
def create_review(req: PerformanceReviewCreate) -> Dict[str, Any]:
    _EMPLOYEES.get(req.employee_id)
    return _PERFORMANCE.create(req.model_dump())


@router.get("/performance")
def list_reviews(employee_id: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _PERFORMANCE.list(filters={"employee_id": employee_id})
    return {"total": len(items), "reviews": items}


# ?? Dashboard + analytics ????????????????????????????????????????????????????????
@router.get("/dashboard")
def hr_dashboard() -> Dict[str, Any]:
    employees = _EMPLOYEES.list()
    leave = _LEAVE.list()
    reviews = _PERFORMANCE.list()
    salary_insights = numeric_insights([float(e.get("base_salary", 0.0)) for e in employees])
    rating_insights = numeric_insights([float(r.get("rating", 0.0)) for r in reviews])
    return {
        "headcount": len(employees),
        "departments": _DEPARTMENTS.count(),
        "employees_by_status": status_breakdown(employees),
        "employees_by_type": status_breakdown(employees, "employment_type"),
        "leave_by_status": status_breakdown(leave),
        "pending_leave": len([l for l in leave if l.get("status") == "pending"]),
        "payroll_runs": _PAYROLL.count(),
        "salary_analytics": salary_insights,
        "performance_rating_analytics": rating_insights,
        "timestamp": utc_now(),
    }
