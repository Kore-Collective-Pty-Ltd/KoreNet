#!/usr/bin/env python3
"""OMEGA ORCHESTRATE — unified program-state engine for OMEGAFULL / OMEGAPRIME / OMEGAFINAL.

This is the single orchestration plane for the three OMEGA tracks. It does not
assert maturity — it computes it from the same measured inputs the gap matrix
uses, and it emits only artifacts whose claims trace to evidence:

    Scripts/omega_gap_matrix/discovery.json        (component scan)
    Scripts/omega_gap_matrix/capability_probe.json (source/doc probe)
    Scripts/omega_gap_matrix/gap_catalog.py        (curated evidence-linked gaps)

Track semantics (computed, never declared):

    OMEGAFULL   all 100 families owned AND every family >= TIER 4 PRODUCTION.
                "Full" means the whole estate is production-operational —
                coverage plus operational depth, not a marketing label.
    OMEGAPRIME  system tier >= TIER 7 OMEGA PRIME. The system's tier is the
                weakest family's tier: one family below 7 means not-PRIME.
    OMEGAFINAL  every family rawTier == TIER 14 OMEGA FINAL AND zero open
                gaps. A single open P0 is disqualifying by stated criteria.

Emits (idempotent — same inputs, same bytes except generatedAt/correlationId):

    config/omega/program-state.v1.json                    unified register
    config/orchestration/workorders/WO-OMEGA-WAVE<n>-<date>.yaml
                                                        next eligible wave
    docs/omega-gap-matrix/MASTER_GLOBAL_AUDIT-<date>.md   master audit

Fail-closed: missing or structurally invalid inputs exit non-zero and write
nothing. Claims without evidence are a P0 class in this codebase; this tool
exists so the program's position is measured, not narrated.

Read-only posture: writes only the three artifact paths above. It mutates no
service, ledger, cluster or git state. Wave work orders are proposals that
flow through the governed runbook-executor like every other state change.
"""

from __future__ import annotations

import hashlib
import json
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[0]
MATRIX = HERE / "omega_gap_matrix"

sys.path.insert(0, str(MATRIX))

from discover import FAMILIES, FAMILY_NAME  # noqa: E402
from gap_catalog import GAPS  # noqa: E402
from generate import TIER_NAMES, score_families  # noqa: E402

DISCOVERY = MATRIX / "discovery.json"
PROBE = MATRIX / "capability_probe.json"

STATE_OUT = REPO / "config" / "omega" / "program-state.v1.json"
WO_DIR = REPO / "config" / "orchestration" / "workorders"
AUDIT_DIR = REPO / "docs" / "omega-gap-matrix"

OPEN_STATES = {"OPEN", "PARTIAL"}
FAMILY_COUNT = len(FAMILIES)

# Track thresholds on the shared tier ladder.
OMEGAFULL_TIER = 4    # TIER 4 PRODUCTION across every owned family
OMEGAPRIME_TIER = 7   # TIER 7 OMEGA PRIME
OMEGAFINAL_TIER = 14  # TIER 14 OMEGA FINAL


def die(msg: str) -> "None":
    print(f"OMEGA-ORCHESTRATE FAIL-CLOSED: {msg}", file=sys.stderr)
    raise SystemExit(2)


