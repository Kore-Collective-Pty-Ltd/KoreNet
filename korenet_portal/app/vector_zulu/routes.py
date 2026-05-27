"""FastAPI routes for Vector Zulu tenant onboarding.

All routes are mounted at ``/vector-zulu/...``. Three audiences:

* **Public** — ``/vector-zulu`` overview (explains what the area is for)
* **Tenant submitter** — ``/vector-zulu/intake/...`` (gated by one-time
  invitation tokens; session strictly scoped to a single tenant slug)
* **Bank operations** — ``/vector-zulu/admin/...`` (gated by the bank
  operator user table; three roles ``owner`` > ``processor`` > ``auditor``)

There is no shared session state between tenant submitters and bank
admins: a tenant's session key is ``vz_intake``; a bank admin's is
``vz_admin``. The require_* helpers enforce the boundary.
"""

from __future__ import annotations

import logging
import secrets
from datetime import datetime, timezone
from typing import Optional

from app.vector_zulu import auth, config, credentials, intake, letter
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

log = logging.getLogger(__name__)

router = APIRouter(prefix="/vector-zulu", tags=["vector-zulu"])

_templates: Optional[Jinja2Templates] = None


def init(templates: Jinja2Templates) -> APIRouter:
    """Bind the parent app's Jinja2Templates instance and return the router.

    Called from :mod:`app.main` once at startup so we render with the same
    base template + globals as the rest of the portal."""
    global _templates
    _templates = templates
    try:
        config.ensure_directories()
    except PermissionError as exc:
        # In production the PVC is mounted at ``/var/lib/korenet-portal``.
        # In local dev / CI without write access to that path, defer to
        # first-write time — the data dir is overridable via
        # ``KORENET_VECTOR_ZULU_DATA_DIR`` for those scenarios.
        log.warning("vector-zulu: cannot create data dir at startup: %s", exc)
    _purge_legacy_reveal_dirs()
    return router


def _purge_legacy_reveal_dirs() -> None:
    """Remove any ``letters/<slug>/_reveal/`` directories left over from
    an earlier build of the credential-reveal flow that wrote decrypted
    bytes to disk. The current flow streams plaintext straight from
    memory to the response, so the directory must never exist on a
    running pod."""
    import shutil

    base = config.LETTERS_DIR
    try:
        if not base.exists():
            return
        for tenant in base.iterdir():
            stale = tenant / "_reveal"
            if stale.is_dir():
                try:
                    shutil.rmtree(stale)
                    log.info(
                        "vector-zulu: purged legacy reveal cache at %s",
                        stale,
                    )
                except OSError as exc:
                    log.warning(
                        "vector-zulu: could not purge legacy reveal cache %s: %s",
                        stale,
                        exc,
                    )
    except OSError as exc:
        log.warning("vector-zulu: legacy reveal scan failed: %s", exc)


def _ctx(request: Request, **extra) -> dict:
    """Wrap the host app's ``ctx`` helper so Vector Zulu templates inherit
    the same theming variables (``tenant``, ``now``, etc.)."""
    from app.main import ctx  # local import to avoid circular import at load

    return ctx(request, **extra)


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------
def _admin_session(request: Request) -> Optional[dict]:
    return request.session.get("vz_admin")


def _intake_session(request: Request) -> Optional[dict]:
    return request.session.get("vz_intake")


def require_admin(request: Request, action: str = "view") -> auth.AdminUser:
    sess = _admin_session(request)
    if not sess:
        raise HTTPException(401, "Bank-side admin sign-in required")
    # Re-validate the session against the persisted user store on every
    # request: if the account was disabled or its role was changed after
    # signin, the session must lose effect immediately rather than
    # waiting for the ``max_age`` to expire.
    sess_username = (sess.get("username") or "").strip()
    live = auth.get_user(sess_username) if sess_username else None
    if live is None:
        # Honour an in-flight bootstrap session even after the user store
        # has been seeded — only if the session still matches the
        # bootstrap identity and bootstrap mode is still active.
        if not (auth.is_bootstrap_session(sess_username, sess.get("role", ""))):
            request.session.pop("vz_admin", None)
            raise HTTPException(401, "Admin session is no longer valid")
        user = auth.AdminUser(
            username=sess_username,
            role=sess["role"],
            password_hash="",
            created_at=sess.get("created_at", ""),
        )
    else:
        if live.disabled:
            request.session.pop("vz_admin", None)
            raise HTTPException(403, "Admin account is disabled")
        if live.role != sess.get("role"):
            # Role changed under us — keep the session alive but use the
            # current role so privilege escalation cannot persist.
            sess["role"] = live.role
        user = live
    if not auth.can(user, action):
        raise HTTPException(
            403,
            f"role {user.role!r} cannot perform {action!r}",
        )
    return user


