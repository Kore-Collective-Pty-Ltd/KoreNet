"""FastAPI routes for Doc Vault — mounted at ``/docs``.

Every data path resolves the caller's ``(audience, bank_id)`` via
:mod:`app.docvault.auth` and trims results in :mod:`app.docvault.store`. The
route layer NEVER trusts a client-supplied audience/bank. Staff-only admin
endpoints are gated by the portal operator session.
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.docvault import audit, auth, config, store, taxonomy

log = logging.getLogger(__name__)

router = APIRouter(prefix="/docs", tags=["docvault"])
_templates: Optional[Jinja2Templates] = None


def init(templates: Jinja2Templates) -> APIRouter:
    global _templates
    _templates = templates
    try:
        config.ensure_directories()
    except PermissionError as exc:  # dev/CI without the PVC path
        log.warning("docvault: cannot create data dir at startup: %s", exc)
    return router


def _require_operator(request: Request) -> str:
    email = auth.operator_email(request)
    try:
        from app import portal_operators

        if not portal_operators.is_operator_session(request.session):
            raise HTTPException(status_code=403, detail="staff sign-in required")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=403, detail="staff sign-in required")
    return email


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else ""


# ---------------------------------------------------------------------------
# Public / audience-aware browsing
# ---------------------------------------------------------------------------
@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
def landing(request: Request) -> HTMLResponse:
    audience, bank_id = auth.resolve(request)
    folders = taxonomy.visible_folders(audience, bank_id)
    rows = "".join(
        f"<li><code>{f.path}</code> "
        f"<small>({', '.join(sorted(f.audiences))}"
        f"{' · ' + f.bank_scope if f.bank_scope else ''})</small></li>"
        for f in folders
    )
    who = audience + (f" · {bank_id}" if bank_id else "")
    html = f"""<!doctype html><html><head><meta charset="utf-8">
