"""Question Bank Factory.

Generates tagged, de-duplicated question pools from registry facts and
fleet doctrine.  Every question's correct answer is traceable to a module
field (category, school, source_location, evidence, deployed host,
dependency edge, associated agent) or to a repository control statement.
"""

from __future__ import annotations

import hashlib
import random
import re
from typing import Dict, List, Optional, Sequence

from .discovery import ModuleRecord
from .registry import ModuleRegistry
from .schools import (
    CERTIFICATIONS,
    MIN_QUESTIONS_PER_CERT_DOMAIN,
    MIN_QUESTIONS_PER_COURSE,
    SCHOOL_BY_KEY,
    SCHOOLS,
    SUBSTANTIAL_COURSE_MIN_LESSONS,
)

QUESTION_BANK_VERSION = "2026.10"

_CATEGORIES = [
    "service",
    "mcp-server",
    "agent",
    "dotnet-module",
    "helm-chart",
    "k8s-manifest",
    "infrastructure",
    "fleet-config",
    "skill",
    "runbook",
    "tool",
]
_TOPICS = [
    "korenet-payment-errors",
    "korenet-settlement-errors",
    "korenet-compliance-errors",
    "korenet-infrastructure-errors",
    "korenet-vault-errors",
]
_SCHOOL_TOPIC = {
    "banking-payments": "korenet-payment-errors",
    "universal-settlement": "korenet-settlement-errors",
    "ledgers": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "audit": "korenet-compliance-errors",
    "security": "korenet-vault-errors",
    "korevault": "korenet-vault-errors",
}

