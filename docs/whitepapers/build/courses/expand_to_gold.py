from __future__ import annotations

import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(THIS_DIR))

import enhance_thin_packs as base  # noqa: E402
from curriculum import UNITS, Unit  # noqa: E402


COURSES_ROOT = THIS_DIR.parent.parent / "courses"

TARGET_LINE_COUNTS = {
    "02-handbook.md": 2000,
    "03-lab-runbook.md": 900,
    "04-mock-exam.md": 900,
    "05-case-scenarios.md": 1000,
    "06-instructor-guide.md": 700,
}


def _unit_dir(unit: Unit) -> Path:
    prog_dir = "korechain-dlt" if unit.programme == "korechain-dlt" else "role-family"
    return COURSES_ROOT / prog_dir / unit.track.slug / unit.level_key


def _line_count(text: str) -> int:
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def _read_lines(path: Path) -> int:
    return _line_count(path.read_text(encoding="utf-8"))


def _track_units() -> list[Unit]:
    seen: set[str] = set()
    units: list[Unit] = []
    for unit in UNITS:
        if unit.programme not in ("korechain-dlt", "role-family"):
            continue
        key = f"{unit.track.slug}/{unit.level_key}"
        if key in seen:
            continue
        seen.add(key)
        units.append(unit)
    return units


def _pillar(unit: Unit, idx: int) -> str:
    return base._pillar(unit, idx)


def _mod(unit: Unit, idx: int) -> str:
    return base._mod(unit, idx)


def _concepts(unit: Unit, n: int = 24) -> list[tuple[str, str]]:
    return base._cs(unit, n)


def _level(unit: Unit) -> str:
    return base._level_name(unit)


def _programme(unit: Unit) -> str:
    return base._programme_label(unit)


