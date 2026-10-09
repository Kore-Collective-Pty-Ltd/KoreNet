"""Tests for the Kore Academy Curriculum Factory.

Covers: taxonomy integrity (schools / levels / certification graph), frozen
artefact consistency, coverage relation (no orphans), question-bank
governance, exam engine (forms, grading, partial credit, attempt policy,
answer hiding), credential verification / badges / passport (no PII), and
pipeline determinism on a synthetic mini-estate.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SERVICE_DIR = os.path.join(_REPO_ROOT, "services", "koreacademy")
_DATA_DIR = os.path.join(_SERVICE_DIR, "data")
if _SERVICE_DIR not in sys.path:
    sys.path.insert(0, _SERVICE_DIR)

from factory import credentials as creds  # noqa: E402
from factory import schools  # noqa: E402
from factory.exam_engine import AttemptPolicyError, ExamEngine  # noqa: E402
from factory.pipeline import run_pipeline  # noqa: E402


def _load(name: str):
    path = os.path.join(_DATA_DIR, name)
    if not os.path.isfile(path):
        pytest.skip(f"frozen artefact not built: {path}")
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


# --------------------------------------------------------------------------- #
# Taxonomy                                                                     #
# --------------------------------------------------------------------------- #
def test_levels_0_to_7_contiguous():
    assert [lvl["level"] for lvl in schools.LEVELS] == list(range(8))
    assert all(60 <= lvl["pass_mark"] <= 80 for lvl in schools.LEVELS)


def test_schools_unique_keys_and_codes():
    keys = [s["key"] for s in schools.SCHOOLS]
    codes = [s["code"] for s in schools.SCHOOLS]
    assert len(keys) == len(set(keys))
    assert len(codes) == len(set(codes))
    assert len(schools.SCHOOLS) >= 24


def test_certifications_reference_known_schools_and_levels():
    for cert in schools.CERTIFICATIONS:
        assert cert["level"] in schools.LEVEL_BY_NUM, cert["code"]
        for s in cert["schools"]:
            assert s in schools.SCHOOL_BY_KEY, (cert["code"], s)
        for req in cert["requires"]:
            assert req in schools.CERT_BY_CODE, (cert["code"], req)
            assert schools.CERT_BY_CODE[req]["level"] <= cert["level"], (
                cert["code"],
                req,
            )


def test_certification_graph_is_acyclic_and_closed():
    graph = schools.certification_graph()
    nodes = {n["code"] for n in graph["nodes"]}
    adj = {}
    for e in graph["edges"]:
        assert e["from"] in nodes and e["to"] in nodes
        if e["kind"] == "prerequisite":
            adj.setdefault(e["from"], []).append(e["to"])
    state = {}

    def visit(n):
        if state.get(n) == 1:
            return False
        if state.get(n) == 2:
            return True
        state[n] = 1
        ok = all(visit(m) for m in adj.get(n, []))
        state[n] = 2
        return ok

    assert all(visit(n) for n in nodes)
    assert any(e["kind"] == "lateral" for e in graph["edges"])


# --------------------------------------------------------------------------- #
# Frozen artefacts                                                             #
# --------------------------------------------------------------------------- #
def test_registry_ids_unique_and_well_formed():
    reg = _load("module_registry.json")
    ids = [m["module_id"] for m in reg["modules"]]
    assert len(ids) == len(set(ids))
    # Retired records keep the id they were minted under; the prefix contract
    # applies to the live set.
    active_ids = [
        m["module_id"] for m in reg["modules"] if m.get("status") != "retired"
    ]
    assert active_ids
    assert all(i.startswith("KOREACADEMY-MODULE-") for i in active_ids)
    assert reg["meta"]["active_modules"] >= 500


def test_every_active_module_classified():
    reg = _load("module_registry.json")
    for m in reg["modules"]:
        if m["status"] == "active":
            assert m["school"] in schools.SCHOOL_BY_KEY, m["module_id"]
            assert m["competencies"], m["module_id"]


def test_coverage_is_total_with_no_orphans():
    cov = _load("coverage_report.json")
    assert cov["meta"]["orphans"] == 0
    assert cov["meta"]["coverage_percent"] == 100.0
    assert cov["orphans"] == []


def test_coverage_relation_links_every_hop():
    cov = _load("coverage_report.json")
    cur = _load("generated_curriculum.json")
    courses = {c["course_code"] for c in cur["courses"]}
    lessons = {l["lesson_id"] for c in cur["courses"] for l in c["lessons"]}
    for rel in cov["relations"][:500]:
        assert rel["course_code"] in courses
        assert rel["lesson_id"] in lessons
        assert rel["competencies"]
        assert rel["certifications"], rel["course_code"]
        assert rel["assessment"]["question_pool_ref"] == rel["course_code"]


def test_courses_unique_codes_every_school_has_orientation():
    cur = _load("generated_curriculum.json")
    codes = [c["course_code"] for c in cur["courses"]]
    assert len(codes) == len(set(codes))
    for s in schools.SCHOOLS:
        assert f"KA-{s['code']}-ORI-L0" in codes


def test_lessons_are_evidence_backed():
    cur = _load("generated_curriculum.json")
    reg = {m["module_id"]: m for m in _load("module_registry.json")["modules"]}
    for c in cur["courses"]:
        for l in c["lessons"]:
            if l.get("module_id"):
                m = reg[l["module_id"]]
                assert (
                    l["sections"]["where_it_lives"]["source_location"]
                    == m["source_location"]
                )
                assert m["source_location"] in l["sections"]["references"]


def test_labs_never_allow_production_or_financial_execution():
    cur = _load("generated_curriculum.json")
    for c in cur["courses"]:
        lab = c.get("lab")
        if lab:
            assert lab["environment"]["production_actions_forbidden"] is True
            assert lab["environment"]["financial_execution"] is False
            assert lab["environment"]["data"] == "synthetic"


def test_substantial_courses_map_to_certifications():
    cur = _load("generated_curriculum.json")
    for c in cur["courses"]:
        if c["course_type"] != "awareness":
            assert c["associated_certifications"], c["course_code"]
            for code in c["associated_certifications"]:
                assert code in schools.CERT_BY_CODE


def test_qa_report_passed():
    qa = _load("factory_qa_report.json")
    assert qa["passed"] is True
    failed = [c for c in qa["checks"] if c["status"] != "PASS"]
    assert failed == []


# --------------------------------------------------------------------------- #
# Question bank                                                                #
# --------------------------------------------------------------------------- #
def test_question_bank_governance():
    bank = _load("question_bank.json")
    qs = bank["questions"]
    ids = [q["question_id"] for q in qs]
    assert len(ids) == len(set(ids))
    for q in qs:
        assert q["explanation"]
        assert q["tags"]["courses"]
        assert 1 <= q["difficulty"] <= 5
        if q["type"] in ("mcq", "true_false"):
            assert 0 <= q["answer"] < len(q["options"])
        elif q["type"] in ("multi", "sequence"):
            assert all(0 <= a < len(q["options"]) for a in q["answer"])
    for r in bank["meta"]["course_pool_report"]:
        if r["substantial"]:
            assert r["questions"] >= schools.MIN_QUESTIONS_PER_COURSE, r["course_code"]
    for r in bank["meta"]["certification_pool_report"]:
        assert r["questions"] >= schools.MIN_QUESTIONS_PER_CERT_DOMAIN, r[
            "certification"
        ]


# --------------------------------------------------------------------------- #
# Exam engine                                                                  #
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def engine():
    return ExamEngine(_load("question_bank.json"))


@pytest.fixture(scope="module")
def course_code():
    cur = _load("generated_curriculum.json")
    return next(
        c["course_code"]
        for c in cur["courses"]
        if c["course_type"] not in ("awareness", "reference") and len(c["lessons"]) >= 5
    )


def test_form_hides_answers_and_is_seed_deterministic(engine, course_code):
    f1 = engine.build_form(target=course_code, seed=7, n_questions=15)
    f2 = engine.build_form(target=course_code, seed=7, n_questions=15)
    assert f1["question_ids"] == f2["question_ids"]
    assert f1["form_id"] == f2["form_id"]
    for q in f1["questions"]:
        assert "answer" not in q and "explanation" not in q
    f3 = engine.build_form(target=course_code, seed=8, n_questions=15)
    assert f3["question_ids"] != f1["question_ids"]


def test_mock_exams_are_distinct_and_stable(engine, course_code):
    m1 = engine.mock_exam(course_code, 1)
    m1b = engine.mock_exam(course_code, 1)
    m2 = engine.mock_exam(course_code, 2)
    assert m1["question_ids"] == m1b["question_ids"]
    assert m1["question_ids"] != m2["question_ids"]
    assert m1["kind"] == "mock-1"


def test_grading_full_and_zero(engine, course_code):
    form = engine.build_form(target=course_code, seed=1, n_questions=20)
    correct = {qid: engine.questions[qid]["answer"] for qid in form["question_ids"]}
    res = engine.grade(form["form_id"], correct)
    assert res["score"] == 100 and res["passed"] is True
    form2 = engine.build_form(target=course_code, seed=2, n_questions=20)
    res2 = engine.grade(form2["form_id"], {})
    assert res2["score"] == 0 and res2["passed"] is False
    assert res2["remediation"]
    assert all("explanation" in r for r in res2["results"])


def test_partial_credit_rules():
    q_multi = {"type": "multi", "answer": [0, 1, 2]}
    assert ExamEngine._score_question(q_multi, [0, 1, 2]) == 1.0
    assert ExamEngine._score_question(q_multi, [0, 1]) == pytest.approx(2 / 3)
    assert ExamEngine._score_question(q_multi, [0, 3]) == 0.0
    q_seq = {"type": "sequence", "answer": [0, 1, 2, 3]}
    assert ExamEngine._score_question(q_seq, [0, 1, 3, 2]) == 0.5
    q_match = {"type": "matching", "answer": [["a", "x"], ["b", "y"]]}
    assert ExamEngine._score_question(q_match, {"a": "x", "b": "z"}) == 0.5
    q_mcq = {"type": "mcq", "answer": 2}
    assert ExamEngine._score_question(q_mcq, "2") == 1.0
    assert ExamEngine._score_question(q_mcq, None) == 0.0


def test_attempt_policy_cooldown_and_limit(course_code):
    eng = ExamEngine(_load("question_bank.json"))
    cand = "learner@example.test"
    f = eng.build_form(target=course_code, seed=3, n_questions=5, candidate=cand)
    eng.grade(f["form_id"], {})
    with pytest.raises(AttemptPolicyError):
        eng.build_form(target=course_code, seed=4, n_questions=5, candidate=cand)
    # Mock exams are exempt from the policy.
    eng.mock_exam(course_code, 1, candidate=cand)


def test_certification_form_spans_multiple_schools(engine):
    form = engine.build_form(target="KCSOA", n_questions=40, seed=11)
    doms = {engine.questions[q]["tags"]["school"] for q in form["question_ids"]}
    assert len(doms) >= 2
    assert (
        form["pass_mark"]
        == schools.LEVEL_BY_NUM[schools.CERT_BY_CODE["KCSOA"]["level"]]["pass_mark"]
    )


def test_engine_audit_log_records_forms_and_grades(engine, course_code):
    before = len(engine.audit_log)
    f = engine.build_form(
        target=course_code, seed=5, n_questions=5, correlation_id="corr-test"
    )
    engine.grade(f["form_id"], {}, correlation_id="corr-test")
    tail = engine.audit_log[before:]
    assert [e["event"] for e in tail] == ["form.issued", "form.graded"]
    assert all(e["correlation_id"] == "corr-test" for e in tail)


# --------------------------------------------------------------------------- #
# Credentials / badges / passport                                              #
# --------------------------------------------------------------------------- #
_KEY = b"test-lick-key"


def _record(score=88, issued=None):
    cid = "KA-TESTCRED0000001"
    email = "learner@example.test"
    return {
        "course_id": "KA-BNK-MCPS-L2",
        "title": "Banking — MCP Servers",
        "track_name": "School of Banking & Payments",
        "credential": "Kore Academy — Banking — MCP Servers (Practitioner)",
        "credential_id": cid,
        "score": score,
        "issued": issued or "2026-10-05 01:00 UTC",
        "lick": creds.compute_lick(_KEY, cid, email, "KA-BNK-MCPS-L2", score),
        "email": email,
    }


def test_verify_valid_and_tampered_without_pii():
    rec = _record()
    view = creds.verify_credential(rec, _KEY, course_level=2)
    assert view["valid"] and view["lick_valid"]
    assert "email" not in json.dumps(view)
    tampered = dict(rec, score=100)
    assert creds.verify_credential(tampered, _KEY)["lick_valid"] is False
    assert creds.verify_credential(None, _KEY)["valid"] is False


def test_renewal_status_transitions():
    now = datetime(2026, 10, 5, tzinfo=timezone.utc)
    assert creds.renewal_status(_record(), 2, now=now)["status"] == "active"
    old = (now - timedelta(days=30 * 36 - 10)).strftime("%Y-%m-%d %H:%M UTC")
    assert (
        creds.renewal_status(_record(issued=old), 2, now=now)["status"] == "renewal-due"
    )
    older = (now - timedelta(days=30 * 36 + 10)).strftime("%Y-%m-%d %H:%M UTC")
    assert (
        creds.renewal_status(_record(issued=older), 2, now=now)["status"] == "expired"
    )
    assert creds.renewal_status(_record(), 0, now=now)["expires"] is None


def test_open_badge_shape_and_pii_free():
    rec = dict(_record(), certifications=["KCPS", "NOPE"])
    badge = creds.open_badge_assertion(
        rec, competencies=["banking-payments:mcp-server"], course_level=2
    )
    assert "OpenBadgeCredential" in badge["type"]
    assert badge["credentialSubject"]["id"].startswith("did:kore:learner:")
    assert "learner@example.test" not in json.dumps(badge)
    assert badge["stackable_toward"] == ["KCPS"]
    assert badge["proof"]["proofValue"] == rec["lick"]


def test_skills_passport_aggregates():
    recs = [
        _record(),
        dict(
            _record(),
            course_id="KA-SEC-ORI-L0",
            credential_id="KA-TESTCRED0000002",
            score=70,
        ),
    ]
    recs[1]["lick"] = creds.compute_lick(
        _KEY, recs[1]["credential_id"], recs[1]["email"], "KA-SEC-ORI-L0", 70
    )
    pp = creds.skills_passport(
        "learner@example.test",
        recs,
        competency_lookup={"KA-BNK-MCPS-L2": ["a", "b"], "KA-SEC-ORI-L0": ["a"]},
        key=_KEY,
    )
    assert pp["passport_id"].startswith("KSP-")
    assert pp["competencies"] == {"a": 88, "b": 88}
    assert len(pp["credentials"]) == 2 and all(e["verified"] for e in pp["credentials"])
    assert "learner@example.test" not in json.dumps(pp)


# --------------------------------------------------------------------------- #
# Pipeline determinism on a synthetic mini-estate                              #
# --------------------------------------------------------------------------- #
def _mini_estate(root):
    (root / "services" / "alpha-payments").mkdir(parents=True)
    (root / "services" / "alpha-payments" / "app.py").write_text(
        '"""Alpha payments service talks to beta-ledger."""\n', encoding="utf-8"
    )
    (root / "services" / "alpha-payments" / "Dockerfile").write_text(
        "FROM python:3.11\n", encoding="utf-8"
    )
    (root / "services" / "beta-ledger").mkdir()
    (root / "services" / "beta-ledger" / "README.md").write_text(
        "# Beta ledger\n\nLedger reconciliation service.\n", encoding="utf-8"
    )
    (root / "services" / "gamma-vault").mkdir()
    (root / "services" / "gamma-vault" / "package.json").write_text(
        json.dumps(
            {"name": "gamma-vault", "version": "1.2.3", "description": "Vault custody"}
        ),
        encoding="utf-8",
    )
    (root / ".github" / "agents").mkdir(parents=True)
    (root / ".github" / "agents" / "sentinel.agent.md").write_text(
        "---\nname: Sentinel\ndescription: Guards alpha-payments and beta-ledger.\n---\n",
        encoding="utf-8",
    )
    (root / "docs" / "runbooks").mkdir(parents=True)
    (root / "docs" / "runbooks" / "retry.md").write_text(
        "# Retry settlement\n\nUse RB-SETTLEMENT-RETRY-001.\n", encoding="utf-8"
    )
    (root / "config" / "fleet").mkdir(parents=True)
    (root / "config" / "fleet" / "service-inventory.option3.yaml").write_text(
        "version: 1\nservices:\n  - key: alpha-payments\n    host: alpha.korenet.cloud\n    namespace: korenet-prod\n    domain: payments-settlement\n",
        encoding="utf-8",
    )


def test_pipeline_is_idempotent_and_reconciles(tmp_path):
    root = tmp_path / "estate"
    root.mkdir()
    _mini_estate(root)
    data = tmp_path / "data"
    s1 = run_pipeline(str(root), str(data), write=True)
    assert (
        s1["reconcile"]["added"] == 6
        and s1["orphans"] == 0
        and s1["coverage_percent"] == 100.0
    )
    reg1 = json.load(open(data / "module_registry.json", encoding="utf-8"))
    ids1 = sorted(m["module_id"] for m in reg1["modules"])
    s2 = run_pipeline(str(root), str(data), write=True)
    assert s2["reconcile"] == {"added": 0, "updated": 6, "retired": 0, "reactivated": 0}
    reg2 = json.load(open(data / "module_registry.json", encoding="utf-8"))
    assert sorted(m["module_id"] for m in reg2["modules"]) == ids1
    # Retire one module, bump another's version -> drift drives retraining.
    import shutil

    shutil.rmtree(root / "services" / "gamma-vault")
    (root / "services" / "beta-ledger" / "package.json").write_text(
        json.dumps({"name": "beta-ledger", "version": "9.0.0"}), encoding="utf-8"
    )
    s3 = run_pipeline(str(root), str(data), write=True)
    assert s3["reconcile"]["retired"] == 1
    reg3 = json.load(open(data / "module_registry.json", encoding="utf-8"))
    retired = [m for m in reg3["modules"] if m["status"] == "retired"]
    assert len(retired) == 1 and retired[0]["canonical_name"] == "gamma-vault"
    drift = reg3["meta"]["drift"]
    assert drift["version_changed"] and drift["version_changed"][0]["to"] == "9.0.0"
    assert drift["retraining_required_for"]
    alpha = next(m for m in reg3["modules"] if m["canonical_name"] == "alpha-payments")
    assert alpha["deployed_location"]["host"] == "alpha.korenet.cloud"
    assert alpha["school"] == "banking-payments"
    assert alpha["operational_maturity"] == "deployed"
