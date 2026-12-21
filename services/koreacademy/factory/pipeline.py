"""Curriculum Factory pipeline.

Estate Discovery -> Module Registry -> Knowledge Extraction -> Dependency
Graph -> Domain Classification -> Competency Mapping -> Curriculum Generation
-> Course / Assessment / Lab Generation -> Certification Mapping -> QA ->
Publication (frozen JSON) -> Version Monitoring (drift report).

Every stage is idempotent: re-running against an unchanged estate produces the
same module IDs, course codes and question IDs (timestamps aside).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .classify import classify_all
from .coverage import build_coverage
from .discovery import discover, summarise
from .generate import CURRICULUM_VERSION, generate_curriculum
from .questions import build_question_bank
from .registry import ModuleRegistry
from .schools import (
    CERTIFICATIONS,
    MIN_QUESTIONS_PER_CERT_DOMAIN,
    MIN_QUESTIONS_PER_COURSE,
    certification_graph,
)

DATA_FILES = {
    "registry": "module_registry.json",
    "curriculum": "generated_curriculum.json",
    "question_bank": "question_bank.json",
    "coverage": "coverage_report.json",
    "certification_graph": "certification_graph.json",
    "qa": "factory_qa_report.json",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write(path: str, data: Dict, *, compact: bool = False) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        if compact:
            json.dump(data, fh, separators=(",", ":"), ensure_ascii=False)
        else:
            json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


def qa_report(
    registry: ModuleRegistry, curriculum: Dict, bank: Dict, coverage: Dict
) -> Dict:
    """Machine-checkable QA gate. ``passed`` is True only when every check passes."""
    checks: List[Dict] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append(
            {"check": name, "status": "PASS" if ok else "FAIL", "detail": detail}
        )

    active = registry.active()
    check("modules_discovered", len(active) > 0, f"{len(active)} active modules")
    check(
        "no_orphan_modules",
        coverage["meta"]["orphans"] == 0,
        f"{coverage['meta']['orphans']} orphans",
    )
    check(
        "coverage_100_percent",
        coverage["meta"]["coverage_percent"] == 100.0,
        f"{coverage['meta']['coverage_percent']}%",
    )
    codes = [c["course_code"] for c in curriculum["courses"]]
    check("course_codes_unique", len(codes) == len(set(codes)), f"{len(codes)} courses")
    lesson_ids = [l["lesson_id"] for c in curriculum["courses"] for l in c["lessons"]]
    check(
        "lesson_ids_unique",
        len(lesson_ids) == len(set(lesson_ids)),
        f"{len(lesson_ids)} lessons",
    )
    unknown_school = [
        c["course_code"] for c in curriculum["courses"] if not c.get("school")
    ]
    check(
        "every_course_has_school",
        not unknown_school,
        f"{len(unknown_school)} without school",
    )
    no_cert = [
        c["course_code"]
        for c in curriculum["courses"]
        if c["course_type"] != "awareness" and not c["associated_certifications"]
    ]
    check(
        "every_substantial_course_maps_to_certification",
        not no_cert,
        f"{len(no_cert)} unmapped: {no_cert[:5]}",
    )
    for q in bank["questions"]:
        if q["type"] in ("mcq", "true_false") and not (
            0 <= int(q["answer"]) < len(q["options"])
        ):
            check("answer_indices_valid", False, q["question_id"])
            break
    else:
        check("answer_indices_valid", True, f"{len(bank['questions'])} questions")
    under = [
        r for r in bank["meta"]["course_pool_report"] if r["meets_target"] is False
    ]
    check(
        "course_pools_meet_minimum",
        not under,
        f"{len(under)} course pools below {MIN_QUESTIONS_PER_COURSE}: {[u['course_code'] for u in under[:5]]}",
    )
    under_cert = [
        r for r in bank["meta"]["certification_pool_report"] if not r["meets_target"]
    ]
    check(
        "certification_pools_meet_minimum",
        not under_cert,
        f"{len(under_cert)} cert pools below {MIN_QUESTIONS_PER_CERT_DOMAIN}: {[u['certification'] for u in under_cert[:5]]}",
    )
    graph = certification_graph()
    node_codes = {n["code"] for n in graph["nodes"]}
    dangling = [
        e
        for e in graph["edges"]
        if e["from"] not in node_codes or e["to"] not in node_codes
    ]
    check(
        "certification_graph_closed",
        not dangling,
        f"{len(graph['nodes'])} nodes, {len(graph['edges'])} edges",
    )
    check("certification_graph_acyclic", _acyclic(graph), "prerequisite edges")
    lab_prod = [
        c["course_code"]
        for c in curriculum["courses"]
        if c.get("lab")
        and (
            c["lab"]["environment"].get("financial_execution")
            or not c["lab"]["environment"].get("production_actions_forbidden")
        )
    ]
    check(
        "labs_never_execute_production_or_money",
        not lab_prod,
        f"{len(lab_prod)} unsafe labs",
    )
    check(
        "every_question_has_explanation",
        all(q.get("explanation") for q in bank["questions"]),
        "",
    )
    return {
        "generated_at": _now(),
        "curriculum_version": CURRICULUM_VERSION,
        "passed": all(c["status"] == "PASS" for c in checks),
        "checks": checks,
        "requires_human_approval": [
            "Publication of Level 5+ courses to the live catalogue",
            "Any change to certification graph edges",
            "Issuance of credentials from factory-generated exams in production",
        ],
    }


def _acyclic(graph: Dict) -> bool:
    adj: Dict[str, List[str]] = {}
    for e in graph["edges"]:
        if e["kind"] == "prerequisite":
            adj.setdefault(e["from"], []).append(e["to"])
    state: Dict[str, int] = {}

    def visit(n: str) -> bool:
        if state.get(n) == 1:
            return False
        if state.get(n) == 2:
            return True
        state[n] = 1
        for m in adj.get(n, []):
            if not visit(m):
                return False
        state[n] = 2
        return True

    return all(visit(n["code"]) for n in graph["nodes"])


def drift_report(previous: Optional[Dict], registry: ModuleRegistry) -> Dict:
    """Version monitoring: which modules changed version / appeared / retired
    since the last frozen registry, driving release-driven retraining."""
    prev_mods = {m["module_id"]: m for m in (previous or {}).get("modules", [])}
    added, retired, version_changed, retrain = [], [], [], []
    for rec in registry:
        old = prev_mods.get(rec.module_id)
        if old is None:
            added.append(rec.module_id)
            continue
        if old.get("status") == "active" and rec.status == "retired":
            retired.append(rec.module_id)
        if (old.get("version") or None) != (rec.version or None):
            version_changed.append(
                {
                    "module_id": rec.module_id,
                    "from": old.get("version"),
                    "to": rec.version,
                }
            )
            retrain.append(rec.module_id)
    return {
        "generated_at": _now(),
        "previous_registry_at": (previous or {}).get("meta", {}).get("generated_at"),
        "added": added,
        "retired": retired,
        "version_changed": version_changed,
        "retraining_required_for": sorted(set(retrain + added)),
    }


def run_pipeline(
    repo_root: str, data_dir: str, *, seed: int = 20261005, write: bool = True
) -> Dict:
    repo_root = os.path.abspath(repo_root)
    data_dir = os.path.abspath(data_dir)
    paths = {k: os.path.join(data_dir, v) for k, v in DATA_FILES.items()}

    previous = None
    if os.path.isfile(paths["registry"]):
        with open(paths["registry"], "r", encoding="utf-8") as fh:
            previous = json.load(fh)

    registry = ModuleRegistry.load(paths["registry"])
    discovered = discover(repo_root)
    counts = registry.reconcile(discovered)
    school_counts = classify_all(registry.active())
    curriculum = generate_curriculum(registry)
    bank = build_question_bank(curriculum, registry, seed=seed).to_dict(
        curriculum["courses"]
    )
    coverage = build_coverage(registry, curriculum, bank)
    qa = qa_report(registry, curriculum, bank, coverage)
    drift = drift_report(previous, registry)
    graph = certification_graph()
    graph["generated_at"] = _now()
    graph["certifications"] = CERTIFICATIONS

    registry.meta.update(
        {
            "discovery_summary": summarise(discovered),
            "school_counts": school_counts,
            "drift": drift,
        }
    )

    if write:
        registry.save(paths["registry"])
        _write(paths["curriculum"], curriculum, compact=True)
        _write(paths["question_bank"], bank, compact=True)
        _write(paths["coverage"], coverage, compact=True)
        _write(paths["certification_graph"], graph)
        _write(paths["qa"], qa)

    return {
        "reconcile": counts,
        "discovery": summarise(discovered),
        "schools": school_counts,
        "courses": curriculum["meta"]["total_courses"],
        "lessons": curriculum["meta"]["total_lessons"],
        "questions": bank["meta"]["total_questions"],
        "duplicates_rejected": bank["meta"]["duplicates_rejected"],
        "coverage_percent": coverage["meta"]["coverage_percent"],
        "orphans": coverage["meta"]["orphans"],
        "qa_passed": qa["passed"],
        "qa_failed_checks": [c["check"] for c in qa["checks"] if c["status"] != "PASS"],
        "qa_failed_details": {
            c["check"]: c["detail"] for c in qa["checks"] if c["status"] != "PASS"
        },
        "drift": {k: (len(v) if isinstance(v, list) else v) for k, v in drift.items()},
        "outputs": paths if write else {},
    }


def _strip_generated_at(data: Dict) -> Dict:
    clone = json.loads(json.dumps(data))
    clone.pop("generated_at", None)
    if isinstance(clone.get("meta"), dict):
        clone["meta"].pop("generated_at", None)
    return clone


def rebuild_question_bank(
    data_dir: str, *, seed: int = 20261005, write: bool = True
) -> Dict:
    """Regenerate the question bank from the frozen registry and curriculum.

    Discovery is not run, so this stage needs no full repository checkout and
    leaves module IDs, lessons and existing question IDs untouched.  It is
    deterministic.  A file is rewritten only when its content changes
    (``generated_at`` is ignored), so a second run writes nothing.

    The coverage report and registry coverage stamps must stay identical.  If
    they would change, the stage refuses and the full pipeline must run.  The
    QA gate is evaluated and nothing is written unless it passes.
    """
    data_dir = os.path.abspath(data_dir)
    paths = {k: os.path.join(data_dir, v) for k, v in DATA_FILES.items()}
    for key in ("registry", "curriculum", "coverage", "qa"):
        if not os.path.isfile(paths[key]):
            raise FileNotFoundError(f"frozen {key} artifact missing: {paths[key]}")

    registry = ModuleRegistry.load(paths["registry"])
    with open(paths["curriculum"], "r", encoding="utf-8") as fh:
        curriculum = json.load(fh)
    with open(paths["coverage"], "r", encoding="utf-8") as fh:
        frozen_coverage = json.load(fh)
    with open(paths["qa"], "r", encoding="utf-8") as fh:
        frozen_qa = json.load(fh)
    previous_bank = None
    if os.path.isfile(paths["question_bank"]):
        with open(paths["question_bank"], "r", encoding="utf-8") as fh:
            previous_bank = json.load(fh)

    stamps_before = {
        r.module_id: (
            r.training_coverage,
            list(r.certification_coverage),
            r.examination_coverage,
        )
        for r in registry
    }
    bank = build_question_bank(curriculum, registry, seed=seed).to_dict(
        curriculum["courses"]
    )
    coverage = build_coverage(registry, curriculum, bank)
    stamps_after = {
        r.module_id: (
            r.training_coverage,
            list(r.certification_coverage),
            r.examination_coverage,
        )
        for r in registry
    }
    if stamps_before != stamps_after or _strip_generated_at(
        coverage
    ) != _strip_generated_at(frozen_coverage):
        raise RuntimeError(
            "question-bank rebuild would change module coverage; run the full pipeline"
        )
    qa = qa_report(registry, curriculum, bank, coverage)

    bank_changed = bank != previous_bank
    qa_changed = qa["checks"] != frozen_qa.get("checks") or qa[
        "passed"
    ] != frozen_qa.get("passed")
    written: List[str] = []
    if write and qa["passed"]:
        if bank_changed:
            _write(paths["question_bank"], bank, compact=True)
            written.append(paths["question_bank"])
        if qa_changed:
            _write(paths["qa"], qa)
            written.append(paths["qa"])

    previous_ids = {
        q["question_id"] for q in (previous_bank or {}).get("questions", [])
    }
    current_ids = {q["question_id"] for q in bank["questions"]}
    return {
        "stage": "question-bank",
        "questions": bank["meta"]["total_questions"],
        "questions_added": len(current_ids - previous_ids),
        "questions_removed": len(previous_ids - current_ids),
        "bank_changed": bank_changed,
        "qa_passed": qa["passed"],
        "qa_failed_checks": [c["check"] for c in qa["checks"] if c["status"] != "PASS"],
        "outputs": written,
    }