def require_intake(request: Request) -> dict:
    sess = _intake_session(request)
    if not sess:
        raise HTTPException(401, "Tenant invitation sign-in required")
    return sess


# ---------------------------------------------------------------------------
# Public overview
# ---------------------------------------------------------------------------
@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
def overview(request: Request):
    assert _templates is not None
    return _templates.TemplateResponse(
        "vector_zulu/overview.html",
        _ctx(
            request,
            sections=config.SECTIONS,
            allowed_exts=sorted(config.ALLOWED_EXTENSIONS),
            max_upload_mb=config.MAX_UPLOAD_BYTES // 1024 // 1024,
            support_contact=config.SUPPORT_CONTACT,
        ),
    )


# ---------------------------------------------------------------------------
# Tenant submitter flow
# ---------------------------------------------------------------------------
@router.get("/intake", response_class=HTMLResponse)
def intake_home(request: Request):
    assert _templates is not None
    sess = _intake_session(request)
    if not sess:
        return _templates.TemplateResponse(
            "vector_zulu/intake_signin.html",
            _ctx(
                request,
                support_contact=config.SUPPORT_CONTACT,
                error=request.session.pop("vz_intake_error", None),
            ),
        )
    sub = intake.get_submission(sess["slug"])
    if not sub:
        request.session.pop("vz_intake", None)
        request.session["vz_intake_error"] = (
            "Your submission area is no longer available. "
            "Contact the bank for a new invitation."
        )
        return RedirectResponse("/vector-zulu/intake", status_code=303)
    creds = credentials.list_credentials(sub.slug)
    return _templates.TemplateResponse(
        "vector_zulu/intake_dashboard.html",
        _ctx(
            request,
            submission=sub,
            sections=config.SECTIONS,
            public_exts=sorted(config.PUBLIC_EXTENSIONS),
            sensitive_exts=sorted(config.SENSITIVE_EXTENSIONS),
            allowed_exts=sorted(config.ALLOWED_EXTENSIONS),
            max_upload_mb=config.MAX_UPLOAD_BYTES // 1024 // 1024,
            environments=config.ENVIRONMENTS,
            credential_types=credentials.CREDENTIAL_TYPES,
            credentials=creds,
            credential_key_origin=credentials.key_origin(),
            support_contact=config.SUPPORT_CONTACT,
            session_id=sess.get("session_id", ""),
        ),
    )


@router.post("/intake/login")
def intake_login(request: Request, token: str = Form(...)):
    inv = intake.consume_invitation(token.strip())
    if not inv:
        request.session["vz_intake_error"] = (
            "Invitation token is invalid, expired, or has already been used. "
            "Contact your bank-side processor for a new one."
        )
        return RedirectResponse("/vector-zulu/intake", status_code=303)

    sub = intake.get_submission(inv.slug)
    if not sub:
        # First time this token has been redeemed → create the submission.
        try:
            sub = intake.create_submission(
                legal_name=inv.legal_name,
                contact_email=inv.contact_email,
                environment=inv.environment,
                effective_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                created_by=f"invite:{inv.token_hash[:12]}",
            )
        except FileExistsError:
            sub = intake.get_submission(inv.slug)
        except (OSError, ValueError) as exc:
            log.exception("intake_login: failed to create submission")
            request.session["vz_intake_error"] = (
                f"Could not provision your submission area: {exc}"
            )
            return RedirectResponse("/vector-zulu/intake", status_code=303)

    session_id = secrets.token_hex(8)
    request.session["vz_intake"] = {
        "slug": sub.slug,
        "legal_name": sub.legal_name,
        "contact_email": sub.contact_email,
        "session_id": session_id,
        "logged_in_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    intake.append_audit(
        sub.slug,
        {
            "action": "tenant_sign_in",
            "actor": f"tenant:{session_id}",
            "remote_addr": request.client.host if request.client else "",
            "user_agent": request.headers.get("user-agent", "")[:200],
        },
    )
    return RedirectResponse("/vector-zulu/intake", status_code=303)