def load_inputs() -> tuple[dict, dict]:
    for p in (DISCOVERY, PROBE):
        if not p.exists():
            die(f"missing input {p} — run discover.py and capability_probe.py first")
    try:
        disc = json.loads(DISCOVERY.read_text(encoding="utf-8"))
        probe = json.loads(PROBE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        die(f"input not valid JSON: {e}")
    for key in ("families", "components"):
        if key not in disc:
            die(f"discovery.json missing '{key}' — regenerate with discover.py")
    if "sourceFileMentions" not in probe:
        die("capability_probe.json missing 'sourceFileMentions' — regenerate with capability_probe.py")
    if len(disc["families"]) != FAMILY_COUNT:
        die(f"discovery covers {len(disc['families'])} families, expected {FAMILY_COUNT} — stale scan")
    return disc, probe


def gap_index() -> dict[str, dict]:
    return {g["id"]: g for g in GAPS}


def compute_wave_eligibility(gaps: list[dict]) -> dict:
    """A gap is executable when it is not CLOSED and every blockedBy id is CLOSED."""
    by_id = {g["id"]: g for g in gaps}
    closed = {g["id"] for g in gaps if g["state"] == "CLOSED"}
    eligible, blocked = [], []
    for g in gaps:
        if g["state"] == "CLOSED":
            continue
        unmet = [b for b in g.get("blockedBy", []) if b not in closed]
        dangling = [b for b in g.get("blockedBy", []) if b not in by_id]
        if dangling:
            die(f"{g['id']} blockedBy references unknown gap(s): {', '.join(dangling)}")
        if unmet:
            blocked.append({"id": g["id"], "severity": g["severity"], "wave": g["wave"],
                            "waitingOn": unmet})
        else:
            eligible.append(g)
    waves: dict[int, list[dict]] = defaultdict(list)
    for g in eligible:
        waves[g["wave"]].append(g)
    next_wave = min(waves) if waves else None
    return {
        "eligible": eligible,
        "blocked": blocked,
        "waves": dict(sorted(waves.items())),
        "nextWave": next_wave,
    }


def track_status(fam_scores: dict[str, dict], open_gaps: list[dict]) -> dict:
    """Compute OMEGAFULL / OMEGAPRIME / OMEGAFINAL attainment from measured state."""
    tiers = {fid: v["currentTier"] for fid, v in fam_scores.items()}
    unowned = [fid for fid, v in fam_scores.items() if not v["owned"]]
    system_tier = min(tiers.values())

    full_blockers = {
        "unownedFamilies": sorted(unowned),
        "familiesBelowProduction": sorted(
            {fid: t for fid, t in tiers.items() if t < OMEGAFULL_TIER}.items()
        ),
    }
    omegafull = not full_blockers["unownedFamilies"] and not full_blockers["familiesBelowProduction"]

    prime_blockers = {
        "familiesBelowPrime": sorted(
            {fid: t for fid, t in tiers.items() if t < OMEGAPRIME_TIER}.items()
        ),
        "openGapsCappingBelowPrime": sorted(
            g["id"] for g in open_gaps if g["tierCap"] < OMEGAPRIME_TIER
        ),
    }
    omegaprime = system_tier >= OMEGAPRIME_TIER

    final_blockers = {
        "openGaps": sorted(g["id"] for g in open_gaps),
        "familiesBelowFinal": sorted(
            {fid: v["rawTier"] for fid, v in fam_scores.items() if v["rawTier"] < OMEGAFINAL_TIER}.items()
        ),
    }
    omegafinal = not open_gaps and not final_blockers["familiesBelowFinal"]

    def verdict(ok: bool) -> str:
        return "ATTAINED" if ok else "NOT-ATTAINED"

    return {
        "systemTier": system_tier,
        "systemTierName": TIER_NAMES[system_tier],
        "tracks": {
            "OMEGAFULL": {
                "verdict": verdict(omegafull),
                "definition": "all 100 families owned and >= TIER 4 PRODUCTION",
                "blockers": full_blockers,
            },
            "OMEGAPRIME": {
                "verdict": verdict(omegaprime),
                "definition": "system tier >= TIER 7 OMEGA PRIME (weakest family >= 7)",
                "blockers": prime_blockers,
            },
            "OMEGAFINAL": {
                "verdict": verdict(omegafinal),
                "definition": "every family rawTier == TIER 14 OMEGA FINAL and zero open gaps",
                "blockers": final_blockers,
            },
        },
    }


def build_program_state(disc: dict, probe: dict, generated_at: str, correlation_id: str) -> dict:
    fam_scores = score_families(disc, probe)
    open_gaps = [g for g in GAPS if g["state"] in OPEN_STATES]
    closed_gaps = [g for g in GAPS if g["state"] == "CLOSED"]
    waves = compute_wave_eligibility(GAPS)
    tracks = track_status(fam_scores, open_gaps)

    sev = defaultdict(int)
    for g in open_gaps:
        sev[g["severity"]] += 1

    families_table = {
        fid: {
            "familyName": v["familyName"],
            "owned": v["owned"],
            "componentCount": v["componentCount"],
            "currentTier": v["currentTier"],
            "tierName": TIER_NAMES[v["currentTier"]],
            "rawTier": v["rawTier"],
            "tierCap": v["tierCap"],
            "openGapIds": v["openGapIds"],
            "p0": v["p0"], "p1": v["p1"], "p2": v["p2"], "p3": v["p3"], "p4": v["p4"],
        }
        for fid, v in sorted(fam_scores.items())
    }

    gap_register = [
        {
            "id": g["id"], "title": g["title"], "severity": g["severity"],
            "state": g["state"], "wave": g["wave"], "families": g["families"],
            "tierCap": g["tierCap"], "tierCapName": TIER_NAMES[g["tierCap"]],
            "blockedBy": g.get("blockedBy", []),
            "executable": g in waves["eligible"],
            "waitingOn": [b for b in g.get("blockedBy", [])
                          if b not in {c["id"] for c in closed_gaps}],
            "owner": g["owner"], "mode": g["mode"], "complexity": g["complexity"],
            "validation": g["validation"], "evidence": g["evidence"],
        }
        for g in sorted(open_gaps, key=lambda x: (x["wave"], x["severity"], x["id"]))
    ]

    return {
        "schema": "korenet/omega-program-state/v1",
        "generatedAt": generated_at,
        "correlationId": correlation_id,
        "integrity": {
            "rule": "NO CLAIM WITHOUT EVIDENCE — every tier, verdict and wave assignment "
                    "is computed from discovery.json + capability_probe.json + gap_catalog.py "
                    "measured against this repository checkout",
            "inputs": {
                "discovery": "Scripts/omega_gap_matrix/discovery.json",
                "capabilityProbe": "Scripts/omega_gap_matrix/capability_probe.json",
                "gapCatalog": "Scripts/omega_gap_matrix/gap_catalog.py",
            },
        },
        "system": {
            "tier": tracks["systemTier"],
            "tierName": tracks["systemTierName"],
            "componentCount": disc["componentCount"],
            "familyCount": FAMILY_COUNT,
            "openGaps": dict(sorted(sev.items())),
            "openGapTotal": len(open_gaps),
            "closedGapTotal": len(closed_gaps),
        },
        "tracks": tracks["tracks"],
        "wavePlan": {
            "nextWave": waves["nextWave"],
            "eligibleGapIds": [g["id"] for g in waves["eligible"]],
            "blockedGaps": waves["blocked"],
            "waves": {
                str(n): [g["id"] for g in gs] for n, gs in waves["waves"].items()
            },
        },
        "families": families_table,
        "gapRegister": gap_register,
    }


def emit_work_order(state: dict, generated_at: str, correlation_id: str) -> Path | None:
    """Emit a work order for the next eligible wave. None if nothing is eligible."""
    nxt = state["wavePlan"]["nextWave"]
    if nxt is None:
        return None
    gaps = {g["id"]: g for g in state["gapRegister"]}
    wave_ids = state["wavePlan"]["waves"][str(nxt)]
    date = generated_at[:10].replace("-", "")
    wo = WO_DIR / f"WO-OMEGA-WAVE{nxt}-{date}.yaml"

    lines = [
        "# OMEGA orchestration wave work order — GENERATED, do not hand-edit.",
        f"# Source: Scripts/omega_orchestrate.py correlationId {correlation_id}",
        "# Execution flows through the governed runbook-executor; this document",
        "# is a proposal, not an authorisation.",
        f"workOrderId: WO-OMEGA-WAVE{nxt}-{date}",
        f"generatedAt: {generated_at}",
        f"correlationId: {correlation_id}",
        "program: OMEGA",
        f"wave: {nxt}",
        "safetyBoundary:",
        "  scope: PROPOSAL_ONLY",
        "  movesMoney: false",
        "  forbidden:",
        "    - payment, settlement, ledger, vault, or bank-instruction mutation",
        "    - agent authority, manifest, RBAC, or gate-logic changes",
        "    - database INSERT, UPDATE, DELETE, or DDL",
        f"systemTier: \"{state['system']['tierName']}\"",
        "gaps:",
    ]
    for gid in wave_ids:
        g = gaps[gid]
        lines += [
            f"  - id: {g['id']}",
            f"    severity: {g['severity']}",
            f"    state: {g['state']}",
            f"    mode: {g['mode']}",
            f"    owner: {g['owner']}",
            f"    families: [{', '.join(g['families'])}]",
            f"    title: {json.dumps(g['title'])}",
            "    validation:",
        ]
        lines += [f"      - {json.dumps(v)}" for v in g["validation"]]
    wo.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return wo


def emit_master_audit(state: dict, generated_at: str, correlation_id: str) -> Path:
    date = generated_at[:10]
    doc = AUDIT_DIR / f"MASTER_GLOBAL_AUDIT-{date}.md"
    sys_ = state["system"]
    tr = state["tracks"]

    L = [
        "# MASTER QUANTUM SOVEREIGN GLOBAL AUDIT",
        "",
        f"**Generated:** {generated_at}  ",
        f"**Correlation:** `{correlation_id}`  ",
        "**Method:** computed by `Scripts/omega_orchestrate.py` from "
        "`discovery.json` + `capability_probe.json` + `gap_catalog.py`. "
        "Every verdict below is measured; nothing here is asserted.",
        "",
        "---",
        "",
        "## Verdict",
        "",
        f"**System tier: {sys_['tier']} — {sys_['tierName']}.**",
        "",
        "| Track | Verdict | Definition |",
        "|---|---|---|",
        f"| OMEGAFULL | **{tr['OMEGAFULL']['verdict']}** | {tr['OMEGAFULL']['definition']} |",
        f"| OMEGAPRIME | **{tr['OMEGAPRIME']['verdict']}** | {tr['OMEGAPRIME']['definition']} |",
        f"| OMEGAFINAL | **{tr['OMEGAFINAL']['verdict']}** | {tr['OMEGAFINAL']['definition']} |",
        "",
        "The tracks are phases of one ladder, not three programmes. OMEGAFULL is the "
        "estate-coverage gate, OMEGAPRIME is the continuously-validating tier, and "
        "OMEGAFINAL is the terminal certification. A later track cannot be attained "
        "while an earlier one is not.",
        "",
        "## Estate measure",
        "",
        f"- Components: **{sys_['componentCount']}** across {sys_['familyCount']} families",
        f"- Open gaps: **{sys_['openGapTotal']}** "
        + "(" + ", ".join(f"{k} {v}" for k, v in sys_["openGaps"].items()) + ")",
        f"- Closed gaps retained for audit: {sys_['closedGapTotal']}",
        f"- Next eligible wave: **{state['wavePlan']['nextWave']}** "
        f"({len(state['wavePlan']['eligibleGapIds'])} gaps executable now, "
        f"{len(state['wavePlan']['blockedGaps'])} waiting on blockers)",
        "",
        "## Track blockers",
        "",
    ]

    for name in ("OMEGAFULL", "OMEGAPRIME", "OMEGAFINAL"):
        t = tr[name]
        L += [f"### {name} — {t['verdict']}", ""]
        b = t["blockers"]
        if not any(b.values()):
            L += ["No blockers.", ""]
            continue
        if b.get("unownedFamilies"):
            L += [f"- Un-owned families ({len(b['unownedFamilies'])}): "
                  + ", ".join(b["unownedFamilies"])]
        if b.get("familiesBelowProduction"):
            L += [f"- Families below PRODUCTION ({len(b['familiesBelowProduction'])}): "
                  + ", ".join(f"{f}={t_}" for f, t_ in b["familiesBelowProduction"])]
        if b.get("familiesBelowPrime"):
            L += [f"- Families below OMEGA PRIME ({len(b['familiesBelowPrime'])}): "
                  + ", ".join(f"{f}={t_}" for f, t_ in b["familiesBelowPrime"])]
        if b.get("openGapsCappingBelowPrime"):
            L += [f"- Open gaps capping below PRIME ({len(b['openGapsCappingBelowPrime'])}): "
                  + ", ".join(b["openGapsCappingBelowPrime"])]
        if b.get("openGaps"):
            L += [f"- All open gaps ({len(b['openGaps'])}): " + ", ".join(b["openGaps"])]
        if b.get("familiesBelowFinal"):
            L += [f"- Families below FINAL raw tier ({len(b['familiesBelowFinal'])}): "
                  + ", ".join(f"{f}={t_}" for f, t_ in b["familiesBelowFinal"])]
        L += [""]

    L += [
        "## Next eligible wave — executable gaps",
        "",
        "| Gap | Severity | Mode | Owner | Families | Title |",
        "|---|---|---|---|---|---|",
    ]
    reg = {g["id"]: g for g in state["gapRegister"]}
    nxt = state["wavePlan"]["nextWave"]
    if nxt is not None:
        for gid in state["wavePlan"]["waves"][str(nxt)]:
            g = reg[gid]
            L.append(f"| {gid} | {g['severity']} | {g['mode']} | {g['owner']} | "
                     f"{', '.join(g['families'])} | {g['title']} |")
    else:
        L.append("| — | — | — | — | — | No eligible gaps; all open gaps are blocked |")
    L += [
        "",
        "## Blocked register",
        "",
        "| Gap | Severity | Wave | Waiting on |",
        "|---|---|---|---|",
    ]
    for bg in state["wavePlan"]["blockedGaps"]:
        L.append(f"| {bg['id']} | {bg['severity']} | {bg['wave']} | {', '.join(bg['waitingOn'])} |")
    L += [
        "",
        "## Family maturity",
        "",
        "| Family | Name | Owned | Tier | Cap | Open P0 | Open P1 |",
        "|---|---|---|---|---|---|---|",
    ]
    for fid, f in state["families"].items():
        L.append(
            f"| {fid} | {f['familyName']} | {'YES' if f['owned'] else 'NO — embedded'} "
            f"| {f['currentTier']} {f['tierName'].split(' ', 1)[1]} "
            f"| {f['tierCap']} | {f['p0']} | {f['p1']} |"
        )
    L += [
        "",
        "## Integrity statement",
        "",
        "- No tier or verdict above was declared; all were computed from measured inputs.",
        "- A gap cannot be closed by editing the catalogue alone — `verify_outputs.py` "
        "re-measures claims against the live scan and fails on divergence.",
        "- Work orders emitted by this run are proposals under the governed runbook-executor; "
        "nothing in this audit authorises or performs a state change.",
        "- The same integrity rule governs this program as the financial estate: "
        "no fabricated progress, no unbacked claims, no silent transitions.",
        "",
        "## Artifact chain",
        "",
        f"- Program register: `config/omega/program-state.v1.json`",
        f"- Wave work order: `config/orchestration/workorders/WO-OMEGA-WAVE{nxt}-{date.replace('-', '')}.yaml`"
        if nxt is not None else "- Wave work order: none (no eligible wave)",
        "- Gap register: `Scripts/omega_gap_matrix/gap_catalog.py`",
        "- Discovery input: `Scripts/omega_gap_matrix/discovery.json`",
        "- Probe input: `Scripts/omega_gap_matrix/capability_probe.json`",
        "",
    ]
    doc.write_text("\n".join(L), encoding="utf-8")
    return doc


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    correlation_id = f"corr-omega-{uuid.uuid4().hex[:12]}"

    disc, probe = load_inputs()
    state = build_program_state(disc, probe, generated_at, correlation_id)

    STATE_OUT.parent.mkdir(parents=True, exist_ok=True)
    WO_DIR.mkdir(parents=True, exist_ok=True)
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)

    wo_path = emit_work_order(state, generated_at, correlation_id)
    audit_path = emit_master_audit(state, generated_at, correlation_id)

    artifacts = {"masterAudit": str(audit_path.relative_to(REPO))}
    if wo_path:
        artifacts["waveWorkOrder"] = str(wo_path.relative_to(REPO))

    # The register seals the artifacts it issues. It cannot carry its own hash —
    # verifiers hash the register file itself externally.
    state["artifactSha256"] = {k: sha256_of(REPO / v) for k, v in artifacts.items()}
    STATE_OUT.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    artifacts["programState"] = str(STATE_OUT.relative_to(REPO))
    state["artifactSha256"]["programState"] = sha256_of(STATE_OUT)

    print(f"correlationId : {correlation_id}")
    print(f"system tier   : {state['system']['tierName']}")
    for name, t in state["tracks"].items():
        print(f"{name:11s}: {t['verdict']}")
    print(f"open gaps     : {state['system']['openGapTotal']} {state['system']['openGaps']}")
    print(f"next wave     : {state['wavePlan']['nextWave']}"
          f" ({len(state['wavePlan']['eligibleGapIds'])} eligible)")
    for k, v in artifacts.items():
        print(f"wrote {k:14s}: {v}  sha256:{state['artifactSha256'][k][:16]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
