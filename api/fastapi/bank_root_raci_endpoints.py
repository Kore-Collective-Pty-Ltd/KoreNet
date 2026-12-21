"""
Bank Root RACI Endpoints — governance enforcement surface.

Source of truth: config/governance/korenet-bank-root-raci.json
Enforcement:    governance/bank-root/bank_root_raci.py
Policy mirror:  policy/korenet/bankroot_raci.rego (OPA PDP)

Endpoints are read/evaluate only — they never activate routes themselves.
All decisions are fail-closed: an unloadable or invalid RACI config returns
HTTP 503 rather than silently allowing anything.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

_ROUTER_DIR = Path(__file__).resolve().parent          # api/fastapi
# Repo checkout: api/fastapi -> repo root is parents[1]. Container image:
# this file lands at /app/, so governance/ + config/ live directly under _ROUTER_DIR.
_REPO_CANDIDATE = _ROUTER_DIR.parents[1] if len(_ROUTER_DIR.parents) > 1 else _ROUTER_DIR
_REPO_ROOT = (
    _REPO_CANDIDATE
    if (_REPO_CANDIDATE / "governance" / "bank-root").is_dir()
    else _ROUTER_DIR
)
_RACIMPL_PATH = _REPO_ROOT / "governance" / "bank-root" / "bank_root_raci.py"
_CONFIG_PATH = _REPO_ROOT / "config" / "governance" / "korenet-bank-root-raci.json"


def _load_raci_impl():
    """Load bank_root_raci.py by file path (it is not an installed package)."""
    module_name = "korenet_bank_root_raci_impl"
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(module_name, _RACIMPL_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {_RACIMPL_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


_impl = None
_impl_error: Optional[str] = None
_rac = None
_rac_error: Optional[str] = None


def _get_impl():
    global _impl, _impl_error
    if _impl is None and _impl_error is None:
        try:
            _impl = _load_raci_impl()
        except Exception as exc:  # noqa: BLE001
            _impl_error = str(exc)
    if _impl is None:
        raise HTTPException(status_code=503, detail=f"RACI enforcement module unavailable: {_impl_error}")
    return _impl


def _get_rac():
    """Load + validate the RACI config once. Fail closed on any error."""
    global _rac, _rac_error
    if _rac is None and _rac_error is None:
        try:
            impl = _get_impl()
            _rac = impl.BankRootRac.from_file(_CONFIG_PATH)
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            _rac_error = str(exc)
    if _rac is None:
        raise HTTPException(status_code=503, detail=f"RACI config invalid: {_rac_error}")
    return _rac


router = APIRouter(prefix="/api/v1/bank-root-raci", tags=["Bank Root RACI"])


class GateEvaluateRequest(BaseModel):
    gate_statuses: Dict[str, str] = Field(default_factory=dict)


class AuthorizeRequest(BaseModel):
    action: str
    actor_role: str
    co_approver_roles: List[str] = Field(default_factory=list)
    compliance_status: Optional[str] = None
    gate_statuses: Optional[Dict[str, str]] = None


@router.get("/health")
async def health():
    try:
        rac = _get_rac()
        return {"status": "OK", "configurationType": "KORENET_BANK_ROOT_RACI",
                "workstreams": len(rac.workstreams), "roles": len(rac.roles)}
    except HTTPException as exc:
        return {"status": "DEGRADED", "detail": exc.detail}


@router.get("/workstreams")
async def workstreams():
    rac = _get_rac()
    return {"workstreams": rac.workstreams}


@router.get("/roles")
async def roles():
    rac = _get_rac()
    return {"roles": rac.roles}


@router.get("/verification")
async def verification():
    impl = _get_impl()
    rac = _get_rac()
    actual = impl.verification_result(rac)
    expected = rac._cfg.get("verificationCommand", {}).get("expectedResult", {})
    mismatches = {k: {"expected": v, "actual": actual.get(k)}
                  for k, v in expected.items() if actual.get(k) != v}
    return {"actual": actual, "expected": expected, "mismatches": mismatches,
            "passed": not mismatches}


@router.post("/gate/evaluate")
async def gate_evaluate(body: GateEvaluateRequest):
    rac = _get_rac()
    result = rac.evaluate_activation_gate(body.gate_statuses)
    return {"enabled": result.enabled, "result": result.result,
            "satisfied": result.satisfied, "failures": result.failures}


@router.post("/authorize")
async def authorize(body: AuthorizeRequest):
    """Separation-of-duties / prohibited-action check for a governed action.

    For ACTIVATE_PRODUCTION_ROUTE the root activation gate is also evaluated
    when gate_statuses are supplied; both must pass.
    """
    impl = _get_impl()
    rac = _get_rac()

    if body.action == impl.ACTION_ACTIVATE_PRODUCTION_ROUTE:
        return rac.authorize_production_activation(
            body.actor_role,
            co_approver_roles=body.co_approver_roles,
            gate_statuses=body.gate_statuses,
        )

    decision = rac.separation_of_duties_check(
        body.action,
        body.actor_role,
        co_approver_roles=body.co_approver_roles,
        compliance_status=body.compliance_status,
    )
    return {"allowed": decision.allowed, "rule": decision.rule, "reason": decision.reason}
