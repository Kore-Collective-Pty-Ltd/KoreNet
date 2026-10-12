"""Proctoring, viva, and Skills Passport v2 tests for the Kore Academy factory.

Domain tests run against the in-memory assessment store. API tests drive the
real Flask app through the test client with auth bypassed for the API
prefixes. ``test_real_sql_*`` runs only when ``KOREACADEMY_SQL_TEST_CONNECTION``
points at a disposable LocalDB database (see Scripts/Test-KoreAcademySql.ps1).
"""

from __future__ import annotations

import importlib
import json
import os
import sys
from datetime import datetime, timezone

import pytest

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SERVICE_DIR = os.path.join(_REPO_ROOT, "services", "koreacademy")
_DATA_DIR = os.path.join(_SERVICE_DIR, "data")
if _SERVICE_DIR not in sys.path:
    sys.path.insert(0, _SERVICE_DIR)

from factory import credentials as creds  # noqa: E402
from factory.assessments import (  # noqa: E402
    DEFAULT_ORAL_RUBRIC,
    AssessmentError,
    MemoryAssessmentStore,
    ProctorService,
    VivaService,
    proctoring_required,
    viva_required,
)
from factory.exam_engine import ExamEngine  # noqa: E402
from factory.schools import certification_graph  # noqa: E402

CAND = "learner@example.test"
KEY = b"assessment-test-key"


def _load(name):
    path = os.path.join(_DATA_DIR, name)
    if not os.path.isfile(path):
        pytest.skip(f"frozen artefact not built: {path}")
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture(scope="module")
def curriculum():
    return _load("generated_curriculum.json")


@pytest.fixture(scope="module")
def courses_by_code(curriculum):
    return {c["course_code"]: c for c in curriculum["courses"]}


@pytest.fixture(scope="module")
def l3_course(curriculum):
    return next(
        c for c in curriculum["courses"] if c["level"] == 3 and len(c["lessons"]) >= 5
    )


@pytest.fixture(scope="module")
def l2_course(curriculum):
    return next(
        c for c in curriculum["courses"] if c["level"] == 2 and len(c["lessons"]) >= 5
    )


def _form(engine, target, candidate=CAND, seed=1):
    return engine.build_form(
        target=target, n_questions=5, seed=seed, candidate=candidate
    )


def _ok_env(camera=True):
    return {
        "single_display": True,
        "fullscreen": True,
        "camera": camera,
        "microphone": True,
    }


def _ok_identity():
    return {"method": "koreid", "verified": True, "reference": "did:kore:test"}


# --------------------------------------------------------------------------- #
# Proctoring                                                                   #
# --------------------------------------------------------------------------- #
def test_requirements_follow_level(courses_by_code, l3_course, l2_course):
    assert proctoring_required(l3_course["course_code"], courses_by_code)
    assert not proctoring_required(l2_course["course_code"], courses_by_code)
    assert proctoring_required("KCSOA", courses_by_code)
    assert viva_required("KCSOA", courses_by_code)
    assert not viva_required("KCIP", courses_by_code)


def test_session_refuses_unverified_identity_or_bad_environment(l3_course):
    engine = ExamEngine(_load("question_bank.json"))
    form = _form(engine, l3_course["course_code"])
    svc = ProctorService(MemoryAssessmentStore())
    with pytest.raises(AssessmentError, match="identity not verified"):
        svc.open_session(
            form=form,
            candidate=CAND,
            mode="live",
            identity={"method": "koreid", "verified": False},
            environment=_ok_env(),
        )
    with pytest.raises(AssessmentError, match="camera"):
        svc.open_session(
            form=form,
            candidate=CAND,
            mode="live",
            identity=_ok_identity(),
            environment=_ok_env(camera=False),
        )
    with pytest.raises(AssessmentError, match="different candidate"):
        svc.open_session(
            form=form,
            candidate="other@example.test",
            mode="live",
            identity=_ok_identity(),
            environment=_ok_env(),
        )
    s = svc.open_session(
        form=form,
        candidate=CAND,
        mode="self-attested",
        identity=_ok_identity(),
        environment=_ok_env(camera=False),
    )
    assert s["status"] == "open" and s["integrity_score"] == 100
    # Re-opening returns the same session (idempotent per form).
    assert (
        svc.open_session(
            form=form,
            candidate=CAND,
            mode="live",
            identity=_ok_identity(),
            environment=_ok_env(),
        )["session_id"]
        == s["session_id"]
    )


