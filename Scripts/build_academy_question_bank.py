"""Kore Academy Question Bank Factory + Mock Exam Forms (directive §12/§13).

Generates a governed, deterministic question bank seeded by real estate facts
(registry kinds/categories/mechanisms/states + doctrine truths) for every
course in the Academy catalog, plus machine-readable mock-exam form specs for
every certification.

Determinism: every RNG is seeded by sha1(courseId / formId) so re-runs are
idempotent. Curation posture: every generated question ships
curationState=GENERATED_NEEDS_REVIEW — auto-generation produces the pool;
human/policy approval promotes a question to exam-eligible (separate gate).
"""

import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ESTATE = ROOT / "estate"

COURSES_JSON = ESTATE / "kore_academy_course_catalog.json"
CERTS_JSON = ESTATE / "kore_academy_certification_catalog.json"
REGISTRY_JSON = ESTATE / "korenet_module_registry.json"

QBANK_OUT = ESTATE / "kore_academy_question_bank.json"
FORMS_OUT = ESTATE / "kore_academy_mock_exam_forms.json"
CURATION_JSON = ROOT / "config" / "academy" / "question_curation.json"

QUESTIONS_PER_COURSE = 75          # leaves rotation headroom vs 50q forms
MIN_FAMILY_POOL = 100              # directive §12 certification-domain floor
CAPSTONE_PASS_MARKS = {
    "KCERT-MASTER-ARCHITECT": 75,
    "KCERT-MASTER-QSG-ARCHITECT": 78,
}

ALL_FAMILIES = [
    "core-platform", "settlement-card-rails", "custody-treasury",
    "identity-signing-access", "ledger-chain-bridge",
    "observability-operations", "compliance-enforcement-sovereignty",
]

KINDS = ["module", "service-app", "python-component", "fleet-agent",
         "runbook", "helm-chart", "test-project", "utility-script",
         "infrastructure-package", "platform-config", "artifact-bundle",
         "academy-course", "agent-skill"]

STATES = ["SOURCE_VERIFIED", "SYNTAX_VERIFIED", "BUILDABLE", "DEPLOYED",
          "CONNECTED", "OBSERVABLE", "SECURED", "TEST_ARTIFACTS_PRESENT",
          "DOCUMENTED", "AUDIT_INDEXED"]


def _seed(key: str) -> random.Random:
    return random.Random(int(hashlib.sha1(key.encode()).hexdigest()[:16], 16))


def _fp(course_id: str, stem: str, options: list) -> str:
    norm = re.sub(r"\s+", " ", stem.strip().lower())
    opts = "|".join(sorted(o.strip().lower() for o in options or []))
    return hashlib.sha1(f"{course_id}::{norm}::{opts}".encode()).hexdigest()


def _sig(stem: str) -> str:
    """Semantic signature: stem with quoted names, identifiers and digits
    stripped. Two questions sharing a signature were stamped from the same
    template — surfaced to SQL as a near-duplicate metric (informational;
    true semantic dedup needs embeddings, which this factory honestly does
    not claim)."""
    s = re.sub(r"'[^']*'", "{X}", stem.lower())
    s = re.sub(r"[a-z0-9-]*\d[a-z0-9-]*", "{N}", s)
    s = re.sub(r"[^a-z{}]+", " ", s)
    return hashlib.sha1(re.sub(r"\s+", " ", s).strip().encode()).hexdigest()[:16]


def _q(course, rng, qtype, difficulty, competency, objective, stem,
       options, answer, explanation, module_refs=None, tags=None):
    return {
        "questionId": None,  # assigned post-dedup
        "courseId": course["courseId"], "family": course["family"],
        "level": course["level"], "levelNum": course["levelNum"],
        "type": qtype, "difficulty": difficulty,
        "competency": competency, "objective": objective,
        "moduleRefs": module_refs or [],
        "stem": stem, "options": options, "answer": answer,
        "explanation": explanation,
        "tags": sorted(set((tags or []) + [course["family"],
                                           course["level"], qtype])),
        "version": "v1", "generated": True,
        "curationState": "GENERATED_NEEDS_REVIEW",
        "examEligible": False,
        "fingerprint": _fp(course["courseId"], stem, options),
        "signature": _sig(stem),
    }


