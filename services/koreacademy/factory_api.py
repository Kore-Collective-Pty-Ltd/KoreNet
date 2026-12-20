"""Flask blueprint exposing the Curriculum Factory to the KoreAcademy portal.

Reads the frozen artefacts under ``data/`` (never runs discovery at request
time) and serves: module registry, schools, generated courses/lessons/labs,
certification graph, coverage relation, QA report, randomized examination
forms + grading, PII-free credential verification, Open Badges assertions and
the Kore Skills Passport.

Public (auth-bypassed) routes: ``/verify/<credential_id>`` and
``/api/academy/badges/<credential_id>`` — both return no learner PII.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any, Callable, Dict, List, Optional

from factory import agent_certification as _acert
from factory import competency as _competency
from factory import credentials as _creds
from factory.assessments import (
    AssessmentError,
    MemoryAssessmentStore,
    ProctorService,
    VivaService,
    proctoring_required,
    target_level,
    viva_required,
)
from factory.exam_engine import AttemptPolicyError, ExamEngine
from factory.schools import (
    CERT_BY_CODE,
    CERTIFICATIONS,
    LEVELS,
    SCHOOLS,
    certification_graph,
)
from flask import Blueprint, abort, jsonify, request

_LOG = logging.getLogger("koreacademy.factory_api")
_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
_REPO_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
)
_DEFAULT_AGENTS_DIR = os.path.join(_REPO_ROOT, ".github", "agents")
PUBLIC_PATHS = ("/verify", "/api/academy/badges", "/api/academy/factory/status")

_FILES = {
    "registry": "module_registry.json",
    "curriculum": "generated_curriculum.json",
    "question_bank": "question_bank.json",
    "coverage": "coverage_report.json",
    "certification_graph": "certification_graph.json",
    "qa": "factory_qa_report.json",
}


class _Artefacts:
    """Lazy, cached loader for the frozen factory JSON."""

    def __init__(self, data_dir: str = _DATA_DIR) -> None:
        self.data_dir = data_dir
        self._cache: Dict[str, Any] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Dict:
        with self._lock:
            if key in self._cache:
                return self._cache[key]
            path = os.path.join(self.data_dir, _FILES[key])
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
            except FileNotFoundError:
                _LOG.warning(
                    json.dumps(
                        {
                            "severity": "WARNING",
                            "source": "koreacademy.factory_api",
                            "message": "artefact missing",
                            "artefact": key,
                            "path": path,
                        }
                    )
                )
                data = {}
            except Exception as exc:
                _LOG.error(
                    json.dumps(
                        {
                            "severity": "HIGH",
                            "source": "koreacademy.factory_api",
                            "message": "artefact unreadable",
                            "artefact": key,
                            "error": str(exc),
                        }
                    )
                )
                data = {}
            self._cache[key] = data
            return data

    def present(self) -> Dict[str, bool]:
        return {
            k: os.path.isfile(os.path.join(self.data_dir, v)) for k, v in _FILES.items()
        }

    def courses(self) -> List[Dict]:
        return self.get("curriculum").get("courses", [])

    def course(self, code: str) -> Optional[Dict]:
        return next((c for c in self.courses() if c["course_code"] == code), None)

    def modules(self) -> List[Dict]:
        return self.get("registry").get("modules", [])

    def module(self, module_id: str) -> Optional[Dict]:
        return next((m for m in self.modules() if m["module_id"] == module_id), None)


def _paginate(items: List[Dict], default_limit: int = 100) -> Dict:
    try:
        limit = max(1, min(500, int(request.args.get("limit", default_limit))))
        offset = max(0, int(request.args.get("offset", 0)))
    except ValueError:
        abort(400)
    return {
        "total": len(items),
        "limit": limit,
        "offset": offset,
        "items": items[offset : offset + limit],
    }


def _slim_course(c: Dict) -> Dict:
    return {
        k: c[k]
        for k in (
            "course_code",
            "title",
            "school",
            "course_type",
            "level",
            "level_name",
            "estimated_minutes",
            "prerequisites",
            "associated_certifications",
            "curriculum_version",
        )
        if k in c
    } | {"lessons": len(c.get("lessons", []))}


def create_blueprint(
    *,
    current_email: Callable[[], str],
    current_user: Callable[[], Dict],
    is_admin: Callable[[], bool],
    correlation_id: Callable[[], str],
    lick_key: bytes,
    credentials_for: Callable[[str], Dict[str, Dict]],
    all_credentials: Callable[[], List[Dict]],
    issue_credential: Callable[[str, Dict, int], Dict],
    publish_event: Optional[Callable[..., Any]] = None,
    data_dir: str = _DATA_DIR,
    attempt_store=None,
    assessment_store=None,
    agents_dir: Optional[str] = None,
) -> Blueprint:
    bp = Blueprint("factory_api", __name__)
    art = _Artefacts(data_dir)
    _engine: Dict[str, ExamEngine] = {}
    _engine_lock = threading.Lock()
    _assess_store = assessment_store or MemoryAssessmentStore()
    proctor = ProctorService(_assess_store)
    viva = VivaService(_assess_store)
    _competency_dir = agents_dir if agents_dir is not None else _DEFAULT_AGENTS_DIR
    _competency_cache: Dict[str, Any] = {}
    _competency_lock = threading.Lock()
    _cert_backing = attempt_store if hasattr(attempt_store, "cert_all") else None
    cert_authority = _acert.CertificationAuthority(
        (
            _acert.MssqlCertificationStore(_cert_backing)
            if _cert_backing is not None
            else _acert.CertificationStore(data_dir)
        ),
        lick_key,
    )

    def _courses_by_code() -> Dict[str, Dict]:
        return {c["course_code"]: c for c in art.courses()}

    def _body() -> Dict:
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            abort(400)
        return body

    def _assessment_error(exc: AssessmentError):
        return jsonify({"error": "assessment_policy", "detail": str(exc)}), 422

    def engine() -> ExamEngine:
        with _engine_lock:
            if "e" not in _engine:
                _engine["e"] = ExamEngine(
                    art.get("question_bank"), attempt_store=attempt_store
                )
            return _engine["e"]

    def _emit(event: str, payload: Dict) -> None:
        if publish_event is None:
            return
        try:
            publish_event(event, payload, correlation_id=correlation_id())
        except Exception as exc:  # report, never swallow silently
            _LOG.error(
                json.dumps(
                    {
                        "severity": "MEDIUM",
                        "source": "koreacademy.factory_api",
                        "message": "event publish failed",
                        "event": event,
                        "error": str(exc),
                        "correlationId": correlation_id(),
                    }
                )
            )

    def _find_credential(credential_id: str) -> Optional[Dict]:
        try:
            return next(
                (
                    r
                    for r in all_credentials()
                    if r.get("credential_id") == credential_id
                ),
                None,
            )
        except Exception as exc:
            _LOG.error(
                json.dumps(
                    {
                        "severity": "MEDIUM",
                        "source": "koreacademy.factory_api",
                        "message": "credential lookup failed",
                        "error": str(exc),
                    }
                )
            )
            abort(503)

    def _course_level(course_id: str) -> Optional[int]:
        c = art.course(course_id)
        return int(c["level"]) if c else None

    def _competency_lookup() -> Dict[str, List[str]]:
        return {
            c["course_code"]: c.get("competency_outcomes", []) for c in art.courses()
        }

    def _competency_report() -> Dict:
        """Fleet agent competency evaluation (read-only, propose-only).

        Built lazily from the frozen artefacts plus the on-disk agent
        manifests; cached because the inputs are frozen per deployment.
        """
        with _competency_lock:
            if "report" in _competency_cache:
                return _competency_cache["report"]
            manifests = _competency.scan_agent_manifests(_competency_dir)
            report = _competency.build_competency_report(
                registry_modules=art.get("registry").get("modules", []),
                coverage_relations=art.get("coverage").get("relations", []),
                manifests=manifests,
                curriculum_version=art.get("curriculum")
                .get("meta", {})
                .get("curriculum_version"),
            )
            _competency_cache["report"] = report
            return report

    # ------------------------------------------------------------- status
    @bp.route("/api/academy/factory/status")
    def factory_status():
        cur = art.get("curriculum").get("meta", {})
        reg = art.get("registry").get("meta", {})
        qa = art.get("qa")
        cov = art.get("coverage").get("meta", {})
        bank = art.get("question_bank").get("meta", {})
        return jsonify(
            {
                "service": "koreacademy.factory",
                "artefacts": art.present(),
                "curriculum_version": cur.get("curriculum_version"),
                "generated_at": cur.get("generated_at"),
                "modules_active": reg.get("active_modules"),
                "modules_retired": reg.get("retired_modules"),
                "schools": cur.get("schools"),
                "courses": cur.get("total_courses"),
                "lessons": cur.get("total_lessons"),
                "questions": bank.get("total_questions"),
                "certifications": len(CERTIFICATIONS),
                "coverage_percent": cov.get("coverage_percent"),
                "orphans": cov.get("orphans"),
                "qa_passed": qa.get("passed"),
                "exam_engine": (
                    engine().stats() if art.present().get("question_bank") else None
                ),
            }
        )

    # ----------------------------------------------------------- registry
    @bp.route("/api/academy/registry")
    def registry_list():
        items = art.modules()
        cat = request.args.get("category")
        school = request.args.get("school")
        status = request.args.get("status", "active")
        q = (request.args.get("q") or "").lower()
        out = []
        for m in items:
            if status and m.get("status") != status:
                continue
            if cat and m.get("category") != cat:
                continue
            if school and m.get("school") != school:
                continue
            if (
                q
                and q
                not in (
                    m.get("canonical_name", "")
                    + " "
                    + m.get("source_location", "")
                    + " "
                    + " ".join(m.get("aliases", []))
                ).lower()
            ):
                continue
            out.append(
                {
                    k: m.get(k)
                    for k in (
                        "module_id",
                        "canonical_name",
                        "category",
                        "school",
                        "source_location",
                        "operational_maturity",
                        "training_coverage",
                        "certification_coverage",
                        "examination_coverage",
                        "version",
                        "status",
                    )
                }
            )
        return jsonify(_paginate(out))

    @bp.route("/api/academy/registry/<module_id>")
    def registry_get(module_id: str):
        m = art.module(module_id)
        if not m:
            abort(404)
        rel = [
            r
            for r in art.get("coverage").get("relations", [])
            if r["module_id"] == module_id
        ]
        return jsonify({"module": m, "coverage": rel})

    # ------------------------------------------------------------ schools
    @bp.route("/api/academy/schools")
    def schools_list():
        gen = {s["key"]: s for s in art.get("curriculum").get("schools", [])}
        return jsonify(
            {
                "levels": LEVELS,
                "schools": [
                    {
                        **s,
                        **{
                            k: gen.get(s["key"], {}).get(k)
                            for k in ("module_count", "course_codes", "certifications")
                        },
                    }
                    for s in SCHOOLS
                ],
            }
        )

    @bp.route("/api/academy/schools/<key>")
    def school_get(key: str):
        s = next((x for x in SCHOOLS if x["key"] == key), None)
        if not s:
            abort(404)
        courses = [_slim_course(c) for c in art.courses() if c["school"] == key]
        modules = [
            {
                k: m.get(k)
                for k in (
                    "module_id",
                    "canonical_name",
                    "category",
                    "training_coverage",
                )
            }
            for m in art.modules()
            if m.get("school") == key and m.get("status") == "active"
        ]
        return jsonify(
            {
                "school": s,
                "courses": courses,
                "modules": modules,
                "certifications": [c for c in CERTIFICATIONS if key in c["schools"]],
            }
        )

    # ------------------------------------------------------------ courses
    @bp.route("/api/academy/courses")
    def courses_list():
        school = request.args.get("school")
        level = request.args.get("level")
        ctype = request.args.get("type")
        out = []
        for c in art.courses():
            if school and c["school"] != school:
                continue
            if level is not None and level != "" and str(c["level"]) != level:
                continue
            if ctype and c["course_type"] != ctype:
                continue
            out.append(_slim_course(c))
        return jsonify(_paginate(out))

    @bp.route("/api/academy/courses/<code>")
    def course_get(code: str):
        c = art.course(code)
        if not c:
            abort(404)
        slim = dict(c)
        slim["lessons"] = [
            {
                k: l.get(k)
                for k in ("lesson_id", "module_id", "title", "category", "minutes")
            }
            for l in c.get("lessons", [])
        ]
        earned = code in credentials_for(current_email())
        return jsonify(
            {
                "course": slim,
                "earned": earned,
                "question_pool": (
                    len(engine().pool(course_code=code))
                    if art.present().get("question_bank")
                    else 0
                ),
            }
        )

    @bp.route("/api/academy/courses/<code>/lessons/<path:lesson_id>")
    def lesson_get(code: str, lesson_id: str):
        c = art.course(code)
        if not c:
            abort(404)
        lesson = next(
            (l for l in c.get("lessons", []) if l["lesson_id"] == lesson_id), None
        )
        if not lesson:
            abort(404)
        return jsonify({"course_code": code, "lesson": lesson})

    @bp.route("/api/academy/courses/<code>/lab")
    def lab_get(code: str):
        c = art.course(code)
        if not c or not c.get("lab"):
            abort(404)
        return jsonify(c["lab"])

    # ----------------------------------------------------- certifications
    @bp.route("/api/academy/certifications")
    def certifications_list():
        cov = {
            x["certification"]: x
            for x in art.get("coverage").get("by_certification", [])
        }
        return jsonify(
            {
                "certifications": [
                    {**c, "coverage": cov.get(c["code"])} for c in CERTIFICATIONS
                ]
            }
        )

    @bp.route("/api/academy/certifications/graph")
    def certifications_graph():
        return jsonify(art.get("certification_graph") or certification_graph())

    @bp.route("/api/academy/certifications/<code>")
    def certification_get(code: str):
        cert = CERT_BY_CODE.get(code)
        if not cert:
            abort(404)
        courses = [
            _slim_course(c)
            for c in art.courses()
            if code in c["associated_certifications"]
        ]
        earned = credentials_for(current_email())
        done = [c["course_code"] for c in courses if c["course_code"] in earned]
        graph = certification_graph()
        return jsonify(
            {
                "certification": cert,
                "prerequisites": [
                    e["from"]
                    for e in graph["edges"]
                    if e["to"] == code and e["kind"] == "prerequisite"
                ],
                "leads_to": [e["to"] for e in graph["edges"] if e["from"] == code],
                "courses": courses,
                "progress": {
                    "courses_total": len(courses),
                    "courses_earned": len(done),
                    "earned": done,
                },
                "question_pool": (
                    len(engine().pool(certification=code))
                    if art.present().get("question_bank")
                    else 0
                ),
                "mock_exams": [1, 2, 3],
            }
        )

    # ----------------------------------------------------------- coverage
    @bp.route("/api/academy/coverage")
    def coverage_get():
        cov = art.get("coverage")
        return jsonify(
            {
                "meta": cov.get("meta"),
                "by_school": cov.get("by_school"),
                "by_certification": cov.get("by_certification"),
                "orphans": cov.get("orphans"),
                "gaps": len(cov.get("gaps", [])),
            }
        )

    @bp.route("/api/academy/factory/qa")
    def qa_get():
        return jsonify(art.get("qa"))

    # ------------------------------------------------------ competency eval
    @bp.route("/api/academy/competency")
    def competency_fleet():
        """Fleet-wide agent competency evaluation + gap report.

        Read-only and propose-only: scores reflect curriculum coverage
        evidence; recommendations never assign training or certify anyone.
        """
        return jsonify(_competency_report())

    @bp.route("/api/academy/competency/<agent>")
    def competency_agent(agent: str):
        report = _competency_report()
        wanted = agent.strip().lower()
        for entry in report["agents"]:
            if entry.get("agent") == wanted or (
                entry.get("name") and entry["name"].lower() == wanted
            ):
                return jsonify(entry)
        abort(404)

    # ------------------------------------------- agent certification (W014)
    def _cert_error(exc: _acert.CertificationError):
        return jsonify({"error": exc.code, "detail": exc.message}), exc.http_status

    def _agent_score(agent: str) -> Optional[float]:
        """Look up the W013 competency score for an agent (slug or name)."""
        wanted = agent.strip().lower()
        for entry in _competency_report().get("agents", []):
            if entry.get("agent") == wanted or (
                entry.get("name") and entry["name"].lower() == wanted
            ):
                score = entry.get("score")
                return float(score) if score is not None else None
        return None

    @bp.route("/api/academy/agent-certifications")
    def agent_certs_list():
        """Sovereign Agent Certification Authority records (read-only)."""
        agent = request.args.get("agent")
        return jsonify({"certifications": cert_authority.list(agent=agent)})

    @bp.route("/api/academy/agent-certifications/<cert_id>")
    def agent_cert_get(cert_id: str):
        record = cert_authority.get(cert_id)
        if record is None:
            abort(404)
        return jsonify(record)

    @bp.route("/api/academy/agent-certifications/agent/<agent>")
    def agent_certs_for(agent: str):
        return jsonify(
            {"agent": agent, "certifications": cert_authority.for_agent(agent)}
        )

    @bp.route("/api/academy/agent-certifications", methods=["POST"])
    def agent_cert_issue():
        """Issue an agent certification. Admin-only; certifier is the
        authenticated caller (never the agent itself)."""
        if not is_admin():
            abort(403)
        body = _body()
        score = body.get("competencyScore")
        if score is None and body.get("agent"):
            score = _agent_score(str(body["agent"]))
        try:
            record = cert_authority.issue(
                agent=str(body.get("agent", "")),
                level=str(body.get("level", "")),
                certifier=current_email(),
                competency_score=score,
                evidence_refs=list(body.get("evidenceRefs") or []),
                authority_reference=str(body.get("authorityReference", "")),
                curriculum_version=body.get("curriculumVersion"),
            )
        except _acert.CertificationError as exc:
            return _cert_error(exc)
        _emit(
            "academy.agent_certification.issued",
            {
                "certificationId": record["certificationId"],
                "agent": record["agent"],
                "level": record["level"],
                "certifier": record["certifier"],
            },
        )
        return jsonify(record), 201

    @bp.route(
        "/api/academy/agent-certifications/<cert_id>/transition", methods=["POST"]
    )
    def agent_cert_transition(cert_id: str):
        if not is_admin():
            abort(403)
        body = _body()
        try:
            record = cert_authority.transition(
                cert_id,
                to_status=str(body.get("toStatus", "")),
                actor=current_email(),
                reason=body.get("reason"),
            )
        except _acert.CertificationError as exc:
            return _cert_error(exc)
        _emit(
            "academy.agent_certification.transition",
            {
                "certificationId": cert_id,
                "status": record["status"],
                "actor": current_email(),
            },
        )
        return jsonify(record)

    @bp.route("/api/academy/factory/drift")
    def drift_get():
        if not is_admin():
            abort(403)
        return jsonify(art.get("registry").get("meta", {}).get("drift", {}))

    # -------------------------------------------------------------- exams
    @bp.route("/api/academy/question-bank/stats")
    def bank_stats():
        meta = art.get("question_bank").get("meta", {})
        return jsonify(
            {
                k: meta.get(k)
                for k in (
                    "version",
                    "total_questions",
                    "duplicates_rejected",
                    "by_type",
                    "by_difficulty",
                )
            }
            | {"exposure_top": engine().exposure_report(10) if is_admin() else None}
        )

    @bp.route("/api/academy/exams/forms", methods=["POST"])
    def exam_form_create():
        body = request.get_json(silent=True) or {}
        target = body.get("target")
        if not target:
            abort(400)
        kind = str(body.get("kind", "final"))
        try:
            form = engine().build_form(
                target=target,
                kind=kind,
                n_questions=int(body.get("n_questions", 40)),
                time_limit_minutes=int(body.get("time_limit_minutes", 90)),
                accommodation_time_multiplier=float(
                    body.get("accommodation_time_multiplier", 1.0)
                ),
                candidate=current_email(),
                correlation_id=correlation_id(),
            )
        except AttemptPolicyError as exc:
            return jsonify({"error": "attempt_policy", "detail": str(exc)}), 429
        except ValueError as exc:
            return jsonify({"error": "no_questions", "detail": str(exc)}), 404
        _emit(
            "exam.form.issued",
            {"formId": form["form_id"], "target": target, "kind": kind},
        )
        return jsonify(form)

    @bp.route("/api/academy/exams/mock/<target>/<int:n>")
    def exam_mock(target: str, n: int):
        if n < 1 or n > 3:
            abort(404)
        try:
            form = engine().mock_exam(
                target, n, candidate=current_email(), correlation_id=correlation_id()
            )
        except ValueError as exc:
            return jsonify({"error": "no_questions", "detail": str(exc)}), 404
        return jsonify(form)

    @bp.route("/api/academy/exams/forms/<form_id>/grade", methods=["POST"])
    def exam_grade(form_id: str):
        body = request.get_json(silent=True) or {}
        answers = body.get("answers") or {}
        if not isinstance(answers, dict):
            abort(400)
        try:
            result = engine().grade(
                form_id,
                answers,
                correlation_id=correlation_id(),
                candidate=None if is_admin() else current_email(),
            )
        except KeyError:
            abort(404)
        except PermissionError:
            _emit(
                "exam.form.denied", {"formId": form_id, "reason": "CANDIDATE_MISMATCH"}
            )
            abort(403)
        if (
            result.get("candidate")
            and result["candidate"] != current_email()
            and not is_admin()
        ):
            abort(403)
        _emit(
            "exam.passed" if result["passed"] else "exam.failed",
            {
                "formId": form_id,
                "target": result["target"],
                "score": result["score"],
                "kind": result["kind"],
            },
        )
        credential = None
        form = engine().get_form(form_id) or {
            "form_id": form_id,
            "target": result["target"],
            "kind": result["kind"],
        }
        gate = proctor.disposition(form, _courses_by_code())
        if (
            result["passed"]
            and result["kind"] == "final"
            and gate["credential_eligible"]
            and result["target"] in {c["course_code"] for c in art.courses()}
        ):
            course = art.course(result["target"])
            if course and course.get("completion", {}).get("certificate_eligible"):
                course_like = {
                    "id": course["course_code"],
                    "title": course["title"],
                    "track": course["school"],
                    "track_name": next(
                        (s["name"] for s in SCHOOLS if s["key"] == course["school"]),
                        course["school"],
                    ),
                    "credential": course["completion"]["credential"],
                }
                credential = issue_credential(
                    result.get("candidate") or current_email(),
                    course_like,
                    int(result["score"]),
                )
                credential = {k: v for k, v in credential.items() if k != "email"}
        elif (
            result["passed"]
            and result["kind"] == "final"
            and not gate["credential_eligible"]
        ):
            _emit(
                "exam.credential.held",
                {
                    "formId": form_id,
                    "target": result["target"],
                    "disposition": gate["disposition"],
                },
            )
        return jsonify({"result": result, "credential": credential, "proctoring": gate})

    # --------------------------------------------------------- proctoring
    @bp.route("/api/academy/assessments/requirements/<target>")
    def assessment_requirements(target: str):
        cbc = _courses_by_code()
        lvl = target_level(target, cbc)
        if lvl is None:
            abort(404)
        return jsonify(
            {
                "target": target,
                "level": lvl,
                "proctoring_required": proctoring_required(target, cbc),
                "viva_required": viva_required(target, cbc),
                "practical_required": bool(
                    (
                        cbc.get(target, {}).get("assessment", {}).get("practical_exam")
                        or {}
                    ).get("required")
                    or CERT_BY_CODE.get(target, {}).get("practical")
                ),
            }
        )

    @bp.route("/api/academy/proctor/sessions", methods=["POST"])
    def proctor_open():
        body = _body()
        form = engine().get_form(str(body.get("form_id", "")))
        if not form:
            abort(404)
        if form.get("candidate") not in (None, current_email()) and not is_admin():
            abort(403)
        try:
            session = proctor.open_session(
                form=form,
                candidate=form.get("candidate") or current_email(),
                mode=str(body.get("mode", "self-attested")),
                identity=body.get("identity")
                or {
                    "method": "m365",
                    "verified": bool(current_user().get("email")),
                    "reference": current_user().get("sub"),
                },
                environment=body.get("environment") or {},
                correlation_id=correlation_id(),
            )
        except AssessmentError as exc:
            _emit(
                "proctor.session.refused",
                {"formId": form["form_id"], "reason": str(exc)},
            )
            return _assessment_error(exc)
        _emit(
            "proctor.session.opened",
            {
                "sessionId": session["session_id"],
                "formId": form["form_id"],
                "mode": session["mode"],
            },
        )
        return jsonify(session), 201

    @bp.route("/api/academy/proctor/sessions/<session_id>")
    def proctor_get(session_id: str):
        session = _assess_store.get_proctor_session(session_id)
        if not session:
            abort(404)
        if session["candidate"] != current_email() and not is_admin():
            abort(403)
        return jsonify(session)

    @bp.route("/api/academy/proctor/sessions/<session_id>/events", methods=["POST"])
    def proctor_event(session_id: str):
        body = _body()
        session = _assess_store.get_proctor_session(session_id)
        if not session:
            abort(404)
        if session["candidate"] != current_email() and not is_admin():
            abort(403)
        try:
            session = proctor.record_event(
                session_id,
                event_type=str(body.get("type", "")),
                detail=body.get("detail"),
                at=body.get("at"),
            )
        except AssessmentError as exc:
            return _assessment_error(exc)
        if session["integrity_score"] < 70:
            _emit(
                "proctor.integrity.low",
                {"sessionId": session_id, "integrity": session["integrity_score"]},
            )
        return jsonify(
            {
                "session_id": session_id,
                "integrity_score": session["integrity_score"],
                "events": len(session["events"]),
            }
        )

    @bp.route("/api/academy/proctor/sessions/<session_id>/close", methods=["POST"])
    def proctor_close(session_id: str):
        session = _assess_store.get_proctor_session(session_id)
        if not session:
            abort(404)
        if session["candidate"] != current_email() and not is_admin():
            abort(403)
        session = proctor.close_session(
            session_id,
            reason=str(
                (request.get_json(silent=True) or {}).get("reason", "submitted")
            ),
        )
        _emit(
            "proctor.session.closed",
            {
                "sessionId": session_id,
                "verdict": session["verdict"],
                "integrity": session["integrity_score"],
            },
        )
        return jsonify(session)

    @bp.route("/api/academy/proctor/sessions/<session_id>/review", methods=["POST"])
    def proctor_review(session_id: str):
        if not is_admin():
            abort(403)
        body = _body()
        try:
            session = proctor.review(
                session_id,
                reviewer=current_email(),
                decision=str(body.get("decision", "")),
                note=str(body.get("note", "")),
            )
        except KeyError:
            abort(404)
        except AssessmentError as exc:
            return _assessment_error(exc)
        _emit(
            "proctor.session.reviewed",
            {
                "sessionId": session_id,
                "decision": session["review"]["decision"],
                "verdict": session["verdict"],
            },
        )
        return jsonify(session)

    # --------------------------------------------------------------- viva
    @bp.route("/api/academy/viva", methods=["POST"])
    def viva_schedule():
        if not is_admin():
            abort(403)
        body = _body()
        target = str(body.get("target", ""))
        lvl = body.get("level") or target_level(target, _courses_by_code())
        if lvl is None:
            abort(404)
        try:
            v = viva.schedule(
                candidate=str(body.get("candidate", "")).lower(),
                target=target,
                level=int(lvl),
                assessors=[str(a).lower() for a in body.get("assessors") or []],
                scheduled_at=str(body.get("scheduled_at", "")),
                rubric=body.get("rubric"),
                correlation_id=correlation_id(),
            )
        except AssessmentError as exc:
            return _assessment_error(exc)
        _emit(
            "viva.scheduled",
            {
                "vivaId": v["viva_id"],
                "target": target,
                "level": v["level"],
                "panel": len(v["panel"]),
            },
        )
        return jsonify(v), 201

    @bp.route("/api/academy/viva")
    def viva_list():
        return jsonify({"vivas": _assess_store.list_vivas(current_email())})

    def _viva_visible(v: Dict) -> bool:
        me = current_email()
        return is_admin() or v["candidate"] == me or me in v["panel"]

    @bp.route("/api/academy/viva/<viva_id>")
    def viva_get(viva_id: str):
        v = _assess_store.get_viva(viva_id)
        if not v:
            abort(404)
        if not _viva_visible(v):
            abort(403)
        if v["candidate"] == current_email() and not is_admin():
            v = {**v, "assessments": {a: {"recorded": True} for a in v["assessments"]}}
        return jsonify(v)

    @bp.route("/api/academy/viva/<viva_id>/assess", methods=["POST"])
    def viva_assess(viva_id: str):
        body = _body()
        try:
            v = viva.record_assessment(
                viva_id,
                assessor=current_email(),
                scores=body.get("scores") or {},
                notes=str(body.get("notes", "")),
            )
        except KeyError:
            abort(404)
        except AssessmentError as exc:
            return _assessment_error(exc)
        _emit(
            "viva.assessed",
            {
                "vivaId": viva_id,
                "recorded": len(v["assessments"]),
                "panel": len(v["panel"]),
            },
        )
        return jsonify(
            {
                "viva_id": viva_id,
                "status": v["status"],
                "recorded": sorted(v["assessments"]),
            }
        )

    @bp.route("/api/academy/viva/<viva_id>/finalise", methods=["POST"])
    def viva_finalise(viva_id: str):
        v = _assess_store.get_viva(viva_id)
        if not v:
            abort(404)
        if not (is_admin() or current_email() in v["panel"]):
            abort(403)
        try:
            v = viva.finalise(viva_id)
        except AssessmentError as exc:
            return _assessment_error(exc)
        _emit(
            "viva.finalised",
            {"vivaId": viva_id, "status": v["status"], "score": v["outcome"]["score"]},
        )
        return jsonify(v)

    @bp.route("/api/academy/viva/<viva_id>/moderate", methods=["POST"])
    def viva_moderate(viva_id: str):
        if not is_admin():
            abort(403)
        body = _body()
        try:
            v = viva.moderate(
                viva_id,
                moderator=current_email(),
                score=body.get("score"),
                note=str(body.get("note", "")),
            )
        except KeyError:
            abort(404)
        except AssessmentError as exc:
            return _assessment_error(exc)
        _emit(
            "viva.moderated",
            {"vivaId": viva_id, "status": v["status"], "score": v["outcome"]["score"]},
        )
        return jsonify(v)

    # ------------------------------------------------- verification / badges
    @bp.route("/verify/<credential_id>")
    @bp.route("/api/academy/verify/<credential_id>")
    def verify(credential_id: str):
        rec = _find_credential(credential_id)
        view = _creds.verify_credential(
            rec, lick_key, course_level=_course_level(rec["course_id"]) if rec else None
        )
        return jsonify(view), (200 if rec else 404)

    @bp.route("/api/academy/badges/<credential_id>")
    def badge(credential_id: str):
        rec = _find_credential(credential_id)
        if not rec:
            abort(404)
        comps = _competency_lookup().get(rec["course_id"], [])
        course = art.course(rec["course_id"])
        rec_aug = dict(rec)
        if course:
            rec_aug["certifications"] = course.get("associated_certifications", [])
        return jsonify(
            _creds.open_badge_assertion(
                rec_aug,
                competencies=comps,
                course_level=_course_level(rec["course_id"]),
            )
        )

    @bp.route("/api/academy/passport")
    def passport():
        email = current_email()
        recs = list(credentials_for(email).values())
        snapshot = _creds.build_skills_passport(
            email,
            recs,
            courses_by_code=_courses_by_code(),
            cert_graph=art.get("certification_graph") or certification_graph(),
            key=lick_key,
            vivas=_assess_store.list_vivas(email),
            proctor_sessions=_assess_store.list_proctor_sessions(email),
        )
        try:
            _assess_store.save_passport_snapshot(snapshot)
        except (
            Exception
        ) as exc:  # durable snapshot is best-effort for the view, never silent
            _LOG.error(
                json.dumps(
                    {
                        "severity": "MEDIUM",
                        "source": "koreacademy.factory_api",
                        "message": "passport snapshot not persisted",
                        "error": str(exc),
                        "correlationId": correlation_id(),
                    }
                )
            )
            snapshot["snapshot_persisted"] = False
        return jsonify(snapshot)

    @bp.route("/verify/passport/<passport_id>")
    @bp.route("/api/academy/verify/passport/<passport_id>")
    def verify_passport(passport_id: str):
        snap = _assess_store.get_passport_snapshot(passport_id)
        view = _creds.verify_passport(snap, lick_key)
        return jsonify(view), (200 if snap else 404)

    @bp.route("/api/academy/renewals")
    def renewals():
        email = current_email()
        out = []
        for r in credentials_for(email).values():
            status = _creds.renewal_status(r, _course_level(r["course_id"]))
            out.append(
                {
                    "credential_id": r["credential_id"],
                    "course_id": r["course_id"],
                    **status,
                }
            )
        return jsonify(
            {
                "renewals": out,
                "cpd_policy": {
                    "renewal_window_days": 90,
                    "mechanism": "re-sit final exam or complete the version-aware retraining course",
                },
            }
        )

    return bp