# Doctrine questions keyed by the categories a course contains.  Answers are
# repository control statements (AGENTS.md / copilot-instructions.md).
_DOCTRINE: Dict[str, List[Dict]] = {
    "*": [
        {
            "type": "mcq",
            "stem": "Which exact operator phrase is required before any state-changing runbook executes?",
            "options": [
                "CONFIRM RUNBOOK EXECUTION: <runbookId>",
                "APPROVE RUNBOOK <runbookId>",
                "EXECUTE NOW",
                "RUN <runbookId> --force",
            ],
            "answer": 0,
            "explanation": "The runbook executor requires the exact phrase `CONFIRM RUNBOOK EXECUTION: <runbookId>`; a mismatch is rejected and audited.",
            "difficulty": 2,
        },
        {
            "type": "mcq",
            "stem": "Where must secrets for KoreNet workloads be stored?",
            "options": [
                "Azure Key Vault, referenced via Workload Identity / CSI",
                "In the Kubernetes manifest as env values",
                "In the agent manifest frontmatter",
                "In a repository .env file",
            ],
            "answer": 0,
            "explanation": "Secrets live only in Key Vault and are never hard-coded in manifests, code or env values.",
            "difficulty": 1,
        },
        {
            "type": "true_false",
            "stem": "A caught error may be silently suppressed if it is non-critical.",
            "options": ["True", "False"],
            "answer": 1,
            "explanation": "Every caught error must be logged as structured JSON and published to its mapped Service Bus topic with correlationId and severity.",
            "difficulty": 1,
        },
        {
            "type": "mcq",
            "stem": "Which field must appear in every tool call and log entry across the fleet?",
            "options": ["correlationId", "userPassword", "podName", "gitSha"],
            "answer": 0,
            "explanation": "correlationId is mandatory on every tool call and log entry.",
            "difficulty": 1,
        },
        {
            "type": "sequence",
            "stem": "Order the steps of the runbook confirmation gate protocol.",
            "options": [
                "Agent proposes runbook with runbookId, parameters and expected outcome",
                "Agent states the exact confirmation phrase required",
                "Human types the exact phrase",
                "Agent calls runbooks_execute with the phrase and correlationId",
                "Agent publishes audit event and posts Teams notification",
            ],
            "answer": [0, 1, 2, 3, 4],
            "explanation": "The five-step protocol is defined in AGENTS.md.",
            "difficulty": 3,
        },
        {
            "type": "mcq",
            "stem": "What does the runbook executor do when PNR preflight reports killSwitchArmed=true but the operator supplied a valid confirmation phrase?",
            "options": [
                "Refuses execution and publishes RUNBOOK_EXECUTION_REJECTED",
                "Executes because the phrase is valid",
                "Executes after a 30-second delay",
                "Asks the agent to self-confirm",
            ],
            "answer": 0,
            "explanation": "The PNR preflight gate is fail-closed; an armed kill-switch refuses execution regardless of the phrase.",
            "difficulty": 3,
        },
    ],
    "agent": [
        {
            "type": "mcq",
            "stem": "Which JWT audience must every fleet agent validate on the unified JWT contract?",
            "options": ["korenet-fleet", "korenet-api", "azure-ad", "mcp-hub"],
            "answer": 0,
            "explanation": "The unified JWT contract uses issuer https://auth.korenet.cloud and audience korenet-fleet.",
            "difficulty": 2,
        },
        {
            "type": "mcq",
            "stem": "An agent cannot resolve its embedded governance block at runtime. What must it do?",
            "options": [
                "Fail closed and report it",
                "Proceed with repository defaults",
                "Request a new grant from another agent",
                "Disable logging and continue",
            ],
            "answer": 0,
            "explanation": "Governance travels with the agent; an agent that cannot resolve it fails closed.",
            "difficulty": 3,
        },
        {
            "type": "multi",
            "stem": "Which headers carry the per-agent LICK signature on every call? (select all that apply)",
            "options": [
                "X-Kore-LICK-Signature",
                "X-Kore-LICK-Timestamp",
                "X-Kore-LICK-Nonce",
                "X-Kore-Session-Cookie",
            ],
            "answer": [0, 1, 2],
            "explanation": "LICK uses Signature, Timestamp and Nonce headers (HMAC-SHA256, anti-replay).",
            "difficulty": 3,
        },
        {
            "type": "mcq",
            "stem": "An agent needs settlement data from the KoreNet database. Which access path is correct now that PostgreSQL is retired (epic #7978)?",
            "options": [
                "A read-only sql.query call through the Azure SQL MCP (sql-mcp)",
                "A direct database connection using the agent's own credentials",
                "A postgres.query call through postgres-mcp",
                "An UPDATE statement issued through sql.query",
            ],
            "answer": 0,
            "explanation": "PostgreSQL is retired (epic #7978). Database reads go through sql-mcp (https://mcp-sql.korenet.cloud/mcp) as parameterized SELECT queries; sql-mcp rejects DDL, DML and stored-procedure execution.",
            "difficulty": 2,
        },
    ],
    "mcp-server": [
        {
            "type": "mcq",
            "stem": "Where is each MCP server registered once so that agents can load its tools on demand?",
            "options": [
                ".vscode/mcp.json",
                "AGENTS.md",
                "package.json of the agent",
                "infra/helm/korenet-umbrella",
            ],
            "answer": 0,
            "explanation": "The MCP hub interface is .vscode/mcp.json; the watchdog registry keeps endpoints alive.",
            "difficulty": 2,
        },
        {
            "type": "true_false",
            "stem": "Loading a tool from the MCP hub grants the agent new authority over state-changing operations.",
            "options": ["True", "False"],
            "answer": 1,
            "explanation": "Loading a tool grants no new authority; write tools remain individually gated.",
            "difficulty": 2,
        },
        {
            "type": "mcq",
            "stem": "In peek-lock mode, what must a consumer do with every message returned by eventbus_receive?",
            "options": [
                "Call exactly one of complete / abandon / deadletter within the lock duration",
                "Nothing; the broker auto-completes",
                "Call complete twice for safety",
                "Republish it to the same topic",
            ],
            "answer": 0,
            "explanation": "Failing to settle a peek-locked message counts as silent error suppression.",
            "difficulty": 3,
        },
        {
            "type": "mcq",
            "stem": "Which MCP server gives the fleet read-only database access now that PostgreSQL is retired (epic #7978)?",
            "options": [
                "sql-mcp, the Azure SQL MCP at https://mcp-sql.korenet.cloud/mcp",
                "postgres-mcp",
                "eventbus-mcp",
                "graph-mcp",
            ],
            "answer": 0,
            "explanation": "The retired postgres-mcp server was replaced by the Azure SQL MCP sql-mcp (Tools/mcp-sql-server, https://mcp-sql.korenet.cloud/mcp), which is read-only.",
            "difficulty": 1,
        },
        {
            "type": "multi",
            "stem": "Which read-only tools does the Azure SQL MCP (sql-mcp) expose? (select all that apply)",
            "options": [
                "sql.query",
                "sql.listSchemas",
                "sql.listTables",
                "sql.describeTable",
                "sql.execute",
            ],
            "answer": [0, 1, 2, 3],
            "explanation": "sql-mcp exposes sql.query (parameterized SELECT/WITH), sql.listSchemas, sql.listTables and sql.describeTable. It has no write or execute tool.",
            "difficulty": 2,
        },
        {
            "type": "true_false",
            "stem": "The sql.query tool on sql-mcp runs an INSERT, UPDATE or DELETE statement when the caller supplies a valid correlationId.",
            "options": ["True", "False"],
            "answer": 1,
            "explanation": "sql-mcp is read-only. sql.query accepts only SELECT/WITH queries and rejects DDL, DML and stored-procedure execution whatever the caller supplies. Writes go through the governed fabric-proxy-mcp gateway.",
            "difficulty": 2,
        },
    ],
    "helm-chart": [
        {
            "type": "multi",
            "stem": "Which Kubernetes settings are prohibited in KoreNet manifests? (select all that apply)",
            "options": [
                "privileged: true",
                "hostNetwork: true",
                "--allow-privileged",
                "resources.limits",
            ],
            "answer": [0, 1, 2],
            "explanation": "Privileged containers, host networking and --allow-privileged are never suggested; resource limits are required.",
            "difficulty": 2,
        },
    ],
    "k8s-manifest": [
        {
            "type": "mcq",
            "stem": "How should a KoreNet container run by default?",
            "options": [
                "Non-root with resource limits and a read-only root filesystem where possible",
                "As root for simplicity",
                "With hostNetwork for performance",
                "Without probes",
            ],
            "answer": 0,
            "explanation": "All Kubernetes resources: non-root, read-only root filesystem where possible, resource limits set.",
            "difficulty": 2,
        },
    ],
    "infrastructure": [
        {
            "type": "mcq",
            "stem": "How must GitHub Actions authenticate to Azure?",
            "options": [
                "OIDC federated credentials",
                "az login with username and password",
                "A long-lived service principal secret in the workflow file",
                "Personal access token",
            ],
            "answer": 0,
            "explanation": "Never use az login with username/password in workflows; use OIDC federated credentials only.",
            "difficulty": 2,
        },
    ],
    "runbook": [
        {
            "type": "mcq",
            "stem": "Under which condition does PNR preflight refuse a runbook even when PNR_PREFLIGHT_URL is unset?",
            "options": [
                'Whenever PNR_PREFLIGHT_DISABLED is not the literal string "true"',
                "Never; unset means disabled",
                "Only on weekends",
                "Only for payment runbooks",
            ],
            "answer": 0,
            "explanation": 'An unset preflight URL fails closed unless PNR_PREFLIGHT_DISABLED is exactly "true".',
            "difficulty": 4,
        },
    ],
    "service": [
        {
            "type": "multi",
            "stem": "Which endpoints form the shared health contract for fleet services? (select all that apply)",
            "options": ["/health", "/health/ready", "/health/live", "/admin/reset"],
            "answer": [0, 1, 2],
            "explanation": "service-inventory sharedCore.healthContract lists /health, /health/ready and /health/live.",
            "difficulty": 1,
        },
    ],
}


