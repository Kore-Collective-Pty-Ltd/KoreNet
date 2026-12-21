"""Agent competency evaluation — read-only, propose-only.

Wave OMP-W013.  Maps the fleet agent manifests under ``.github/agents/``
onto the Curriculum Factory's module registry and coverage relation, then
scores each agent's *training evidence* — never the agent itself.

For every agent the report answers: which curriculum modules back this
agent, which courses/lessons/questions/certifications cover it, how strong
that coverage is (0-100), which gaps remain, and what remediation is
*proposed*.  Evaluation is deliberately non-mutating:

* it never assigns courses, issues credentials, or marks anything certified;
* recommendations are advisory strings for a human owner to action;
* a missing manifest, retired module or absent coverage is reported as a
  gap, never silently skipped or fabricated.

Scoring is deterministic and explainable::

    score = 40 * training_covered
          + 30 * min(questions, EXAM_TARGET) / EXAM_TARGET
          + 20 * min(certifications, 3) / 3
          + 10 * min(competencies, 4) / 4

``training_covered`` is 1 when the registry stamp is ``"covered"``.
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional

# Score weights — documented in the module docstring; change deliberately.
W_TRAINING = 40.0
W_EXAMINATION = 30.0
W_CERTIFICATION = 20.0
W_COMPETENCY = 10.0
EXAM_TARGET_QUESTIONS = 24
CERT_TARGET = 3
COMPETENCY_TARGET = 4
PROFICIENCY_FLOOR = 60.0

AGENTS_REL_PREFIX = ".github/agents/"
MANIFEST_SUFFIX = ".agent.md"

# Gap codes emitted by :func:`evaluate_agent`.  Kept stable — the API and
# tests key off them.
GAP_CODES = (
    "manifest_missing",
    "module_retired",
    "no_training_coverage",
    "no_assessment_items",
    "no_certification_mapped",
    "below_proficiency",
)

_RECOMMENDATIONS = {
    "manifest_missing": (
        "Agent manifest file is absent; restore the manifest or retire the "
        "registry module so discovery and training stay in lock-step."
    ),
    "module_retired": (
        "Only a retired registry module matches this agent; re-register or "
        "formally retire the agent."
    ),
    "no_training_coverage": (
        "No curriculum lessons cover this agent's module; propose authoring "
        "or mapping training content."
    ),
    "no_assessment_items": (
        "No examination questions are tagged to this agent's module; "
        "propose growing the question bank for its mapped courses."
    ),
    "no_certification_mapped": (
        "No certification is mapped to this agent's coverage; propose a "
        "certification mapping so competency is attestable."
    ),
    "below_proficiency": (
        "Competency score is below the proficiency floor; propose a focused "
        "remediation plan (training + assessment + certification)."
    ),
}

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---", re.DOTALL)
_NAME_RE = re.compile(r"(?m)^name:\s*(.+?)\s*$")
_DESC_RE = re.compile(r"(?ms)^description:\s*>?\s*\n?(.*?)(?=^[a-zA-Z_]+:|\Z)")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_agent_manifest(path: str) -> Dict:
    """Extract the small front-matter surface of an ``*.agent.md`` file.

    Returns ``name``/``description`` when present; never raises on a
    malformed file — missing fields degrade to ``None``/``""``.
    """
    entry = {
        "path": path,
        "name": None,
        "description": "",
        "exists": os.path.isfile(path),
    }
    if not entry["exists"]:
        return entry
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read(64 * 1024)
    except OSError:
        return entry
    fm = _FRONTMATTER_RE.match(text)
    head = fm.group(1) if fm else text[:4096]
    name = _NAME_RE.search(head)
    if name:
        entry["name"] = name.group(1).strip().strip('"').strip("'")
    desc = _DESC_RE.search(head)
    if desc:
        entry["description"] = " ".join(desc.group(1).split())[:500]
    return entry


def scan_agent_manifests(agents_dir: str) -> List[Dict]:
    """Scan ``agents_dir`` for ``*.agent.md`` manifests.

    Each entry carries the repo-relative ``source_location`` used by the
    module registry (``.github/agents/<file>``) so matching is exact.
    Returns ``[]`` when the directory does not exist.
    """
    out: List[Dict] = []
    if not agents_dir or not os.path.isdir(agents_dir):
        return out
    for fname in sorted(os.listdir(agents_dir)):
        if not fname.endswith(MANIFEST_SUFFIX):
            continue
        full = os.path.join(agents_dir, fname)
        if not os.path.isfile(full):
            continue
        rel = AGENTS_REL_PREFIX + fname
        entry = parse_agent_manifest(full)
        entry["source_location"] = rel
        entry["agent"] = fname[: -len(MANIFEST_SUFFIX)]
        out.append(entry)
    return out


def index_coverage(relations: Iterable[Dict]) -> Dict[str, Dict]:
    """Group coverage relations by module_id.

    Returns ``module_id -> {"courses": set, "lessons": set, "questions": int}``.
    """
    idx: Dict[str, Dict] = {}
    for rel in relations or []:
        mid = rel.get("module_id")
        if not mid:
            continue
        slot = idx.setdefault(mid, {"courses": set(), "lessons": set(), "questions": 0})
        if rel.get("course_code"):
            slot["courses"].add(rel["course_code"])
        if rel.get("lesson_id"):
            slot["lessons"].add(rel["lesson_id"])
        assessment = rel.get("assessment") or {}
        try:
            slot["questions"] += int(assessment.get("lesson_questions") or 0)
        except (TypeError, ValueError):
            pass
    return idx


def _module_candidates(modules: Iterable[Dict], source_location: str) -> List[Dict]:
    """All registry records pointing at ``source_location``, active first."""
    matches = [m for m in modules or [] if m.get("source_location") == source_location]
    matches.sort(key=lambda m: 0 if m.get("status") == "active" else 1)
    return matches


def score_agent(
    *,
    training_coverage: str,
    questions: int,
    certifications: Iterable[str],
    competencies: Iterable[str],
) -> Dict:
    """Deterministic 0-100 competency-evidence score + breakdown."""
    certs = list(certifications or [])
    comps = list(competencies or [])
    exam = (
        W_EXAMINATION
        * min(max(questions, 0), EXAM_TARGET_QUESTIONS)
        / (EXAM_TARGET_QUESTIONS)
    )
    cert = W_CERTIFICATION * min(len(certs), CERT_TARGET) / CERT_TARGET
    comp = W_COMPETENCY * min(len(comps), COMPETENCY_TARGET) / COMPETENCY_TARGET
    training = W_TRAINING if training_coverage == "covered" else 0.0
    total = round(training + exam + cert + comp, 1)
    return {
        "score": total,
        "breakdown": {
            "training": round(training, 1),
            "examination": round(exam, 1),
            "certification": round(cert, 1),
            "competency_breadth": round(comp, 1),
        },
    }


def evaluate_agent(module: Dict, manifest: Optional[Dict], cov: Dict) -> Dict:
    """Score one agent module against its manifest + coverage evidence."""
    questions = int(module.get("examination_coverage") or 0)
    certs = list(module.get("certification_coverage") or [])
    comps = list(module.get("competencies") or [])
    scored = score_agent(
        training_coverage=module.get("training_coverage") or "none",
        questions=questions,
        certifications=certs,
        competencies=comps,
    )

    gaps: List[Dict] = []
    if manifest is None or not manifest.get("exists"):
        gaps.append(
            {
                "code": "manifest_missing",
                "detail": (f"manifest not found at {module.get('source_location')}"),
            }
        )
    if module.get("status") != "active":
        gaps.append(
            {
                "code": "module_retired",
                "detail": f"registry status is '{module.get('status')}'",
            }
        )
    if module.get("training_coverage") != "covered":
        gaps.append(
            {
                "code": "no_training_coverage",
                "detail": "no curriculum lessons cover this module",
            }
        )
    if questions <= 0:
        gaps.append(
            {
                "code": "no_assessment_items",
                "detail": "no examination questions tagged to this module",
            }
        )
    if not certs:
        gaps.append(
            {
                "code": "no_certification_mapped",
                "detail": "no certification mapped to this module's coverage",
            }
        )
    if scored["score"] < PROFICIENCY_FLOOR:
        gaps.append(
            {
                "code": "below_proficiency",
                "detail": (f"score {scored['score']} below floor {PROFICIENCY_FLOOR}"),
            }
        )

    recommendations = [
        {"code": g["code"], "recommendation": _RECOMMENDATIONS[g["code"]]} for g in gaps
    ]

    return {
        "agent": (manifest or {}).get("agent")
        or os.path.splitext(os.path.basename(module.get("source_location") or ""))[0],
        "name": (manifest or {}).get("name") or module.get("canonical_name"),
        "module_id": module.get("module_id"),
        "manifest": module.get("source_location"),
        "manifest_present": bool(manifest and manifest.get("exists")),
        "status": module.get("status"),
        "school": module.get("school"),
        "operational_maturity": module.get("operational_maturity"),
        "competencies": comps,
        "coverage": {
            "training": module.get("training_coverage") or "none",
            "courses": sorted(cov.get("courses") or ()),
            "course_count": len(cov.get("courses") or ()),
            "lesson_count": len(cov.get("lessons") or ()),
            "questions": questions,
            "certifications": sorted(certs),
        },
        "score": scored["score"],
        "score_breakdown": scored["breakdown"],
        "gaps": gaps,
        "recommendations": recommendations,
        # Explicit non-authority marker: evaluation proposes, never assigns.
        "authority": "read-only-evaluation",
    }


def build_competency_report(
    *,
    registry_modules: Iterable[Dict],
    coverage_relations: Iterable[Dict],
    manifests: Iterable[Dict],
    curriculum_version: Optional[str] = None,
) -> Dict:
    """Build the fleet competency report.

    ``registry_modules`` are raw module dicts (active + retired),
    ``coverage_relations`` the flattened relation list from
    ``coverage_report.json``, and ``manifests`` the output of
    :func:`scan_agent_manifests`.
    """
    modules = list(registry_modules or [])
    manifests = list(manifests or [])
    cov_idx = index_coverage(coverage_relations)
    manifest_by_loc = {m["source_location"]: m for m in manifests}
    covered_locations = {m.get("source_location") for m in modules}

    # Evaluate every agent manifest location once, using the best registry
    # record for it (active beats retired — retired duplicates are kept in
    # the registry for audit but must not double-count an agent).
    best_by_loc: Dict[str, Dict] = {}
    for module in modules:
        loc = module.get("source_location") or ""
        if not loc.endswith(MANIFEST_SUFFIX):
            continue
        current = best_by_loc.get(loc)
        if current is None or (
            current.get("status") != "active" and module.get("status") == "active"
        ):
            best_by_loc[loc] = module

    agents: List[Dict] = []
    seen_agents: set = set()
    for loc in sorted(best_by_loc):
        module = best_by_loc[loc]
        manifest = manifest_by_loc.get(loc)
        cov = cov_idx.get(module.get("module_id"), {})
        agents.append(evaluate_agent(module, manifest, cov))
        seen_agents.add(loc)

    # Registry records pointing at manifests that no longer exist on disk
    # are still evaluated above (manifest=None -> manifest_missing gap);
    # manifests with no registry record at all are reported separately.

    unregistered: List[Dict] = []
    for manifest in manifests:
        loc = manifest["source_location"]
        if loc in covered_locations or loc in seen_agents:
            continue
        unregistered.append(
            {
                "agent": manifest["agent"],
                "name": manifest.get("name"),
                "manifest": loc,
                "gap": {
                    "code": "unregistered_manifest",
                    "detail": "agent manifest has no module-registry record",
                },
                "recommendation": (
                    "Propose registering this agent in the module registry "
                    "(or removing the stale manifest)."
                ),
            }
        )

    agents.sort(key=lambda a: (a["agent"] or "").lower())
    scores = [a["score"] for a in agents]
    gap_counts: Dict[str, int] = {}
    by_school: Dict[str, Dict[str, int]] = {}
    for a in agents:
        school = a.get("school") or "unclassified"
        slot = by_school.setdefault(school, {"agents": 0, "with_gaps": 0})
        slot["agents"] += 1
        if a["gaps"]:
            slot["with_gaps"] += 1
        for g in a["gaps"]:
            gap_counts[g["code"]] = gap_counts.get(g["code"], 0) + 1

    return {
        "meta": {
            "generated_at": _now(),
            "curriculum_version": curriculum_version,
            "agents_evaluated": len(agents),
            "agents_with_gaps": sum(1 for a in agents if a["gaps"]),
            "unregistered_manifests": len(unregistered),
            "mean_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
            "proficiency_floor": PROFICIENCY_FLOOR,
            "authority": "read-only-evaluation",
        },
        "summary": {
            "by_school": dict(sorted(by_school.items())),
            "gap_counts": dict(sorted(gap_counts.items())),
        },
        "agents": agents,
        "unregistered_manifests": unregistered,
    }