def test_integrity_penalties_flag_and_block_credential(l3_course, courses_by_code):
    engine = ExamEngine(_load("question_bank.json"))
    form = _form(engine, l3_course["course_code"])
    svc = ProctorService(MemoryAssessmentStore())
    s = svc.open_session(
        form=form,
        candidate=CAND,
        mode="live",
        identity=_ok_identity(),
        environment=_ok_env(),
    )
    # Open session blocks grading release.
    assert svc.disposition(form, courses_by_code)["disposition"] == "session-open"
    for ev in ("tab_switch", "tab_switch", "multiple_faces"):
        s = svc.record_event(s["session_id"], event_type=ev)
    assert s["integrity_score"] == 65
    with pytest.raises(AssessmentError, match="unknown proctor event"):
        svc.record_event(s["session_id"], event_type="made_up")
    s = svc.close_session(s["session_id"])
    assert s["verdict"] == "flagged"
    gate = svc.disposition(form, courses_by_code)
    assert (
        gate["disposition"] == "under_review" and gate["credential_eligible"] is False
    )
    # Reviewer clears it; candidate cannot self-review.
    with pytest.raises(AssessmentError, match="own session"):
        svc.review(s["session_id"], reviewer=CAND, decision="clear", note="x")
    with pytest.raises(AssessmentError, match="note required"):
        svc.review(
            s["session_id"],
            reviewer="proctor@example.test",
            decision="clear",
            note="  ",
        )
    s = svc.review(
        s["session_id"],
        reviewer="proctor@example.test",
        decision="clear",
        note="camera glitch confirmed",
    )
    assert svc.disposition(form, courses_by_code)["credential_eligible"] is True
    s = svc.review(
        s["session_id"],
        reviewer="proctor@example.test",
        decision="void",
        note="identity mismatch on recording",
    )
    assert svc.disposition(form, courses_by_code)["disposition"] == "void"


def test_disposition_without_session(l3_course, l2_course, courses_by_code):
    engine = ExamEngine(_load("question_bank.json"))
    svc = ProctorService(MemoryAssessmentStore())
    f3 = _form(engine, l3_course["course_code"])
    f2 = _form(engine, l2_course["course_code"], seed=2)
    assert svc.disposition(f3, courses_by_code) == {
        "disposition": "unproctored",
        "credential_eligible": False,
        "session_id": None,
        "reason": "proctored session required for this level",
    }
    assert svc.disposition(f2, courses_by_code)["credential_eligible"] is True
    mock = engine.mock_exam(l3_course["course_code"], 1)
    assert svc.disposition(mock, courses_by_code)["disposition"] == "not-required"


# --------------------------------------------------------------------------- #
# Viva                                                                         #
# --------------------------------------------------------------------------- #
def _scores(val):
    return {r["criterion"]: val for r in DEFAULT_ORAL_RUBRIC}