<title>KoreNet Doc Vault</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{{font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:880px;margin:2rem auto;padding:0 1rem;color:#1b1f24}}
code{{background:#f3f4f6;padding:.1rem .35rem;border-radius:4px}}
.muted{{color:#6b7280}} h1{{font-size:1.4rem}}</style></head>
<body>
<h1>KoreNet Document Centre</h1>
<p class="muted">You are viewing as: <strong>{who}</strong>. Folders below are filtered to your access.</p>
<ul>{rows or '<li class="muted">No folders available for your access level.</li>'}</ul>
<p class="muted">Data API: <code>GET /docs/api/folders</code>, <code>GET /docs/api/documents?folder=…</code>.
Regulator/bank access: <code>POST /docs/access</code> with your KoreNet-issued code.</p>
</body></html>"""
    audit.record("docvault.landing", audience=audience, bank_id=bank_id, ip=_client_ip(request))
    return HTMLResponse(html)


@router.get("/api/folders")
def api_folders(request: Request) -> JSONResponse:
    audience, bank_id = auth.resolve(request)
    folders = taxonomy.visible_folders(audience, bank_id)
    return JSONResponse(
        {
            "audience": audience,
            "bank_id": bank_id,
            "folders": [
                {
                    "path": f.path,
                    "name": f.name,
                    "audiences": sorted(f.audiences),
                    "bank_scope": f.bank_scope,
                    "sensitivity": f.sensitivity,
                }
                for f in folders
            ],
        }
    )


@router.get("/api/documents")
def api_documents(request: Request, folder: Optional[str] = None) -> JSONResponse:
    audience, bank_id = auth.resolve(request)
    docs = store.list_documents(audience, bank_id, folder_path=folder)
    return JSONResponse(
        {
            "audience": audience,
            "bank_id": bank_id,
            "folder": folder,
            "documents": [
                {
                    "doc_id": d.doc_id,
                    "name": d.name,
                    "folder_path": d.folder_path,
                    "status": d.status,
                    "sensitivity": d.sensitivity,
                    "size": d.size,
                    "content_type": d.content_type,
                    "updated_at": d.updated_at,
                }
                for d in docs
            ],
        }
    )


@router.get("/download/{doc_id}")
def download(request: Request, doc_id: str):
    audience, bank_id = auth.resolve(request)
    doc = store.get_document(doc_id, audience, bank_id)
    if doc is None:
        # Do not distinguish "not found" from "not entitled" — both are 404 so
        # an unauthorised caller cannot probe for the existence of a document.
        audit.record(
            "docvault.download.denied",
            audience=audience,
            bank_id=bank_id,
            doc_id=doc_id,
            ip=_client_ip(request),
        )
        raise HTTPException(status_code=404, detail="not found")
    try:
        path = store.blob_path(doc_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="bad id")
    if not path.exists():
        raise HTTPException(status_code=404, detail="not found")
    audit.record(
        "docvault.download",
        audience=audience,
        bank_id=bank_id,
        doc_id=doc_id,
        name=doc.name,
        ip=_client_ip(request),
    )
    return FileResponse(path, media_type=doc.content_type, filename=doc.name)


# ---------------------------------------------------------------------------
# Guest access (KoreNet-managed extranet codes for regulator / bank)
# ---------------------------------------------------------------------------
@router.post("/access")
async def access(request: Request, code: str = Form(...)):
    grant = store.redeem_grant(code.strip())
    if grant is None:
        audit.record("docvault.access.denied", audience="anonymous", ip=_client_ip(request))
        raise HTTPException(status_code=401, detail="invalid or revoked code")
    auth.set_from_grant(request, grant)
    audit.record(
        "docvault.access.granted",
        audience=grant.audience,
        bank_id=grant.bank_id,
        label=grant.label,
        ip=_client_ip(request),
    )
    return RedirectResponse(url="/docs", status_code=303)


@router.post("/logout")
def logout(request: Request):
    audience, bank_id = auth.resolve(request)
    auth.clear(request)
    audit.record("docvault.logout", audience=audience, bank_id=bank_id, ip=_client_ip(request))
    return RedirectResponse(url="/docs", status_code=303)


# ---------------------------------------------------------------------------
# Staff admin (operator session only)
# ---------------------------------------------------------------------------
@router.post("/admin/grant")
def admin_issue_grant(
    request: Request,
    audience: str = Form(...),
    label: str = Form(...),
    bank_id: Optional[str] = Form(None),
):
    operator = _require_operator(request)
    try:
        secret = store.issue_grant(audience, bank_id or None, label, operator)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    audit.record(
        "docvault.grant.issued",
        audience="staff",
        operator=operator,
        grant_audience=audience,
        bank_id=bank_id,
        label=label,
    )
    # Secret is returned ONCE for the operator to hand to the guest.
    return JSONResponse({"code": secret, "audience": audience, "bank_id": bank_id})


@router.post("/admin/upload")
async def admin_upload(
    request: Request,
    folder_path: str = Form(...),
    audiences: str = Form(...),  # comma-separated
    file: UploadFile = File(...),
    status: str = Form("draft"),
    sensitivity: str = Form("internal"),
    name: Optional[str] = Form(None),
):
    operator = _require_operator(request)
    aud_list = [a.strip() for a in audiences.split(",") if a.strip()]
    blob = await file.read()
    doc = store.Document(
        doc_id=store.new_doc_id(),
        folder_path=folder_path,
        name=name or file.filename or "document",
        audiences=aud_list,
        status=status,
        sensitivity=sensitivity,
        content_type=file.content_type or "application/octet-stream",
    )
    try:
        doc = store.upsert_document(doc, blob_bytes=blob)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    audit.record(
        "docvault.upload",
        audience="staff",
        operator=operator,
        doc_id=doc.doc_id,
        folder_path=doc.folder_path,
        doc_audiences=doc.audiences,
        bank_scope=doc.bank_scope,
        status=doc.status,
    )
    return JSONResponse({"doc_id": doc.doc_id, "folder_path": doc.folder_path})