_PARENTS = [
    "Services",
    "MCP Servers",
    "Agent Fleet",
    ".NET Modules",
    "Helm Charts",
    "Helm Charts (infra)",
    "Infrastructure",
    "Kubernetes Manifests",
    "Fleet Configuration",
    "Agent Skills",
    "Runbooks",
    "Tooling",
]
_SEC_TAGS = [
    "workload-identity",
    "key-vault",
    "mtls",
    "lick-signature",
    "hmac-signing",
    "jwt",
    "rbac",
    "zero-trust",
    "oidc",
    "non-root-container",
    "read-only-rootfs",
]
_NAMESPACES: List[str] = []
_RB_IDS: List[str] = []
_RB_TITLES: List[str] = []


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", text.lower())).strip()


def _qid(stem: str, options: Sequence[str]) -> str:
    raw = _norm(stem) + "|" + "|".join(sorted(_norm(o) for o in options))
    return "Q-" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12].upper()


class QuestionBank:
    def __init__(self) -> None:
        self.questions: Dict[str, Dict] = {}
        self._stem_to_qid: Dict[str, str] = {}
        self.duplicates_rejected = 0

    def _merge_tags(self, qid: str, q: Dict) -> None:
        existing = self.questions[qid]
        for key in ("courses", "lessons", "certifications", "competencies"):
            merged = set(existing["tags"].get(key, [])) | set(q["tags"].get(key, []))
            existing["tags"][key] = sorted(x for x in merged if x)

    def add(self, q: Dict) -> Optional[str]:
        qid = _qid(q["stem"], q["options"])
        stem_hash = hashlib.sha1(_norm(q["stem"]).encode("utf-8")).hexdigest()
        if qid in self.questions:
            self._merge_tags(qid, q)
            self.duplicates_rejected += 1
            return qid
        if stem_hash in self._stem_to_qid and q["type"] != "matching":
            # Same stem, different distractor draw: keep the first, merge tags.
            self._merge_tags(self._stem_to_qid[stem_hash], q)
            self.duplicates_rejected += 1
            return self._stem_to_qid[stem_hash]
        self._stem_to_qid[stem_hash] = qid
        q["question_id"] = qid
        q.setdefault("exposure", 0)
        q.setdefault("version", QUESTION_BANK_VERSION)
        self.questions[qid] = q
        return qid

    def for_course(self, course_code: str) -> List[Dict]:
        return [
            q for q in self.questions.values() if course_code in q["tags"]["courses"]
        ]

    def for_certification(self, cert_code: str) -> List[Dict]:
        return [
            q
            for q in self.questions.values()
            if cert_code in q["tags"]["certifications"]
        ]

    def to_dict(self, courses: List[Dict]) -> Dict:
        pool_report = []
        for c in courses:
            n = len(self.for_course(c["course_code"]))
            substantial = (
                c["course_type"] not in ("awareness", "reference")
                and len(c["lessons"]) >= SUBSTANTIAL_COURSE_MIN_LESSONS
            )
            pool_report.append(
                {
                    "course_code": c["course_code"],
                    "lessons": len(c["lessons"]),
                    "questions": n,
                    "substantial": substantial,
                    "target": MIN_QUESTIONS_PER_COURSE if substantial else None,
                    "meets_target": (
                        (n >= MIN_QUESTIONS_PER_COURSE) if substantial else None
                    ),
                }
            )
        cert_report = []
        for cert in CERTIFICATIONS:
            n = len(self.for_certification(cert["code"]))
            cert_report.append(
                {
                    "certification": cert["code"],
                    "questions": n,
                    "target": MIN_QUESTIONS_PER_CERT_DOMAIN,
                    "meets_target": n >= MIN_QUESTIONS_PER_CERT_DOMAIN,
                }
            )
        by_type: Dict[str, int] = {}
        by_diff: Dict[str, int] = {}
        for q in self.questions.values():
            by_type[q["type"]] = by_type.get(q["type"], 0) + 1
            by_diff[str(q["difficulty"])] = by_diff.get(str(q["difficulty"]), 0) + 1
        return {
            "meta": {
                "version": QUESTION_BANK_VERSION,
                "total_questions": len(self.questions),
                "duplicates_rejected": self.duplicates_rejected,
                "by_type": dict(sorted(by_type.items())),
                "by_difficulty": dict(sorted(by_diff.items())),
                "course_pool_report": pool_report,
                "certification_pool_report": cert_report,
            },
            "questions": sorted(
                self.questions.values(), key=lambda q: q["question_id"]
            ),
        }