def _mc(rng, correct, distractors, n=4):
    opts = [correct] + [d for d in distractors if d != correct]
    rng.shuffle(opts)
    return opts[:n] if len(opts) >= n else opts + ["None of the above"] * (n - len(opts))


def doctrine_questions(course, rng):
    """Estate/governance doctrine — same truths, tagged per course."""
    C = lambda *a, **k: _q(course, rng, *a, **k)
    qs = [
        C("mcq", 2, "estate-truth-model", "Identify evidence-backed states",
          "In the KoreNet estate truth model, which state is asserted ONLY "
          "from a normalized Kubernetes observed-inventory match?",
          _mc(rng, "DEPLOYED", ["DEPLOY_CONFIG_PRESENT", "SOURCE_VERIFIED",
                                "DOCUMENTED", "CONNECTED"]),
          "DEPLOYED",
          "DEPLOYED is earned solely from the omegafinal observed-software-"
          "inventory snapshot; manifests alone only yield DEPLOY_CONFIG_PRESENT."),
        C("true-false", 1, "estate-truth-model", "Distinguish presence from proof",
          "TEST_ARTIFACTS_PRESENT proves the unit's tests pass in CI.",
          ["True", "False"], "False",
          "The state records that a test project or tests/ directory exists; "
          "pass/fail requires separate CI evidence."),
        C("mcq", 2, "governance", "Recognise never-self-asserted states",
          "Which truth-state is never self-asserted and requires external "
          "sign-off?",
          _mc(rng, "PRODUCTION_VERIFIED",
              ["DEPLOYED", "OMEGA_FINAL", "CERTIFICATION_COVERED", "SECURED"]),
          "PRODUCTION_VERIFIED",
          "By policy the count is zero until an external authority signs off; "
          "no unit may mark itself production-verified on metadata alone."),
        C("true-false", 1, "documentation", "Classify generated evidence",
          "A generated module card in estate/module_docs/ counts as authored "
          "documentation.",
          ["True", "False"], "False",
          "Cards are labelled GENERATED and count toward DOCUMENTED coverage "
          "only as generated evidence, distinct from authored docs."),
        C("mcq", 2, "governance", "Apply the AGENTS.md gate",
          "Under AGENTS.md, which change is NOT gated?",
          _mc(rng, "Shipping a feature, test, or dashboard",
              ["Amending agent manifests", "Changing PNR preflight logic",
               "Modifying the kill-switch",
               "Editing the owner-controls section"]),
          "Shipping a feature, test, or dashboard",
          "Governance changes are always gated; ordinary build work — "
          "features, refactoring, tests, documentation — is not."),
        C("mcq", 2, "omega-architecture", "Describe OmegaFull scope",
          "OmegaFull indexing covers which modules?",
          _mc(rng, "Every registered module in the estate",
              ["Only deployed services", "Only fleet agents",
               "Only Helm charts", "Only Academy courses"]),
          "Every registered module in the estate",
          "OMEGA_FULL = full estate index; it is true for every registered "
          "unit post-registration."),
        C("true-false", 2, "omega-architecture", "Distinguish convergence classes",
          "An 'indexed-only' OmegaFinal unit is runtime-orchestrated.",
          ["True", "False"], "False",
          "indexed-only units are knowledge/evidence surfaces — never "
          "executed; the classes are disjoint by construction."),
        C("sequencing", 3, "certification", "Order the certification ladder",
          "Order the KoreNet family certification ladder from foundation to "
          "apex.",
          ["associate", "engineer", "practitioner", "architect",
           "sovereign-auditor"],
          ["associate", "engineer", "practitioner", "architect",
           "sovereign-auditor"],
          "The ladder chains by levelNum 1→2→3→5→6; each rung requires the "
          "previous in the certification pathway graph."),
        C("mcq", 3, "governance", "Fail-closed runbook gates",
          "Before a state-changing runbook executes, what must occur?",
          _mc(rng, "PNR preflight plus an explicit confirmation phrase",
              ["A Teams notification only", "Automatic execution on schedule",
               "An agent self-authorisation",
               "A documentation review"]),
          "PNR preflight plus an explicit confirmation phrase",
          "State change is gated — kill-switch armed state and owner "
          "confirmation are mandatory; failure defaults to closed."),
        C("true-false", 2, "governance", "Owner-controls boundary",
          "An agent may amend the AGENTS.md owner-controls section when it "
          "detects a weakness.",
          ["True", "False"], "False",
          "No agent may amend that section — recommendations go to the owner; "
          "agent-enacted governance change is the failure mode the rule "
          "prevents."),
        C("mcq", 2, "lab-safety", "Sandbox isolation doctrine",
          "What may a Kore Academy lab NEVER do?",
          _mc(rng, "Initiate a real financial transaction or production action",
              ["Use synthetic ledger data", "Run in an isolated namespace",
               "Construct ISO 20022 messages", "Simulate a settlement"]),
          "Initiate a real financial transaction or production action",
          "Labs use synthetic data, test accounts and isolated namespaces; "
          "no path to live rails exists by construction."),
        C("mcq", 2, "audit", "Explain audit-indexing evidence",
          "AUDIT_INDEXED is granted when a unit's path appears where?",
          _mc(rng, "In the OMEGAFINAL-LIBRARY catalogs",
              ["In the Kubernetes inventory snapshot",
               "In a Helm Chart.yaml", "In the gap register",
               "In the Academy catalogue"]),
          "In the OMEGAFINAL-LIBRARY catalogs",
          "The Library catalogs by artifact domain; registry cross-reference "
          "to it is the AUDIT_INDEXED evidence."),
        C("fill-in", 2, "estate-truth-model", "Recall the deployment state",
          "The truth-state asserted only from a normalized Kubernetes "
          "observed-inventory match is ____.",
          None, "DEPLOYED",
          "DEPLOYED is earned solely from observed-inventory evidence."),
        C("mcq", 2, "deployment", "Distinguish config from observation",
          "DEPLOY_CONFIG_PRESENT asserts what, exactly?",
          _mc(rng, "A deployable manifest exists on disk",
              ["The unit is running in a cluster",
               "The unit passed readiness probes",
               "The unit is production-verified",
               "The unit has ingress"]),
          "A deployable manifest exists on disk",
          "Config presence is static evidence; DEPLOYED and "
          "READY_REPLICAS_OBSERVED are separate, observation-backed states."),
        C("true-false", 2, "module-registry", "Classify evidence bundles",
          "Artifact-bundle directories are catalogued as estate capabilities.",
          ["True", "False"], "False",
          "Timestamped evidence/output directories are catalogued as "
          "evidence, not capabilities."),
        C("sequencing", 3, "estate-truth-model", "Order the truth pipeline",
          "Order the truth-state pipeline for a code unit, first to last.",
          ["DISCOVERED", "SOURCE_VERIFIED", "SYNTAX_VERIFIED", "BUILDABLE",
           "DEPLOYED"],
          ["DISCOVERED", "SOURCE_VERIFIED", "SYNTAX_VERIFIED", "BUILDABLE",
           "DEPLOYED"],
          "Discovery registers the unit; source, syntax and build evidence "
          "are earned statically; DEPLOYED only from observed inventory."),
        C("mcq", 2, "academy-runtime", "Identify the runtime catalogue source",
          "The KoreAcademy runtime catalogue must load from which artifact?",
          _mc(rng, "The frozen services/koreacademy/data/"
                   "curriculum_catalogue.json",
              ["The build-time curriculum.py import",
               "The estate registry directly",
               "The question bank", "The certification graph"]),
          "The frozen services/koreacademy/data/curriculum_catalogue.json",
          "Runtime uses the frozen JSON; importing build-time code couples "
          "the service to the generator."),
        C("mcq", 3, "module-registry", "Apply mirror-exclusion policy",
          "Mirror and staging trees (.acr, .buildctx-*, korenet-fresh, "
          "KoreNet_FINAL_BUILD) are treated how by the estate builder?",
          _mc(rng, "Excluded from canonical counts",
              ["Counted as separate units",
               "Counted only if deployed", "Indexed but not audited",
               "Merged into parent units"]),
          "Excluded from canonical counts",
          "Mirrors duplicate the canonical tree; counting them would "
          "double-report the estate."),
        C("scenario", 4, "operations", "React to a stale evidence snapshot",
          "The observed-inventory snapshot is weeks old and readiness gates "
          "are blocking a rollout on stale evidence. What is the correct "
          "action?",
          _mc(rng, "Re-run the read-only fleet inventory capture to refresh "
                   "evidence, then re-verify",
              ["Override the gate for speed",
               "Mark units PRODUCTION_VERIFIED from the stale data",
               "Delete the gap register entries",
               "Reclassify units as indexed-only"]),
          "Re-run the read-only fleet inventory capture to refresh evidence, "
          "then re-verify",
          "States are earned by evidence; stale snapshots are refreshed via "
          "generate_omegafinal_software_inventory.py + merge_fleet_"
          "inventory.py, never overridden."),
    ]
    return qs