def test_viva_panel_rules_and_rubric_validation():
    svc = VivaService(MemoryAssessmentStore())
    with pytest.raises(AssessmentError, match="requires 2 independent"):
        svc.schedule(
            candidate=CAND,
            target="KCSOA",
            level=5,
            assessors=["a@x.test", CAND],
            scheduled_at="2026-11-01T09:00:00+00:00",
        )
    with pytest.raises(AssessmentError, match="total 100"):
        svc.schedule(
            candidate=CAND,
            target="KCSOA",
            level=5,
            assessors=["a@x.test", "b@x.test"],
            scheduled_at="2026-11-01T09:00:00+00:00",
            rubric=[{"criterion": "x", "weight": 50}],
        )
    with pytest.raises(AssessmentError, match="ISO-8601"):
        svc.schedule(
            candidate=CAND,
            target="KCSOA",
            level=5,
            assessors=["a@x.test", "b@x.test"],
            scheduled_at="tomorrow",
        )
    v = svc.schedule(
        candidate=CAND,
        target="KCSOA",
        level=5,
        assessors=["b@x.test", "a@x.test", "a@x.test"],
        scheduled_at="2026-11-01T09:00:00+00:00",
    )
    assert v["panel"] == ["a@x.test", "b@x.test"] and v["pass_mark"] == 75


def test_viva_scoring_pass_and_divergence_moderation():
    svc = VivaService(MemoryAssessmentStore())
    v = svc.schedule(
        candidate=CAND,
        target="KCSOA",
        level=5,
        assessors=["a@x.test", "b@x.test"],
        scheduled_at="2026-11-01T09:00:00+00:00",
    )
    vid = v["viva_id"]
    with pytest.raises(AssessmentError, match="not on the panel"):
        svc.record_assessment(vid, assessor="zz@x.test", scores=_scores(80))
    with pytest.raises(AssessmentError, match="scores missing"):
        svc.record_assessment(vid, assessor="a@x.test", scores={"only one": 80})
    with pytest.raises(AssessmentError, match="integer 0-100"):
        svc.record_assessment(vid, assessor="a@x.test", scores=_scores(80.5))
    svc.record_assessment(vid, assessor="a@x.test", scores=_scores(80), notes="solid")
    with pytest.raises(AssessmentError, match="already recorded"):
        svc.record_assessment(vid, assessor="a@x.test", scores=_scores(90))
    with pytest.raises(AssessmentError, match="awaiting assessors: b@x.test"):
        svc.finalise(vid)
    svc.record_assessment(vid, assessor="b@x.test", scores=_scores(84))
    v = svc.finalise(vid)
    assert v["status"] == "passed" and v["outcome"] == {
        "score": 82,
        "spread": 4,
        "passed": True,
    }
    assert svc.passed_for(CAND, "KCSOA")
    # Divergent panel -> moderation, moderator must be independent.
    v2 = svc.schedule(
        candidate=CAND,
        target="KCEA",
        level=6,
        assessors=["a@x.test", "b@x.test"],
        scheduled_at="2026-11-02T09:00:00+00:00",
    )
    svc.record_assessment(v2["viva_id"], assessor="a@x.test", scores=_scores(95))
    svc.record_assessment(v2["viva_id"], assessor="b@x.test", scores=_scores(60))
    v2 = svc.finalise(v2["viva_id"])
    assert v2["status"] == "moderation-required" and v2["outcome"]["passed"] is None
    with pytest.raises(AssessmentError, match="independent"):
        svc.moderate(v2["viva_id"], moderator="a@x.test", score=80, note="n")
    v2 = svc.moderate(
        v2["viva_id"],
        moderator="chief@x.test",
        score=70,
        note="reviewed recording; b was closer",
    )
    assert v2["status"] == "failed" and v2["outcome"]["moderated_by"] == "chief@x.test"


# --------------------------------------------------------------------------- #
# Skills Passport v2                                                           #
# --------------------------------------------------------------------------- #
def _cred(course, score=88):
    cid = "KA-" + course["course_code"].replace("-", "")[:14]
    return {
        "course_id": course["course_code"],
        "title": course["title"],
        "track_name": course["school"],
        "credential": course["completion"]["credential"],
        "credential_id": cid,
        "score": score,
        "issued": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "lick": creds.compute_lick(KEY, cid, CAND, course["course_code"], score),
        "email": CAND,
    }


