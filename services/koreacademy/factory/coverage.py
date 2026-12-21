"""Coverage relation and orphan detection.

Builds MODULE -> COMPETENCY -> COURSE -> LESSON -> ASSESSMENT -> CERTIFICATION
for every active module and reports any module without traceable coverage.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List

from .registry import ModuleRegistry
from .schools import CERTIFICATIONS


def build_coverage(
    registry: ModuleRegistry, curriculum: Dict, question_bank: Dict
) -> Dict:
    lessons_by_module: Dict[str, List[Dict]] = {}
    course_by_code = {c["course_code"]: c for c in curriculum["courses"]}
    for course in curriculum["courses"]:
        for lesson in course["lessons"]:
            mid = lesson.get("module_id")
            if mid:
                lessons_by_module.setdefault(mid, []).append(
                    {
                        "course_code": course["course_code"],
                        "lesson_id": lesson["lesson_id"],
                    }
                )

    questions_by_lesson: Dict[str, int] = {}
    questions_by_module: Dict[str, int] = {}
    for q in question_bank.get("questions", []):
        for lid in q["tags"].get("lessons", []):
            questions_by_lesson[lid] = questions_by_lesson.get(lid, 0) + 1
        mid = q["tags"].get("module_id")
        if mid:
            questions_by_module[mid] = questions_by_module.get(mid, 0) + 1

    relations: List[Dict] = []
    orphans: List[Dict] = []
    gaps: List[Dict] = []
    for rec in registry.active():
        links = lessons_by_module.get(rec.module_id, [])
        if not links:
            orphans.append(
                {
                    "module_id": rec.module_id,
                    "canonical_name": rec.canonical_name,
                    "category": rec.category,
                    "school": rec.school,
                }
            )
            rec.training_coverage = "none"
            rec.certification_coverage = []
            rec.examination_coverage = 0
            continue
        certs = sorted(
            {
                c
                for l in links
                for c in course_by_code[l["course_code"]]["associated_certifications"]
            }
        )
        n_q = questions_by_module.get(rec.module_id, 0)
        rec.training_coverage = "covered"
        rec.certification_coverage = certs
        rec.examination_coverage = n_q
        if n_q == 0:
            gaps.append(
                {
                    "module_id": rec.module_id,
                    "canonical_name": rec.canonical_name,
                    "reason": "no assessment items generated",
                }
            )
        if not certs:
            gaps.append(
                {
                    "module_id": rec.module_id,
                    "canonical_name": rec.canonical_name,
                    "reason": "no certification mapped",
                }
            )
        for l in links:
            course = course_by_code[l["course_code"]]
            relations.append(
                {
                    "module_id": rec.module_id,
                    "competencies": rec.competencies,
                    "course_code": l["course_code"],
                    "lesson_id": l["lesson_id"],
                    "assessment": {
                        "lesson_questions": questions_by_lesson.get(l["lesson_id"], 0),
                        "question_pool_ref": course["assessment"].get(
                            "question_pool_ref"
                        ),
                        "practical": bool(
                            (course["assessment"].get("practical_exam") or {}).get(
                                "required"
                            )
                        ),
                    },
                    "certifications": course["associated_certifications"],
                    "treatments": curriculum.get("module_treatments", {}).get(
                        rec.module_id, []
                    ),
                }
            )

    active = registry.active()
    covered = sum(1 for r in active if r.training_coverage == "covered")
    by_school: Dict[str, Dict[str, int]] = {}
    for r in active:
        s = by_school.setdefault(
            r.school or "unclassified", {"modules": 0, "covered": 0}
        )
        s["modules"] += 1
        if r.training_coverage == "covered":
            s["covered"] += 1
    cert_cov = []
    for cert in CERTIFICATIONS:
        mods = sum(1 for r in active if cert["code"] in r.certification_coverage)
        courses = [
            c["course_code"]
            for c in curriculum["courses"]
            if cert["code"] in c["associated_certifications"]
        ]
        cert_cov.append(
            {"certification": cert["code"], "modules": mods, "courses": len(courses)}
        )

    return {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "modules_active": len(active),
            "modules_covered": covered,
            "coverage_percent": (
                round(100.0 * covered / len(active), 2) if active else 0.0
            ),
            "orphans": len(orphans),
            "gaps": len(gaps),
            "relations": len(relations),
        },
        "by_school": dict(sorted(by_school.items())),
        "by_certification": cert_cov,
        "orphans": orphans,
        "gaps": gaps,
        "relations": relations,
    }