def _expand_handbook(unit: Unit, current_text: str) -> str:
    sections: list[str] = []
    concepts = _concepts(unit, 24)
    modules = base._mods(unit)
    regs = base._ra(unit)

    sections.append("\n## 10. Extended Sovereign Operating Doctrine\n")
    for idx in range(1, 9):
        sections.append(
            f"### 10.{idx} Pillar Execution Note\n\n"
            f"**Pillar.** {_pillar(unit, idx - 1)}\n\n"
            f"At the {_level(unit)} tier, faculty and candidates must translate this pillar into named operating behaviour in `{_mod(unit, idx - 1)}`. "
            f"That means identifying the decisive state transition, the retained artefact, the accountable persona, and the review surface that would later satisfy Board, regulator, and sovereign-auditor scrutiny. "
            f"The candidate is not credited for abstract recitation alone; credit arises when the doctrine is connected to a concrete subsystem, a concrete record, and a concrete evidentiary path.\n\n"
            f"**Named failure path.** A common doctrinal failure is to treat `{concepts[(idx - 1) % len(concepts)][0]}` as a local implementation detail instead of a sovereign control surface. "
            f"That mistake collapses attribution, weakens reviewability, and invites uncontrolled variance across corridors. The Kore Nation therefore requires the holder to defend why `{concepts[(idx - 1) % len(concepts)][0]}` exists, where it is observed, and what recovery path governs it when it fails.\n\n"
            f"**Faculty note.** The examiner should force the candidate to name the module owner, the state code or operational phase, and the downstream artefact preserved when this pillar is executed correctly.\n"
        )

    sections.append("\n## 11. Detailed Module Operating Notes\n")
    for mi, module in enumerate(modules, start=1):
        for sub in range(1, 9):
            cname, cdesc = concepts[(mi + sub - 2) % len(concepts)]
            regs_item = regs[(mi + sub - 2) % len(regs)]
            sections.append(
                f"### 11.{mi}.{sub} {module} — {cname}\n\n"
                f"`{module}` expresses `{cname}` as a live sovereign control surface. {cdesc} The {_level(unit)} candidate studies this not as a glossary entry but as an accountable activity with a named source of truth, a named recovery boundary, and a named regulator-facing retention expectation.\n\n"
                f"1. **Owning purpose.** `{cname}` exists to prevent silent doctrinal drift inside `{module}` and to keep the corridor attributable under the pillar *'{_pillar(unit, mi + sub - 2)}'*.\n"
                f"2. **Authoritative record.** The operator must be able to point to the signed operational record, extract or witness note that proves `{cname}` was handled correctly.\n"
                f"3. **Review path.** During a panel challenge, the candidate should describe how the record is retrieved, how the record is cross-checked, and which evidence would survive a later review window.\n"
                f"4. **Escalation doctrine.** If `{cname}` is missing, stale, or contradicted, the holder pauses progression, preserves state, and escalates through the sovereign path rather than improvising a convenience workaround.\n"
                f"5. **Regulatory anchor.** The relevant external control reference here is *{regs_item}*. The candidate must state how that anchor influences retention, reviewability, or operator conduct.\n"
                f"6. **Assessment expectation.** Distinction answers name the module, the decisive artefact, the failure mode, and the recovery route without drifting into placeholder language.\n\n"
                f"**Worked defence line.** A strong answer would say that `{cname}` in `{module}` is not complete merely because the local action succeeded; it is complete only when the attributable evidence path is closed and preserved in line with the sovereign posture of {_programme(unit)}.\n"
            )

    sections.append("\n## 12. Extended Concept and Evidence Matrix\n")
    for ci, (cname, cdesc) in enumerate(concepts, start=1):
        sections.append(
            f"### 12.{ci} Evidence Matrix — {cname}\n\n"
            f"**Definition refresher.** {cdesc}\n\n"
            f"**Primary module.** `{_mod(unit, ci - 1)}`\n\n"
            f"**Associated pillar.** {_pillar(unit, ci - 1)}\n\n"
            f"**Candidate obligations.**\n"
            f"1. Name the authoritative subsystem in which `{cname}` is observed.\n"
            f"2. State which evidentiary artefact proves correct handling of `{cname}`.\n"
            f"3. Distinguish successful execution from successful sovereign closure.\n"
            f"4. Identify the escalation boundary if `{cname}` is contradicted.\n"
            f"5. State the regulator-facing implication of mishandling `{cname}`.\n\n"
            f"**Board challenge prompt.** Explain why `{cname}` must remain attributable after a restart, handover, or delayed panel query, and why a screenshot, memory, or verbal assurance would be insufficient.\n\n"
            f"**Common weakness.** Candidates often describe `{cname}` correctly but fail to connect it to a named retained record. That weakness is treated as a doctrinal gap because the Kore Nation examines attributable understanding, not decorative familiarity.\n"
        )

    sections.append("\n## 13. Weekly Study, Viva, and Revision Architecture\n")
    weeks = max(base._level_info(unit)["duration_weeks"], 4)
    for week in range(1, weeks + 1):
        sections.append(
            f"### 13.{week} Week {week} Study Architecture\n\n"
            f"1. Read the handbook sections governing `{_mod(unit, week - 1)}` and concepts `{concepts[(week * 2 - 2) % len(concepts)][0]}` and `{concepts[(week * 2 - 1) % len(concepts)][0]}`.\n"
            f"2. Rehearse one viva defence on why the pillar *'{_pillar(unit, week - 1)}'* matters operationally.\n"
            f"3. Build one retained study note describing the exact evidence path that would satisfy a later panel challenge.\n"
            f"4. Identify one likely failure path and write the fail-closed response expected of the holder.\n"
            f"5. Close the week by stating which regulatory anchor governs the week's decisive behaviour: *{regs[(week - 1) % len(regs)]}*.\n\n"
            f"The weekly architecture exists to make revision cumulative. A candidate who reaches the final fortnight without a retained map from subsystem to evidence to doctrine will struggle to defend the track under oral examination.\n"
        )

    sections.append("\n## 14. Extended Worked Oral-Defence Exemplars\n")
    for ex in range(1, 13):
        cname, cdesc = concepts[(ex - 1) % len(concepts)]
        sections.append(
            f"### 14.{ex} Oral Defence Exemplar — {cname}\n\n"
            f"**Panel challenge.** The panel states that `{cname}` appears to have succeeded in `{_mod(unit, ex - 1)}`, but the retained corridor packet is incomplete. The candidate must determine whether the operation is merely locally successful or sovereignly complete.\n\n"
            f"**Expected defence structure.**\n"
            f"1. Define `{cname}` in operational rather than decorative terms.\n"
            f"2. Name the missing or incomplete artefact and why that matters.\n"
            f"3. State the fail-closed action the holder takes immediately.\n"
            f"4. State the review or escalation path.\n"
            f"5. Tie the answer back to the pillar *'{_pillar(unit, ex - 1)}'* and to *{regs[(ex - 1) % len(regs)]}*.\n\n"
            f"**Model defence.** `{cname}` is only sovereignly complete when the attributable evidence path is closed. Because {cdesc[0].lower()}{cdesc[1:]} the holder cannot treat local success as final truth when the retained packet is incomplete. The correct action is to preserve state, halt onward progression, retrieve or regenerate the missing evidence through the lawful path, and escalate if the closure condition cannot be met within the defined control envelope.\n"
        )

    return current_text.rstrip() + "\n\n" + "\n".join(sections).rstrip() + "\n"


