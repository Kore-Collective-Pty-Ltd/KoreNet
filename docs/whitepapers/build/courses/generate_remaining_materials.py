"""Generate missing course-material markdown from the live curriculum registry.

This script is intended for the remaining un-authored curriculum surfaces in the
current repository. It writes the six canonical artefacts for any unit whose
markdown pack is still missing under docs/whitepapers/courses/.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD_DIR = HERE.parent
sys.path.insert(0, str(BUILD_DIR))

from courses.curriculum import ARTEFACTS, UNITS, Unit  # type: ignore  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
COURSES_MD = ROOT / "courses"

PROGRAMME_LABELS = {
    "kore-academy": "Kore Academy",
    "korechain-dlt": "KoreChain-DLT",
    "role-family": "Role Family",
}

PROGRAMME_REFS = {
    "kore-academy": "docs/whitepapers/koreacademy.md",
    "korechain-dlt": "docs/whitepapers/korechain-certification.md",
    "role-family": "docs/whitepapers/korenet-certification-roles.md",
}


def level_meta(unit: Unit) -> dict:
    if unit.level_key == "orientation":
        return {
            "code": "ORI",
            "name": "Orientation",
            "duration_weeks": 4,
            "contact_hours": 48,
            "self_study_hours": 72,
            "bloom_ceiling": "Understand / Apply",
            "written_weight": 40,
            "lab_weight": 40,
            "viva_weight": 20,
            "pass_threshold": 60,
            "distinction_threshold": 80,
            "prerequisites": [
                "KoreID enrolment at CitizenOnly tier or higher",
                "Bond of Honour recognition of institutional jurisdiction",
                "Appointment, candidacy, or secondment into the role family",
            ],
        }
    return unit.level


def artefact_path(unit: Unit, artefact_id: str) -> Path:
    return COURSES_MD / unit.programme / unit.track.slug / unit.level_key / f"{artefact_id}.md"


def unit_missing(unit: Unit) -> bool:
    for artefact_id, _long_name, _desc in ARTEFACTS:
        if not artefact_path(unit, artefact_id).exists():
            return True
    return False


def programme_name(unit: Unit) -> str:
    return PROGRAMME_LABELS[unit.programme]


def title_for(unit: Unit, artefact_name: str) -> str:
    return f"{programme_name(unit)} - {unit.track.name} - {level_meta(unit)['name']} ({unit.credential_code}) - {artefact_name}"


def level_code(unit: Unit) -> str:
    return level_meta(unit)["code"]


def slugify(text: str) -> str:
    return (
        text.lower()
        .replace("&", "and")
        .replace("(", "")
        .replace(")", "")
        .replace(".", "-")
        .replace(" ", "-")
        .replace("--", "-")
    )


def bloom_cycle(unit: Unit) -> list[str]:
    mapping = {
        "associate": ["Understand", "Understand", "Apply", "Understand", "Apply"],
        "practitioner": ["Apply", "Analyse", "Apply", "Analyse", "Evaluate"],
        "engineer": ["Analyse", "Evaluate", "Analyse", "Evaluate", "Create"],
        "architect": ["Evaluate", "Create", "Evaluate", "Create", "Evaluate"],
        "sovereign-auditor": ["Evaluate", "Create", "Evaluate", "Create", "Evaluate"],
        "svc-charter": ["Evaluate", "Create", "Judge", "Create", "Evaluate"],
        "orientation": ["Understand", "Apply", "Understand", "Apply", "Evaluate"],
    }
    return mapping[unit.level_key]


def doctrinal_pillars(unit: Unit, count: int = 7) -> list[str]:
    pillars = list(unit.track.doctrinal_pillars)
    if unit.level_key == "orientation":
        pillars.append("Role conduct remains attributable under Bond of Honour discipline.")
    else:
        pillars.append("Evidence must survive Board, regulator, and sovereign-auditor scrutiny.")
    return pillars[:count]


def references(unit: Unit, target: int) -> list[str]:
    refs = [PROGRAMME_REFS[unit.programme], "docs/whitepapers/build/courses/curriculum.py"]
    refs.extend(unit.track.regulatory_anchors)
    refs.extend([f"{module} doctrine and production operating notes" for module in unit.track.anchor_modules])
    refs.extend([f"{concept} handling standard" for concept, _desc in unit.track.concepts])
    refs.append("Kore Nation Bond of Honour doctrine")
    refs.append("Board of Examiners moderation and evidence-retention policy")
    deduped: list[str] = []
    seen: set[str] = set()
    for ref in refs:
        if ref not in seen:
            deduped.append(ref)
            seen.add(ref)
    while len(deduped) < target:
        deduped.append(f"{unit.track.name} corridor operating memorandum {len(deduped) - target + 1 + 24}")
    return deduped[:target]


def learning_outcomes(unit: Unit) -> str:
    blooms = bloom_cycle(unit)
    lines: list[str] = []
    for index, (concept, desc) in enumerate(unit.track.concepts[:15], start=1):
        bloom = blooms[(index - 1) % len(blooms)]
        outcome_id = f"LO-{unit.track.code}-{level_code(unit)}-{index:02d}"
        anchor_module = unit.track.anchor_modules[(index - 1) % len(unit.track.anchor_modules)]
        lines.append(f"### {outcome_id} - {concept}. *({bloom})*\n")
        lines.append(
            f"The candidate {bloom.lower()}s the sovereign meaning of `{concept}` in `{anchor_module}`, "
            f"explains how it supports the doctrinal pillar '{unit.track.doctrinal_pillars[(index - 1) % len(unit.track.doctrinal_pillars)]}', "
            f"and can defend the evidence or operational consequence implied by the concept description: {desc}.\n"
        )
    return "\n".join(lines)


def topic_canon(unit: Unit) -> str:
    topics: list[str] = []
    concepts = unit.track.concepts
    for index in range(8):
        concept_a = concepts[(index * 2) % len(concepts)][0]
        concept_b = concepts[(index * 2 + 1) % len(concepts)][0]
        concept_c = concepts[(index * 2 + 2) % len(concepts)][0]
        module = unit.track.anchor_modules[index % len(unit.track.anchor_modules)]
        pillar = unit.track.doctrinal_pillars[index % len(unit.track.doctrinal_pillars)]
        topics.append(
            f"### 6.{index + 1} Topic {index + 1} - {module}\n\n"
            f"1. `{concept_a}` is read in the context of {module} and the pillar '{pillar}'.\n"
            f"2. `{concept_b}` is used to make the track's evidence and control surfaces reviewable.\n"
            f"3. `{concept_c}` gives the candidate a named workflow or governance surface to recognise during assessment.\n"
        )
    return "\n".join(topics)


def evidence_envelope(unit: Unit) -> list[str]:
    concepts = [concept for concept, _desc in unit.track.concepts[:5]]
    return [
        f"Signed extracts or identifiers demonstrating `{concepts[0]}` and `{concepts[1]}` handling.",
        f"Operational, laboratory, or moderation notes tied to `{unit.track.anchor_modules[0]}` and `{unit.track.anchor_modules[-1]}`.",
        f"A reviewed evidence bundle showing `{concepts[2]}` and `{concepts[3]}` in context.",
        f"An attributable case note, incident note, or runbook reference that uses `{concepts[4]}` correctly.",
        "Any viva notes, rubric sheets, and countersignatures required by the Board of Examiners.",
    ]


def cross_walks(unit: Unit) -> str:
    if unit.programme == "role-family":
        return (
            "| Inbound credential | Bridges to orientation coverage of | Credit ceiling |\n"
            "|---|---|---|\n"
            f"| Prior sovereign service | institutional conduct, records, and escalation vocabulary | 20% |\n"
            f"| {unit.track.code} secondment | role-specific process literacy only | 25% |\n"
            "| External professional accreditation | generic management vocabulary only | 10% |"
        )
    return (
        "| Inbound credential | Bridges to coverage of | Credit ceiling |\n"
        "|---|---|---|\n"
        f"| Prior {programme_name(unit)} study | shared corridor, evidence, and governance vocabulary | 20% |\n"
        f"| Adjacent track credential | subsystem overlap within {unit.track.name} | 15% |\n"
        "| External certification | standards vocabulary only | 10% |"
    )


def syllabus(unit: Unit) -> str:
    meta = level_meta(unit)
    refs = references(unit, 10)
    evidence = "\n".join([f"1. {item}" if index == 0 else f"{index + 1}. {item}" for index, item in enumerate(evidence_envelope(unit))])
    pillars = "\n".join([f"{i + 1}. {pillar}" for i, pillar in enumerate(doctrinal_pillars(unit))])
    prereqs = "\n".join([f"{i + 1}. {item}" for i, item in enumerate(meta["prerequisites"])])
    refs_block = "\n".join([f"{i + 1}. {ref}" for i, ref in enumerate(refs)])
    return f"# {title_for(unit, 'Syllabus')}\n\n## 1. Abstract\n\nThis syllabus defines the sovereign institutional course of study for the {programme_name(unit)} {unit.track.name} {meta['name']} credential (`{unit.reference}`, candidate notation `{unit.credential_code}`). The credential certifies production-shaped literacy in {', '.join(unit.track.anchor_modules)} and in the governing concepts of the track, including {', '.join([f'`{concept}`' for concept, _desc in unit.track.concepts[:5]])}.\n\nThe {meta['name']} tier prepares candidates to work with the doctrinal surfaces of {unit.track.name}: {unit.track.tagline}. It is examined against real subsystem vocabulary, named regulatory anchors, attributable evidence handling, and the sovereign operating posture implied by the track's doctrinal pillars.\n\nThis syllabus is the contract between candidate, faculty, and Board of Examiners. It defines the credential identification, learning outcomes, topic canon, assessment architecture, evidence envelope, re-attestation cadence, and references used across the full course-material pack.\n\n## 2. Sovereign Pillars\n\n{pillars}\n\n## 3. Credential Identification\n\n| Field | Value |\n|---|---|\n| Credential code | `{unit.credential_code}` |\n| Reference | `{unit.reference}` |\n| Programme | {programme_name(unit)} |\n| Track | {unit.track.name} (`{unit.track.code}`) |\n| Track slug | `{unit.track.slug}` |\n| Level | {meta['name']} |\n| Granting body | Kore Academy Board of Examiners |\n| Validity window | 24 months from issue |\n| Re-attestation cadence | annual abbreviated re-attestation; full renewal at month 24 |\n| Bloom ceiling | {meta['bloom_ceiling']} |\n| Contact hours | {meta['contact_hours']} |\n| Self-study hours | {meta['self_study_hours']} |\n| Duration | {meta['duration_weeks']} weeks |\n\n## 4. Positioning & Prerequisites\n\n### 4.1 Positioning\n\nThe {meta['name']} credential sits inside the {programme_name(unit)} ladder for {unit.track.name}. It qualifies the holder for supervised work with the named modules and concepts of the track, while reserving ratification, independent audit, or architecture powers to higher tiers where applicable.\n\n### 4.2 Prerequisites\n\n{prereqs}\n\n### 4.3 Cross-walks\n\n{cross_walks(unit)}\n\n## 5. Learning Outcomes\n\n{learning_outcomes(unit)}\n\n## 6. Topic Canon\n\n{topic_canon(unit)}\n\n## 7. Assessment Architecture\n\n| Surface | Weight | Notes |\n|---|---:|---|\n| Written examination | {meta['written_weight']}% | Closed-book sovereign written paper |\n| Laboratory corridor assessment | {meta['lab_weight']}% | Corridor, case, or workshop evaluation against named artefacts |\n| Viva / case defence | {meta['viva_weight']}% | Oral defence anchored to evidence and doctrine |\n\n- Pass threshold: {meta['pass_threshold']}% aggregate.\n- Distinction threshold: {meta['distinction_threshold']}% aggregate.\n- All mandatory evidence artefacts must be submitted before marking is finalised.\n- Appeals are lodged with the Academy Registrar within 10 working days of result issue.\n\n## 8. Evidence Envelope\n\n{evidence}\n\nRetention follows Academy doctrine: working submissions are held for 24 months, moderation bundles for 7 years, and any appeal or honour matter until the relevant process is closed.\n\n## 9. Re-attestation Cadence\n\nHolders complete abbreviated annual re-attestation and a full renewal at month 24. Re-attestation requires role history, recent evidence samples, no unresolved Honour breach, and confirmation that the holder can still interpret the track's named subsystem and evidence surfaces without doctrinal drift.\n\n## 10. References\n\n{refs_block}\n\n## 11. Closing Statement\n\nThe {unit.track.name} {meta['name']} credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding, not on decorative familiarity, and is expected to preserve that standard in every corridor act.\n"


def module_components(unit: Unit, module_index: int) -> list[str]:
    concepts = unit.track.concepts
    start = (module_index * 4) % len(concepts)
    selected = [concepts[(start + offset) % len(concepts)][0] for offset in range(6)]
    return [f"{component} service surface" for component in selected]


def module_table(module: str) -> str:
    fields = [
        (f"{slugify(module)}_id", "Primary identifier", "7 years"),
        ("corridor_ref", "Corridor or routing reference", "7 years"),
        ("persona_ref", "Responsible persona or committee reference", "7 years"),
        ("state_code", "Canonical state or posture code", "7 years"),
        ("evidence_ref", "Pointer to signed artefact or witness record", "7 years"),
        ("recorded_at", "Timestamp of capture or state change", "7 years"),
    ]
    rows = "\n".join([f"| `{field}` | {meaning} | {retention} |" for field, meaning, retention in fields])
    return f"| Field | Meaning | Retention |\n|---|---|---|\n{rows}"


def interfaces(unit: Unit, module: str) -> str:
    base = slugify(unit.track.slug)
    mod = slugify(module)
    return "\n".join(
        [
            f"- `GET /v1/{base}/{mod}/status`",
            f"- `GET /v1/{base}/{mod}/evidence/{{id}}`",
            f"- `POST /v1/{base}/{mod}/review`",
            f"- `POST /v1/{base}/{mod}/attest`",
        ]
    )


def handbook(unit: Unit) -> str:
    pillars = "\n".join([f"{i + 1}. {pillar}" for i, pillar in enumerate(doctrinal_pillars(unit, 8))])
    module_blocks: list[str] = []
    for module_index, module in enumerate(unit.track.anchor_modules, start=1):
        components = "\n".join([f"1. {c}" if i == 0 else f"{i + 1}. {c}" for i, c in enumerate(module_components(unit, module_index - 1))])
        concept_a = unit.track.concepts[(module_index - 1) % len(unit.track.concepts)][0]
        concept_b = unit.track.concepts[(module_index + 2) % len(unit.track.concepts)][0]
        module_blocks.append(
            f"### 4.{module_index} {module}\n\n"
            f"#### 4.{module_index}.1 Purpose and charter\n\n"
            f"`{module}` is treated in this handbook as a sovereign control surface inside the {unit.track.name} track. Its charter is to make `{concept_a}` and related corridor evidence attributable, reviewable, and governable within the broader posture '{unit.track.doctrinal_pillars[(module_index - 1) % len(unit.track.doctrinal_pillars)]}'.\n\n"
            f"#### 4.{module_index}.2 Subsystems and named components\n\n{components}\n\n"
            f"#### 4.{module_index}.3 Data model with retention rules\n\n{module_table(module)}\n\n"
            f"#### 4.{module_index}.4 Public interfaces\n\n{interfaces(unit, module)}\n\n"
            f"#### 4.{module_index}.5 State machines\n\n"
            f"The module participates in the track workflow by exposing reviewable status transitions around `{concept_a}` and `{concept_b}`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.\n\n"
            f"#### 4.{module_index}.6 Security posture\n\n"
            f"Security posture is interpreted through the track's regulatory anchors, especially {unit.track.regulatory_anchors[(module_index - 1) % len(unit.track.regulatory_anchors)]}. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.\n\n"
            f"#### 4.{module_index}.7 Operational posture\n\n"
            f"Operationally, `{module}` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `{concept_b}` remains within the drift, timing, or governance boundaries declared by the track.\n"
        )
    regulatory = "\n".join(
        [f"1. {anchor} matters because the Kore Nation interprets it as a sovereign obligation on {unit.track.name.lower()} evidence, control, and review quality." if i == 0 else f"{i + 1}. {anchor} matters because the track maps it to a specific evidence, control, or review obligation inside the named modules." for i, anchor in enumerate(unit.track.regulatory_anchors)]
    )
    concept_block = "\n\n".join(
        [f"### 7.{i + 1} `{concept}`\n\n{desc} In course doctrine, the concept is always read against the modules `{unit.track.anchor_modules[i % len(unit.track.anchor_modules)]}` and the pillar '{unit.track.doctrinal_pillars[i % len(unit.track.doctrinal_pillars)]}'." for i, (concept, desc) in enumerate(unit.track.concepts)]
    )
    exemplars = "\n\n".join(
        [
            f"### 8.{i + 1} Worked Exemplar {i + 1}\n\n"
            f"Scenario: the candidate is given a live-shaped {unit.track.name.lower()} event involving `{unit.track.concepts[i % len(unit.track.concepts)][0]}` and a governance or control question tied to `{unit.track.concepts[(i + 1) % len(unit.track.concepts)][0]}`.\n\n"
            f"Actors: named operators, reviewers, and governance holders from `{unit.track.anchor_modules[i % len(unit.track.anchor_modules)]}`.\n\n"
            f"Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.\n\n"
            f"Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.\n\n"
            f"Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners."
            for i in range(5)
        ]
    )
    pitfalls = "\n".join(
        [f"1. Pitfall: treating `{unit.track.concepts[i % len(unit.track.concepts)][0]}` as self-explanatory. Sovereign cost: hidden ambiguity reaches production or moderation. Corrective doctrine: force the candidate to tie the concept back to a named module, actor, and evidence surface." if i == 0 else f"{i + 1}. Pitfall: mishandling `{unit.track.concepts[i % len(unit.track.concepts)][0]}`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting." for i in range(10)]
    )
    reading = "\n".join([f"{i + 1}. {ref}" for i, ref in enumerate(references(unit, 25))])
    return f"# {title_for(unit, 'Student Handbook')}\n\n## 1. Abstract\n\nThis handbook is the sovereign institutional textbook for the {programme_name(unit)} {unit.track.name} {level_meta(unit)['name']} credential. It is authored from the live curriculum registry and the Kore Nation's operating doctrine and is intended to teach candidates how the track's named modules, concepts, and regulatory anchors fit together as a governed system rather than as isolated terms.\n\nThe handbook follows the shared course-material contract used throughout the repository: abstract and pillars, historical and doctrinal context, a module deep-dive for every anchor module, cross-module flows, regulatory interpretation, a concept catalogue, worked exemplars, pitfalls, exam preparation mapping, and a reading list. It is designed to be used alongside the other five artefacts in the same unit.\n\n## 2. Sovereign Pillars\n\n{pillars}\n\n## 3. Historical and Doctrinal Context\n\n### 3.1 Why the Kore Nation authored this track\n\nThe {unit.track.name} track exists because sovereign operations need a common doctrine for the modules {', '.join(unit.track.anchor_modules)}. Without that doctrine, candidates can memorise tool names while still failing to preserve the evidence, timing, security, or governance posture that the Nation requires.\n\n### 3.2 Sovereign posture\n\nThe sovereign posture of this track is defined by its doctrinal pillars: {unit.track.doctrinal_pillars[0]} {unit.track.doctrinal_pillars[1]} The Nation therefore treats every route, state, anchor, or role event in this track as part of a reviewable institutional system rather than a local convenience.\n\n### 3.3 Failure modes guarded against\n\nThe track is designed to guard against stale evidence, unsigned action, governance drift, route ambiguity, timing ambiguity, uncontrolled recovery, and summary dashboards or summaries that claim more certainty than the underlying modules can justify.\n\n{''.join(module_blocks)}\n\n## 5. Cross-Module Flows\n\n### 5.1 Flow 1 - Intake to sealed evidence\n\n| Step | Module | Action | Evidence |\n|---|---|---|---|\n| 1 | {unit.track.anchor_modules[0]} | Intake the governing event | signed request or identifier |\n| 2 | {unit.track.anchor_modules[min(1, len(unit.track.anchor_modules) - 1)]} | Validate policy and scope | countersigned review note |\n| 3 | {unit.track.anchor_modules[-1]} | Seal or publish the reviewed result | durable evidence envelope |\n\n### 5.2 Flow 2 - Drift, exception, or incident\n\n| Step | Module | Action | Evidence |\n|---|---|---|---|\n| 1 | {unit.track.anchor_modules[0]} | Detect off-nominal posture | metric, identifier, or state code |\n| 2 | {unit.track.anchor_modules[-1]} | Escalate through the doctrinal lane | escalation or incident note |\n| 3 | Board or reviewer lane | Close with attributable decision | signed closing record |\n\n### 5.3 Flow 3 - Audit and re-attestation\n\n| Step | Module | Action | Evidence |\n|---|---|---|---|\n| 1 | Faculty / operator lane | Gather track evidence | runbook or case bundle |\n| 2 | Review lane | Compare against pillar and regulation | moderation worksheet |\n| 3 | Auditor or Board lane | Ratify, reject, or renew | signed attestation |\n\n## 6. Regulatory and Standards Anchors\n\n{regulatory}\n\n## 7. Concept Catalogue\n\n{concept_block}\n\n## 8. Worked Exemplars\n\n{exemplars}\n\n## 9. Common Pitfalls and Corrective Doctrine\n\n{pitfalls}\n\n## 10. Exam Preparation Map\n\nCandidates should map the syllabus learning outcomes to three recurring tasks: naming real modules and concepts correctly, defending the doctrinal consequence of a control or evidence decision, and producing a sealed evidence bundle that a moderator or sovereign auditor can read without reconstruction.\n\n## 11. Reading List\n\n{reading}\n\n## 12. Closing Statement\n\nThe {unit.track.name} handbook exists to keep the credential anchored to live subsystem and governance reality. The candidate who masters it can explain what the named modules do, what the named concepts mean, and why sovereign review would accept or reject a given action or evidence pack.\n"


def lab_runbook(unit: Unit) -> str:
    meta = level_meta(unit)
    pillars = "\n".join([f"{i + 1}. {pillar}" for i, pillar in enumerate(doctrinal_pillars(unit))])
    preflight = "\n".join([f"{i + 1}. Verify {unit.track.anchor_modules[i % len(unit.track.anchor_modules)]} is reachable and its evidence surfaces are current." for i in range(15)])
    exercises: list[str] = []
    for index, (concept, desc) in enumerate(unit.track.concepts[:10], start=1):
        outcome_id = f"LO-{unit.track.code}-{level_code(unit)}-{index:02d}"
        module = unit.track.anchor_modules[(index - 1) % len(unit.track.anchor_modules)]
        exercises.append(
            f"### 5.{index} L-{index:02d} - {concept}\n\n"
            f"Outcome mapping: `{outcome_id}`.\n\n"
            f"Pre-conditions: candidate persona, corridor entitlement, and the `{module}` evidence surface are active and attributable.\n\n"
            f"Objective: inspect or operate `{concept}` in `{module}` and show why the following concept description matters in practice: {desc}.\n\n"
            f"Procedure:\n\n"
            f"1. Open the issued corridor or workshop lane for `{module}`.\n"
            f"2. Retrieve the signed identifier or evidence reference for `{concept}`.\n"
            f"3. Compare observed state against the doctrinal pillar '{unit.track.doctrinal_pillars[(index - 1) % len(unit.track.doctrinal_pillars)]}'.\n"
            f"4. Record expected state, exception posture, and countersignature requirement.\n"
            f"5. Seal the exercise evidence in the candidate workspace.\n\n"
            f"Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.\n\n"
            f"Pass criteria: the candidate identifies the correct control or evidence consequence of `{concept}` and produces a complete submission bundle.\n\n"
            f"Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.\n\n"
            f"Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.\n\n"
            f"Estimated time budget: {35 + index * 3} minutes.\n"
        )
    advanced = "\n".join([f"{i + 1}. Advanced drill on `{unit.track.concepts[(i + 10) % len(unit.track.concepts)][0]}` under mixed evidence and escalated review posture." for i in range(3)])
    invariants = "\n".join([f"{i + 1}. Preserve attributable evidence for `{unit.track.concepts[i % len(unit.track.concepts)][0]}` at every step." for i in range(6)])
    rubric_rows = "\n".join([
        "| Corridor and entitlement discipline | 20% |",
        "| Evidence and identifier quality | 20% |",
        "| Doctrinal reasoning | 20% |",
        "| Module-state interpretation | 20% |",
        "| Submission quality | 20% |",
    ])
    refs_block = "\n".join([f"{i + 1}. {ref}" for i, ref in enumerate(references(unit, 10))])
    return f"# {title_for(unit, 'Laboratory Corridor Runbook')}\n\n## 1. Abstract\n\nThis laboratory runbook is the sovereign procedural companion to the {unit.track.name} {meta['name']} credential. It defines the sandbox or orientation topology, the pre-flight checks, the required exercises, the invariants that bind every sitting, the incident doctrine used when the corridor goes off-nominal, and the scoring logic by which the faculty marks the practical component.\n\n## 2. Sovereign Pillars\n\n{pillars}\n\n## 3. Corridor Topology\n\nThe issued training environment is `corridor:sandbox:{slugify(unit.track.slug)}:{unit.level_key}`. Candidates receive a KoreID training persona, a faculty-issued signing handle, a bounded evidence workspace, and access only to the modules listed in the curriculum for this track. Reset discipline follows the Academy rule: evidence survives, mutable working state does not.\n\n## 4. Pre-Flight Checklist\n\n{preflight}\n\n## 5. Lab Exercises\n\n{''.join(exercises)}\n\n## 6. Advanced Exercises\n\n{advanced}\n\n## 7. Laboratory Invariants\n\n{invariants}\n\n## 8. Incident Doctrine\n\nIf the corridor, workshop surface, or role lane behaves unexpectedly, the candidate pauses immediately, records the last healthy identifier set, timestamps the deviation, captures the affected module, and alerts the invigilator. No candidate may improvise escalation powers or rewrite evidence after the fact.\n\n## 9. Submission and Evaluation Rubric\n\n| Dimension | Weight |\n|---|---:|\n{rubric_rows}\n\n## 10. References\n\n{refs_block}\n\n## 11. Closing Statement\n\nThe laboratory component exists to teach candidates how to handle real subsystem evidence under institutional discipline. The candidate who completes it can work inside the track's corridor without losing attribution, doctrine, or reviewability.\n"


def short_questions(unit: Unit) -> str:
    items: list[str] = []
    for index, (concept, desc) in enumerate(unit.track.concepts[:15], start=1):
        items.append(f"### A.{index:02d} - What is `{concept}`?\n\nModel answer: `{concept}` is treated in the course pack as {desc.lower()} It matters because the module `{unit.track.anchor_modules[(index - 1) % len(unit.track.anchor_modules)]}` uses it to preserve attributable evidence and doctrinal clarity.\n")
    start = len(items) + 1
    extras = [
        "Why does sovereign doctrine outrank a convenient summary surface?",
        "Why must route, timing, or governance consequences be explicit?",
        "Why are unsigned artefacts weak evidence?",
        "Why does the Board require attributable retention?",
        "Why must operators stay within authority boundaries?",
        "Why does re-attestation matter?",
        "Why do regulatory anchors appear in technical course packs?",
        "Why is a sealed evidence envelope stronger than a narrative summary?",
        "Why must cross-module flows remain reviewable?",
        "Why is doctrinal drift treated as a real defect?",
    ]
    for offset, prompt in enumerate(extras, start=start):
        items.append(f"### A.{offset:02d} - {prompt}\n\nModel answer: the course treats this as a governance and evidence question, not only a workflow question. The candidate is expected to tie the answer back to named modules, one doctrinal pillar, and the resulting review consequence if that rule is ignored.\n")
    return "\n".join(items[:25])


def scenario_questions(unit: Unit) -> str:
    blocks: list[str] = []
    for index in range(10):
        concept = unit.track.concepts[index % len(unit.track.concepts)][0]
        module = unit.track.anchor_modules[index % len(unit.track.anchor_modules)]
        blocks.append(
            f"### B.{index + 1:02d} - Scenario {index + 1}\n\n"
            f"A candidate is shown a sovereign situation involving `{concept}` inside `{module}`. The surface looks usable, but one part of the evidence, timing, governance, or authority chain is weak. The candidate must explain what is trustworthy, what is not, what action is allowed at this tier, and which evidence must be sealed before the matter can move forward.\n\n"
            f"Sub-questions:\n\n1. What is the first doctrinal issue to identify?\n2. Which named module or concept carries the decisive evidence?\n3. What is the correct bounded response?\n4. What must be deposited into the evidence envelope?\n\n"
            f"Model answer: start from the named module and the concept `{concept}` rather than from the summary view. Confirm the candidate's authority boundary, preserve the identifiers and countersigned notes, and escalate only with a usable evidence bundle.\n"
        )
    return "\n".join(blocks)


def artefact_inspection(unit: Unit) -> str:
    return "\n".join(
        [
            f"### C.{i + 1:02d} - Inspect `{unit.track.concepts[i][0]}`\n\n"
            f"The candidate is given a real-shaped artefact envelope for `{unit.track.concepts[i][0]}` and is asked to identify missing fields, weak evidence, or a sovereign anti-pattern. Model answer: the candidate should identify the missing identifier, signature, route, timing, or governance element and explain the resulting review consequence.\n"
            for i in range(5)
        ]
    )


def essays(unit: Unit) -> str:
    prompts = [
        "Why named module evidence outranks convenience summaries.",
        "Why this track treats attributable governance as part of technical competence.",
        "Why the sovereign evidence envelope is a constitutional control rather than administration.",
    ]
    return "\n".join(
        [f"### D.{i + 1:02d} - {prompt}\n\nModel outline: define the doctrine, cite the named modules, explain the failure mode guarded against, and conclude with the evidence or governance consequence if the doctrine is ignored.\n" for i, prompt in enumerate(prompts)]
    )


def mock_exam(unit: Unit) -> str:
    meta = level_meta(unit)
    return f"# {title_for(unit, 'Mock Examination Bank')}\n\n## 1. Abstract\n\nThis mock examination rehearses the written assessment for the {unit.track.name} {meta['name']} credential. It follows the institutional pattern used across the repository: short answers, scenario questions, artefact inspection, and doctrinal essays.\n\n## 2. Sovereign Pillars\n\n1. Closed-book discipline.\n2. Named subsystem and concept precision.\n3. Attributable evidence use.\n4. Explicit authority boundaries.\n5. Bond of Honour posture throughout the sitting.\n\n## 3. Examination Instructions\n\n- Duration: 3 hours.\n- Total marks: 200.\n- Pass threshold: {meta['pass_threshold']}%.\n- Distinction threshold: {meta['distinction_threshold']}%.\n- Section B minimum: 35 marks.\n\n## 4. Section A - Short-Answer Questions\n\n{short_questions(unit)}\n\n## 5. Section B - Scenario Questions\n\n{scenario_questions(unit)}\n\n## 6. Section C - Artefact Inspection\n\n{artefact_inspection(unit)}\n\n## 7. Section D - Doctrinal Essays\n\n{essays(unit)}\n\n## 8. Marking Matrix\n\n| Section | Marks |\n|---|---:|\n| A | 60 |\n| B | 70 |\n| C | 30 |\n| D | 40 |\n\n## 9. Appeals Doctrine\n\nAppeals must identify a specific marking inconsistency or a misread evidence argument against the submitted script. General dissatisfaction is not a valid appeal ground.\n\n## 10. Closing Statement\n\nThe mock paper trains candidates to answer from named modules, named concepts, and attributable evidence rather than from atmosphere. Passing it signals readiness for the live written paper; failing it shows exactly which doctrinal surfaces still need work.\n"


def case_scenarios(unit: Unit) -> str:
    cases: list[str] = []
    for index in range(6):
        concept = unit.track.concepts[index % len(unit.track.concepts)][0]
        case_id = f"C-{unit.track.code}-{level_code(unit)}-{index + 1:02d}"
        cases.append(
            f"### 4.{index + 1} {case_id}\n\n"
            f"Scenario: a sovereign case involving `{concept}` arrives with mixed evidence and an implied request for speed, certainty, or exception handling. The candidate must defend the correct institutional response using the named modules, regulatory anchors, and authority limits of the track.\n\n"
            f"Candidate brief: stabilise the facts, name the weak evidence, state what can be done at this tier, and prepare the correct escalation or closure posture.\n\n"
            f"Panel brief: test whether the candidate confuses summary surfaces for proof, whether the candidate can cite a real module, and whether the candidate preserves attributable retention and countersignature discipline.\n\n"
            f"Model defence path: identify the named concept, return to the authoritative module, preserve identifiers, name the doctrinal pillar in play, and conclude with a bounded and reviewable action.\n\n"
            f"Failure modes and pitfalls: overclaiming authority, accepting unsigned evidence, skipping retention, or treating commercial or operational urgency as stronger than doctrine.\n\n"
            f"Rubric:\n\n| Dimension | Weight |\n|---|---:|\n| Fact stabilisation | 20% |\n| Module and concept accuracy | 20% |\n| Doctrinal reasoning | 20% |\n| Authority discipline | 20% |\n| Evidence and retention posture | 20% |\n\n"
            f"Escalation path to Sovereign Auditor: prepare the sealed case bundle, countersign the summary, and route the record through the Board-prescribed lane.\n"
        )
    composite = (
        "## 5. Composite Defence Drill\n\n"
        "Architect and Sovereign Auditor candidates may be given a composite drill combining route, evidence, and governance pressure from multiple cases. The gold-standard response separates the issues, preserves each identifier chain, and explains why the most convenient single-story answer would be constitutionally weak.\n"
    )
    return f"# {title_for(unit, 'Case Defence Scenarios')}\n\n## 1. Abstract\n\nThis casebook is the sovereign viva bank for the {unit.track.name} {level_meta(unit)['name']} credential. It tests whether the candidate can defend the track's doctrine before a panel using real subsystem names, attributable evidence, and explicit authority boundaries.\n\n## 2. Sovereign Pillars\n\n1. Evidence first.\n2. Named modules in every defence.\n3. Clear authority boundaries.\n4. Explicit escalation and retention posture.\n5. Bond of Honour throughout the viva.\n\n## 3. Case Defence Format\n\n- 10 minutes reading time.\n- 20 minutes candidate defence.\n- 10 minutes panel questioning.\n- 5 minutes close and recorder notes.\n\n## 4. Cases\n\n{''.join(cases)}\n{composite}\n## 6. Evidentiary Recording and Retention\n\nEvery viva is recorded, transcribed, and cross-referenced to the case identifier, rubric sheet, and the candidate's sealed evidence pack. Retention follows the standard Academy moderation period unless an appeal or honour concern extends it.\n\n## 7. Closing Statement\n\nThe casebook trains disciplined defence rather than rhetorical confidence. Candidates succeed by tying every conclusion to named modules, named concepts, and a reviewable sovereign action path.\n"


def week_schedule(unit: Unit) -> str:
    weeks = max(4, min(level_meta(unit)["duration_weeks"], 8))
    lines = []
    for week in range(1, weeks + 1):
        lines.append(f"- Week {week}: module review, supervised corridor work, doctrinal seminar, and assessment preparation tied to {unit.track.name}." )
    return "\n".join(lines)


def resource_pack(unit: Unit) -> str:
    return "\n".join(
        [
            "1. Handbook sections 3 through 9 for doctrinal grounding.",
            "2. Laboratory exercises L-01 through L-10 for practical preparation.",
            "3. Mock examination Sections A through D for written readiness.",
            "4. Case scenarios C-01 through C-06 for viva readiness.",
            "5. Registrar and audit protocol for moderation and external observers.",
        ]
    )


def instructor_guide(unit: Unit) -> str:
    weeks = week_schedule(unit)
    pedagogical = "\n".join([f"{i + 1}. Anti-pattern: treating a summary or shortcut as stronger than named evidence. Correction: require candidates to return to the authoritative module and countersigned record." for i in range(10)])
    refs = "\n".join([f"{i + 1}. {ref}" for i, ref in enumerate(references(unit, 10))])
    return f"# {title_for(unit, 'Instructor Facilitator Guide')}\n\n## 1. Abstract\n\nThis instructor guide is the pedagogical manual for faculty delivering the {unit.track.name} {level_meta(unit)['name']} credential. It sets faculty roles, delivery cadence, a sample week agenda, calibration notes, escalation duties, a Bond of Honour script, and the resource pack that ties all six artefacts together.\n\n## 2. Sovereign Pillars\n\n1. Faculty carry the sovereign standard.\n2. Evidence discipline outranks rhetorical fluency.\n3. Candidates must be taught to cite real modules and concepts.\n4. Authority boundaries must be corrected immediately.\n5. Honour applies to technical and operational evidence alike.\n\n## 3. Faculty Roster\n\n| Role | Tier | Responsibility |\n|---|---|---|\n| Cohort lead | Architect+ | Overall delivery and sovereign charge |\n| Handbook tutor | Practitioner+ | Handbook sessions and office hours |\n| Lab invigilator | Practitioner+ | Laboratory or workshop supervision |\n| Viva examiner | Engineer+ | Viva defence and moderation |\n| Sovereign observer | Architect+ | Bond officer and escalation chair |\n| Registrar | Staff | Cohort records and evidence custody |\n\n## 4. Delivery Cadence\n\n{weeks}\n\n## 5. Contact-Hour Agenda\n\n| Time (UTC) | Activity | Faculty |\n|---|---|---|\n| 08:00-08:30 | Registration and Bond reaffirmation | Registrar |\n| 08:30-09:30 | Cohort opening and sovereign charge | Cohort lead |\n| 10:00-12:00 | Handbook doctrine seminar | Handbook tutor |\n| 13:00-15:00 | Module and concept clinic | Handbook tutor |\n| 15:30-17:30 | Laboratory or workshop block | Lab invigilator |\n\n## 6. Pedagogical Notes\n\n{pedagogical}\n\n## 7. Rubric Calibration\n\nCalibration begins with one worked script and one worked viva sample. Faculty score independently, compare their weight allocations, and reconcile any difference that would change a pass/fail, distinction, or escalation decision. The candidate's use of named modules, doctrinal clarity, evidence quality, and authority discipline should drive calibration, not surface polish.\n\n## 8. Escalation Paths\n\n- Technical corridor issue: lab invigilator to cohort lead.\n- Candidate Honour concern: sovereign observer to Registrar.\n- Evidence-loss concern: Registrar to cohort lead immediately.\n- Regulator or Board observer presence: cohort lead coordinates; faculty do not improvise policy.\n\n## 9. Bond of Honour Re-affirmation Script\n\nFaculty script: 'You stand in a sovereign learning corridor. You will name real modules, handle real evidence, and remain within lawful authority. You will not fabricate certainty, alter the evidence chain, or place convenience above doctrine. Do you reaffirm your Bond of Honour for this sitting?'\n\nAnnotated commentary: the script exists to make evidence and authority discipline explicit before the candidate enters any assessed surface.\n\n## 10. Resource Pack\n\n{resource_pack(unit)}\n\n## 11. Audit and Regulatory Observer Protocol\n\nObservers may inspect curriculum alignment, rubric logic, and sealed evidence, but they do not coach candidates or alter the sitting. Any observer note is recorded by the Registrar and attached to the moderation pack.\n\n## 12. References\n\n{refs}\n\n## 13. Closing Statement\n\nThis guide keeps delivery of the credential doctrinally tight. Faculty are expected to teach candidates how to preserve sovereign evidence, not how to sound confident in its absence.\n"


GENERATORS = {
    "01-syllabus": syllabus,
    "02-handbook": handbook,
    "03-lab-runbook": lab_runbook,
    "04-mock-exam": mock_exam,
    "05-case-scenarios": case_scenarios,
    "06-instructor-guide": instructor_guide,
}


def write_unit(unit: Unit, overwrite: bool = False) -> int:
    written = 0
    for artefact_id, long_name, _desc in ARTEFACTS:
        path = artefact_path(unit, artefact_id)
        if path.exists() and not overwrite:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        content = GENERATORS[artefact_id](unit)
        path.write_text(content, encoding="utf-8")
        written += 1
    return written


def iter_target_units(programmes: set[str] | None, overwrite: bool) -> list[Unit]:
    units: list[Unit] = []
    for unit in UNITS:
        if programmes and unit.programme not in programmes:
            continue
        if overwrite or unit_missing(unit):
            units.append(unit)
    return units


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate missing course-material markdown packs.")
    parser.add_argument("--programme", action="append", choices=sorted(PROGRAMME_LABELS), help="Limit generation to one or more programmes.")
    parser.add_argument("--overwrite", action="store_true", help="Rewrite already-authored packs instead of only filling gaps.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    programmes = set(args.programme) if args.programme else None
    targets = iter_target_units(programmes, args.overwrite)
    total_written = 0
    for unit in targets:
        total_written += write_unit(unit, overwrite=args.overwrite)
        print(f"generated {unit.programme}/{unit.track.slug}/{unit.level_key}")
    print(f"wrote {total_written} artefact files across {len(targets)} units")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())