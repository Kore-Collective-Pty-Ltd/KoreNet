#!/usr/bin/env python3
"""KoreAcademy - sovereign online education & certification portal.

An online learning platform that delivers every KoreNet system certification
course (settlement, ledger, compliance, banking, platform engineering, AI fleet
operations, security and the business suite). Learners sign in with Microsoft
365 (all tenant users welcome; @korenet.cloud users are granted admin roles via
the shared korenet_auth middleware), study the curriculum, sit a graded exam and
earn a verifiable, LICK-stamped KoreNet credential.

Config (environment):
  AZURE_TENANT_ID / AZURE_CLIENT_ID / AZURE_CLIENT_SECRET   M365 OAuth (MSAL)
  AUTH_ALLOW_ALL_M365_USERS   default true - any tenant user may sign in
  AUTH_SESSION_SECRET (or KORENET_SIGNING_KEY / KORENET_JWT_SECRET)
                              shared Flask session signing key (multi-replica)
  KORENET_LICK_HMAC_KEY / UNIVERSAL_LICK_HMAC_KEY
                              key used to LICK-stamp issued credentials
  PORT                        bind port (default 8080)

Learner progress and issued credentials are held in an in-memory store, matching
the platform's volatile dev mode. No business state is persisted here.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import threading
from datetime import datetime, timezone

from flask import (
    Flask,
    abort,
    g,
    redirect,
    render_template_string,
    request,
    session,
)
from werkzeug.middleware.proxy_fix import ProxyFix

import courses as catalogue
import ui
from korenet_auth import register_auth

VERSION = "1.0.0"

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

# Multi-layer auth (mTLS / service-key / JWT / M365 OAuth). All M365 tenant
# users may sign in; @korenet.cloud users get admin/superadmin/portal_admin.
register_auth(app, service_name="KoreAcademy")

_LICK_KEY = (
    os.environ.get("KORENET_LICK_HMAC_KEY")
    or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
    or os.environ.get("KORENET_SIGNING_KEY")
    or "koreacademy-dev-lick-key"
).encode("utf-8")

# --------------------------------------------------------------------------- #
# In-memory credential store: { email: { course_id: record } }                #
# --------------------------------------------------------------------------- #
_LOCK = threading.Lock()
_CREDENTIALS: dict[str, dict[str, dict]] = {}
_ATTEMPTS = 0


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _current_user() -> dict:
    user = session.get("user") or getattr(g, "_auth_user", None) or {}
    return user


def _user_email() -> str:
    return (_current_user().get("email") or "anonymous").lower()


def _is_admin() -> bool:
    roles = set(_current_user().get("roles", []))
    return bool(roles & {"admin", "superadmin", "portal_admin"})


def _ctx(**extra) -> dict:
    base = {
        "user_email": _user_email(),
        "is_admin": _is_admin(),
        "catalogue_version": catalogue.CATALOGUE_VERSION,
    }
    base.update(extra)
    return base


def _render(body: str, title: str, **ctx) -> str:
    template = ui.HEAD + ui.TOPBAR + body + ui.FOOT
    return render_template_string(template, title=title, **_ctx(**ctx))


def _earned_for(email: str) -> dict[str, dict]:
    with _LOCK:
        return dict(_CREDENTIALS.get(email, {}))


def _issue_credential(email: str, course: dict, score: int) -> dict:
    """Create a LICK-stamped credential record and store it (idempotent-ish:
    keeps the best score)."""
    issued = _now_iso()
    raw = f"{email}|{course['id']}|{issued}".encode("utf-8")
    credential_id = "KA-" + hashlib.sha256(raw).hexdigest()[:16].upper()
    lick = hmac.new(
        _LICK_KEY,
        f"{credential_id}|{email}|{course['id']}|{score}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    record = {
        "course_id": course["id"],
        "title": course["title"],
        "track_name": course["track_name"],
        "credential": course["credential"],
        "credential_id": credential_id,
        "score": score,
        "issued": issued,
        "lick": lick,
        "email": email,
    }
    with _LOCK:
        user_creds = _CREDENTIALS.setdefault(email, {})
        existing = user_creds.get(course["id"])
        if not existing or score >= existing.get("score", 0):
            user_creds[course["id"]] = record
            return record
        return existing


# --------------------------------------------------------------------------- #
# Health (bypassed by auth middleware)                                        #
# --------------------------------------------------------------------------- #
@app.route("/health")
@app.route("/health/live")
def health_live():
    return {"status": "ok", "service": "koreacademy", "version": VERSION}


@app.route("/health/ready")
def health_ready():
    return {
        "status": "ok",
        "service": "koreacademy",
        "courses": len(catalogue.COURSES),
        "tracks": len(catalogue.TRACKS),
    }


# --------------------------------------------------------------------------- #
# Catalogue (home)                                                            #
# --------------------------------------------------------------------------- #
@app.route("/")
def home():
    email = _user_email()
    earned = _earned_for(email)
    tracks = []
    for tr in catalogue.TRACKS:
        track_courses = catalogue.courses_in_track(tr["key"])
        if track_courses:
            tracks.append({**tr, "courses": track_courses})
    return _render(
        ui.HOME_BODY,
        title="Home",
        tracks=tracks,
        track_count=len(catalogue.TRACKS),
        course_count=len(catalogue.COURSES),
        earned_count=len(earned),
        in_progress_count=max(0, len(catalogue.COURSES) - len(earned)),
        earned_ids=set(earned.keys()),
    )


# --------------------------------------------------------------------------- #
# Course detail                                                               #
# --------------------------------------------------------------------------- #
@app.route("/course/<cid>")
def course_detail(cid: str):
    course = catalogue.course(cid)
    if not course:
        abort(404)
    earned = _earned_for(_user_email()).get(cid)
    return _render(ui.COURSE_BODY, title=course["title"], course=course, earned=earned)


# --------------------------------------------------------------------------- #
# Exam                                                                        #
# --------------------------------------------------------------------------- #
@app.route("/exam/<cid>", methods=["GET", "POST"])
def exam(cid: str):
    global _ATTEMPTS
    course = catalogue.course(cid)
    if not course:
        abort(404)

    if request.method == "GET":
        return _render(ui.EXAM_BODY, title=f"{course['title']} Exam", course=course)

    # Grade submission
    exam_qs = course["exam"]
    correct = 0
    for idx, q in enumerate(exam_qs):
        try:
            chosen = int(request.form.get(f"q{idx}", "-1"))
        except ValueError:
            chosen = -1
        if chosen == q["answer"]:
            correct += 1
    total = len(exam_qs)
    score = round((correct / total) * 100) if total else 0
    passed = score >= course["pass_mark"]

    with _LOCK:
        _ATTEMPTS += 1

    if passed:
        _issue_credential(_user_email(), course, score)

    return _render(
        ui.RESULT_BODY,
        title="Exam Result",
        course=course,
        score=score,
        correct=correct,
        total=total,
        passed=passed,
    )


# --------------------------------------------------------------------------- #
# Certificate                                                                 #
# --------------------------------------------------------------------------- #
@app.route("/certificate/<cid>")
def certificate(cid: str):
    course = catalogue.course(cid)
    if not course:
        abort(404)
    rec = _earned_for(_user_email()).get(cid)
    if not rec:
        return redirect(f"/course/{cid}")
    holder_name = _current_user().get("name") or _user_email()
    return _render(
        ui.CERT_BODY,
        title=f"Certificate - {course['title']}",
        course=course,
        rec=rec,
        holder_name=holder_name,
    )


# --------------------------------------------------------------------------- #
# My certifications                                                           #
# --------------------------------------------------------------------------- #
@app.route("/my/certifications")
def my_certifications():
    records = sorted(
        _earned_for(_user_email()).values(),
        key=lambda r: r["issued"],
        reverse=True,
    )
    return _render(ui.MYCERTS_BODY, title="My Certifications", records=records)


# --------------------------------------------------------------------------- #
# Admin                                                                       #
# --------------------------------------------------------------------------- #
@app.route("/admin")
def admin():
    if not _is_admin():
        abort(403)
    with _LOCK:
        learner_count = len(_CREDENTIALS)
        all_records = [r for creds in _CREDENTIALS.values() for r in creds.values()]
        attempts = _ATTEMPTS
    recent = sorted(all_records, key=lambda r: r["issued"], reverse=True)[:25]
    return _render(
        ui.ADMIN_BODY,
        title="Academy Admin",
        learner_count=learner_count,
        issued_count=len(all_records),
        attempt_count=attempts,
        course_count=len(catalogue.COURSES),
        recent=recent,
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
