"""PMO + Project Management router with strict failgates.

Guardrails enforced:
- No in-memory/dev persistence fallback (PostgreSQL must be available)
- No mock/simulated/static/stub payload content
- No demo/test sample data acceptance
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field

from ..persistence import get_database

router = APIRouter(tags=["Project Office", "Project Management"])

_PROJECTS_MODULE = "projects"
_PMO_MODULE = "pmo"

_FAILGATED_TEXT_PATTERN = re.compile(
    r"\b(mock|stub|simulate|simulation|dummy|fake|sample|test-data|hardcoded|static-data|fixture|sandbox|lorem)\b",
    flags=re.IGNORECASE,
)


class ProjectCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)
    owner: str = Field(..., min_length=2, max_length=120)
    status: str = Field(default="planned", description="planned|active|on_hold|done|archived")
    priority: str = Field(default="medium", description="low|medium|high|critical")
    due_date: Optional[str] = Field(default=None, description="ISO date string")


class ProjectUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    owner: Optional[str] = Field(default=None, min_length=2, max_length=120)
    status: Optional[str] = Field(default=None, description="planned|active|on_hold|done|archived")
    priority: Optional[str] = Field(default=None, description="low|medium|high|critical")
    due_date: Optional[str] = None


class ProjectTaskCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    assignee: str = Field(default="", max_length=120)
    status: str = Field(default="todo", description="todo|in_progress|blocked|done")
    due_date: Optional[str] = None


class PMOInitiativeCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    sponsor: str = Field(..., min_length=2, max_length=120)
    objective: str = Field(default="", max_length=3000)
    status: str = Field(default="proposed", description="proposed|approved|in_progress|completed|cancelled")
    project_ids: List[str] = Field(default_factory=list)


class PMOAccessUserRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=254)
    full_name: str = Field(..., min_length=2, max_length=120)
    role: str = Field(default="member", description="owner|admin|member|viewer")


class PMOBootstrapUsersRequest(BaseModel):
    include_default_main_users: bool = True
    additional_users: List[PMOAccessUserRequest] = Field(default_factory=list)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _db():
    return get_database(module="persistence")


def _require_real_pg() -> None:
    db = _db()
    pg_available = bool(getattr(db, "_pg_available", False))
    if not pg_available:
        raise HTTPException(
            status_code=503,
            detail="FAILGATED: PostgreSQL persistence is required (in-memory fallback is blocked).",
        )


def _assert_not_stubbed(value: Any) -> None:
    if isinstance(value, str):
        if _FAILGATED_TEXT_PATTERN.search(value):
            raise HTTPException(
                status_code=422,
                detail="FAILGATED: mock/static/simulation/stub content is not allowed.",
            )
        return

    if isinstance(value, dict):
        for v in value.values():
            _assert_not_stubbed(v)
        return

    if isinstance(value, list):
        for v in value:
            _assert_not_stubbed(v)


def _parse_payload(raw: str) -> Dict[str, Any]:
    try:
        return json.loads(raw) if raw else {}
    except Exception:
        return {}


def _normalize_korenet_email(email: str) -> str:
    normalized = (email or "").strip().lower()
    if not normalized or "@" not in normalized:
        raise HTTPException(status_code=422, detail="Email must be valid.")
    if not normalized.endswith("@korenet.cloud"):
        raise HTTPException(
            status_code=422,
            detail="Only korenet.cloud mail users are allowed for this access list.",
        )
    return normalized


def _pdf_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_intro_pdf(lines: List[str]) -> bytes:
    safe_lines = [_pdf_escape(line) for line in lines]
    stream_lines = ["BT", "/F1 12 Tf", "50 790 Td"]
    first = True
    for line in safe_lines:
        if not first:
            stream_lines.append("0 -16 Td")
        stream_lines.append(f"({line}) Tj")
        first = False
    stream_lines.append("ET")
    content = "\n".join(stream_lines).encode("utf-8")

    objects: List[bytes] = []
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n")
    objects.append(
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>\nendobj\n"
    )
    objects.append(
        f"4 0 obj\n<< /Length {len(content)} >>\nstream\n".encode("utf-8")
        + content
        + b"\nendstream\nendobj\n"
    )
    objects.append(b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

    header = b"%PDF-1.4\n"
    body = b""
    offsets = [0]
    cursor = len(header)
    for obj in objects:
        offsets.append(cursor)
        body += obj
        cursor += len(obj)

    xref_start = len(header) + len(body)
    xref = [f"xref\n0 {len(offsets)}\n".encode("utf-8")]
    xref.append(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        xref.append(f"{off:010d} 00000 n \n".encode("utf-8"))

    trailer = (
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF\n".encode(
            "utf-8"
        )
    )

    return header + body + b"".join(xref) + trailer


def _persist_event(module: str, action: str, entity_id: str, payload: Dict[str, Any]) -> str:
    _require_real_pg()
    _assert_not_stubbed(payload)
    return _db().save_audit(
        action=action,
        entity_id=entity_id,
        details=json.dumps(payload, default=str),
        module=module,
    )


def _rebuild_projects(limit: int = 5000) -> Dict[str, Dict[str, Any]]:
    _require_real_pg()
    events = _db().get_audit_trail(module=_PROJECTS_MODULE, limit=limit)
    events = sorted(events, key=lambda e: e.get("timestamp", ""))

    state: Dict[str, Dict[str, Any]] = {}
    for event in events:
        action = (event.get("action") or "").upper()
        project_id = event.get("entity_id")
        payload = _parse_payload(event.get("details", ""))

        if not project_id:
            continue

        if action == "PROJECT_CREATED":
            state[project_id] = payload
        elif action == "PROJECT_UPDATED" and project_id in state:
            state[project_id].update(payload)
            state[project_id]["updated_at"] = payload.get("updated_at", _utc_now())
        elif action == "PROJECT_TASK_ADDED" and project_id in state:
            task = payload.get("task") or {}
            state[project_id].setdefault("tasks", []).append(task)
            state[project_id]["updated_at"] = payload.get("updated_at", _utc_now())
        elif action == "PROJECT_ARCHIVED" and project_id in state:
            state[project_id]["status"] = "archived"
            state[project_id]["updated_at"] = payload.get("updated_at", _utc_now())

    return state


def _rebuild_initiatives(limit: int = 5000) -> Dict[str, Dict[str, Any]]:
    _require_real_pg()
    events = _db().get_audit_trail(module=_PMO_MODULE, limit=limit)
    events = sorted(events, key=lambda e: e.get("timestamp", ""))

    state: Dict[str, Dict[str, Any]] = {}
    for event in events:
        action = (event.get("action") or "").upper()
        initiative_id = event.get("entity_id")
        payload = _parse_payload(event.get("details", ""))

        if not initiative_id:
            continue

        if action == "PMO_INITIATIVE_CREATED":
            state[initiative_id] = payload
        elif action == "PMO_INITIATIVE_UPDATED" and initiative_id in state:
            state[initiative_id].update(payload)
            state[initiative_id]["updated_at"] = payload.get("updated_at", _utc_now())

    return state


def _rebuild_access_users(limit: int = 5000) -> Dict[str, Dict[str, Any]]:
    _require_real_pg()
    events = _db().get_audit_trail(module=_PMO_MODULE, limit=limit)
    events = sorted(events, key=lambda e: e.get("timestamp", ""))

    state: Dict[str, Dict[str, Any]] = {}
    for event in events:
        action = (event.get("action") or "").upper()
        payload = _parse_payload(event.get("details", ""))
        email = (payload.get("email") or "").strip().lower()
        if not email:
            continue

        if action in ("PMO_ACCESS_USER_ADDED", "PMO_ACCESS_USER_UPDATED"):
            state[email] = payload
        elif action == "PMO_ACCESS_USER_REMOVED" and email in state:
            state.pop(email, None)

    return state


@router.get("/api/v1/projects/health")
def projects_health() -> Dict[str, Any]:
    projects = _rebuild_projects(limit=2000)
    return {
        "status": "ok",
        "module": "project-management",
        "projects": len(projects),
        "storage": "postgres-audit-trail",
        "failgate": "strict",
        "timestamp": _utc_now(),
    }


@router.post("/api/v1/projects")
def create_project(request: ProjectCreateRequest) -> Dict[str, Any]:
    payload = request.model_dump()
    _assert_not_stubbed(payload)

    project_id = f"PRJ-{uuid.uuid4().hex[:10].upper()}"
    now = _utc_now()
    project = {
        "project_id": project_id,
        "name": request.name,
        "description": request.description,
        "owner": request.owner,
        "status": request.status,
        "priority": request.priority,
        "due_date": request.due_date,
        "tasks": [],
        "created_at": now,
        "updated_at": now,
    }

    _persist_event(_PROJECTS_MODULE, "PROJECT_CREATED", project_id, project)
    return project


@router.get("/api/v1/projects")
def list_projects(
    status: Optional[str] = Query(default=None),
    owner: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    _assert_not_stubbed({"status": status or "", "owner": owner or ""})
    projects = list(_rebuild_projects().values())
    if status:
        projects = [p for p in projects if str(p.get("status", "")).lower() == status.lower()]
    if owner:
        projects = [p for p in projects if str(p.get("owner", "")).lower() == owner.lower()]
    projects.sort(key=lambda p: p.get("updated_at", ""), reverse=True)
    return {"total": len(projects), "projects": projects}


@router.get("/api/v1/projects/{project_id}")
def get_project(project_id: str) -> Dict[str, Any]:
    _assert_not_stubbed(project_id)
    projects = _rebuild_projects()
    if project_id not in projects:
        raise HTTPException(status_code=404, detail=f"Project not found: {project_id}")
    return projects[project_id]


@router.patch("/api/v1/projects/{project_id}")
def update_project(project_id: str, request: ProjectUpdateRequest) -> Dict[str, Any]:
    _assert_not_stubbed(project_id)
    projects = _rebuild_projects()
    if project_id not in projects:
        raise HTTPException(status_code=404, detail=f"Project not found: {project_id}")

    updates = request.model_dump(exclude_none=True)
    _assert_not_stubbed(updates)
    updates["updated_at"] = _utc_now()
    _persist_event(_PROJECTS_MODULE, "PROJECT_UPDATED", project_id, updates)

    updated = projects[project_id].copy()
    updated.update(updates)
    return updated


@router.post("/api/v1/projects/{project_id}/tasks")
def add_project_task(project_id: str, request: ProjectTaskCreateRequest) -> Dict[str, Any]:
    _assert_not_stubbed(project_id)
    _assert_not_stubbed(request.model_dump())

    projects = _rebuild_projects()
    if project_id not in projects:
        raise HTTPException(status_code=404, detail=f"Project not found: {project_id}")

    task = {
        "task_id": f"TSK-{uuid.uuid4().hex[:10].upper()}",
        "title": request.title,
        "assignee": request.assignee,
        "status": request.status,
        "due_date": request.due_date,
        "created_at": _utc_now(),
    }

    _persist_event(
        _PROJECTS_MODULE,
        "PROJECT_TASK_ADDED",
        project_id,
        {"task": task, "updated_at": _utc_now()},
    )
    return task


@router.get("/api/v1/projects/{project_id}/tasks")
def list_project_tasks(project_id: str) -> Dict[str, Any]:
    _assert_not_stubbed(project_id)
    project = get_project(project_id)
    tasks = project.get("tasks", [])
    return {"project_id": project_id, "total": len(tasks), "tasks": tasks}


@router.post("/api/v1/pmo/initiatives")
def create_initiative(request: PMOInitiativeCreateRequest) -> Dict[str, Any]:
    payload = request.model_dump()
    _assert_not_stubbed(payload)

    initiative_id = f"PMO-{uuid.uuid4().hex[:10].upper()}"
    now = _utc_now()
    initiative = {
        "initiative_id": initiative_id,
        "title": request.title,
        "sponsor": request.sponsor,
        "objective": request.objective,
        "status": request.status,
        "project_ids": request.project_ids,
        "created_at": now,
        "updated_at": now,
    }

    _persist_event(_PMO_MODULE, "PMO_INITIATIVE_CREATED", initiative_id, initiative)
    return initiative


@router.get("/api/v1/pmo/initiatives")
def list_initiatives(status: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    _assert_not_stubbed(status or "")
    initiatives = list(_rebuild_initiatives().values())
    if status:
        initiatives = [
            i for i in initiatives if str(i.get("status", "")).lower() == status.lower()
        ]
    initiatives.sort(key=lambda i: i.get("updated_at", ""), reverse=True)
    return {"total": len(initiatives), "initiatives": initiatives}


@router.get("/api/v1/pmo/dashboard")
def pmo_dashboard() -> Dict[str, Any]:
    initiatives = list(_rebuild_initiatives().values())
    projects = list(_rebuild_projects().values())

    projects_by_status: Dict[str, int] = {}
    for p in projects:
        key = str(p.get("status", "unknown")).lower()
        projects_by_status[key] = projects_by_status.get(key, 0) + 1

    initiatives_by_status: Dict[str, int] = {}
    for i in initiatives:
        key = str(i.get("status", "unknown")).lower()
        initiatives_by_status[key] = initiatives_by_status.get(key, 0) + 1

    return {
        "projects_total": len(projects),
        "initiatives_total": len(initiatives),
        "access_users_total": len(_rebuild_access_users()),
        "projects_by_status": projects_by_status,
        "initiatives_by_status": initiatives_by_status,
        "failgate": "strict",
        "timestamp": _utc_now(),
    }


@router.get("/api/v1/pmo/access/endpoints")
def pmo_access_endpoints() -> Dict[str, Any]:
    endpoints = [
        "/api/v1/pmo/access/users",
        "/api/v1/pmo/access/users/bootstrap-main",
        "/api/v1/pmo/access/endpoints",
        "/api/v1/pmo/whitepaper",
        "/api/v1/pmo/whitepaper/intro.pdf",
        "/api/v1/projects",
        "/api/v1/projects/{project_id}",
        "/api/v1/projects/{project_id}/tasks",
    ]
    return {
        "domain": "korenet.cloud",
        "module": "pmo-project-management",
        "endpoints": endpoints,
        "timestamp": _utc_now(),
    }


@router.get("/api/v1/pmo/access/users")
def list_pmo_access_users() -> Dict[str, Any]:
    users = list(_rebuild_access_users().values())
    users.sort(key=lambda u: u.get("updated_at", ""), reverse=True)
    return {"total": len(users), "users": users, "timestamp": _utc_now()}


@router.post("/api/v1/pmo/access/users")
def add_pmo_access_user(request: PMOAccessUserRequest) -> Dict[str, Any]:
    payload = request.model_dump()
    _assert_not_stubbed(payload)
    email = _normalize_korenet_email(request.email)
    now = _utc_now()

    user = {
        "email": email,
        "full_name": request.full_name.strip(),
        "role": request.role.strip().lower(),
        "status": "active",
        "updated_at": now,
    }
    _persist_event(_PMO_MODULE, "PMO_ACCESS_USER_ADDED", email, user)
    return user


@router.post("/api/v1/pmo/access/users/bootstrap-main")
def bootstrap_main_mail_users(
    request: PMOBootstrapUsersRequest,
) -> Dict[str, Any]:
    _assert_not_stubbed(request.model_dump())

    bootstrap_users: List[PMOAccessUserRequest] = []
    if request.include_default_main_users:
        bootstrap_users.extend(
            [
                PMOAccessUserRequest(
                    email="sarah@korenet.cloud", full_name="Sarah", role="admin"
                ),
                PMOAccessUserRequest(
                    email="michael@korenet.cloud", full_name="Michael", role="admin"
                ),
                PMOAccessUserRequest(
                    email="kris@korenet.cloud", full_name="Kris", role="admin"
                ),
            ]
        )
    bootstrap_users.extend(request.additional_users)

    upserted: List[Dict[str, Any]] = []
    for user in bootstrap_users:
        upserted.append(add_pmo_access_user(user))

    return {
        "upserted": len(upserted),
        "users": upserted,
        "timestamp": _utc_now(),
    }


@router.get("/api/v1/pmo/whitepaper")
def pmo_whitepaper() -> Dict[str, Any]:
    modules = [
        {
            "name": "Project Office (PMO)",
            "focus": "Governance, portfolio oversight, initiative alignment",
        },
        {
            "name": "Project Management",
            "focus": "Project lifecycle, milestones, tasks, ownership",
        },
        {
            "name": "Access Control",
            "focus": "korenet.cloud mail users and endpoint access governance",
        },
    ]

    return {
        "title": "KoreNet PMO + Project Management Module Whitepaper",
        "version": "1.0",
        "modules": modules,
        "access_endpoints": pmo_access_endpoints().get("endpoints", []),
        "intro_pdf_endpoint": "/api/v1/pmo/whitepaper/intro.pdf",
        "timestamp": _utc_now(),
    }


@router.get("/api/v1/pmo/whitepaper/intro.pdf")
def pmo_whitepaper_intro_pdf() -> Response:
    summary = pmo_whitepaper()
    users_total = list_pmo_access_users().get("total", 0)

    lines = [
        "KoreNet PMO + Project Management Module",
        "Whitepaper Intro",
        "",
        f"Generated: {_utc_now()}",
        f"Registered korenet.cloud access users: {users_total}",
        "",
        "Modules:",
    ]
    for module in summary["modules"]:
        lines.append(f"- {module['name']}: {module['focus']}")
    lines.append("")
    lines.append("Key Access Endpoints:")
    for endpoint in summary["access_endpoints"]:
        lines.append(f"- {endpoint}")

    pdf_bytes = _build_intro_pdf(lines)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'inline; filename="korenet-pmo-whitepaper-intro.pdf"'
        },
    )