def _tags(
    course: Dict, lesson: Optional[Dict], rec: Optional[ModuleRecord], objective: str
) -> Dict:
    return {
        "courses": [course["course_code"]],
        "lessons": [lesson["lesson_id"]] if lesson else [],
        "module_id": rec.module_id if rec else None,
        "competencies": (
            list(rec.competencies)
            if rec
            else list(course.get("competency_outcomes", []))[:3]
        ),
        "certifications": list(course.get("associated_certifications", [])),
        "objective": objective,
        "school": course["school"],
        "level": course["level"],
        "jurisdiction": None,
        "version": QUESTION_BANK_VERSION,
    }


def _distractors(
    rng: random.Random, pool: Sequence[str], correct: str, n: int = 3
) -> List[str]:
    cands = [p for p in dict.fromkeys(pool) if p and p != correct]
    rng.shuffle(cands)
    return cands[:n]


def _mcq(
    stem: str,
    correct: str,
    distractors: List[str],
    explanation: str,
    difficulty: int,
    rng: random.Random,
) -> Optional[Dict]:
    if len(distractors) < 2:
        return None
    options = [correct] + distractors
    rng.shuffle(options)
    return {
        "type": "mcq",
        "stem": stem,
        "options": options,
        "answer": options.index(correct),
        "explanation": explanation,
        "difficulty": difficulty,
    }


