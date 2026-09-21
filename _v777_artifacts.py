"""Emit the gated-convergence runbook proposal (b) and multi-version decision
list (c) from the v777 convergence plan. Propose-only artifacts; converge nothing.
"""
import json
import sys
from datetime import datetime, timezone

CONV = sys.argv[1]
RB_OUT = sys.argv[2]
MV_OUT = sys.argv[3]
now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

conv = json.load(open(CONV, encoding="utf-8"))
repos = conv["repos"]
gated = [r for r in repos if r["action"] == "HOLD_RUNBOOK"]
multiv = [r for r in repos if r["action"] == "HOLD_HUMAN"]


def q(s):
    return '"' + str(s).replace('"', "'") + '"'


# ---- (b) runbook proposal YAML ----
rb = []
rb.append("# RB-KRN-SPLIT-BRAIN-CONVERGE-001 — gated split-brain convergence PROPOSAL")
rb.append("# ---------------------------------------------------------------------------")
rb.append("# Reviewable governance ARTIFACT. Registration-only / DRAFT / disabled.")
rb.append("# Proposes converging GATED financial/security split-brain services onto a")
rb.append("# single, HUMAN-CHOSEN good digest tagged 777. It converges NOTHING and moves")
rb.append("# NO funds. Every convergence step is a redeploy = Tier-2 state change and stays")
rb.append("# behind the runbook gate (confirmation phrase + PNR preflight + signed envelope).")
rb.append("")
rb.append("runbookId: RB-KRN-SPLIT-BRAIN-CONVERGE-001")
rb.append('version: "0.1.0"')
rb.append("status: DRAFT")
rb.append("registrationOnly: true")
rb.append("disabledForExecution: true")
rb.append("movesMoney: false")
rb.append("deploys: true            # redeploy of gated services -> Tier-2 gated")
rb.append("mode: FAIL_CLOSED")
rb.append(f"generatedUtc: {now}")
rb.append(f"authoredBy: {q('Benjii Prime (agent) — proposal only, no execution')}")
rb.append("")
rb.append("gate:")
rb.append("  requires:")
rb.append("    - human_chosen_good_digest_per_repo   # agent must NOT guess")
rb.append("    - runbook_registered_and_enabled")
rb.append("    - rs256_signed_approval_envelope")
rb.append("    - pnr_preflight_armed_and_killswitch_clear")
rb.append('    - exact_phrase: "CONFIRM RUNBOOK EXECUTION: RB-KRN-SPLIT-BRAIN-CONVERGE-001"')
rb.append("  note: >-")
rb.append("    For each target the operator supplies goodDigest. The executor pins the")
rb.append("    deployment to that digest, tags it 777, and rolls out. No autonomous digest")
rb.append("    selection; no convergence onto a 7.7.7 / shared-stub digest.")
rb.append("")
rb.append(f"targets:   # {len(gated)} gated split-brain repos (candidate digests only; pick one)")
for r in sorted(gated, key=lambda x: x["repo"]):
    rb.append(f"  - repo: {r['repo']}")
    rb.append(f"    category: {r['category']}")
    rb.append(f"    deploys: {json.dumps(r['deploys'])}")
    rb.append(f"    declaredTags: {json.dumps(r['declaredTags'])}")
    rb.append("    candidateDigests:   # tag(s)@pods:shortDigest — operator selects goodDigest")
    for d in r["liveDigests"]:
        rb.append(f"      - {q(d)}")
    rb.append("    goodDigest: PENDING_OPERATOR_INPUT")
rb.append("")
rb.append("verdict: >-")
rb.append("  Until an operator supplies goodDigest per target and passes the gate, every")
rb.append("  gated split-brain stays as-is. This file authorises and converges nothing.")
open(RB_OUT, "w", encoding="utf-8", newline="\n").write("\n".join(rb) + "\n")

# ---- (c) multi-version decision list YAML ----
mv = []
mv.append("# v777 multi-version split-brain DECISION LIST (operator picks the winner)")
mv.append("# ---------------------------------------------------------------------------")
mv.append("# NON-gated repos running >1 genuine version. The agent will NOT pick a winner")
mv.append("# (accuracy-first). For each repo set 'chosenTag' to the version that should win;")
mv.append("# convergence (retag 777 + rollout) then follows as a separate reviewed step.")
mv.append(f"generatedUtc: {now}")
mv.append(f"count: {len(multiv)}")
mv.append("repos:")
for r in sorted(multiv, key=lambda x: x["repo"]):
    mv.append(f"  - repo: {r['repo']}")
    mv.append(f"    deploys: {json.dumps(r['deploys'])}")
    mv.append(f"    declaredTags: {json.dumps(r['declaredTags'])}")
    mv.append("    liveVersions:   # tag(s)@pods:shortDigest")
    for d in r["liveDigests"]:
        mv.append(f"      - {q(d)}")
    mv.append("    chosenTag: PENDING_OPERATOR_INPUT")
open(MV_OUT, "w", encoding="utf-8", newline="\n").write("\n".join(mv) + "\n")

print(f"(b) gated runbook proposal : {len(gated)} targets -> {RB_OUT}")
print(f"(c) multi-version list     : {len(multiv)} repos   -> {MV_OUT}")