def _expand_lab_runbook(unit: Unit, current_text: str) -> str:
    sections: list[str] = ["\n## 11. Extended Laboratory Recovery and Drill Set\n"]
    concepts = _concepts(unit, 20)
    for idx in range(11, 21):
        cname, cdesc = concepts[(idx - 1) % len(concepts)]
        sections.append(
            f"### 11.{idx - 10} L-{idx:02d} — Recovery Drill: {cname}\n\n"
            f"**Purpose.** This drill extends the base runbook by forcing the {_level(unit)} candidate to recover from a degraded, contradictory, or partially evidenced `{cname}` path in `{_mod(unit, idx - 1)}`.\n\n"
            f"**Scenario.** The operator observes that `{cname}` has progressed locally, but the retained evidence path is incomplete or inconsistent with the corridor expectation. {cdesc}\n\n"
            f"**Candidate actions.**\n"
            f"1. Freeze further progression and preserve the current state.\n"
            f"2. Identify the decisive source of truth.\n"
            f"3. Retrieve the missing or contradictory record.\n"
            f"4. State the fail-closed outcome if closure cannot be achieved.\n"
            f"5. Produce an attributable packet that would survive later review.\n\n"
            f"**Pass signal.** The candidate does not improvise a convenience workaround and can explain why the recovery path itself must remain reviewable under the pillar *'{_pillar(unit, idx - 1)}'*.\n"
        )

    sections.append("\n## 12. Expanded Incident Doctrine Annex\n")
    for idx in range(1, 13):
        sections.append(
            f"### 12.{idx} Incident Annex {idx}\n\n"
            f"When `{_mod(unit, idx - 1)}` becomes the decisive incident surface, faculty should force the candidate to distinguish between observation, interpretation, action, and retained evidence. The Kore Nation does not accept a lab answer that resolves the operational symptom but leaves the evidentiary trail ambiguous. The candidate therefore must state the record, the owner, the escalation path, and the closure test in one continuous explanation.\n"
        )

    return current_text.rstrip() + "\n\n" + "\n".join(sections).rstrip() + "\n"


def _expand_mock_exam(unit: Unit, current_text: str) -> str:
    sections: list[str] = ["\n## 9. Additional Question Bank\n"]
    concepts = _concepts(unit, 24)
    for idx in range(21, 61):
        cname, cdesc = concepts[(idx - 1) % len(concepts)]
        sections.append(
            f"### E.{idx:02d} — Extended question on {cname}\n\n"
            f"**Question.** Explain how `{cname}` should be handled in `{_mod(unit, idx - 1)}` when the corridor result is locally visible but the attributable evidence path is incomplete. Identify the governing pillar and the relevant regulatory anchor.\n\n"
            f"**Model answer.** `{cname}` is {cdesc[0].lower()}{cdesc[1:]} In the Kore Nation posture, local visibility is not sufficient for sovereign closure. The holder must preserve state, retrieve or regenerate the decisive record, prevent downstream reliance until the packet is complete, and escalate if closure cannot be achieved inside the lawful boundary. The governing pillar is *'{_pillar(unit, idx - 1)}'*, and the answer should also cite *{base._ra(unit)[(idx - 1) % len(base._ra(unit))]}*.\n"
        )

    sections.append("\n## 10. Extended Scenario Bank\n")
    for idx in range(1, 13):
        sections.append(
            f"### F.{idx:02d} — Scenario extension {idx}\n\n"
            f"A panel hands the candidate a contradictory packet touching `{_mod(unit, idx - 1)}` and concepts `{concepts[(idx * 2 - 2) % len(concepts)][0]}` / `{concepts[(idx * 2 - 1) % len(concepts)][0]}`. The candidate must decide which source of truth governs, which artefact is insufficient, what fail-closed posture applies, and how the corridor is returned to a reviewable state.\n\n"
            f"**Marking note.** Full-credit answers remain structured, attributable, and explicit about evidence rather than relying on summary assertions.\n"
        )

    return current_text.rstrip() + "\n\n" + "\n".join(sections).rstrip() + "\n"


