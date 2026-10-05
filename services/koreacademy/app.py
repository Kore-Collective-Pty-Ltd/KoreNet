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

import courses as catalogue
import ui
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

from korenet_auth import register_auth

# --------------------------------------------------------------------------- #
# Sovereign online build (additive, all fail-open). Each module degrades to a   #
# safe no-op if its optional surface is unavailable, so the portal always runs. #
# --------------------------------------------------------------------------- #
try:
    import metrics as academy_metrics
except Exception:  # pragma: no cover - metrics are enhancement-only
    academy_metrics = None

try:
    import store as academy_store

    _STORE = academy_store.get_store()
except Exception:  # pragma: no cover
    academy_store = None
    _STORE = None

try:
    import anchor as academy_anchor
except Exception:  # pragma: no cover
    academy_anchor = None

try:
    import eventbus as academy_eventbus
except Exception:  # pragma: no cover
    academy_eventbus = None

try:
    import catalogue_full
except Exception:  # pragma: no cover
    catalogue_full = None

try:
    import tutor as academy_tutor
    import tutor_ui
except Exception:  # pragma: no cover
    academy_tutor = None
    tutor_ui = None

try:
    import learning_paths as academy_paths
except Exception:  # pragma: no cover
    academy_paths = None

try:
    from integrations import aiml as academy_aiml
except Exception:  # pragma: no cover
    academy_aiml = None
try:
    from integrations import korehq as academy_korehq
except Exception:  # pragma: no cover
    academy_korehq = None
try:
    from integrations import onekore as academy_onekore
except Exception:  # pragma: no cover
    academy_onekore = None
try:
    from integrations import passport as academy_passport
except Exception:  # pragma: no cover
    academy_passport = None
try:
    from integrations import quest as academy_quest
except Exception:  # pragma: no cover
    academy_quest = None
try:
    from integrations import symbolic as academy_symbolic
except Exception:  # pragma: no cover
    academy_symbolic = None

import factory_api as academy_factory_api

VERSION = "1.3.0"

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

# Credential verification + Open Badges are public, PII-free surfaces.
if academy_factory_api is not None:
    _extra_public = ",".join(academy_factory_api.PUBLIC_PATHS)
    _existing_bypass = os.environ.get("AUTH_BYPASS_PATHS", "")
    os.environ["AUTH_BYPASS_PATHS"] = ",".join(p for p in (_existing_bypass, _extra_public) if p)

# Multi-layer auth (mTLS / service-key / JWT / M365 OAuth). All M365 tenant
# users may sign in; @korenet.cloud users get admin/superadmin/portal_admin.
register_auth(app, service_name="KoreAcademy")

# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "academy")
except Exception:  # pragma: no cover
    pass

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


def _corr() -> str:
    """Current request correlationId (set by the observability middleware)."""
    try:
        return g.get("correlation_id") or "no-correlation"
    except Exception:
        return "no-correlation"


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
    html = render_template_string(template, title=title, **_ctx(**ctx))
    # Inject the AI tutor widget after rendering so its JS/CSS braces are never
    # interpreted by Jinja. Skipped on the dedicated full-page tutor route.
    if tutor_ui is not None and "/tutor-page-marker" not in body:
        try:
            html = html.replace("</body>", tutor_ui.TUTOR_WIDGET + "</body>", 1)
        except Exception:
            pass
    return html


def _earned_for(email: str) -> dict[str, dict]:
    if _STORE is not None:
        try:
            return _STORE.get_credentials(email)
        except Exception:
            pass
    with _LOCK:
        return dict(_CREDENTIALS.get(email, {}))


def _persist_credential(email: str, course_id: str, record: dict) -> dict:
    """Persist a credential, keeping the best score. Uses the durable store
    when available, otherwise the in-memory map."""
    if _STORE is not None:
        try:
            return _STORE.save_credential(email, record)
        except Exception:
            pass
    with _LOCK:
        user_creds = _CREDENTIALS.setdefault(email, {})
        existing = user_creds.get(course_id)
        if not existing or record["score"] >= existing.get("score", 0):
            user_creds[course_id] = record
            return record
        return existing


