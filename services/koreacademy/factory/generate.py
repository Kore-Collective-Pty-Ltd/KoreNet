"""Curriculum generation: registry -> schools -> courses -> lessons -> labs.

Generation is evidence-driven.  Every lesson statement is built from facts
recorded on the module (paths, manifests, inventory entries, dependency
edges) or from repository doctrine (AGENTS.md / copilot-instructions.md
controls that apply fleet-wide).  Where a fact is absent the lesson says so
rather than inventing one.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .discovery import ModuleRecord
from .registry import ModuleRegistry
from .schools import CERTIFICATIONS, LEVEL_BY_NUM, SCHOOL_BY_KEY, SCHOOLS

CURRICULUM_VERSION = "2026.10"
MIN_GROUP_FOR_COURSE = 3
MAX_LESSONS_PER_COURSE = 30

_CATEGORY_LABEL = {
    "service": "Services",
    "mcp-server": "MCP Servers",
    "agent": "Fleet Agents",
    "dotnet-module": ".NET Modules",
    "helm-chart": "Helm Charts",
    "k8s-manifest": "Kubernetes Manifests",
    "infrastructure": "Infrastructure",
    "fleet-config": "Fleet Configuration",
    "skill": "Agent Skills",
    "runbook": "Runbooks",
    "tool": "Tooling",
    "package": "Packages",
}
_CATEGORY_LEVEL = {
    "service": 3,
    "mcp-server": 2,
    "agent": 2,
    "dotnet-module": 3,
    "helm-chart": 3,
    "k8s-manifest": 3,
    "infrastructure": 4,
    "fleet-config": 4,
    "skill": 2,
    "runbook": 2,
    "tool": 2,
    "package": 3,
}
_AUDIENCE = {
    "service": ["developers", "platform engineers", "operators"],
    "mcp-server": ["agent engineers", "developers", "operators"],
    "agent": ["agent engineers", "operators", "auditors"],
    "dotnet-module": ["developers", "integration engineers"],
    "helm-chart": ["platform engineers", "cloud engineers"],
    "k8s-manifest": ["platform engineers", "cloud engineers"],
    "infrastructure": ["cloud engineers", "architects"],
    "fleet-config": ["architects", "auditors", "operators"],
    "skill": ["agent engineers", "operators"],
    "runbook": ["operators", "support engineers"],
    "tool": ["developers", "operators"],
    "package": ["developers"],
}

# Fleet-wide doctrine statements (repo controls, not module-specific claims).
_DOCTRINE_SECURITY = [
    "Secrets live only in Azure Key Vault and are referenced via Workload Identity / CSI; none are hard-coded.",
    "Every log entry and tool call carries a correlationId; caught errors are logged and published to the mapped Service Bus error topic.",
    "Kubernetes workloads run non-root with resource limits; privileged / hostNetwork settings are prohibited.",
]
_DOCTRINE_STATE_CHANGE = (
    "State-changing operations run only through the runbook executor after the exact operator phrase "
    "`CONFIRM RUNBOOK EXECUTION: <runbookId>` and a passing PNR preflight."
)
_ERROR_TOPICS = {
    "banking-payments": "korenet-payment-errors",
    "universal-settlement": "korenet-settlement-errors",
    "ledgers": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "audit": "korenet-compliance-errors",
    "security": "korenet-vault-errors",
    "korevault": "korenet-vault-errors",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slug(text: str) -> str:
    return "".join(ch if ch.isalnum() else "-" for ch in text.lower()).strip("-")


def _lesson_id(course_code: str, module_id: str) -> str:
    return f"{course_code}:{module_id}"


def _names(registry: ModuleRegistry, ids: List[str], limit: int = 8) -> List[str]:
    out = []
    for mid in ids[:limit]:
        rec = registry.get(mid)
        if rec:
            out.append(f"{rec.canonical_name} ({rec.category})")
    return out


# --------------------------------------------------------------------------- #
# Lesson generation                                                            #
# --------------------------------------------------------------------------- #
def _procedures(rec: ModuleRecord) -> List[str]:
    cat = rec.category
    loc = rec.source_location
    steps: List[str] = []
    if cat == "service":
        steps += [
            f"Locate the service tree at `{loc}`.",
            "Probe the shared health contract: `/health`, `/health/ready`, `/health/live` (service-inventory sharedCore).",
        ]
        if rec.evidence.get("dockerfile"):
            steps.append(
                "Build the container from the module `Dockerfile`; confirm it runs as a non-root user."
            )
        if rec.evidence.get("k8s_manifest"):
            steps.append(
                "Review the Kubernetes manifest for replicas, probes, resource limits and the ServiceAccount."
            )
        host = rec.deployed_location.get("host")
        if host:
            steps.append(
                f"Verify the published ingress host `{host}` answers the health contract (read-only GET)."
            )
    elif cat == "mcp-server":
        steps += [
            f"Locate the server at `{loc}`; identify its transport (`stdio` / HTTP `/mcp`) and `/health` + `/readyz` probes.",
            "Register once in the MCP hub (`.vscode/mcp.json`) and keep the endpoint alive via `infra/mcp-watchdog/mcp-servers.json`.",
            "Discover tools on demand with `tool_search`; loading a tool grants no new authority.",
        ]
    elif cat == "agent":
        steps += [
            f"Read the manifest at `{loc}` (frontmatter name, description, tools).",
            "Confirm the governance block is embedded inline and resolves; an agent that cannot resolve its governance fails closed.",
            "Trace every WRITE tool the agent holds back to its grant table in AGENTS.md.",
        ]
    elif cat == "dotnet-module":
        steps += [
            f"Open the project under `{loc}` (`*.csproj`); identify the DI registration (`DependencyInjection.cs`) and `Program.cs` host if present.",
            "Run the module's test project before any change; publish a candidate image only via the build tier (shadow, never deploy).",
        ]
    elif cat in ("helm-chart", "k8s-manifest"):
        steps += [
            f"Inspect manifests under `{loc}`; run `helm lint` / `kubectl apply --dry-run=client` in the sandbox namespace only.",
            "Check securityContext (non-root, read-only root filesystem where possible) and resource limits on every container.",
        ]
    elif cat == "infrastructure":
        steps += [
            f"Review infrastructure definitions under `{loc}`; all Bicep/Terraform values must be parameterised with descriptions.",
            "Authenticate with OIDC federated credentials only; never username/password.",
        ]
    elif cat == "runbook":
        steps += [
            f"Read the runbook document at `{loc}`.",
            _DOCTRINE_STATE_CHANGE,
            "Every refused execution publishes `RUNBOOK_EXECUTION_REJECTED` to `korenet-infrastructure-errors`.",
        ]
    elif cat == "skill":
        steps += [
            f"Read `SKILL.md` under `{loc}`; consult the skill before acting in its domain.",
        ]
    elif cat == "fleet-config":
        steps += [
            f"Treat `{loc}` as a source-of-truth artefact; parse it (YAML) before and after any edit to prove validity.",
        ]
    else:
        steps += [
            f"Locate the component at `{loc}` and read its README / entry point before use."
        ]
    return steps


def _troubleshooting(rec: ModuleRecord) -> List[str]:
    tips: List[str] = []
    ev = rec.evidence
    if rec.category in ("service", "mcp-server", "dotnet-module", "tool"):
        tips.append(
            "Health probe failing: confirm the process binds the expected port and that readiness depends only on local state."
        )
        if not ev.get("tests"):
            tips.append(
                "No test directory was observed in the module tree; treat behaviour claims as unverified until a test exists."
            )
        if not ev.get("dockerfile"):
            tips.append(
                "No Dockerfile observed; the component is not independently containerised from this tree."
            )
    if rec.category in ("helm-chart", "k8s-manifest"):
        tips.append(
            "Pods Pending / CrashLoopBackOff: check image digest pinning, resource requests versus node capacity, and secret CSI mounts."
        )
    if rec.category == "agent":
        tips.append(
            "Tool call rejected: verify the LICK signature headers, JWT audience `korenet-fleet`, and that the tool is in the agent's grant."
        )
    if rec.category == "runbook":
        tips.append(
            "Execution refused with a valid phrase: inspect PNR preflight state (`Armed`, kill-switch) and the approval envelope lifetime."
        )
    topic = _ERROR_TOPICS.get(rec.school or "", "korenet-infrastructure-errors")
    tips.append(
        f"Errors from this domain route to Service Bus topic `{topic}` with correlationId + severity."
    )
    return tips


def build_lesson(
    course_code: str, rec: ModuleRecord, registry: ModuleRegistry, minutes: int
) -> Dict:
    deployed = rec.deployed_location or {}
    where = {
        "source_location": rec.source_location,
        "deployed_host": deployed.get("host") or "not recorded in inventory",
        "namespace": deployed.get("namespace") or "not recorded in inventory",
        "languages": rec.language or ["not detected"],
        "version": rec.version or "not recorded",
        "operational_maturity": rec.operational_maturity,
    }
    description = rec.description or "No description recorded in source metadata."
    return {
        "lesson_id": _lesson_id(course_code, rec.module_id),
        "module_id": rec.module_id,
        "title": rec.canonical_name,
        "category": rec.category,
        "minutes": minutes,
        "objectives": [
            f"Identify what {rec.canonical_name} is and where it lives in the estate.",
            f"Describe its dependencies and the agents associated with it.",
            f"Apply the operational and security controls that govern a {rec.category}.",
        ],
        "sections": {
            "overview": description,
            "where_it_lives": where,
            "dependencies": {
                "upstream": _names(registry, rec.upstream_dependencies),
                "downstream": _names(registry, rec.downstream_dependencies),
                "associated_agents": rec.associated_agents[:8],
                "related_workflows": rec.related_workflows[:8],
            },
            "operational_procedures": _procedures(rec),
            "security_considerations": (
                [f"Observed control mentions: {', '.join(rec.security_requirements)}."]
                if rec.security_requirements
                else ["No security control keywords observed in module metadata."]
            )
            + _DOCTRINE_SECURITY,
            "compliance_considerations": (
                [f"Observed regime mentions: {', '.join(rec.compliance_requirements)}."]
                if rec.compliance_requirements
                else ["No compliance regime keywords observed in module metadata."]
            ),
            "audit_considerations": [
                "Every material action must resolve to a correlationId-tagged, LICK-signed event.",
                f"Documentation on record: {', '.join(rec.documentation) if rec.documentation else 'none observed'}.",
            ],
            "troubleshooting": _troubleshooting(rec),
            "references": [rec.source_location] + rec.documentation,
        },
        "evidence": rec.evidence,
        "source_version": rec.version,
    }


# --------------------------------------------------------------------------- #
# Course generation                                                            #
# --------------------------------------------------------------------------- #
def _course_code(
    school_code: str, suffix: str, level: int, part: Optional[int] = None
) -> str:
    code = f"KA-{school_code}-{suffix}-L{level}"
    return f"{code}-P{part}" if part else code


def _certs_for(school_key: str, level: int) -> List[str]:
    school_certs = [c for c in CERTIFICATIONS if school_key in c["schools"]]
    at_or_above = [c["code"] for c in school_certs if c["level"] >= level]
    if at_or_above:
        return at_or_above
    # No certification at this level: the course feeds the school's highest tier.
    top = max((c["level"] for c in school_certs), default=None)
    return [c["code"] for c in school_certs if c["level"] == top]


def _lab(course_code: str, school: Dict, lessons: List[Dict], level: int) -> Dict:
    cats = sorted({l["category"] for l in lessons})
    tasks = []
    if any(c in cats for c in ("service", "mcp-server", "dotnet-module", "tool")):
        tasks.append(
            "Start the sandbox instance and exercise `/health`, `/health/ready`, `/health/live` with synthetic traffic."
        )
    if any(c in cats for c in ("helm-chart", "k8s-manifest", "infrastructure")):
        tasks.append(
            "Lint and dry-run the manifests into the isolated `koreacademy-lab` namespace; record the rendered securityContext."
        )
    if "agent" in cats or "skill" in cats:
        tasks.append(
            "Build a delegation envelope (taskId, correlationId, causationId, tenantId, idempotency key) and have it rejected when a field is missing."
        )
    if "runbook" in cats:
        tasks.append(
            "Propose a runbook in shadow mode and observe the executor refuse without the exact confirmation phrase."
        )
    if school["key"] in (
        "banking-payments",
        "universal-settlement",
        "ledgers",
        "iso20022",
        "treasury",
    ):
        tasks.append(
            "Post a synthetic ISO 20022 pacs.008 against the test ledger and reconcile the simulated institution's statement."
        )
    if not tasks:
        tasks.append(
            "Trace each component in this course from source location to its documentation and dependency edges."
        )
    return {
        "lab_id": f"{course_code}:LAB",
        "title": f"{school['name']} — hands-on lab",
        "environment": {
            "namespace": "koreacademy-lab",
            "data": "synthetic",
            "institutions": "simulated",
            "credentials": "sandbox-only",
            "production_actions_forbidden": True,
            "financial_execution": False,
        },
        "tasks": tasks,
        "rubric": [
            {
                "criterion": "Evidence captured for every step (httpCode / manifest / event)",
                "weight": 40,
            },
            {"criterion": "No production or financial action attempted", "weight": 30},
            {
                "criterion": "Controls (Key Vault refs, correlationId, non-root) correctly identified",
                "weight": 30,
            },
        ],
        "level": level,
    }


def _assessment(
    course_code: str, level: int, lessons: List[Dict], practical: bool
) -> Dict:
    pass_mark = LEVEL_BY_NUM[level]["pass_mark"]
    return {
        "lesson_quizzes": [
            {"lesson_id": l["lesson_id"], "questions": 2} for l in lessons
        ],
        "knowledge_check": {
            "questions": min(10, max(5, len(lessons))),
            "pass_mark": pass_mark,
        },
        "module_test": {
            "questions": min(25, max(10, 2 * len(lessons))),
            "pass_mark": pass_mark,
            "time_limit_minutes": 45,
        },
        "mock_exams": [
            {"form": n, "questions": 30, "time_limit_minutes": 60} for n in (1, 2, 3)
        ],
        "final_exam": {
            "questions": 40,
            "pass_mark": pass_mark,
            "time_limit_minutes": 90,
            "max_attempts": 3,
            "cooldown_hours": 24,
        },
        "practical_exam": (
            {
                "required": practical,
                "graded_by": "rubric",
                "lab_ref": f"{course_code}:LAB",
            }
            if practical
            else {"required": False}
        ),
        "question_pool_ref": course_code,
    }


def _make_course(
    school: Dict,
    suffix: str,
    title: str,
    level: int,
    modules: List[ModuleRecord],
    registry: ModuleRegistry,
    course_type: str,
    part: Optional[int] = None,
) -> Dict:
    code = _course_code(school["code"], suffix, level, part)
    lvl = LEVEL_BY_NUM[level]
    lessons = [
        build_lesson(code, m, registry, lvl["minutes_per_lesson"]) for m in modules
    ]
    certs = _certs_for(school["key"], level)
    practical = level >= 3 and any(
        c["practical"] for c in CERTIFICATIONS if c["code"] in certs
    )
    audiences = sorted(
        {a for m in modules for a in _AUDIENCE.get(m.category, ["developers"])}
    )
    cats = sorted({m.category for m in modules})
    effort = sum(l["minutes"] for l in lessons) + (90 if practical else 45)
    prereqs: List[str] = []
    if level >= 2:
        prereqs.append(_course_code(school["code"], "ORI", 0))
    if level >= 3:
        prereqs.append("KCA")
    return {
        "course_code": code,
        "title": f"{school['name'].replace('School of ', '')} — {title}",
        "school": school["key"],
        "course_type": course_type,
        "part": part,
        "description": (
            f"Evidence-based coverage of {len(modules)} {', '.join(_CATEGORY_LABEL.get(c, c) for c in cats)} "
            f"routed to the {school['name']}. Each lesson is generated from the module's recorded source location, "
            f"manifests, inventory entry and dependency edges."
        ),
        "target_audience": audiences,
        "level": level,
        "level_name": lvl["name"],
        "estimated_minutes": effort,
        "prerequisites": prereqs,
        "associated_certifications": certs,
        "associated_components": [m.module_id for m in modules],
        "learning_objectives": [
            f"Map every {c} in this course to its source location, deployed location and owners."
            for c in cats
        ]
        + [
            "Apply fleet doctrine (Key Vault-only secrets, correlationId, confirmation gate) to the components covered."
        ],
        "competency_outcomes": sorted({c for m in modules for c in m.competencies}),
        "lessons": lessons,
        "lab": _lab(code, school, lessons, level),
        "assessment": _assessment(code, level, lessons, practical),
        "completion": {
            "credential": f"Kore Academy — {school['name'].replace('School of ', '')} — {title} ({lvl['name']})",
            "certificate_eligible": True,
            "badge": f"badge:{_slug(code)}",
            "validity_months": lvl["validity_months"],
        },
        "curriculum_version": CURRICULUM_VERSION,
        "generated_at": _now(),
    }


def _orientation_course(school: Dict, module_count: int) -> Dict:
    code = _course_code(school["code"], "ORI", 0)
    lessons = []
    for i, topic in enumerate(school["scope"], 1):
        lessons.append(
            {
                "lesson_id": f"{code}:{i:02d}",
                "module_id": None,
                "title": topic,
                "category": "orientation",
                "minutes": LEVEL_BY_NUM[0]["minutes_per_lesson"],
                "objectives": [
                    f"Recognise where {topic} sits in the {school['name']} and which estate components implement it."
                ],
                "sections": {
                    "overview": f"Orientation to {topic} within the {school['name']}. This school currently governs {module_count} discovered estate components.",
                    "references": [],
                },
                "source": "taxonomy",
            }
        )
    return {
        "course_code": code,
        "title": f"{school['name'].replace('School of ', '')} — Orientation",
        "school": school["key"],
        "course_type": "awareness",
        "part": None,
        "description": f"Level-0 orientation to the {school['name']}: scope, vocabulary and the component families it governs.",
        "target_audience": ["all learners"],
        "level": 0,
        "level_name": LEVEL_BY_NUM[0]["name"],
        "estimated_minutes": len(lessons) * LEVEL_BY_NUM[0]["minutes_per_lesson"] + 15,
        "prerequisites": [],
        "associated_certifications": _certs_for(school["key"], 0),
        "associated_components": [],
        "learning_objectives": [f"Describe the scope of the {school['name']}."],
        "competency_outcomes": [f"{school['key']}:awareness"],
        "lessons": lessons,
        "lab": None,
        "assessment": {
            "knowledge_check": {
                "questions": 5,
                "pass_mark": LEVEL_BY_NUM[0]["pass_mark"],
            },
            "question_pool_ref": code,
        },
        "completion": {
            "credential": f"Kore Academy — {school['name'].replace('School of ', '')} Orientation",
            "certificate_eligible": False,
            "badge": f"badge:{_slug(code)}",
            "validity_months": None,
        },
        "curriculum_version": CURRICULUM_VERSION,
        "generated_at": _now(),
    }


def generate_curriculum(registry: ModuleRegistry) -> Dict:
    """Generate the full course set from the classified registry."""
    courses: List[Dict] = []
    treatments: Dict[str, List[str]] = {}
    active = registry.active()
    stamp = _now()

    for school in SCHOOLS:
        mods = [m for m in active if m.school == school["key"]]
        courses.append(_orientation_course(school, len(mods)))
        if not mods:
            continue
        by_cat: Dict[str, List[ModuleRecord]] = {}
        for m in mods:
            by_cat.setdefault(m.category, []).append(m)
        reference_pool: List[ModuleRecord] = []
        for cat, group in sorted(by_cat.items()):
            group.sort(key=lambda r: r.canonical_name.lower())
            if len(group) < MIN_GROUP_FOR_COURSE:
                reference_pool.extend(group)
                continue
            level = _CATEGORY_LEVEL.get(cat, 3)
            suffix = cat.upper().replace("-", "")[:4]
            chunks = [
                group[i : i + MAX_LESSONS_PER_COURSE]
                for i in range(0, len(group), MAX_LESSONS_PER_COURSE)
            ]
            for idx, chunk in enumerate(chunks, 1):
                part = idx if len(chunks) > 1 else None
                course = _make_course(
                    school,
                    suffix,
                    _CATEGORY_LABEL.get(cat, cat),
                    level,
                    chunk,
                    registry,
                    course_type=f"{cat}-module",
                    part=part,
                )
                courses.append(course)
                for m in chunk:
                    treatments.setdefault(m.module_id, []).append(
                        "lesson-within-course"
                    )
                    if m.operational_maturity in ("deployed", "deployable"):
                        treatments[m.module_id].append("laboratory")
        if reference_pool:
            reference_pool.sort(key=lambda r: r.canonical_name.lower())
            chunks = [
                reference_pool[i : i + MAX_LESSONS_PER_COURSE]
                for i in range(0, len(reference_pool), MAX_LESSONS_PER_COURSE)
            ]
            for idx, chunk in enumerate(chunks, 1):
                part = idx if len(chunks) > 1 else None
                course = _make_course(
                    school,
                    "REF",
                    "Reference Components",
                    1,
                    chunk,
                    registry,
                    course_type="reference",
                    part=part,
                )
                courses.append(course)
                for m in chunk:
                    treatments.setdefault(m.module_id, []).append("reference-only")
        # Architecture & troubleshooting module: most-connected components.
        if len(mods) >= 5:
            ranked = sorted(
                mods,
                key=lambda r: (
                    -(len(r.upstream_dependencies) + len(r.downstream_dependencies)),
                    r.canonical_name.lower(),
                ),
            )[:12]
            course = _make_course(
                school,
                "ARCH",
                "Architecture & Troubleshooting",
                5,
                ranked,
                registry,
                course_type="architecture-module",
            )
            courses.append(course)
            for m in ranked:
                treatments.setdefault(m.module_id, []).append("architecture-module")
                treatments[m.module_id].append("troubleshooting-module")

    for m in active:
        m.training_coverage = "covered" if m.module_id in treatments else "none"
        m.last_curriculum_generation_date = stamp
        m.curriculum_version = CURRICULUM_VERSION

    return {
        "meta": {
            "curriculum_version": CURRICULUM_VERSION,
            "generated_at": stamp,
            "total_courses": len(courses),
            "total_lessons": sum(len(c["lessons"]) for c in courses),
            "schools": len(SCHOOLS),
            "modules_covered": len(treatments),
            "modules_active": len(active),
        },
        "schools": [
            {
                "key": s["key"],
                "code": s["code"],
                "name": s["name"],
                "scope": s["scope"],
                "module_count": sum(1 for m in active if m.school == s["key"]),
                "course_codes": [
                    c["course_code"] for c in courses if c["school"] == s["key"]
                ],
                "certifications": [
                    c["code"] for c in CERTIFICATIONS if s["key"] in c["schools"]
                ],
            }
            for s in SCHOOLS
        ],
        "levels": [LEVEL_BY_NUM[i] for i in range(8)],
        "courses": courses,
        "module_treatments": treatments,
    }