def module_questions(course, rng, pool, need):
    """Registry-fact questions seeded by the course family's module pool."""
    qs, seen = [], set()
    pool = pool or []
    if not pool:
        return qs
    if len(pool) >= 4:
        sample = rng.sample(pool, 4)
        qs.append(_q(
            course, rng, "matching", 3, "module-registry",
            "Match modules to kinds",
            "Match each module to its KoreNet Module Registry kind.",
            [s["name"] for s in sample],
            {s["name"]: (s.get("kind") or "module") for s in sample},
            "Kinds come straight from korenet_module_registry.json; "
            "kind buckets are the estate's coarse-grain classification.",
            [s["moduleId"] for s in sample]))
        seen.add(qs[0]["fingerprint"])
    idx = 0
    templates = ["kind", "category", "family_map", "mechanism", "state_tf",
                 "obs_gap", "signals", "projrefs", "completion",
                 "deploy_gap", "file_unit", "entrypoint", "path_locate",
                 "fillin_mech"]
    while len(qs) < need and idx < need * 6:
        m = pool[idx % len(pool)]
        t = templates[idx % len(templates)]
        idx += 1
        q = None
        name, kind = m["name"], m.get("kind") or "module"
        mech = m.get("omegaFinalMechanism") or ""
        rt = "runtime-orchestrated" if (
            "indexed-only" not in mech and any(
                k in mech for k in ("deploy", "workload", "runtime"))) \
            else "indexed-only"
        if t == "kind":
            q = _q(course, rng, "mcq", 2, "module-registry",
                   "Classify a registry unit",
                   f"Module '{name}' is classified in the KoreNet Module "
                   "Registry as which kind?",
                   _mc(rng, kind, [k for k in KINDS if k != kind]), kind,
                   f"'{name}' resolves to kind '{kind}' in "
                   "korenet_module_registry.json.", [m["moduleId"]])
        elif t == "category":
            cat = m.get("category") or "uncategorised"
            q = _q(course, rng, "mcq", 2, "module-registry",
                   "Map a unit to its estate category",
                   f"Which estate category does '{name}' ({kind}) belong to?",
                   _mc(rng, cat, [c for c in
                                  {"application", "component", "capability",
                                   "infrastructure", "evidence", "documentation",
                                   "academy"} if c != cat]), cat,
                   f"The registry records category '{cat}' for {name}.",
                   [m["moduleId"]])
        elif t == "family_map":
            fams = m.get("academyFamilies") or []
            correct = fams[0] if fams else "none mapped"
            q = _q(course, rng, "mcq", 3, "academy-mapping",
                   "Trace module→Academy family coverage",
                   f"Which Academy family provides educational coverage for "
                   f"'{name}'?",
                   _mc(rng, correct, [f for f in ALL_FAMILIES if f != correct]),
                   correct,
                   f"{name} maps to {correct} via the coverage relation "
                   "MODULE → COMPETENCY → COURSE.", [m["moduleId"]])
        elif t == "mechanism":
            q = _q(course, rng, "mcq", 3, "omega-architecture",
                   "Classify OmegaFinal convergence",
                   f"Under OmegaFinal, '{name}' converges as which class?",
                   _mc(rng, rt, ["indexed-only" if rt == "runtime-orchestrated"
                                 else "runtime-orchestrated",
                                 "unclassified", "pending-convergence"]),
                   rt,
                   f"Mechanism: {mech or 'not recorded'} — classes are "
                   "disjoint in the convergence manifest.", [m["moduleId"]])
        elif t == "state_tf":
            st = rng.choice(STATES)
            holds = st in set(m.get("states", []))
            q = _q(course, rng, "true-false", 3, "estate-truth-model",
                   "Verify a unit's truth-state",
                   f"Module '{name}' currently carries the truth-state {st}.",
                   ["True", "False"], "True" if holds else "False",
                   f"Registry states for {name}: "
                   f"{', '.join(sorted(m.get('states', []))) or 'none'}.",
                   [m["moduleId"]])
        elif t == "obs_gap":
            obs = "OBSERVABLE" in set(m.get("states", []))
            q = _q(course, rng, "scenario", 4, "operations",
                   "Interpret a missing observability state",
                   f"During triage you find '{name}' lacks the OBSERVABLE "
                   "truth-state. What does that indicate?",
                   _mc(rng,
                       "No health/telemetry signals were detected in its "
                       "build manifests — a monitoring evidence gap",
                       ["The unit is deployed but unhealthy",
                        "The unit failed its tests",
                        "The unit is unregistered",
                        "The unit is production-verified"]),
                   "No health/telemetry signals were detected in its build "
                   "manifests — a monitoring evidence gap",
                   "OBSERVABLE is earned from OpenTelemetry/health signals in "
                   "manifests; absence is a gap-register item, not a runtime "
                   "health verdict.", [m["moduleId"]])
        elif t == "signals" and m.get("signals"):
            sig = sorted(m["signals"])[0]
            q = _q(course, rng, "mcq", 3, "integration",
                   "Identify a connectivity signal",
                   f"Which integration signal was detected in the build "
                   f"manifests of '{name}'?",
                   _mc(rng, sig, [s for s in ["servicebus", "grpc", "fastapi",
                                             "keyvault", "opentelemetry",
                                             "health", "mtls", "jwt"]
                                  if s != sig]), sig,
                   f"Signals in manifests for {name}: "
                   f"{', '.join(sorted(m['signals']))}.", [m["moduleId"]])
        elif t == "projrefs" and m.get("projectRefs"):
            n = len(m["projectRefs"])
            q = _q(course, rng, "mcq", 2, "dependency-graph",
                   "Read declared project references",
                   f"How many project references does '{name}' declare?",
                   _mc(rng, str(n), [str(n + 1), str(max(n - 1, 0)),
                                     str(n + 3)]), str(n),
                   f"{name} declares {n} project reference(s); these feed "
                   "the estate dependency graph.", [m["moduleId"]])
        elif t == "completion":
            pct = m.get("completionPct")
            bucket = ("fully complete (100%)"
                      if (pct or 0) >= 100 else
                      "partial (between 0% and 100%)"
                      if (pct or 0) > 0 else "incomplete (0%)")
            q = _q(course, rng, "mcq", 2, "module-registry",
                   "Interpret a completion score",
                   f"In the module completion matrix, '{name}' currently "
                   "sits in which band?",
                   _mc(rng, bucket,
                       [b for b in ["fully complete (100%)",
                                    "partial (between 0% and 100%)",
                                    "incomplete (0%)"] if b != bucket]),
                   bucket,
                   f"completionPct for {name} is {pct}%.",
                   [m["moduleId"]])
        elif t == "deploy_gap":
            st = set(m.get("states", []))
            has_cfg, has_dep = ("DEPLOY_CONFIG_PRESENT" in st,
                                "DEPLOYED" in st)
            q = _q(course, rng, "scenario", 4, "operations",
                   "Diagnose a deployment evidence gap",
                   f"'{name}' has deploy config on disk but no observed "
                   "workload match in the fleet inventory. Which truth-state "
                   "is missing?",
                   _mc(rng, "DEPLOYED",
                       ["DEPLOY_CONFIG_PRESENT", "SOURCE_VERIFIED",
                        "SYNTAX_VERIFIED"]), "DEPLOYED",
                   f"{name}: DEPLOY_CONFIG_PRESENT={has_cfg}, "
                   f"DEPLOYED={has_dep} — config is static evidence, "
                   "DEPLOYED requires an observed workload.",
                   [m["moduleId"]])
        elif t == "file_unit":
            fu = bool(m.get("fileUnit"))
            q = _q(course, rng, "true-false", 2, "module-registry",
                   "Classify file-level units",
                   f"'{name}' is registered as a file-level unit "
                   "(single-file module).",
                   ["True", "False"], "True" if fu else "False",
                   f"fileUnit flag for {name}: {fu}.", [m["moduleId"]])
        elif t == "entrypoint":
            ep = bool(m.get("hasEntrypoint"))
            q = _q(course, rng, "true-false", 2, "module-registry",
                   "Identify runnable entrypoints",
                   f"'{name}' has a detected entrypoint (main/app module).",
                   ["True", "False"], "True" if ep else "False",
                   f"hasEntrypoint for {name}: {ep}.", [m["moduleId"]])
        elif t == "path_locate":
            path = (m.get("path") or "").replace("\\", "/")
            top = path.split("/")[0] if path else "unknown"
            q = _q(course, rng, "mcq", 1, "module-registry",
                   "Locate a unit in the repo tree",
                   f"Which top-level tree does '{name}' live under?",
                   _mc(rng, top,
                       [d for d in ["services", "korenet_infrastructure",
                                    "Tools", "Scripts", "docs", "config",
                                    "estate", "tests"] if d != top]),
                   top,
                   f"Registry path for {name}: {path}.", [m["moduleId"]])
        elif t == "fillin_mech" and mech:
            q = _q(course, rng, "fill-in", 3, "omega-architecture",
                   "Recall a unit's convergence mechanism",
                   f"The OmegaFinal convergence mechanism recorded for "
                   f"'{name}' is '____'.",
                   None, mech,
                   f"Mechanism as emitted by the convergence manifest: "
                   f"{mech}.", [m["moduleId"]])
        if q and q["fingerprint"] not in seen:
            seen.add(q["fingerprint"])
            qs.append(q)
    return qs