def test_passport_v2_competency_levels_eligibility_and_signature(
    curriculum, courses_by_code, l3_course, l2_course
):
    graph = certification_graph()
    recs = [_cred(l2_course, 90), _cred(l3_course, 80)]
    tampered = dict(_cred(l3_course, 80), score=99)  # LICK no longer matches
    pp = creds.build_skills_passport(
        CAND,
        recs + [tampered],
        courses_by_code=courses_by_code,
        cert_graph=graph,
        key=KEY,
    )
    assert pp["version"] == "2.0" and pp["holder"].startswith("did:kore:learner:")
    assert CAND not in json.dumps(pp["public"])
    # Tampered credential is listed but contributes no competency evidence.
    assert [c for c in pp["credentials"] if c["lick_valid"] is False]
    comp = next(iter(pp["competencies"].values()))
    assert comp["level"] >= 2 and comp["level_name"] and comp["evidence"]
    for cert in l3_course["associated_certifications"]:
        assert pp["certifications"][cert]["courses_earned"] >= 1
    # KCA has no prerequisites and the L2 course does not complete it => eligible.
    assert pp["certifications"]["KCA"]["prerequisites_met"] is True
    # Master-tier certs are gated by prerequisites nobody has completed.
    assert pp["certifications"]["KMQSA"]["eligible"] is False
    assert pp["next_recommended"]
    # Signature verifies and tampering is detected on the stored snapshot.
    view = creds.verify_passport(pp, KEY)
    assert view["valid"] is True and "email" not in json.dumps(view)
    forged = json.loads(json.dumps(pp))
    forged["public"]["certifications_complete"].append("KMA")
    assert creds.verify_passport(forged, KEY)["valid"] is False
    assert creds.verify_passport(None, KEY)["valid"] is False


def test_passport_viva_gate_on_practical_certifications(courses_by_code):
    graph = certification_graph()
    # Every course feeding KCSOA earned, but no viva -> incomplete.
    kcsoa_courses = [
        c
        for c in courses_by_code.values()
        if "KCSOA" in c["associated_certifications"] and c["course_type"] != "awareness"
    ]
    recs = [_cred(c) for c in kcsoa_courses]
    pp = creds.build_skills_passport(
        CAND, recs, courses_by_code=courses_by_code, cert_graph=graph, key=KEY
    )
    cert = pp["certifications"]["KCSOA"]
    assert (
        cert["courses_earned"] == cert["courses_total"]
        and cert["viva_required"] is True
    )
    assert cert["complete"] is False
    pp2 = creds.build_skills_passport(
        CAND,
        recs,
        courses_by_code=courses_by_code,
        cert_graph=graph,
        key=KEY,
        vivas=[{"target": "KCSOA", "status": "passed"}],
    )
    assert pp2["certifications"]["KCSOA"]["viva_passed"] is True


# --------------------------------------------------------------------------- #
# API flow through Flask                                                       #
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def client(monkeypatch_module):
    monkeypatch_module.setenv("AUTH_BYPASS_PATHS", "/api,/verify")
    monkeypatch_module.setenv("AUTH_SESSION_SECRET", "assessment-test-secret")
    for k in (
        "KOREACADEMY_SQL_CONNECTION_STRING",
        "KORENET_SQL_CONNECTION_STRING",
        "KUBERNETES_SERVICE_HOST",
        "KORENET_ENVIRONMENT",
        "KORENET_PG_CONNECTION_STRING",
    ):
        monkeypatch_module.delenv(k, raising=False)
    # Other suites (e.g. crm-portal) also expose a top-level ``app``; make sure
    # the academy service dir wins regardless of collection order.
    if _SERVICE_DIR in sys.path:
        sys.path.remove(_SERVICE_DIR)
    sys.path.insert(0, _SERVICE_DIR)
    for mod in ("app", "factory_api", "store"):
        sys.modules.pop(mod, None)
    academy = importlib.import_module("app")
    assert str(academy.__file__).startswith(_SERVICE_DIR), academy.__file__
    return academy.app.test_client()