def _enrich_and_broadcast(email: str, course: dict, record: dict) -> dict:
    """Best-effort sovereign side effects for a freshly issued credential:
    KoreChain/LICK anchoring, KorePassport VC, symbolic seal, QU.E.S.T.
    readiness, metrics, and Service Bus events. Never raises."""
    corr = _corr()
    track = course.get("track", "")

    if academy_metrics is not None:
        try:
            academy_metrics.record_credential(track)
        except Exception:
            pass

    if academy_anchor is not None:
        try:
            anc = academy_anchor.anchor_credential(record, correlation_id=corr)
            record["anchor"] = {
                "anchor_id": anc.get("anchor_id"),
                "ull_ref": anc.get("ull_ref"),
                "anchored": anc.get("anchored"),
            }
            if academy_metrics is not None:
                academy_metrics.record_anchor(bool(anc.get("anchored")))
            if academy_eventbus is not None:
                academy_eventbus.publish_event(
                    "credential.anchored",
                    {"credentialId": record.get("credential_id"), **record["anchor"]},
                    correlation_id=corr,
                )
        except Exception:
            pass

    if academy_symbolic is not None:
        try:
            sym = academy_symbolic.get_symbolic_engine().mint_symbol(
                record, correlation_id=corr
            )
            record["symbol"] = {
                "symbol_id": sym.get("symbol_id"),
                "glyph": sym.get("glyph"),
                "token": sym.get("token"),
            }
        except Exception:
            pass

    if academy_passport is not None:
        try:
            holder = {"id": email, "name": _current_user().get("name") or email}
            vc = academy_passport.get_passport_client().issue_passport_credential(
                holder, record, correlation_id=corr
            )
            record["passport_id"] = vc.get("id")
        except Exception:
            pass

    if academy_quest is not None:
        try:
            earned_codes = sorted(_earned_for(email).keys())
            academy_quest.get_quest_client().attest_operator_readiness(
                email, earned_codes, correlation_id=corr
            )
        except Exception:
            pass

    if academy_eventbus is not None:
        try:
            academy_eventbus.publish_event(
                "credential.issued",
                {
                    "credentialId": record.get("credential_id"),
                    "track": track,
                    "score": record.get("score"),
                },
                correlation_id=corr,
            )
        except Exception:
            pass

    # Re-persist the enriched record (best-score store keeps it consistent).
    return _persist_credential(email, course["id"], record)


def _issue_credential(email: str, course: dict, score: int) -> dict:
    """Create a LICK-stamped credential record, persist it (idempotent: keeps
    the best score), then run sovereign side effects (anchor/passport/symbol/
    QU.E.S.T./metrics/events)."""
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
    stored = _persist_credential(email, course["id"], record)
    # Only run side effects when this issuance actually won (best score path).
    if stored.get("credential_id") == credential_id:
        stored = _enrich_and_broadcast(email, course, stored)
    return stored


def _all_credentials() -> list[dict]:
    if _STORE is not None:
        return _STORE.all_credentials()
    with _LOCK:
        return [rec for by_course in _CREDENTIALS.values() for rec in by_course.values()]


# ─────────────── Curriculum Factory API (registry / courses / exams / verify) ──
if academy_factory_api is not None:
    app.register_blueprint(
        academy_factory_api.create_blueprint(
            current_email=_user_email,
            current_user=_current_user,
            is_admin=_is_admin,
            correlation_id=_corr,
            lick_key=_LICK_KEY,
            credentials_for=_earned_for,
            all_credentials=_all_credentials,
            issue_credential=_issue_credential,
            publish_event=(academy_eventbus.publish_event if academy_eventbus is not None else None),
        )
    )


