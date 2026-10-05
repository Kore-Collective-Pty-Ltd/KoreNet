import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from services.koreacademy.factory.credentials import compute_lick, verify_credential
from services.koreacademy.factory.exam_engine import ExamEngine
from services.koreacademy.factory.registry import ModuleRegistry


DATA = Path(__file__).resolve().parents[1] / "data"


def load(name):
    with (DATA / name).open(encoding="utf-8") as source:
        return json.load(source)


def test_frozen_registry_and_curriculum_counts_match_records():
    registry = ModuleRegistry.load(str(DATA / "module_registry.json"))
    curriculum = load("generated_curriculum.json")
    bank = load("question_bank.json")
    assert len({record.module_id for record in registry}) == len(registry)
    assert curriculum["meta"]["total_courses"] == len(curriculum["courses"])
    assert curriculum["meta"]["total_lessons"] == sum(
        len(course["lessons"]) for course in curriculum["courses"]
    )
    assert curriculum["meta"]["modules_active"] == len(registry.active())
    assert bank["meta"]["total_questions"] == len(bank["questions"])
    assert len({question["question_id"] for question in bank["questions"]}) == len(
        bank["questions"]
    )


def test_exam_forms_hide_answers_and_grade_exact_correct_answers():
    bank = load("question_bank.json")
    target = next(
        question["tags"]["courses"][0]
        for question in bank["questions"]
        if question["tags"].get("courses")
    )
    engine = ExamEngine(bank)
    form = engine.build_form(target=target, n_questions=10, seed=42)
    assert form["question_ids"]
    assert all(
        "answer" not in question and "explanation" not in question
        for question in form["questions"]
    )
    answers = {
        question_id: engine.questions[question_id]["answer"]
        for question_id in form["question_ids"]
    }
    grade = engine.grade(form["form_id"], answers)
    assert grade["score"] == 100
    assert grade["passed"]
    assert not grade["expired"]


def test_empty_question_pool_is_rejected():
    engine = ExamEngine({"questions": []})
    with pytest.raises(ValueError, match="no questions available"):
        engine.build_form(target="missing-course")


def test_wrong_candidate_is_rejected_before_grading_side_effects():
    bank = load("question_bank.json")
    target = next(
        question["tags"]["courses"][0]
        for question in bank["questions"]
        if question["tags"].get("courses")
    )
    engine = ExamEngine(bank)
    form = engine.build_form(
        target=target, n_questions=10, seed=43, candidate="owner@example.invalid"
    )
    before = list(engine.audit_log)
    with pytest.raises(PermissionError, match="different candidate"):
        engine.grade(form["form_id"], {}, candidate="other@example.invalid")
    assert engine.audit_log == before


def test_credential_verification_rejects_tampering_and_hides_email():
    key = b"isolated-release-test-key"
    record = {
        "credential_id": "release-test-credential",
        "email": "release-test@example.invalid",
        "course_id": "release-test-course",
        "score": 90,
        "issued": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }
    record["lick"] = compute_lick(
        key, record["credential_id"], record["email"], record["course_id"], record["score"]
    )
    verified = verify_credential(record, key)
    assert verified["valid"]
    assert "email" not in verified
    assert record["email"] not in json.dumps(verified)
    record["score"] = 91
    assert not verify_credential(record, key)["valid"]