@router.post("/intake/signout")
def intake_signout(request: Request):
    sess = _intake_session(request)
    if sess:
        intake.append_audit(
            sess["slug"],
            {
                "action": "tenant_sign_out",
                "actor": f"tenant:{sess.get('session_id', '')}",
            },
        )
    request.session.pop("vz_intake", None)
    return RedirectResponse("/vector-zulu/intake", status_code=303)


@router.post("/intake/upload")
async def intake_upload(
    request: Request,
    section: str = Form(...),
    submission_type: str = Form(...),
    notes: str = Form(""),
    upload: UploadFile = File(...),
):
    sess = require_intake(request)
    if section not in config.SECTION_KEYS:
        raise HTTPException(400, f"unknown section: {section}")
    payload = await upload.read()
    filename = upload.filename or "upload"
    actor = f"tenant:{sess.get('session_id', '')}"
    # Sensitive extensions are routed through the encrypted credential
    # vault instead of the public section folder.
    if intake.is_sensitive_extension(filename):
        try:
            rec = credentials.deposit_file(
                slug=sess["slug"],
                section=section,
                name=filename,
                original_filename=filename,
                mime=upload.content_type or "application/octet-stream",
                payload=payload,
                deposited_by=actor,
                notes=notes,
            )
        except (ValueError, PermissionError) as exc:
            request.session["toast"] = f"Credential rejected: {exc}"
            return RedirectResponse("/vector-zulu/intake", status_code=303)
        request.session["toast"] = (
            f"Encrypted credential deposited · {rec.cid} · "
            f"{config.section_label(section)} (Fernet, key={credentials.key_origin()})"
        )
        return RedirectResponse("/vector-zulu/intake", status_code=303)

    try:
        uf = intake.store_upload(
            slug=sess["slug"],
            section=section,
            submission_type=submission_type or section,
            filename=filename,
            payload=payload,
            uploaded_by=actor,
            mime=upload.content_type or "application/octet-stream",
            remote_addr=request.client.host if request.client else "",
            user_agent=request.headers.get("user-agent", "")[:200],
        )
    except (ValueError, PermissionError, FileNotFoundError) as exc:
        request.session["toast"] = f"Upload rejected: {exc}"
        return RedirectResponse("/vector-zulu/intake", status_code=303)

    if notes.strip():
        intake.append_audit(
            sess["slug"],
            {
                "action": "note",
                "actor": actor,
                "section": section,
                "filename": uf.filename,
                "notes": notes.strip()[:1024],
            },
        )
    request.session["toast"] = (
        f"Uploaded {uf.filename} into "
        f"{config.section_label(section)} · sha256={uf.sha256[:16]}…"
    )
    return RedirectResponse("/vector-zulu/intake", status_code=303)


@router.post("/intake/credential")
def intake_credential_paste(
    request: Request,
    section: str = Form(...),
    name: str = Form(...),
    credential_type: str = Form(...),
    value: str = Form(...),
    notes: str = Form(""),
):
    sess = require_intake(request)
    actor = f"tenant:{sess.get('session_id', '')}"
    try:
        rec = credentials.deposit_paste(
            slug=sess["slug"],
            section=section,
            name=name,
            credential_type=credential_type,
            value=value,
            deposited_by=actor,
            notes=notes,
        )
    except (ValueError, PermissionError) as exc:
        request.session["toast"] = f"Credential rejected: {exc}"
        return RedirectResponse("/vector-zulu/intake", status_code=303)
    request.session["toast"] = (
        f"Credential vaulted · {rec.cid} · "
        f"{rec.credential_type} into {config.section_label(section)} "
        f"(Fernet, key={credentials.key_origin()})"
    )
    return RedirectResponse("/vector-zulu/intake", status_code=303)


@router.post("/intake/confirm")
def intake_confirm(request: Request):
    sess = require_intake(request)
    try:
        sub = intake.mark_submitted(
            sess["slug"], submitted_by=f"tenant:{sess.get('session_id', '')}"
        )
    except FileNotFoundError:
        raise HTTPException(404, "submission not found")
    request.session["toast"] = (
        "Submission finalised. The bank-side onboarding desk has been notified."
    )
    return RedirectResponse(
        f"/vector-zulu/intake/confirmation?ref={sub.slug}",
        status_code=303,
    )