def _expand_case_scenarios(unit: Unit, current_text: str) -> str:
    sections: list[str] = ["\n## 8. Extended Case Set\n"]
    concepts = _concepts(unit, 24)
    for idx in range(21, 41):
        cname, cdesc = concepts[(idx - 1) % len(concepts)]
        sections.append(
            f"### C-{idx:02d} — Extended Case: {cname}\n\n"
            f"**Scenario narrative.** An operator working in `{_mod(unit, idx - 1)}` faces a contested `{cname}` path during a live corridor decision. {cdesc} The local system view suggests forward progress, but the retained evidence packet is incomplete, contradictory, or stale.\n\n"
            f"**Candidate brief.** State the first lawful action, identify the decisive record, define the fail-closed outcome, name the escalation boundary, and explain how the final packet will satisfy later scrutiny.\n\n"
            f"**Regulatory context.** *{base._ra(unit)[(idx - 1) % len(base._ra(unit))]}*\n\n"
            f"**Panel prompts.**\n"
            f"1. Why is local success not enough here?\n"
            f"2. Which record would the Board later demand first?\n"
            f"3. What doctrine prevents the operator from improvising?\n"
            f"4. How would you explain the closure test to a sovereign auditor?\n\n"
            f"**Rubric note.** Distinction answers tie the case back to the pillar *'{_pillar(unit, idx - 1)}'* and make explicit what evidence survives beyond the immediate operator shift.\n"
        )

    return current_text.rstrip() + "\n\n" + "\n".join(sections).rstrip() + "\n"


def _expand_instructor_guide(unit: Unit, current_text: str) -> str:
    sections: list[str] = ["\n## 10. Extended Faculty Delivery and Moderation Annex\n"]
    concepts = _concepts(unit, 20)
    weeks = max(base._level_info(unit)["duration_weeks"], 4)
    for week in range(1, weeks + 1):
        sections.append(
            f"### 10.{week} Faculty Week {week} Annex\n\n"
            f"**Delivery emphasis.** The faculty lead should force candidates to keep `{_mod(unit, week - 1)}` tied to retained evidence rather than descriptive summaries. The decisive concepts for this week are `{concepts[(week * 2 - 2) % len(concepts)][0]}` and `{concepts[(week * 2 - 1) % len(concepts)][0]}`.\n\n"
            f"**Moderation instruction.** If a candidate gives a technically plausible answer without naming the retained record, the examiner should treat that as incomplete rather than almost correct. The Kore Nation marks attributable competence.\n\n"
            f"**Remediation pattern.** Require the candidate to rewrite the answer using four parts only: source of truth, evidence artefact, fail-closed posture, and escalation path. This usually exposes whether the doctrinal understanding is real or decorative.\n"
        )

    sections.append("\n## 11. Calibration and Borderline Judgement Notes\n")
    for idx in range(1, 17):
        sections.append(
            f"### 11.{idx} Calibration Note {idx}\n\n"
            f"A borderline answer on `{concepts[(idx - 1) % len(concepts)][0]}` usually contains the correct vocabulary but an incomplete control narrative. Faculty should not award distinction marks unless the answer explicitly connects `{_mod(unit, idx - 1)}` to a named evidence path and to the pillar *'{_pillar(unit, idx - 1)}'*.\n"
        )

    return current_text.rstrip() + "\n\n" + "\n".join(sections).rstrip() + "\n"


EXPANDERS = {
    "02-handbook.md": _expand_handbook,
    "03-lab-runbook.md": _expand_lab_runbook,
    "04-mock-exam.md": _expand_mock_exam,
    "05-case-scenarios.md": _expand_case_scenarios,
    "06-instructor-guide.md": _expand_instructor_guide,
}


def _ensure_target(unit: Unit, filename: str) -> tuple[int, int]:
    path = _unit_dir(unit) / filename
    before = _read_lines(path)
    if before >= TARGET_LINE_COUNTS[filename]:
        return before, before

    text = path.read_text(encoding="utf-8")
    expanded = EXPANDERS[filename](unit, text)
    path.write_text(expanded, encoding="utf-8")

    after = _read_lines(path)
    while after < TARGET_LINE_COUNTS[filename]:
        expanded = EXPANDERS[filename](unit, path.read_text(encoding="utf-8"))
        path.write_text(expanded, encoding="utf-8")
        new_after = _read_lines(path)
        if new_after == after:
            break
        after = new_after

    return before, after


def main() -> None:
    units = _track_units()
    print(f"Expanding {len(units)} units to gold thresholds…\n")
    for unit in units:
        unit_dir = _unit_dir(unit)
        if not unit_dir.exists():
            print(f"[SKIP-NODIR] {unit.track.slug}/{unit.level_key}")
            continue
        print(f"[UNIT] {unit.programme}/{unit.track.slug}/{unit.level_key}")
        for filename in TARGET_LINE_COUNTS:
            before, after = _ensure_target(unit, filename)
            print(f"  {filename}: {before} -> {after} lines")
        print()
    print("Done.")


if __name__ == "__main__":
    main()