def capstone_questions(course, rng, all_modules):
    pool = rng.sample(all_modules, min(40, len(all_modules)))
    qs = doctrine_questions(course, rng)
    extra = [
        _q(course, rng, "scenario", 5, "capstone-defence",
           "Defend an evidence chain",
           "A Sovereign Board member challenges that your dossier's DEPLOYED "
           "claims rest on generated metadata. What is the correct response?",
           _mc(rng,
               "Produce the normalized observed-inventory evidence or "
               "withdraw the claim",
               ["Assert completion anyway", "Mark the unit certified",
                "Defer to the next assessment window",
                "Reclassify the unit indexed-only"]),
           "Produce the normalized observed-inventory evidence or withdraw "
           "the claim",
           "Truth-states are earned by evidence, never asserted; the dossier "
           "stands or falls on its evidence chain."),
        _q(course, rng, "case-study", 5, "capstone-defence",
           "limits.md candour",
           "Your capstone design is flawless on paper. What must limits.md "
           "contain for the Board to proceed?",
           _mc(rng,
               "An explicit account of what the design cannot do and where "
               "it fails closed",
               ["A summary of strengths only", "The marketing brief",
                "A list of deferred tickets", "Nothing — it is optional"]),
           "An explicit account of what the design cannot do and where it "
           "fails closed",
           "At apex level the Board reads limits first; unstated limits are "
           "a governance failure, not a documentation gap."),
    ]
    return qs + extra + module_questions(
        course, rng, pool, QUESTIONS_PER_COURSE - len(qs) - len(extra))