@pytest.fixture(scope="module")
def monkeypatch_module():
    from _pytest.monkeypatch import MonkeyPatch

    mp = MonkeyPatch()
    yield mp
    mp.undo()


def test_api_proctored_final_holds_then_releases_credential(client, l3_course):
    code = l3_course["course_code"]
    bank = {q["question_id"]: q for q in _load("question_bank.json")["questions"]}
    req = client.get(f"/api/academy/assessments/requirements/{code}").get_json()
    assert req["proctoring_required"] is True
    form = client.post(
        "/api/academy/exams/forms",
        json={"target": code, "kind": "final", "n_questions": 8},
    ).get_json()
    answers = {qid: bank[qid]["answer"] for qid in form["question_ids"]}
    # Grading without a proctor session: pass recorded, credential held.
    r = client.post(
        f"/api/academy/exams/forms/{form['form_id']}/grade", json={"answers": answers}
    ).get_json()
    assert r["result"]["passed"] is True and r["credential"] is None
    assert r["proctoring"]["disposition"] == "unproctored"
    # New form with a proctored, clean session -> credential released.
    form2 = client.post(
        "/api/academy/exams/forms",
        json={"target": "KCIP", "kind": "final", "n_questions": 8},
    ).get_json()
    assert (
        client.get("/api/academy/assessments/requirements/KCIP").get_json()[
            "proctoring_required"
        ]
        is False
    )
    form3 = client.get("/api/academy/exams/mock/" + code + "/2").get_json()
    rs = client.post(
        "/api/academy/proctor/sessions",
        json={
            "form_id": form3["form_id"],
            "mode": "self-attested",
            "identity": _ok_identity(),
            "environment": _ok_env(False),
        },
    )
    assert rs.status_code == 201
    sid = rs.get_json()["session_id"]
    bad = client.post(
        "/api/academy/proctor/sessions",
        json={
            "form_id": form2["form_id"],
            "mode": "live",
            "identity": _ok_identity(),
            "environment": _ok_env(False),
        },
    )
    assert bad.status_code == 422 and bad.get_json()["error"] == "assessment_policy"
    assert (
        client.post(
            f"/api/academy/proctor/sessions/{sid}/events", json={"type": "focus_lost"}
        ).get_json()["integrity_score"]
        == 95
    )
    closed = client.post(
        f"/api/academy/proctor/sessions/{sid}/close", json={}
    ).get_json()
    assert closed["verdict"] == "clear"
    answers3 = {qid: bank[qid]["answer"] for qid in form3["question_ids"]}
    r3 = client.post(
        f"/api/academy/exams/forms/{form3['form_id']}/grade", json={"answers": answers3}
    ).get_json()
    assert r3["proctoring"]["disposition"] == "clear"
    # Mock exams never issue credentials regardless of proctoring.
    assert r3["credential"] is None
    assert client.get(f"/api/academy/proctor/sessions/{sid}").status_code == 200
    assert client.get("/api/academy/proctor/sessions/PROC-NOPE").status_code == 404


def test_api_viva_requires_admin_and_passport_verifies(client):
    # Anonymous (bypassed auth => not admin) cannot schedule a viva.
    assert (
        client.post(
            "/api/academy/viva",
            json={
                "candidate": CAND,
                "target": "KCSOA",
                "assessors": ["a@x.test", "b@x.test"],
                "scheduled_at": "2026-11-01T09:00:00+00:00",
            },
        ).status_code
        == 403
    )
    assert client.get("/api/academy/viva").get_json() == {"vivas": []}
    pp = client.get("/api/academy/passport").get_json()
    assert pp["version"] == "2.0" and pp["passport_id"].startswith("KSP-")
    assert "snapshot_persisted" not in pp
    v = client.get(f"/verify/passport/{pp['passport_id']}")
    assert v.status_code == 200 and v.get_json()["valid"] is True
    assert "email" not in json.dumps(v.get_json()) and "anonymous" not in json.dumps(
        v.get_json()
    )
    assert client.get("/verify/passport/KSP-NOPE").status_code == 404


