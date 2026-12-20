#!/usr/bin/env python3
"""OMEGA CONVERGENCE — reconcile the OMEGAPRIME mission registry with the
OMEGAFULL / OMEGAPRIME / OMEGAFINAL program tracks.

W015 deliverable. Reads the measured program register emitted by
``Scripts/omega_orchestrate.py`` and the live omegaprime mission registry,
then emits a convergence register and a narrative audit. Every verdict is
computed — nothing is declared:

    CONVERGED     all registry missions COMPLETED AND every track ATTAINED
    NOT-CONVERGED otherwise, with the blocking set enumerated

Fail-closed: a missing/invalid program-state exits non-zero and writes
nothing. An unreachable mission registry is recorded honestly as
``registryReachable: false`` and forces NOT-CONVERGED — a convergence claim
without registry evidence is not a convergence claim.

Read-only posture: writes only the two artifact paths below. No service,
ledger, cluster or git mutation.

    config/omega/convergence.v1.json
    docs/omega-gap-matrix/OMEGAFINAL_CONVERGENCE-<date>.md
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[0]
STATE_IN = REPO / "config" / "omega" / "program-state.v1.json"
STATE_OUT = REPO / "config" / "omega" / "convergence.v1.json"
AUDIT_DIR = REPO / "docs" / "omega-gap-matrix"
MISSION_PREFIX = "OMP-W"
MISSION_COUNT = 16


def die(msg: str) -> "None":
    print(f"omega_convergence: FATAL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def load_program_state(path: Path) -> dict:
    if not path.is_file():
        die(f"program state missing: {path} (run Scripts/omega_orchestrate.py first)")
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        die(f"program state unreadable: {exc}")
    if state.get("schema") != "korenet/omega-program-state/v1":
        die(f"unexpected program-state schema: {state.get('schema')}")
    for key in ("tracks", "wavePlan", "system"):
        if key not in state:
            die(f"program state missing '{key}'")
    return state


def fetch_missions(api_base: str, timeout: float = 10.0) -> list[dict]:
    """Read the OMEGAPRIME mission registry. Raises on transport failure."""
    url = api_base.rstrip("/") + "/api/v1/missions?programId=OMEGAPRIME"
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    missions = data.get("missions", data if isinstance(data, list) else [])
    return [m for m in missions if str(m.get("missionId", "")).startswith(MISSION_PREFIX)]


def load_missions_file(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    missions = data.get("missions", data if isinstance(data, list) else [])
    return [m for m in missions if str(m.get("missionId", "")).startswith(MISSION_PREFIX)]


def mission_section(missions: list[dict], reachable: bool) -> dict:
    by_id = {m.get("missionId"): m for m in missions}
    expected = [f"{MISSION_PREFIX}{i:03d}" for i in range(1, MISSION_COUNT + 1)]
    rows = []
    for mid in expected:
        m = by_id.get(mid)
        rows.append(
            {
                "missionId": mid,
                "present": m is not None,
                "name": (m or {}).get("missionName"),
                "status": (m or {}).get("executionStatus"),
                "completed": bool(m) and m.get("executionStatus") == "COMPLETED",
            }
        )
    completed = sum(1 for r in rows if r["completed"])
    return {
        "registryReachable": reachable,
        "expectedMissions": MISSION_COUNT,
        "observedMissions": len(rows),
        "completedMissions": completed,
        "allCompleted": reachable and completed == MISSION_COUNT,
        "missions": rows,
    }


def build_convergence(state: dict, missions: list[dict] | None, api_base: str | None) -> dict:
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if missions is not None:
        msec = mission_section(missions, reachable=True)
        registry_evidence = {"source": "api", "apiBase": api_base}
    else:
        msec = mission_section([], reachable=False)
        registry_evidence = {"source": "none", "apiBase": api_base}

    tracks = {}
    for name, t in state["tracks"].items():
        tracks[name] = {
            "verdict": t.get("verdict"),
            "converged": t.get("verdict") == "ATTAINED",
            "definition": t.get("definition"),
        }
    tracks_converged = all(t["converged"] for t in tracks.values())

    wp = state.get("wavePlan", {})
    open_total = state.get("system", {}).get("openGapTotal")

    converged = bool(msec["allCompleted"] and tracks_converged)
    blockers = []
    if not msec["allCompleted"]:
        blockers.append(
            f"mission registry: {msec['completedMissions']}/{msec['expectedMissions']} "
            "missions COMPLETED"
        )
    for name, t in tracks.items():
        if not t["converged"]:
            blockers.append(f"track {name}: {t['verdict']}")
    if not blockers:
        blockers.append("no blockers — all missions complete and all tracks attained")

    return {
        "schema": "korenet/omega-convergence/v1",
        "generatedAt": generated_at,
        "correlationId": state.get("correlationId"),
        "programStateRef": "config/omega/program-state.v1.json",
        "registryEvidence": registry_evidence,
        "missionProgram": msec,
        "tracks": tracks,
        "remainingWork": {
            "openGapTotal": open_total,
            "nextWave": wp.get("nextWave"),
            "eligibleGapCount": len(wp.get("eligibleGapIds", [])),
            "blockedGapCount": len(wp.get("blockedGaps", [])),
        },
        "convergence": {
            "verdict": "CONVERGED" if converged else "NOT-CONVERGED",
            "criteria": (
                "all OMP-W001..W016 missions COMPLETED AND "
                "OMEGAFULL + OMEGAPRIME + OMEGAFINAL all ATTAINED"
            ),
            "blockers": blockers,
        },
    }


def emit_audit(conv: dict, state: dict, path: Path) -> None:
    c = conv["convergence"]
    m = conv["missionProgram"]
    L = [
        "# OMEGAFINAL / OMEGAFULL CONVERGENCE — GENERATED, do not hand-edit",
        "",
        f"- Generated: `{conv['generatedAt']}`",
        f"- Program register correlation: `{conv.get('correlationId')}`",
        f"- Verdict: **{c['verdict']}**",
        "",
        "## Criteria",
        "",
        f"- {c['criteria']}",
        "",
        "## Mission registry (OMEGAPRIME program)",
        "",
        f"- Registry reachable: `{m['registryReachable']}`",
        f"- Missions completed: **{m['completedMissions']}/{m['expectedMissions']}**",
        "",
        "| Mission | Status |",
        "|---|---|",
    ]
    for row in m["missions"]:
        L.append(f"| {row['missionId']} | {row['status'] or 'MISSING'} |")
    L += [
        "",
        "## Track verdicts (computed by omega_orchestrate)",
        "",
        "| Track | Verdict | Converged |",
        "|---|---|---|",
    ]
    for name, t in conv["tracks"].items():
        L.append(f"| {name} | {t['verdict']} | {'yes' if t['converged'] else 'no'} |")
    rw = conv["remainingWork"]
    L += [
        "",
        "## Remaining work",
        "",
        f"- Open gaps: **{rw['openGapTotal']}**",
        f"- Next eligible wave: **{rw['nextWave']}** "
        f"({rw['eligibleGapCount']} executable, {rw['blockedGapCount']} blocked)",
        "",
        "## Blockers",
        "",
    ]
    L += [f"- {b}" for b in c["blockers"]]
    L += [
        "",
        "---",
        "*Computed by `Scripts/omega_convergence.py` from "
        "`config/omega/program-state.v1.json` and the omegaprime mission "
        "registry. No claim without evidence.*",
        "",
    ]
    path.write_text("\n".join(L), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--api", default="http://localhost:18081",
                    help="omegaprime API base (default: port-forward)")
    ap.add_argument("--missions-file", type=Path, default=None,
                    help="offline missions JSON instead of API")
    ap.add_argument("--state", type=Path, default=STATE_IN,
                    help="program-state.v1.json path")
    ap.add_argument("--no-registry", action="store_true",
                    help="skip registry fetch (forces NOT-CONVERGED)")
    args = ap.parse_args()

    state = load_program_state(args.state)

    missions = None
    api_base = None
    if args.missions_file:
        missions = load_missions_file(args.missions_file)
        api_base = f"file:{args.missions_file}"
    elif not args.no_registry:
        api_base = args.api
        try:
            missions = fetch_missions(args.api)
        except Exception as exc:
            print(f"omega_convergence: registry unreachable ({exc}); "
                  "recording NOT-CONVERGED", file=sys.stderr)

    conv = build_convergence(state, missions, api_base)

    STATE_OUT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    STATE_OUT.write_text(json.dumps(conv, indent=2) + "\n", encoding="utf-8")
    audit = AUDIT_DIR / f"OMEGAFINAL_CONVERGENCE-{datetime.now(timezone.utc):%Y-%m-%d}.md"
    emit_audit(conv, state, audit)

    print(f"correlationId : {conv.get('correlationId')}")
    print(f"verdict       : {conv['convergence']['verdict']}")
    print(f"missions      : {conv['missionProgram']['completedMissions']}/"
          f"{conv['missionProgram']['expectedMissions']} COMPLETED "
          f"(reachable={conv['missionProgram']['registryReachable']})")
    for name, t in conv["tracks"].items():
        print(f"  {name}: {t['verdict']}")
    print(f"wrote convergence : {STATE_OUT.relative_to(REPO)}")
    print(f"wrote audit       : {audit.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