@router.get("/intake/confirmation", response_class=HTMLResponse)
def intake_confirmation(request: Request, ref: str = ""):
    sess = require_intake(request)
    if ref and ref != sess["slug"]:
        raise HTTPException(403, "cross-tenant access blocked")
    sub = intake.get_submission(sess["slug"])
    if not sub:
        raise HTTPException(404, "submission not found")
    assert _templates is not None
    return _templates.TemplateResponse(
        "vector_zulu/intake_confirmation.html",
        _ctx(
            request,
            submission=sub,
            support_contact=config.SUPPORT_CONTACT,
        ),
    )


@router.get("/intake/file/{section}/{filename}")
def intake_download(request: Request, section: str, filename: str):
    sess = require_intake(request)
    try:
        path, _sha = intake.read_file(sess["slug"], section, filename)
    except (PermissionError, FileNotFoundError):
        raise HTTPException(404, "not found")
    intake.append_audit(
        sess["slug"],
        {
            "action": "tenant_download",
            "actor": f"tenant:{sess.get('session_id', '')}",
            "section": section,
            "filename": path.name,
        },
    )
    return FileResponse(str(path), filename=path.name)


# ---------------------------------------------------------------------------
# Bank-side admin
# ---------------------------------------------------------------------------
@router.get("/admin", response_class=HTMLResponse)
def admin_home(request: Request):
    assert _templates is not None
    sess = _admin_session(request)
    if not sess:
        return _templates.TemplateResponse(
            "vector_zulu/admin_signin.html",
            _ctx(
                request,
                error=request.session.pop("vz_admin_error", None),
                bootstrap_enabled=bool(config.BOOTSTRAP_ADMIN_PASSWORD)
                and not auth.list_users(),
                bootstrap_username=config.BOOTSTRAP_ADMIN_USERNAME,
            ),
        )
    # Re-validate the session against the live user store (handles the
    # disabled-after-signin / role-changed-after-signin cases). Bubble
    # the HTTPException up so callers see the same 401/403 they would
    # get from any other admin endpoint.
    user = require_admin(request, "view")
    submissions = intake.list_submissions()
    invitations = intake.list_invitations()
    return _templates.TemplateResponse(
        "vector_zulu/admin_dashboard.html",
        _ctx(
            request,
            admin_username=user.username,
            admin_role=user.role,
            submissions=submissions,
            invitations=invitations,
            environments=config.ENVIRONMENTS,
            sections=config.SECTIONS,
            section_keys=config.SECTION_KEYS,
        ),
    )


@router.post("/admin/signin")
def admin_signin(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
):
    user = auth.authenticate(username, password)
    if not user:
        request.session["vz_admin_error"] = "Invalid credentials."
        return RedirectResponse("/vector-zulu/admin", status_code=303)
    request.session["vz_admin"] = {
        "username": user.username,
        "role": user.role,
        "created_at": user.created_at,
    }
    return RedirectResponse("/vector-zulu/admin", status_code=303)


@router.post("/admin/signout")
def admin_signout(request: Request):
    request.session.pop("vz_admin", None)
    return RedirectResponse("/vector-zulu/admin", status_code=303)


@router.post("/admin/invite")
def admin_invite(
    request: Request,
    legal_name: str = Form(...),
    contact_email: str = Form(...),
    environment: str = Form("Production"),
):
    user = require_admin(request, "invite")
    try:
        raw, rec = intake.issue_invitation(
            legal_name=legal_name,
            contact_email=contact_email,
            environment=environment,
            created_by=f"admin:{user.username}",
        )
    except (ValueError, OSError) as exc:
        request.session["toast"] = f"Invitation rejected: {exc}"
        return RedirectResponse("/vector-zulu/admin", status_code=303)
    # Show the raw token to the processor ONCE — they need to relay it to
    # the tenant out-of-band.
    request.session["vz_admin_last_invite"] = {
        "token": raw,
        "slug": rec.slug,
        "legal_name": rec.legal_name,
        "contact_email": rec.contact_email,
        "environment": rec.environment,
        "submission_url": "https://vector.korenet.cloud/vector-zulu/intake",
        "created_at": rec.created_at,
        "created_by": rec.created_by,
    }
    request.session["toast"] = (
        f"Invitation issued for {rec.legal_name} ({rec.environment}). "
        f"The token is shown ONCE below — relay it to the tenant out-of-band."
    )
    return RedirectResponse("/vector-zulu/admin#last-invite", status_code=303)