# --------------------------------------------------------------------------- #
# Health (bypassed by auth middleware)                                        #
# --------------------------------------------------------------------------- #
@app.route("/api/apex/integration-status")
def api_apex_integration_status():
    """Cross-portal Omega Ultra federation health (Academy mesh)."""
    import sys as _sys

    _shared = os.path.join(os.path.dirname(__file__), "..", "shared")
    if _shared not in _sys.path:
        _sys.path.insert(0, _shared)
    from portal_integration_mesh import build_integration_status  # noqa: E402
    from flask import request as _req

    no_recurse = _req.args.get("no_recurse") == "1"
    extra = {}
    try:
        from integrations.onekore import onekore_status
        from integrations.korehq import korehq_status
        from integrations.passport import passport_status
        from integrations.quest import quest_status
        from integrations.symbolic import symbolic_status

        extra["integrations"] = {
            "onekore": onekore_status(),
            "korehq": korehq_status(),
            "passport": passport_status(),
            "quest": quest_status(),
            "symbolic": symbolic_status(),
        }
    except Exception:
        extra["integrations"] = {"status": "adapters_unavailable"}
    return build_integration_status(
        "academy",
        service_name="KoreAcademy · academy.korenet.cloud",
        public_url=os.environ.get("ACADEMY_PORTAL_PUBLIC_URL", "https://academy.korenet.cloud"),
        no_recurse=no_recurse,
        extra_peers=extra,
    )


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
    email = _user_email()
    if _STORE is not None:
        try:
            _STORE.record_enrollment(email, cid, correlation_id=_corr())
        except Exception:
            pass
    if academy_metrics is not None:
        try:
            academy_metrics.record_enrollment(course.get("track"))
        except Exception:
            pass
    earned = _earned_for(email).get(cid)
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

    email = _user_email()
    corr = _corr()

    with _LOCK:
        _ATTEMPTS += 1

    if academy_metrics is not None:
        try:
            academy_metrics.record_exam(passed, score)
        except Exception:
            pass
    if _STORE is not None:
        try:
            _STORE.record_attempt(email, cid, score, passed, correlation_id=corr)
        except Exception:
            pass
    if academy_eventbus is not None:
        try:
            academy_eventbus.publish_event(
                "exam.passed" if passed else "exam.failed",
                {"course_id": cid, "score": score, "track": course.get("track")},
                correlation_id=corr,
            )
        except Exception:
            pass

    if passed:
        _issue_credential(email, course, score)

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


def _recommendations(email: str, limit: int = 5) -> list[dict]:
    """Unified next-course recommendations: learning_paths (primary), aiml fallback."""
    earned = list(_earned_for(email).keys())
    if academy_paths is not None:
        try:
            recs = academy_paths.recommend_next(earned, limit=limit)
            if recs:
                return recs
        except Exception:
            pass
    if academy_aiml is not None:
        try:
            return academy_aiml.get_aiml_client().recommend_next(
                earned, catalogue.COURSES
            )[:limit]
        except Exception:
            pass
    return []


# --------------------------------------------------------------------------- #
# Learner dashboard + sovereign learning paths                                #
# --------------------------------------------------------------------------- #
@app.route("/dashboard")
def dashboard():
    email = _user_email()
    earned = _earned_for(email)
    records = sorted(earned.values(), key=lambda r: r["issued"], reverse=True)
    earned_count = len(earned)
    course_count = len(catalogue.COURSES)
    return _render(
        ui.DASHBOARD_BODY,
        title="Dashboard",
        records=records,
        course_count=course_count,
        earned_count=earned_count,
        in_progress_count=max(0, course_count - earned_count),
        recommendations=_recommendations(email, limit=6),
    )


@app.route("/paths")
def paths_index():
    email = _user_email()
    earned_ids = list(_earned_for(email).keys())
    paths: list[dict] = []
    if academy_paths is not None:
        try:
            for p in academy_paths.get_paths():
                prog = academy_paths.path_progress(p["id"], earned_ids)
                paths.append({**p, "progress": prog})
        except Exception:
            paths = []
    overview = {}
    if academy_paths is not None:
        try:
            overview = academy_paths.catalogue_overview()
        except Exception:
            overview = {}
    return _render(
        _PATHS_BODY,
        title="Learning Paths",
        paths=paths,
        overview=overview,
        earned_count=len(earned_ids),
    )