# --------------------------------------------------------------------------- #
# Real SQL parity (LocalDB)                                                    #
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(
    not os.environ.get("KOREACADEMY_SQL_TEST_CONNECTION"),
    reason="Requires an explicitly provisioned disposable SQL Server LocalDB database",
)
def test_real_sql_assessment_store_roundtrip_and_restart(l3_course):
    from mssql_store import MssqlLearnerStore

    connection = os.environ["KOREACADEMY_SQL_TEST_CONNECTION"]
    assert "database=koreacademysqltest_" in connection.lower()
    first = MssqlLearnerStore(connection)
    second = MssqlLearnerStore(connection)
    assert first.health() == {"status": "ok", "backend": "mssql", "tables": 11}

    bank = _load("question_bank.json")
    engine = ExamEngine(bank, attempt_store=first)
    form = _form(
        engine,
        l3_course["course_code"],
        candidate="sql-proctor@example.invalid",
        seed=11,
    )
    proc = ProctorService(first)
    s = proc.open_session(
        form=form,
        candidate="sql-proctor@example.invalid",
        mode="live",
        identity=_ok_identity(),
        environment=_ok_env(),
    )
    proc.record_event(
        s["session_id"], event_type="unauthorized_device", detail="second laptop"
    )
    proc.record_event(s["session_id"], event_type="focus_lost")
    # A second replica sees the same session via the form index and closes it.
    proc2 = ProctorService(second)
    closed = proc2.close_session(s["session_id"])
    assert closed["verdict"] == "flagged" and closed["integrity_score"] == 65
    assert second.get_proctor_session_for_form(form["form_id"])["status"] == "closed"
    assert len(second.list_proctor_sessions("sql-proctor@example.invalid")) == 1
    reviewed = proc2.review(
        s["session_id"],
        reviewer="reviewer@example.invalid",
        decision="clear",
        note="device was the approved spare",
    )
    assert (
        first.get_proctor_session(s["session_id"])["verdict"] == "clear"
        and reviewed["status"] == "reviewed"
    )

    viva = VivaService(first)
    v = viva.schedule(
        candidate="sql-viva@example.invalid",
        target="KCSOA",
        level=5,
        assessors=["p1@example.invalid", "p2@example.invalid"],
        scheduled_at="2026-11-01T09:00:00+00:00",
    )
    VivaService(second).record_assessment(
        v["viva_id"], assessor="p1@example.invalid", scores=_scores(80)
    )
    viva.record_assessment(
        v["viva_id"], assessor="p2@example.invalid", scores=_scores(78)
    )
    final = VivaService(second).finalise(v["viva_id"])
    assert final["status"] == "passed"
    assert [x["viva_id"] for x in first.list_vivas("sql-viva@example.invalid")] == [
        v["viva_id"]
    ]

    graph = certification_graph()
    courses_by_code = {
        c["course_code"]: c for c in _load("generated_curriculum.json")["courses"]
    }
    pp = creds.build_skills_passport(
        "sql-viva@example.invalid",
        [],
        courses_by_code=courses_by_code,
        cert_graph=graph,
        key=KEY,
        vivas=first.list_vivas("sql-viva@example.invalid"),
    )
    first.save_passport_snapshot(pp)
    first.save_passport_snapshot(pp)  # same signature -> no new version
    stored = second.get_passport_snapshot(pp["passport_id"])
    assert stored["public"]["signature"] == pp["public"]["signature"]
    assert creds.verify_passport(stored, KEY)["valid"] is True
    changed = creds.build_skills_passport(
        "sql-viva@example.invalid",
        [],
        courses_by_code=courses_by_code,
        cert_graph=graph,
        key=KEY,
        vivas=[],
        now=datetime(2030, 1, 1, tzinfo=timezone.utc),
    )
    second.save_passport_snapshot(changed)
    assert (
        second.get_passport_snapshot(pp["passport_id"])["public"]["signature"]
        == changed["public"]["signature"]
    )