def _load_curation() -> dict:
    """Human/policy curation ledger. An approval only takes effect if the
    recorded fingerprint still matches the regenerated question — edits to
    the bank revoke eligibility automatically."""
    if not CURATION_JSON.exists():
        return {}
    doc = json.load(open(CURATION_JSON))
    return {d["questionId"]: d for d in doc.get("decisions", [])
            if d.get("action") == "approved"}


def main():
    courses = json.load(open(COURSES_JSON))["courses"]
    certs = json.load(open(CERTS_JSON))["certifications"]
    modules = json.load(open(REGISTRY_JSON))["modules"]
    approvals = _load_curation()

    by_family = defaultdict(list)
    for m in modules:
        for f in m.get("academyFamilies", []):
            by_family[f].append(m)
    for f in by_family:
        by_family[f].sort(key=lambda m: m["moduleId"])

    questions, fingerprints = [], set()
    for course in courses:
        rng = _seed(course["courseId"])
        if course["family"] == "capstone":
            qs = capstone_questions(course, rng, modules)
        else:
            pool = by_family.get(course["family"], [])
            qs = doctrine_questions(course, rng)
            qs += module_questions(
                course, rng, rng.sample(pool, min(len(pool), 200)),
                QUESTIONS_PER_COURSE - len(qs))
        for i, q in enumerate(qs[:QUESTIONS_PER_COURSE], 1):
            if q["fingerprint"] in fingerprints:
                continue
            fingerprints.add(q["fingerprint"])
            q["questionId"] = f"KAQ-{i:04d}-{course['courseId']}"
            appr = approvals.get(q["questionId"])
            if appr and appr.get("fingerprint") == q["fingerprint"]:
                q["curationState"] = "CURATED_APPROVED"
                q["examEligible"] = True
                q["curation"] = {"reviewer": appr.get("reviewer"),
                                 "decidedAt": appr.get("decidedAt"),
                                 "note": appr.get("note")}
            elif appr:
                q["curationState"] = "CURATED_STALE_APPROVAL"
            questions.append(q)

    fam_pool = Counter(q["family"] for q in questions)
    fam_pool["capstone"] = len(questions)  # capstone draws the union

    # ---- mock-exam form specs: diagnostic + 3 mocks + timed sim per cert
    forms = []
    for c in certs:
        cid = c["certificationId"]
        fam, lvl = c["family"], c["levelNum"]
        is_cap = bool(c.get("capstone")) or fam == "capstone"
        pool_spec = ({"families": ALL_FAMILIES, "maxLevelNum": 99}
                     if is_cap else {"families": [fam], "maxLevelNum": lvl})
        pool_size = (len(questions) if is_cap else
                     sum(1 for q in questions
                         if q["family"] == fam and q["levelNum"] <= lvl))
        pass_mark = CAPSTONE_PASS_MARKS.get(cid, 70)
        for ftype, qcount, tlim in [("diagnostic", 20, 30),
                                    ("mock-1", 50, 90), ("mock-2", 50, 90),
                                    ("mock-3", 50, 90),
                                    ("timed-simulation", 50, 75)]:
            forms.append({
                "formId": f"{cid}-{ftype.upper()}",
                "certificationId": cid, "family": fam, "type": ftype,
                "questionCount": qcount, "timeLimitMin": tlim,
                "passMarkPct": pass_mark,
                "attemptPolicy": {"maxAttempts": 3, "cooldownHours": 24},
                "pool": pool_spec, "poolSize": pool_size,
                "poolUtilizationPct": round(100.0 * qcount / pool_size, 1)
                if pool_size else None,
                "seed": int(hashlib.sha1(
                    f"{cid}:{ftype}".encode()).hexdigest()[:8], 16),
                "curationState": "GENERATED_NEEDS_REVIEW",
            })

    bank = {
        "schema": "korenet.academy-question-bank/v1",
        "generated": datetime.now(timezone.utc).isoformat(),
        "counts": {
            "total": len(questions),
            "curatedApproved": sum(1 for q in questions
                                   if q["curationState"] == "CURATED_APPROVED"),
            "staleApprovals": sum(1 for q in questions
                                  if q["curationState"] == "CURATED_STALE_APPROVAL"),
            "byType": dict(sorted(Counter(q["type"] for q in questions).items())),
            "byCourse": dict(sorted(Counter(q["courseId"] for q in questions).items())),
            "byFamily": dict(sorted(fam_pool.items())),
            "byDifficulty": dict(sorted(Counter(str(q["difficulty"]) for q in questions).items())),
        },
        "questions": questions,
    }
    forms_doc = {
        "schema": "korenet.academy-mock-exam-forms/v1",
        "generated": bank["generated"],
        "counts": {"forms": len(forms),
                   "certifications": len(certs),
                   "byType": dict(sorted(Counter(f["type"] for f in forms).items()))},
        "forms": forms,
    }
    QBANK_OUT.write_text(json.dumps(bank, indent=1), encoding="utf-8")
    FORMS_OUT.write_text(json.dumps(forms_doc, indent=1), encoding="utf-8")
    print(json.dumps({"questions": len(questions), "forms": len(forms),
                      "byType": bank["counts"]["byType"],
                      "byFamily": bank["counts"]["byFamily"]}))


if __name__ == "__main__":
    main()