@app.route("/paths/<path_id>")
def path_detail(path_id: str):
    email = _user_email()
    earned_ids = list(_earned_for(email).keys())
    p = None
    prog = {"completed": 0, "total": 0, "percent": 0, "next_course_id": None}
    if academy_paths is not None:
        try:
            p = academy_paths.path(path_id)
            if p:
                prog = academy_paths.path_progress(path_id, earned_ids)
        except Exception:
            p = None
    if not p:
        abort(404)
    courses = [catalogue.course(cid) for cid in p.get("course_ids", [])]
    courses = [c for c in courses if c]
    return _render(
        _PATH_DETAIL_BODY,
        title=p.get("title", "Learning Path"),
        path=p,
        progress=prog,
        courses=courses,
        earned_ids=set(earned_ids),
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
    learner_count = 0
    all_records: list[dict] = []
    attempts = 0
    if _STORE is not None:
        try:
            st = _STORE.stats()
            learner_count = st.get("learners", 0)
            attempts = st.get("attempts", 0)
            all_records = _STORE.all_credentials()
        except Exception:
            _STORE_OK = False
        else:
            _STORE_OK = True
    else:
        _STORE_OK = False
    if not _STORE_OK:
        with _LOCK:
            learner_count = len(_CREDENTIALS)
            all_records = [r for creds in _CREDENTIALS.values() for r in creds.values()]
            attempts = _ATTEMPTS
    recent = sorted(all_records, key=lambda r: r.get("issued", ""), reverse=True)[:25]
    tutor_stats = {}
    if academy_tutor is not None:
        try:
            tutor_stats = academy_tutor.tutor_analytics()
        except Exception:
            tutor_stats = {}
    return _render(
        ui.ADMIN_BODY,
        title="Academy Admin",
        learner_count=learner_count,
        issued_count=len(all_records),
        attempt_count=attempts,
        course_count=len(catalogue.COURSES),
        recent=recent,
        tutor_stats=tutor_stats,
    )


# --------------------------------------------------------------------------- #
# AI tutor — online assisted guidance                                         #
# --------------------------------------------------------------------------- #
@app.route("/tutor")
def tutor_page():
    if academy_tutor is None or tutor_ui is None:
        abort(404)
    # The marker keeps the floating widget from double-injecting on this page.
    body = tutor_ui.TUTOR_PAGE_BODY + "<!--/tutor-page-marker-->"
    return _render(body, title="Academy Tutor")


@app.route("/tutor/ask", methods=["POST"])
def tutor_ask():
    if academy_tutor is None:
        return {
            "answer": "The tutor is not available.",
            "citations": [],
            "mode": "offline",
        }, 503
    body = request.get_json(silent=True) or {}
    question = (body.get("question") or "").strip()
    if not question:
        return {"error": "question required"}, 400
    course = catalogue.course(body.get("course_id") or "")
    corr = _corr()
    try:
        result = academy_tutor.get_tutor().ask(
            question, course=course, correlation_id=corr
        )
    except Exception:
        return {
            "answer": "The tutor could not answer right now. Please review the "
            "course curriculum and try again.",
            "citations": [],
            "mode": "offline",
            "correlation_id": corr,
        }
    if academy_metrics is not None:
        try:
            academy_metrics.record_tutor_call(result.get("mode", "offline"))
        except Exception:
            pass
    if academy_aiml is not None:
        try:
            academy_aiml.get_aiml_client().record_tutor_usage(
                result.get("mode", "offline"),
                result.get("model", "offline"),
                correlation_id=corr,
            )
        except Exception:
            pass
    return result


@app.route("/tutor/stream", methods=["POST"])
def tutor_stream():
    """Server-Sent Events streaming tutor answers (LLM or offline chunks)."""
    if academy_tutor is None:
        abort(503)
    from flask import Response

    body = request.get_json(silent=True) or {}
    question = (body.get("question") or "").strip()
    if not question:
        return {"error": "question required"}, 400
    course = catalogue.course(body.get("course_id") or "")
    corr = _corr()

    def _generate():
        try:
            for frame in academy_tutor.sse_answer(
                question, course=course, correlation_id=corr
            ):
                yield frame
        except Exception:
            yield 'data: {"delta": "The tutor is unavailable right now."}\n\n'
            yield 'data: {"done": true, "citations": [], "mode": "offline"}\n\n'

    if academy_metrics is not None:
        try:
            academy_metrics.record_tutor_call("stream")
        except Exception:
            pass
    return Response(
        _generate(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# --------------------------------------------------------------------------- #
# Full institutional catalogue (65 credential units) + online prospectus      #
# --------------------------------------------------------------------------- #
@app.route("/catalogue/full")
def catalogue_full_view():
    if catalogue_full is None:
        abort(404)
    try:
        by_prog = catalogue_full.by_programme()
        stats = catalogue_full.stats()
    except Exception:
        abort(503)
    return _render(
        _FULL_CATALOGUE_BODY,
        title="Full Certification Catalogue",
        by_programme=by_prog,
        stats=stats,
    )


@app.route("/prospectus")
def prospectus_view():
    """Serve the generated self-contained online prospectus if present, else
    fall back to the live full-catalogue view."""
    candidate = os.path.join(
        os.path.dirname(__file__),
        "..",
        "..",
        "docs",
        "whitepapers",
        "prospectus",
        "online",
        "index.html",
    )
    try:
        with open(os.path.abspath(candidate), "r", encoding="utf-8") as fh:
            return fh.read()
    except Exception:
        return redirect("/catalogue/full")


# --------------------------------------------------------------------------- #
# Academy JSON API (operational intelligence; read-only)                       #
# --------------------------------------------------------------------------- #
@app.route("/api/academy/status")
def api_status():
    def _safe(fn):
        try:
            return fn()
        except Exception:
            return None

    return {
        "service": "koreacademy",
        "version": VERSION,
        "correlationId": _corr(),
        "courses": len(catalogue.COURSES),
        "institutional_units": (
            _safe(lambda: catalogue_full.stats().get("total_units"))
            if catalogue_full
            else None
        ),
        "store": _safe(lambda: _STORE.health()) if _STORE else None,
        "tutor": _safe(academy_tutor.tutor_status) if academy_tutor else None,
        "tutor_analytics": (
            _safe(academy_tutor.tutor_analytics) if academy_tutor else None
        ),
        "learning_paths": (
            _safe(lambda: {"count": len(academy_paths.get_paths())})
            if academy_paths
            else None
        ),
        "catalogue_overview": (
            _safe(academy_paths.catalogue_overview) if academy_paths else None
        ),
        "integrations": {
            "passport": (
                _safe(academy_passport.passport_status) if academy_passport else None
            ),
            "onekore": (
                _safe(academy_onekore.onekore_status) if academy_onekore else None
            ),
            "korehq": _safe(academy_korehq.korehq_status) if academy_korehq else None,
            "quest": _safe(academy_quest.quest_status) if academy_quest else None,
            "symbolic": (
                _safe(academy_symbolic.symbolic_status) if academy_symbolic else None
            ),
            "aiml": _safe(academy_aiml.aiml_status) if academy_aiml else None,
        },
        "anchor": _safe(academy_anchor.anchor_status) if academy_anchor else None,
        "eventbus": (
            _safe(academy_eventbus.eventbus_status) if academy_eventbus else None
        ),
    }


@app.route("/api/academy/catalogue")
def api_catalogue():
    if catalogue_full is None:
        return {"units": [], "stats": {}}
    try:
        return {"units": catalogue_full.units(), "stats": catalogue_full.stats()}
    except Exception:
        return {"units": [], "stats": {}}


@app.route("/api/academy/recommend")
def api_recommend():
    earned = list(_earned_for(_user_email()).keys())
    recs = _recommendations(_user_email(), limit=10)
    return {"recommendations": recs, "earned": len(earned)}


@app.route("/api/academy/paths")
def api_paths():
    if academy_paths is None:
        return {"paths": []}
    earned = list(_earned_for(_user_email()).keys())
    try:
        out = []
        for p in academy_paths.get_paths():
            out.append({**p, "progress": academy_paths.path_progress(p["id"], earned)})
        return {"paths": out, "overview": academy_paths.catalogue_overview()}
    except Exception:
        return {"paths": [], "overview": {}}


@app.route("/metrics/academy")
def metrics_academy():
    if academy_metrics is None:
        abort(404)
    from flask import Response

    return Response(academy_metrics.render_prometheus(), mimetype="text/plain")


@app.route("/api/academy/sitrep")
def api_sitrep():
    if not _is_admin():
        abort(403)
    snap = {}
    if academy_metrics is not None:
        try:
            snap = academy_metrics.snapshot()
        except Exception:
            snap = {}
    store_stats = {}
    if _STORE is not None:
        try:
            store_stats = _STORE.stats()
        except Exception:
            store_stats = {}
    sitrep = {
        "service": "koreacademy",
        "correlationId": _corr(),
        "metrics": snap,
        "store": store_stats,
        "courses": len(catalogue.COURSES),
        "tutor_analytics": (
            academy_tutor.tutor_analytics()
            if academy_tutor and hasattr(academy_tutor, "tutor_analytics")
            else {}
        ),
        "learning_paths": (len(academy_paths.get_paths()) if academy_paths else 0),
        "institutional_units": (
            catalogue_full.stats().get("total_units") if catalogue_full else None
        ),
    }
    if academy_korehq is not None:
        try:
            academy_korehq.get_korehq_client().publish_academy_sitrep(
                {**store_stats, "courses": len(catalogue.COURSES)},
                correlation_id=_corr(),
            )
        except Exception:
            pass
    return sitrep


# Server-rendered body for the full institutional catalogue (65 units).
_FULL_CATALOGUE_BODY = """
<div class="wrap">
  <div class="hero">
    <h1>Full Sovereign Certification Catalogue</h1>
    <p>The complete institutional curriculum across the KoreNet sovereign stack:
       {{ stats.total_units }} credential units in {{ stats.programmes }} programmes
       and {{ stats.tracks }} tracks. <a href="/prospectus">Open the full prospectus</a>.</p>
  </div>
  {% for programme, units in by_programme.items() %}
  <div class="section-title">{{ programme }} <span class="ab">{{ units|length }} units</span></div>
  <div class="grid">
    {% for u in units %}
    <div class="card">
      <h3>{{ u.title }}</h3>
      <p>{{ u.track_tagline }}</p>
      <div class="meta">
        <span class="tag">{{ u.credential_code }}</span>
        <span class="tag level">{{ u.level_name }}</span>
        <span class="tag time">{{ u.track_name }}</span>
      </div>
    </div>
    {% endfor %}
  </div>
  {% endfor %}
</div>
"""


# Server-rendered learning paths index.
_PATHS_BODY = """
<div class="wrap">
  <div class="hero">
    <span class="eyebrow"><span class="spark"></span> Sovereign Learning Paths</span>
    <h1>Curated Certification Journeys</h1>
    <p>Structured paths across settlement, compliance, DLT, treasury, platform
       engineering and business suite operations. You have {{ earned_count }}
       credential(s) toward these journeys.</p>
    {% if overview.total_units %}
    <p class="note good">Institutional catalogue: {{ overview.total_units }} units
       across {% for p in overview.programmes %}{{ p.name }} ({{ p.units }}){% if not loop.last %}, {% endif %}{% endfor %}.</p>
    {% endif %}
  </div>
  <div class="grid">
    {% for p in paths %}
    <a class="card" href="/paths/{{ p.id }}">
      <h3>{{ p.title }}</h3>
      <p>{{ p.summary }}</p>
      <div class="meta">
        <span class="tag">{{ p.progress.completed }}/{{ p.progress.total }} complete</span>
        <span class="tag level">{{ p.progress.percent }}%</span>
      </div>
      <div class="progress" style="margin-top:14px"><i style="width:{{ p.progress.percent }}%"></i></div>
    </a>
    {% endfor %}
    {% if not paths %}
    <div class="note">Learning paths are loading. <a href="/">Browse the catalogue</a>.</div>
    {% endif %}
  </div>
</div>
"""

_PATH_DETAIL_BODY = """
<div class="wrap">
  <div class="crumbs"><a href="/paths">Learning Paths</a> / {{ path.title }}</div>
  <div class="hero">
    <h1>{{ path.title }}</h1>
    <p>{{ path.summary }}</p>
    <div class="progress" style="max-width:480px;margin-top:16px"><i style="width:{{ progress.percent }}%"></i></div>
    <p style="margin-top:10px;color:var(--muted)">{{ progress.completed }} of {{ progress.total }} courses complete ({{ progress.percent }}%)</p>
  </div>
  <div class="section-title">Path Courses <span class="ab">{{ courses|length }} courses</span></div>
  <div class="grid">
    {% for c in courses %}
    <a class="card" href="/course/{{ c.id }}">
      {% if c.id in earned_ids %}<div class="ribbon">EARNED</div>{% endif %}
      <h3>{{ c.title }}</h3>
      <p>{{ c.track_name }} - {{ c.level }}</p>
      <div class="meta">
        <span class="tag">{{ c.credential }}</span>
        <span class="tag level">Pass {{ c.pass_mark }}%</span>
      </div>
    </a>
    {% endfor %}
  </div>
  {% if progress.next_course_id %}
  <div class="btnrow">
    <a class="btn primary" href="/course/{{ progress.next_course_id }}">Continue: next course</a>
    <a class="btn" href="/tutor">Ask the AI tutor</a>
  </div>
  {% endif %}
</div>
"""


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