def _module_questions(
    course: Dict,
    lesson: Dict,
    rec: ModuleRecord,
    registry: ModuleRegistry,
    rng: random.Random,
    all_hosts: List[str],
    same_cat_paths: List[str],
) -> List[Dict]:
    qs: List[Optional[Dict]] = []
    name = rec.canonical_name
    school = SCHOOL_BY_KEY.get(rec.school or "", {"name": "unknown"})
    qs.append(
        _mcq(
            f"Which category of estate component is `{name}`?",
            rec.category,
            _distractors(rng, _CATEGORIES, rec.category),
            f"`{name}` was discovered at `{rec.source_location}` and recorded with category `{rec.category}`.",
            1,
            rng,
        )
    )
    qs.append(
        _mcq(
            f"Under which Kore Academy school is `{name}` governed?",
            school["name"],
            _distractors(rng, [s["name"] for s in SCHOOLS], school["name"]),
            f"Classification routed `{name}` to the {school['name']}.",
            1,
            rng,
        )
    )
    qs.append(
        _mcq(
            f"Where in the repository does `{name}` live?",
            rec.source_location,
            _distractors(rng, same_cat_paths, rec.source_location),
            f"The recorded source location is `{rec.source_location}`.",
            2,
            rng,
        )
    )
    if "k8s_manifest" in rec.evidence:
        has = bool(rec.evidence.get("k8s_manifest"))
        qs.append(
            {
                "type": "true_false",
                "stem": f"A Kubernetes manifest was observed in the source tree of `{name}`.",
                "options": ["True", "False"],
                "answer": 0 if has else 1,
                "explanation": f"Discovery evidence for `{name}`: k8s_manifest={has}.",
                "difficulty": 2,
            }
        )
    host = (rec.deployed_location or {}).get("host")
    if host and len(all_hosts) >= 4:
        qs.append(
            _mcq(
                f"Which published host serves `{name}` according to the fleet service inventory?",
                host,
                _distractors(rng, all_hosts, host),
                f"service-inventory.option3.yaml records host `{host}` for `{name}`.",
                2,
                rng,
            )
        )
    if rec.upstream_dependencies:
        dep = registry.get(rec.upstream_dependencies[0])
        if dep:
            others = [
                registry.get(m)
                for m in rng.sample(registry.module_ids(), min(12, len(registry)))
            ]
            distract = [
                o.canonical_name
                for o in others
                if o
                and o.module_id not in rec.upstream_dependencies
                and o.module_id != rec.module_id
            ]
            qs.append(
                _mcq(
                    f"Which component does the metadata of `{name}` reference as a dependency?",
                    dep.canonical_name,
                    _distractors(rng, distract, dep.canonical_name),
                    f"A textual cross-reference from `{name}` to `{dep.canonical_name}` was recorded as an upstream dependency edge.",
                    3,
                    rng,
                )
            )
    if len(rec.associated_agents) >= 1:
        agents_all = [a.canonical_name for a in registry.find(category="agent")]
        correct = rec.associated_agents[:3]
        distract = _distractors(
            rng,
            [a for a in agents_all if a not in rec.associated_agents],
            "",
            n=max(1, 4 - len(correct)),
        )
        options = correct + distract
        rng.shuffle(options)
        if len(options) >= 3:
            qs.append(
                {
                    "type": "multi",
                    "stem": f"Which fleet agents are associated with `{name}`? (select all that apply)",
                    "options": options,
                    "answer": sorted(options.index(a) for a in correct),
                    "explanation": f"Agent manifests mentioning `{name}`: {', '.join(correct)}.",
                    "difficulty": 3,
                }
            )
    topic = _SCHOOL_TOPIC.get(rec.school or "", "korenet-infrastructure-errors")
    qs.append(
        _mcq(
            f"An error is caught inside `{name}` ({school['name']}). To which Service Bus topic must it be published?",
            topic,
            _distractors(rng, _TOPICS, topic),
            f"Errors in the {school['name']} domain route to `{topic}` with correlationId and severity.",
            3,
            rng,
        )
    )
    mat = rec.operational_maturity
    qs.append(
        _mcq(
            f"What operational maturity did discovery record for `{name}`?",
            mat,
            _distractors(
                rng,
                [
                    "deployed",
                    "deployable",
                    "buildable",
                    "source-only",
                    "declared",
                    "documented",
                ],
                mat,
            ),
            f"Maturity is derived from observed evidence (inventory host/namespace, Dockerfile, manifest): `{mat}`.",
            2,
            rng,
        )
    )
    if rec.parent_system:
        qs.append(
            _mcq(
                f"Which parent system does the registry record for `{name}`?",
                rec.parent_system,
                _distractors(rng, _PARENTS, rec.parent_system),
                f"`{name}` was discovered under the `{rec.parent_system}` scan.",
                1,
                rng,
            )
        )
    if rec.language:
        lang = rec.language[0]
        qs.append(
            _mcq(
                f"Which implementation language was detected in the source tree of `{name}`?",
                lang,
                _distractors(
                    rng,
                    ["python", "typescript", "csharp", "powershell", "go", "solidity"],
                    lang,
                ),
                f"Language detection on `{rec.source_location}` found: {', '.join(rec.language)}.",
                1,
                rng,
            )
        )
    for ev_key, label in (
        ("dockerfile", "Dockerfile"),
        ("tests", "test directory or test files"),
        ("readme", "README"),
    ):
        if ev_key in rec.evidence:
            has = bool(rec.evidence.get(ev_key))
            qs.append(
                {
                    "type": "true_false",
                    "stem": f"A {label} was observed in the source tree of `{name}`.",
                    "options": ["True", "False"],
                    "answer": 0 if has else 1,
                    "explanation": f"Discovery evidence for `{name}`: {ev_key}={has}.",
                    "difficulty": 2,
                }
            )
    ns = (rec.deployed_location or {}).get("namespace")
    if ns and len(_NAMESPACES) >= 4:
        qs.append(
            _mcq(
                f"In which Kubernetes namespace does the fleet inventory place `{name}`?",
                ns,
                _distractors(rng, _NAMESPACES, ns),
                f"service-inventory.option3.yaml records namespace `{ns}` for `{name}`.",
                2,
                rng,
            )
        )
    if rec.downstream_dependencies:
        dep = registry.get(rec.downstream_dependencies[0])
        if dep:
            others = [
                registry.get(m)
                for m in rng.sample(registry.module_ids(), min(12, len(registry)))
            ]
            distract = [
                o.canonical_name
                for o in others
                if o
                and o.module_id not in rec.downstream_dependencies
                and o.module_id != rec.module_id
            ]
            qs.append(
                _mcq(
                    f"Which component's metadata references `{name}` (a downstream dependent)?",
                    dep.canonical_name,
                    _distractors(rng, distract, dep.canonical_name),
                    f"`{dep.canonical_name}` carries a textual cross-reference to `{name}`, recorded as a downstream edge.",
                    3,
                    rng,
                )
            )
    if rec.security_requirements:
        tag = rec.security_requirements[0]
        qs.append(
            _mcq(
                f"Which security control is mentioned in the metadata of `{name}`?",
                tag,
                _distractors(rng, _SEC_TAGS, tag),
                f"Observed control mentions for `{name}`: {', '.join(rec.security_requirements)}.",
                3,
                rng,
            )
        )
    if rec.category == "runbook":
        rb_ids = [a for a in rec.aliases if a.startswith("RB-")]
        if rb_ids and len(_RB_IDS) >= 4:
            qs.append(
                _mcq(
                    f'Which runbook identifier is referenced in the document "{name}"?',
                    rb_ids[0],
                    _distractors(
                        rng, [r for r in _RB_IDS if r not in rb_ids], rb_ids[0]
                    ),
                    f"The document at `{rec.source_location}` references {', '.join(rb_ids)}.",
                    2,
                    rng,
                )
            )
        if len(_RB_TITLES) >= 4:
            qs.append(
                _mcq(
                    f"Which runbook document is stored at `{rec.source_location}`?",
                    name,
                    _distractors(rng, _RB_TITLES, name),
                    f'`{rec.source_location}` holds the document titled "{name}".',
                    2,
                    rng,
                )
            )
        qs.append(
            {
                "type": "true_false",
                "stem": f'The procedure described in "{name}" may be executed by an agent as soon as it has read the document.',
                "options": ["True", "False"],
                "answer": 1,
                "explanation": "Any state-changing runbook requires the exact confirmation phrase plus a passing PNR preflight; reading a document grants no execution authority.",
                "difficulty": 2,
            }
        )
        qs.append(
            _mcq(
                f'A refused execution of the runbook in "{name}" publishes which event, and to which topic?',
                "RUNBOOK_EXECUTION_REJECTED to korenet-infrastructure-errors",
                [
                    "RUNBOOK_EXECUTION_REJECTED to korenet-payment-errors",
                    "RUNBOOK_SKIPPED to quest-decision-log",
                    "No event; refusals are silent",
                ],
                "Every refused execution publishes RUNBOOK_EXECUTION_REJECTED to korenet-infrastructure-errors with the preflight reason.",
                3,
                rng,
            )
        )
    out = []
    for q in qs:
        if q is None:
            continue
        q["tags"] = _tags(course, lesson, rec, lesson["objectives"][0])
        out.append(q)
    return out