@router.get("/admin/tenant/{slug}", response_class=HTMLResponse)
def admin_tenant_detail(request: Request, slug: str):
    user = require_admin(request, "view")
    sub = intake.get_submission(slug)
    if not sub:
        raise HTTPException(404, "tenant not found")
    audit = intake.read_audit(sub.slug)
    letters = letter.list_letters(sub.slug)
    creds = credentials.list_credentials(sub.slug)
    assert _templates is not None
    return _templates.TemplateResponse(
        "vector_zulu/admin_tenant_detail.html",
        _ctx(
            request,
            admin_username=user.username,
            admin_role=user.role,
            submission=sub,
            sections=config.SECTIONS,
            audit=audit,
            letters=letters,
            credentials=creds,
            credential_key_origin=credentials.key_origin(),
            can_letter=auth.can(user, "letter"),
            can_delete=auth.can(user, "delete"),
            can_reveal=user.role == "owner",
        ),
    )


@router.post("/admin/tenant/{slug}/credential/{cid}/reveal")
def admin_credential_reveal(
    request: Request, slug: str, cid: str, reason: str = Form("")
):
    user = require_admin(request, "view")
    if user.role != "owner":
        raise HTTPException(403, "owner role required to reveal credentials")
    try:
        rec, plaintext = credentials.reveal(
            slug,
            cid,
            actor=f"admin:{user.username}",
            actor_role=user.role,
            reason=reason,
        )
    except FileNotFoundError:
        raise HTTPException(404, "credential not found")
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    if rec.kind == "file":
        # Stream the decrypted bytes straight back to the caller without
        # ever writing them to disk — keeps the at-rest encryption
        # guarantee intact. ``no-store`` discourages downstream caching.
        fname = (rec.original_filename or rec.name).replace('"', "")
        return Response(
            content=plaintext,
            media_type=rec.mime or "application/octet-stream",
            headers={
                "content-disposition": f'attachment; filename="{fname}"',
                "cache-control": "no-store",
            },
        )
    # Pasted credentials are surfaced as a one-page HTML reveal with a
    # "copy" button — they are NEVER kept in the session.
    assert _templates is not None
    return _templates.TemplateResponse(
        "vector_zulu/admin_credential_reveal.html",
        _ctx(
            request,
            admin_username=user.username,
            admin_role=user.role,
            submission=intake.get_submission(slug),
            record=rec,
            plaintext=plaintext.decode("utf-8", errors="replace"),
            reason=reason,
        ),
    )


@router.post("/admin/tenant/{slug}/credential/{cid}/revoke")
def admin_credential_revoke(
    request: Request, slug: str, cid: str, reason: str = Form("")
):
    user = require_admin(request, "view")
    if user.role != "owner":
        raise HTTPException(403, "owner role required to revoke credentials")
    ok = credentials.revoke(
        slug,
        cid,
        actor=f"admin:{user.username}",
        actor_role=user.role,
        reason=reason,
    )
    if not ok:
        raise HTTPException(404, "credential not found")
    request.session["toast"] = f"Credential {cid} revoked."
    return RedirectResponse(f"/vector-zulu/admin/tenant/{slug}", status_code=303)


@router.get("/admin/tenant/{slug}/audit.jsonl")
def admin_tenant_audit_raw(request: Request, slug: str):
    require_admin(request, "view")
    sub = intake.get_submission(slug)
    if not sub:
        raise HTTPException(404, "tenant not found")
    folder = sub.folder
    if folder is None:
        raise HTTPException(404, "submission not found")
    path = folder / "audit.jsonl"
    headers = {
        "content-disposition": (f'attachment; filename="{sub.slug}-audit.jsonl"'),
    }
    if not path.exists():
        # An empty audit log is a valid state for a brand-new tenant;
        # ``FileResponse`` would 500 on the missing file.
        return Response(
            content=b"",
            media_type="application/jsonl",
            headers=headers,
        )
    return FileResponse(
        str(path),
        media_type="application/jsonl",
        filename=f"{sub.slug}-audit.jsonl",
    )


