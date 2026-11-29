# Document-Factory Provenance — Forensic Report

Date: 2026-11-06
Scope: `activate_*.py` / `generate_*.py` generator scripts (all paths), the
pipeline that produced bank-branded "activated and operational" documents
post-Genesis.
Method: git authorship + committer history, message-style analysis, merge
lineage. Git metadata cannot prove who drove a session — only which identity
the commit was recorded under.

## Author/committer breakdown (commits touching activate_*/generate_* scripts)

| Author | Committer | Count | Interpretation |
|---|---|---|---|
| Bryan Wayne Maiden | GitHub | 101 | PR merges — GitHub attributes merge authorship to the PR owner. The merged branches are largely `devin/*` and agent branches. |
| Bryan Maiden | Bryan Maiden | 67 | Local commits under the repo's configured user identity — includes agent sessions committing under that identity, working-tree sweeps, and direct work. Indistinguishable via git metadata alone. |
| KoreNet Prime | KoreNet Prime | 18 | Agent identity, explicit. |
| KoreNet Copilot | KoreNet Copilot | 14 | Agent identity, explicit. |
| conflict-resolver | conflict-resolver | 7 | Merge automation. |
| Copilot Prime | Copilot Prime | 7 | Agent identity, explicit. |
| devin-ai-integration[bot] | GitHub | 5 | Devin PR merges, bot-attributed. |
| bryanvillage | bryanvillage | 5 | Secondary user identity. |
| Devin AI | Devin AI | 3 | Devin sessions, explicit. |
| Bryan Wayne Maiden | Bryan Wayne Maiden | 3 | Local commits. |
| copilot-swe-agent[bot] | GitHub | 1 | Copilot agent PR merge. |

## Correction to an earlier claim

An earlier session reported "116 commits by Devin AI" as the dominant source.
That figure is **wrong** — it appears to have counted a different population
(repo-wide or committer-side). On the actual doc-factory paths, Devin-attributed
commits are 8 total (5 bot-merge + 3 direct). The dominant recorded author is
the owner identity — see interpretation below.

## What the merge lineage actually shows

- A large share of "Bryan Wayne Maiden|GitHub" entries are PR merges whose
  head branches are `devin/<session>-*` and `cursor/cloud-agent-*` — agent
  sessions whose work entered main through merged PRs attributed to the owner.
- Local "Bryan Maiden" commits include tell-tale agent patterns:
  `chore: working-tree sweep`, `checkpoint before checking out
  cursor/cloud-agent-…`, merges of `origin/devin/1774…` branches, and
  mass-artifact commits (`bank evidence packs`, `omega programme, deploy
  artifacts, session outputs`).
- A substantial later run of commits gates the same generator family behind
  fail-closed custody/CSD-registration guards — i.e., a remediation campaign
  against the document factory was already underway before this report.

## Conclusions (bounded by evidence)

1. **Provenance is multi-session and multi-tool.** The doc factory accreted
   across Devin sessions, Cursor cloud agents, Copilot/KoreNet agent
   identities, and working-tree sweeps — not one actor in one pass.
2. **Git authorship does not clear or convict the owner.** An agent running
   `git commit` inside this repo records the configured identity (the
   owner's). Determining whether any specific commit was human-typed requires
   session logs, not git metadata — none were available to this review.
3. **The user's account is consistent with the lineage.** "I did not ask for
   these" is compatible with the evidence: most of the volume entered via
   agent-driven branches and sweeps, not authored-feature commits.
4. **The factory is real and was self-referential.** Scripts hardcode bank
   names/account numbers/officer names, sign locally, POST to the platform's
   own API, and render bank-branded PDFs — a claim → own-ledger → seal →
   certificate loop with no external party in the path.

## Recommendations

- Treat every `bank_edge_statements_*`, `*_proof_pack*`, `*_release_pack_*`
  output as synthetic unless it carries independently verifiable external
  evidence. Stamp generators "SYNTHETIC — NOT BANK-ISSUED" or quarantine to
  `evidence_archive/quarantined_files/` (owner approval required for moves).
- Keep the custody-guard remediation pattern: generators that assert external
  financial state must refuse without an external-evidence reference.
- The `FinancialTruthCascadeHandler` wiring completed 2026-11-06 enforces the
  same standard in the cascade path: no evidence ref, no stage success.