def _matching(course: Dict, lessons: List[Dict], rng: random.Random) -> Optional[Dict]:
    pairs = [(l["title"], l["category"]) for l in lessons if l.get("module_id")]
    cats = {c for _, c in pairs}
    if len(pairs) < 4 or len(cats) < 2:
        return None
    rng.shuffle(pairs)
    pairs = pairs[:5]
    return {
        "type": "matching",
        "stem": f"Match each component in {course['title']} to its discovered category.",
        "options": [p[0] for p in pairs],
        "targets": sorted({p[1] for p in pairs}),
        "answer": [[p[0], p[1]] for p in pairs],
        "explanation": "Categories are recorded on each module in the registry.",
        "difficulty": 2,
        "tags": _tags(course, None, None, course["learning_objectives"][0]),
    }


def build_question_bank(
    curriculum: Dict, registry: ModuleRegistry, seed: int = 20261005
) -> QuestionBank:
    rng = random.Random(seed)
    bank = QuestionBank()
    all_hosts = sorted(
        {
            (r.deployed_location or {}).get("host")
            for r in registry.active()
            if (r.deployed_location or {}).get("host")
        }
    )
    _NAMESPACES[:] = sorted(
        {
            (r.deployed_location or {}).get("namespace")
            for r in registry.active()
            if (r.deployed_location or {}).get("namespace")
        }
    )
    _RB_IDS[:] = sorted(
        {
            a
            for r in registry.find(category="runbook")
            for a in r.aliases
            if a.startswith("RB-")
        }
    )
    _RB_TITLES[:] = sorted(
        {r.canonical_name for r in registry.find(category="runbook")}
    )
    paths_by_cat: Dict[str, List[str]] = {}
    for r in registry.active():
        paths_by_cat.setdefault(r.category, []).append(r.source_location)

    for course in curriculum["courses"]:
        cats = set()
        for lesson in course["lessons"]:
            mid = lesson.get("module_id")
            if not mid:
                continue
            rec = registry.get(mid)
            if not rec:
                continue
            cats.add(rec.category)
            for q in _module_questions(
                course,
                lesson,
                rec,
                registry,
                rng,
                all_hosts,
                paths_by_cat.get(rec.category, []),
            ):
                bank.add(q)
        m = _matching(course, course["lessons"], rng)
        if m:
            bank.add(m)
        doctrine_keys = ["*"] + sorted(cats)
        for key in doctrine_keys:
            for d in _DOCTRINE.get(key, []):
                q = dict(d)
                q["options"] = list(d["options"])
                q["tags"] = _tags(course, None, None, course["learning_objectives"][-1])
                bank.add(q)
        school = SCHOOL_BY_KEY[course["school"]]
        scope_n = len(school["scope"]) if course["course_type"] == "awareness" else 6
        substantial = (
            course["course_type"] not in ("awareness", "reference")
            and len(course["lessons"]) >= SUBSTANTIAL_COURSE_MIN_LESSONS
        )
        for i, topic in enumerate(school["scope"]):
            if i >= scope_n and not (
                substantial
                and len(bank.for_course(course["course_code"]))
                < MIN_QUESTIONS_PER_COURSE
            ):
                break
            q = _mcq(
                f'Which school\'s scope includes "{topic}"?',
                school["name"],
                _distractors(
                    rng,
                    [s["name"] for s in SCHOOLS if topic not in s["scope"]],
                    school["name"],
                ),
                f"\"{topic}\" is listed in the scope of the {school['name']}.",
                1,
                rng,
            )
            if q:
                q["tags"] = _tags(course, None, None, course["learning_objectives"][0])
                bank.add(q)
    apply_platform_currency(bank, registry)
    return bank