@router.get("/admin/tenant/{slug}/file/{section}/{filename}")
def admin_tenant_download(request: Request, slug: str, section: str, filename: str):
    user = require_admin(request, "view")
    try:
        path, _sha = intake.read_file(slug, section, filename)
    except (PermissionError, FileNotFoundError):
        raise HTTPException(404, "not found")
    intake.append_audit(
        slug,
        {
            "action": "admin_download",
            "actor": f"admin:{user.username}",
            "section": section,
            "filename": path.name,
        },
    )
    return FileResponse(str(path), filename=path.name)


@router.post("/admin/tenant/{slug}/letter")
def admin_generate_letter(request: Request, slug: str):
    user = require_admin(request, "letter")
    sub = intake.get_submission(slug)
    if not sub:
        raise HTTPException(404, "tenant not found")
    submission_id = (
        f"VZ-{sub.slug.upper()}-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    )
    submission_url = "https://vector.korenet.cloud/vector-zulu/intake"
    try:
        docx_path, pdf_path = letter.render_letter(
            sub,
            submission_id=submission_id,
            submission_url=submission_url,
        )
    except letter.LetterRenderError as exc:
        request.session["toast"] = f"PDF render failed: {exc}"
        return RedirectResponse(
            f"/vector-zulu/admin/tenant/{sub.slug}", status_code=303
        )
    intake.append_audit(
        sub.slug,
        {
            "action": "letter_generated_by_admin",
            "actor": f"admin:{user.username}",
            "submission_id": submission_id,
            "pdf_filename": pdf_path.name,
            "docx_filename": docx_path.name,
        },
    )
    request.session["toast"] = (
        f"Letter generated: {pdf_path.name} ({pdf_path.stat().st_size // 1024} KiB)"
    )
    return RedirectResponse(f"/vector-zulu/admin/tenant/{sub.slug}", status_code=303)


@router.get("/admin/tenant/{slug}/letter/{filename}")
def admin_letter_download(request: Request, slug: str, filename: str):
    user = require_admin(request, "view")
    try:
        path = letter.letter_path(slug, filename)
    except (PermissionError, FileNotFoundError):
        raise HTTPException(404, "not found")
    intake.append_audit(
        slug,
        {
            "action": "letter_download",
            "actor": f"admin:{user.username}",
            "filename": path.name,
        },
    )
    media = (
        "application/pdf"
        if path.suffix.lower() == ".pdf"
        else "application/octet-stream"
    )
    return FileResponse(str(path), filename=path.name, media_type=media)


@router.get("/admin/users", response_class=HTMLResponse)
def admin_users(request: Request):
    user = require_admin(request, "manage_users")
    assert _templates is not None
    return _templates.TemplateResponse(
        "vector_zulu/admin_users.html",
        _ctx(
            request,
            admin_username=user.username,
            admin_role=user.role,
            users=auth.list_users(),
            roles=auth.ROLES,
        ),
    )


@router.post("/admin/users")
def admin_create_user(
    request: Request,
    new_username: str = Form(...),
    new_password: str = Form(...),
    new_role: str = Form(...),
):
    user = require_admin(request, "manage_users")
    try:
        created = auth.create_user(
            username=new_username,
            password=new_password,
            role=new_role,
            created_by=user.username,
        )
    except ValueError as exc:
        request.session["toast"] = f"User creation failed: {exc}"
        return RedirectResponse("/vector-zulu/admin/users", status_code=303)
    request.session["toast"] = (
        f"User {created.username!r} created with role {created.role!r}"
    )
    return RedirectResponse("/vector-zulu/admin/users", status_code=303)


# ---------------------------------------------------------------------------
# Programmatic API — small read-only surface for CI/CD probes
# ---------------------------------------------------------------------------
@router.get("/api/v1/health")
def vz_health() -> dict:
    return {
        "status": "ok",
        "feature": "vector-zulu-tenant-onboarding",
        "data_dir": str(config.DATA_DIR),
        "submissions": len(intake.list_submissions()),
        "invitations": len(intake.list_invitations()),
    }