# Retired estate components and the current component that replaces them as a
# distractor.  Dependency distractors are sampled from every registry record,
# including retired ones, so a removed component can appear as a wrong answer
# and be presented as part of the current estate.  PostgreSQL is retired
# (epic #7978): read-only database access is served by the Azure SQL MCP
# ``sql-mcp`` (``Tools/mcp-sql-server``, https://mcp-sql.korenet.cloud/mcp).
RETIRED_COMPONENT_SUCCESSORS: Dict[str, str] = {
    "mcp-postgres-server": "mcp-sql-server",
    "postgresql": "mcp-sql-server",
}


def _correct_indices(q: Dict) -> set:
    ans = q.get("answer")
    if isinstance(ans, int):
        return {ans}
    if isinstance(ans, list):
        return {a for a in ans if isinstance(a, int)}
    return set()


def apply_platform_currency(bank: QuestionBank, registry: ModuleRegistry) -> int:
    """Replace retired-component distractors with their current successor.

    Deterministic, consumes no randomness and is idempotent.  It rewrites only
    distractors (never a correct option) and only when all of these hold: the
    retired name has no active record, the successor is active, the successor
    is not already an option, and the successor is not related to the
    question's module (itself, upstream, downstream).  The last check stops a
    distractor from becoming a second correct answer.

    ``question_id`` is kept at its generation-time value.  The currency
    rewrite is a presentation update, so it does not re-key questions;
    learner exposure and attempt history stay bound to the same id.
    """
    active_names = {r.canonical_name for r in registry.active()}
    swaps = {
        old: new
        for old, new in RETIRED_COMPONENT_SUCCESSORS.items()
        if old not in active_names and new in active_names
    }
    if not swaps:
        return 0
    rewritten = 0
    for qid in sorted(bank.questions):
        q = bank.questions[qid]
        if q["type"] not in ("mcq", "multi"):
            continue
        correct = _correct_indices(q)
        related: set = set()
        mid = q.get("tags", {}).get("module_id")
        rec = registry.get(mid) if mid else None
        if rec is not None:
            for dep_id in (
                [rec.module_id]
                + list(rec.upstream_dependencies)
                + list(rec.downstream_dependencies)
            ):
                dep = registry.get(dep_id)
                if dep is not None:
                    related.add(dep.canonical_name)
        for i, opt in enumerate(list(q["options"])):
            new = swaps.get(opt)
            if new is None or i in correct:
                continue
            if new in q["options"] or new in related:
                continue
            q["options"][i] = new
            rewritten += 1
    return rewritten
