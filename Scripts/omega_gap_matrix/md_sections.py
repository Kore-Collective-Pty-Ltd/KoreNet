#!/usr/bin/env python3
"""OMEGA GAP MATRIX — markdown renderers.

Every domain document is rendered from the same catalogue, so a number cannot
disagree between two artifacts. Domain narrative that is not derivable from the
catalogue is authored here and cites its evidence inline.
"""

from __future__ import annotations

from pathlib import Path


def render_all(**ctx):
    g = _Ctx(**ctx)
    g.exec_summary()
    g.family_matrix()
    g.application_matrix()
    g.critical_path()
    g.parallel_workstreams()
    g.p0_p1()
    g.domain_docs()
    g.acceptance_tests()
    g.implementation_prompts()
    g.readme_index()


class _Ctx:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    # -- helpers ----------------------------------------------------------
    def gaps_for(
        self, families: set[str], extra_ids: set[str] | None = None
    ) -> list[dict]:
        out = [x for x in self.GAPS if families & set(x["families"])]
        if extra_ids:
            have = {x["id"] for x in out}
            out += [
                x for x in self.GAPS if x["id"] in extra_ids and x["id"] not in have
            ]
        order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3, "P4": 4}
        return sorted(out, key=lambda x: (order[x["severity"]], x["wave"], x["id"]))

    def sev_table(self, gaps: list[dict]) -> str:
        rows = [
            "| Gap | Severity | State | Wave | Mode | Closable by |",
            "|---|---|---|---|---|---|",
        ]
        for x in gaps:
            rows.append(
                f"| {x['id']} — {x['title']} | **{x['severity']}** | {x['state']} | "
                f"{x['wave']} | {x['mode']} | {x['owner']} |"
            )
        return "\n".join(rows)

    def domain_doc(
        self,
        filename: str,
        title: str,
        subtitle: str,
        families: set[str],
        narrative: str,
        extra_ids: set[str] | None = None,
    ) -> None:
        gaps = self.gaps_for(families, extra_ids)
        parts = [
            self.header(title, subtitle),
            narrative.strip(),
            "",
            "## Gap summary",
            "",
            self.sev_table(gaps),
            "",
            "## Detail",
            "",
        ]
        parts += [self.gap_block(x) for x in gaps]
        if not gaps:
            parts.append(
                "_No catalogued gap maps to this domain. That is a scope statement, "
                "not an assurance: absence of a catalogued gap is not evidence of correctness._"
            )
        self.w(filename, "\n".join(parts))

    # -- 01 ---------------------------------------------------------------
    def exec_summary(self):
        t, fs = self.TIER_NAMES, self.fam_scores
        tot = self.totals
        owned = sum(1 for v in fs.values() if v["owned"])
        rows = [
            "| Family | Current tier | Target | Gap to OmegaFinal | P0 | P1 | P2 | P3 | "
            "Parallelizable | Blocked by | Critical dependency | Implementation status |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for fid, name, _ in self.FAMILIES:
            v = fs[fid]
            blocked = sorted(
                {
                    b
                    for gid in v["openGapIds"]
                    for b in next(x for x in self.GAPS if x["id"] == gid)["blockedBy"]
                }
            )
            waves = sorted(
                {
                    next(x for x in self.GAPS if x["id"] == gid)["wave"]
                    for gid in v["openGapIds"]
                }
            )
            par = (
                "YES"
                if len(waves) <= 1
                else f"PARTIAL (waves {min(waves)}-{max(waves)})" if waves else "YES"
            )
            crit = v["openGapIds"][0] if v["openGapIds"] else "-"
            impl = (
                "UNOWNED — capability embedded elsewhere"
                if not v["owned"]
                else (
                    "BLOCKED"
                    if v["p0"]
                    else "IN PROGRESS" if v["p1"] else "STRUCTURAL WORK ONLY"
                )
            )
            rows.append(
                f"| {fid} {name} | {v['currentTier']} {t[v['currentTier']].split(' ',2)[-1]} | "
                f"14 OMEGA FINAL | {v['gapToOmegaFinal']} | {v['p0']} | {v['p1']} | {v['p2']} | "
                f"{v['p3']} | {par} | {', '.join(blocked) or '-'} | {crit} | {impl} |"
            )

        top_block = [x for x in self.open_gaps if x["severity"] == "P0"][:10]
        quick = [x for x in self.open_gaps if x["complexity"] == "LOW"][:10]
        by_tier: dict[int, list[str]] = {}
        for v in fs.values():
            by_tier.setdefault(v["currentTier"], []).append(v["familyName"])

        body = f"""{self.header("01 — OMEGA EXECUTIVE SUMMARY",
                    "KORE NATION / KORENET / L.I.F.E. — complete brownfield application, family, tier and deployment gap assessment")}
## Verdict

**System tier: {self.system_tier} — {t[self.system_tier]}.**

The system tier is the **weakest family**, not an average. Averaging would hide the exact failures
that matter, which is the specific thing this assessment was asked not to do. The distribution
behind that single number is:

| Tier | Families | Comment |
|---|---|---|
{chr(10).join(f"| {k} {t[k]} | {len(v)} | " + ("includes all 17 families with no owning component" if k == 0 else "") + " |" for k, v in sorted(by_tier.items()))}

So the honest reading is not "the system is at DISCOVERY". It is: **a real, substantially built
platform contains {len(by_tier.get(0, []))} families that have not cleared FOUNDATION, and the
system can only be as strong as those.**

**OMEGA FINAL is not achievable today.** {len(self.p0)} P0 and {len(self.p1)} P1 gaps are open.
By the stated acceptance criteria a single unresolved P0 is disqualifying.

The most important finding is not any individual defect. It is that **the estate's reporting
surface has repeatedly asserted outcomes it did not have evidence for** — fabricated health
responses on 50 workloads, self-asserted reconciliation flags, fabricated proof artifacts,
fabricated write endpoints, and self-generated licences attributed to third parties. Substantial
remediation has already landed against this class. The remaining exposure is that the *reporting*
of remediation is itself the thing most likely to be overstated, which is why every claim in this
assessment carries its evidence.

## What is genuinely strong

This is a large, real system. It is not a shell.

- **{tot['components']} first-party components** discovered across {owned} of 100 families, with
  {tot['statusCounts'].get('COMPLETE', 0)} carrying source, tests, a deployment artifact and a CI
  reference simultaneously.
- **Fail-closed engineering is the house style where it has been applied.** The custody guard,
  the bank-acknowledgement guard, the sovereign-override gate, the FNB edge 503, the Investec
  readiness 503 and the Standard Bank rail gates all refuse rather than fabricate. These are
  correct and should be the template for everything else.
- **The governance gate chain is real.** PNR preflight, an RS256 approval envelope bound to a
  parameter hash and a single-use nonce, an exact confirmation phrase, and a kill switch. It has
  been observed rejecting correctly.
- **Several severe defects have already been closed**, and this assessment verified the closures
  rather than assuming them — for example the Genesis S13/S14/S15 executors now inject
  `IGenesisLedgerEvidence` and emit honest markers such as `not_applicable_one_directional_mirror`
  instead of hardcoded `true` (verified {self.GENERATED[:10]}).

## Structural measurements

| Measure | Value |
|---|---|
| Components discovered | {tot['components']} |
| Deployable (deployment artifact exists) | {tot['deployable']} ({round(100*tot['deployable']/tot['components'])}%) |
| Referenced in a CI workflow | {tot['inCi']} ({round(100*tot['inCi']/tot['components'])}%) |
| Carrying any test evidence | {tot['withTests']} ({round(100*tot['withTests']/tot['components'])}%) |
| Carrying a README | {tot['withReadme']} ({round(100*tot['withReadme']/tot['components'])}%) |
| Duplicate name groups | {tot['duplicateGroups']} |
| Packaging (chart / manifest directories) | {tot['statusCounts'].get('PACKAGING', 0)} |
| Build manifest but no source (UNKNOWN) | {tot['statusCounts'].get('UNKNOWN', 0)} |
| Families with no owning component | {len(tot['unownedFamilies'])} of 100 |
| Open gaps | {len(self.open_gaps)} (P0 {self.sev_counts.get('P0',0)}, P1 {self.sev_counts.get('P1',0)}, P2 {self.sev_counts.get('P2',0)}, P3 {self.sev_counts.get('P3',0)}, P4 {self.sev_counts.get('P4',0)}) |
| Closed gaps retained for audit | {len(self.closed_gaps)} |

No family is absent. The {tot['unownedFamilies']} families with no owning component all have
source-code references — UETR alone appears in 4,047 source files. They are **un-owned, not
missing**, which is a different and more tractable problem. All 17 families assessed under
G-P2-001 now carry a recorded ownership decision (gap_catalog.FAMILY_OWNERSHIP).

## Family register

{chr(10).join(rows)}

## TOP 10 BLOCKERS

{chr(10).join(f"{i}. **{x['id']}** — {x['title']}" for i, x in enumerate(top_block, 1))}

## TOP 10 QUICK WINS

Low-complexity items that measurably move the assessment.

{chr(10).join(f"{i}. **{x['id']}** ({x['severity']}, {x['owner']}) — {x['title']}" for i, x in enumerate(quick, 1))}

## TOP 10 ARCHITECTURAL RISKS

1. Two conflicting deployment control planes (ArgoCD umbrella vs ~103 stray Helm releases) manage the same services — G-P1-003.
2. The ArgoCD `targetRevision` is a pinned commit, so merged chart fixes do not deploy — G-P1-003.
3. Ingress hostname ownership resolves to the oldest claimant, silently — G-P1-006.
4. A wildcard `*.korenet.cloud` ingress answers undefined hosts with a healthy document — G-P1-006.
5. Payment state is fragmented across six divergent stores with no canonical owner — G-P0-009.
6. {tot['unownedFamilies']} substantial capabilities have no owning component — G-P2-001 (ownership decisions recorded for all 17 assessed families).
7. {tot['duplicateGroups']} duplicate component-name groups create ambiguous ownership — G-P1-012.
8. `korenet-api` is a single point of failure hosting PNR, fleet governance and most financial controllers.
9. The runbook executor's registry is hardcoded, so every new runbook costs an image rebuild — G-P1-004.
10. Common.Fabric sources are not valid UTF-8, so any bulk transform risks silent corruption — G-P2-005.

## TOP 10 SECURITY RISKS

1. Production JWT signing secret in plaintext pod specs — G-P0-002.
2. 79 controllers with class-level `[AllowAnonymous]`, including bank and ledger surfaces — G-P0-001.
3. Tenant credential packs downloaded 74 times by 73 external IPs — G-P0-014.
4. Leaked ops token still live under three unrotated key names — G-P0-013.
5. No reachable issuing CA: certificates cannot be issued or revoked — G-P0-011.
6. No Key Vault audit logging on any of 21 vaults — G-P0-012.
7. Private keys in pushed git history, unrotated — G-P0-015.
8. A shared authentication identity holds Key Vault write at vault scope — G-P1-017.
9. `.b64` wrapping bypasses every key-material ignore pattern — G-P0-015.
10. `korenet-client-mtls` is a cross-namespace trust bundle: one certificate reaches 39 ingresses — G-P0-011.

## TOP 10 FINANCIAL RISKS

1. Nostro balances are seeded placeholders flagged as reconciled — G-P0-006.
2. No statement table exists, so nothing has ever been reconciled against a bank — G-P0-007.
3. Internal vault balances of USD 3.77 quadrillion sit alongside bank state — G-P0-008.
4. `settlement.payment` and `settlement.bank_ack` have never been written — G-P0-005.
5. Inbound JP Morgan callbacks are acknowledged and discarded — G-P0-004.
6. Vault reservation is absent from the direct ISO 20022 dispatch paths — G-P1-001.
7. Only one bank rail (Standard Bank H2H) has genuine credentials — G-P0-010.
8. Fabricated write endpoints assert payment, card issuance and trade execution — G-P0-016.
9. Financial CronJobs double-fire across namespaces, and one reports success unconditionally — G-P1-002.
10. Roughly 433 fabricated proof artifacts name real people, banks and account numbers — G-P0-017.

## TOP 10 DATA RISKS

1. 40 percent of payment UETRs exist in exactly one of four stores — G-P0-009.
2. `is_reconciled` is self-asserted everywhere — G-P0-006, G-P0-007.
3. Nostro account numbers duplicate 7-9 times, each carrying the full balance, so sums double-count — G-P0-006.
4. `ledger_fabric.py` holds money in an in-memory dict using floats — G-P0-009.
5. CRM is an independent database with one narrow push linkage — G-P2-010.
6. No exercised restore for any critical store — G-P1-014.
7. No event replay proof on the settlement path — G-P1-015.
8. Fabricated BICs reached the authoritative `ops.bank_profile` table (now corrected) — G-P0-019.
9. Microsoft Fabric has a lakehouse but zero pipelines — G-P1-009.
10. Common.Fabric source encoding corruption risks silent data loss during any bulk edit — G-P2-005.

## TOP 10 EXTERNAL DEPENDENCIES

{chr(10).join(f"{i}. **{d['name']}** ({d['type']}) — {d['status']}. {d['capability']}." for i, d in enumerate(self.EXTERNAL_DEPENDENCIES[:10], 1))}

## TOP 10 ITEMS PREVENTING OMEGA FINAL

1. {len(self.p0)} open P0 gaps. Any one is disqualifying.
2. No reconciliation is possible: there is no statement store — G-P0-007.
3. No single source of truth for payment state — G-P0-009.
4. Uncontrolled authorization surface on 79 controllers — G-P0-001.
5. Production signing secret readable from pod specs — G-P0-002.
6. Health and SLA signals are fabricated on 50 workloads — G-P0-003.
7. Certificates cannot be issued or revoked — G-P0-011.
8. Secret access is unauditable — G-P0-012.
9. Disaster recovery has never been exercised — G-P1-014.
10. Agents assert governance they cannot support, corrupting the human decision input — G-P0-021.

## What this assessment did not do

- It did not verify runtime behaviour. Where a runtime fact is cited it is a previously recorded
  measurement, labelled as such with its date.
- It did not execute any runbook, arm any gate, or touch any financial state.
- It did not convert UNKNOWN into COMPLETE, CONFIGURED into CONNECTED, or CONNECTED into VERIFIED.
- It did not downgrade a gap to improve a score. The scoring model is published in
  `07_FAMILY_MATURITY_MATRIX.md` so the arithmetic can be checked.
"""
        self.w("01_OMEGA_EXECUTIVE_SUMMARY.md", body)

    # -- 07 ---------------------------------------------------------------
    def family_matrix(self):
        t, fs = self.TIER_NAMES, self.fam_scores
        rows = [
            "| Family | Owned | Comp | "
            + " | ".join(d[:4] for d in self.DIMENSIONS)
            + " | Raw | Cap | **Current** | Gap |",
            "|---|---|---|" + "---|" * len(self.DIMENSIONS) + "---|---|---|---|",
        ]
        for fid, name, _ in self.FAMILIES:
            v = fs[fid]
            rows.append(
                f"| {fid} {name} | {'Y' if v['owned'] else 'N'} | {v['componentCount']} | "
                + " | ".join(str(v["scores"][d]) for d in self.DIMENSIONS)
                + f" | {v['rawTier']} | {v['tierCap']} | **{v['currentTier']}** | {v['gapToOmegaFinal']} |"
            )

        by_tier = {}
        for v in fs.values():
            by_tier.setdefault(v["currentTier"], []).append(v["familyName"])

        body = (
            f"""{self.header("07 — FAMILY MATURITY MATRIX",
                   "Independent maturity calculation for each of the 100 families")}
## Scoring model (published so it can be checked)

Base scores are measured, not estimated:

| Dimension | Derivation |
|---|---|
| FUNCTIONAL | Owned families: `30 + 45 x (non-UNKNOWN share) - 10 x (duplicate share)`. Un-owned families with source references: fixed `22`. |
| INTEGRATION | `0.6 x deployable% + 0.4 x CI%`, then reduced by 25% of every open gap penalty on that family. |
| TEST | Share of the family's components with test evidence. |
| DOCUMENTATION | Share of the family's components carrying a README. |
| OPERATIONS | Share of the family's components referenced in a CI workflow. |
| SECURITY / DATA / OBSERVABILITY / GOVERNANCE / COMPLIANCE / RESILIENCE | Start from a neutral baseline (62 / 55 / 45 / 58 / 52 / 45) and are reduced by open gaps mapped to that dimension. A neutral baseline is used deliberately: absence of a catalogued gap is not evidence of strength, so these never start at 100. |

Gap penalties: P0 = 45, P1 = 22, P2 = 9, P3 = 4, P4 = 1, multiplied by state weight
(OPEN 1.0, PARTIAL 0.6, CLOSED 0.0).

Tier gates, applied in order — a family stops at the first gate it fails:

| Tier | Requires |
|---|---|
| 1 FOUNDATION | FUNCTIONAL >= 40, DOCUMENTATION >= 5 |
| 2 CORE | FUNCTIONAL >= 55, TEST >= 15 |
| 3 INTEGRATED | INTEGRATION >= 50, SECURITY >= 50 |
| 4 PRODUCTION | OPERATIONS >= 60, OBSERVABILITY >= 50, RESILIENCE >= 50 |
| 5 SOVEREIGN | GOVERNANCE >= 60, COMPLIANCE >= 60 |
| 6-14 | every dimension >= 65 / 70 / 75 / 78 / 80 / 82 / 85 / 88 / 95 |

The result is then **capped** by the lowest `tierCap` of any open gap on that family.
This is what stops a critical failure being averaged away: a family with an open P0 whose
`tierCap` is 2 cannot report tier 5 no matter how good its other scores are.

**System tier = {self.system_tier} ({t[self.system_tier]})** = the minimum across all families.

## Tier distribution

{chr(10).join(f"- **Tier {k} {t[k]}** — {len(v)} families" for k, v in sorted(by_tier.items()))}

## Full matrix

{chr(10).join(rows)}

## Un-owned families

These {len([1 for v in fs.values() if not v['owned']])} families have no component directory, but every one of them is referenced by
source code. They are un-owned, not absent. Ownership is what makes a capability versionable,
testable, deployable and answerable to an SLA.

| Family | Source-file mentions | Interpretation |
|---|---|---|
"""
            + "\n".join(
                f"| {fid} {fs[fid]['familyName']} | {fs[fid]['sourceFileMentions']} | "
                + (
                    "substantial capability spread across other components"
                    if fs[fid]["sourceFileMentions"] > 500
                    else (
                        "moderate embedded capability"
                        if fs[fid]["sourceFileMentions"] > 100
                        else "thin — verify whether the family is genuinely in scope"
                    )
                )
                + " |"
                for fid, _n, _k in self.FAMILIES
                if not fs[fid]["owned"]
            )
            + """

Probe method: 21,729 tracked source files were read once and matched against each family's
keyword set (`Scripts/omega_gap_matrix/capability_probe.py`). A keyword hit is evidence of a
mention, never of a working capability.
"""
        )
        self.w("07_FAMILY_MATURITY_MATRIX.md", body)

    # -- 08 ---------------------------------------------------------------
    def application_matrix(self):
        apps = self.apps
        by_family: dict[str, list] = {}
        for a in apps:
            by_family.setdefault(a["primaryFamily"], []).append(a)

        sections = []
        for fid, name, _ in self.FAMILIES:
            group = by_family.get(fid)
            if not group:
                continue
            rows = [
                "| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |",
                "|---|---|---|---|---|---|---|---|---|---|---|",
            ]
            for a in sorted(group, key=lambda x: x["componentName"].lower()):
                y = lambda b: "Y" if b else "-"  # noqa: E731
                rows.append(
                    f"| {a['componentName']} | `{a['path']}` | {a['language']} | "
                    f"{a['sourceFiles']} | {y(a['hasTests'])} | {y(a['hasDockerfile'])} | "
                    f"{y(a['hasHelmChart'])} | {y(a['hasK8sManifest'])} | {y(a['referencedInCi'])} | "
                    f"{y(a['hasReadme'])} | {a['status']} |"
                )
            sections.append(
                f"### {fid} — {name} ({len(group)} applications)\n\n"
                + "\n".join(rows)
                + "\n"
            )

        body = f"""{self.header("08 — APPLICATION MATURITY MATRIX",
                   f"{len(apps)} deployable applications, grouped by primary family")}
## Definition

An **application** is a discovered component that carries a deployment artifact (Dockerfile,
Helm chart or Kubernetes manifest) and is not a test project. Machine-readable form:
`03_COMPLETE_APPLICATION_REGISTER.json`.

## How to read `Status`

| Status | Means |
|---|---|
| COMPLETE | source, tests, a deployment artifact and a CI reference all exist **in the repository**. It does **not** mean the service runs correctly. `runtimeVerified` is `false` for every component in this assessment. |
| PARTIAL | source exists; at least one of tests / deployment artifact / CI reference is missing. |
| DUPLICATE | the canonical component name resolves to more than one directory. |
| PACKAGING | a chart or manifest directory. It carries no source because packaging is what it is, so it is neither assessable nor a finding. |
| UNKNOWN | a build manifest or Dockerfile exists but there is no recognisable source, and it is not packaging. This population is where a stub-image factory hides. |
| TEST_ONLY | test project. |

## Estate totals

| Measure | Count | Share |
|---|---|---|
| Applications | {len(apps)} | 100% |
| With tests | {sum(1 for a in apps if a['hasTests'])} | {round(100*sum(1 for a in apps if a['hasTests'])/len(apps))}% |
| Referenced in CI | {sum(1 for a in apps if a['referencedInCi'])} | {round(100*sum(1 for a in apps if a['referencedInCi'])/len(apps))}% |
| With README | {sum(1 for a in apps if a['hasReadme'])} | {round(100*sum(1 for a in apps if a['hasReadme'])/len(apps))}% |
| Status UNKNOWN | {sum(1 for a in apps if a['status']=='UNKNOWN')} | {round(100*sum(1 for a in apps if a['status']=='UNKNOWN')/len(apps))}% |

{len([a for a in apps if not a['referencedInCi']])} deployable applications are not referenced by any CI workflow. Those can drift from
their built artifact without anything detecting it — the mechanism behind the stale-tag and
stub-image incidents recorded in this repository.

## By family

{chr(10).join(sections)}
"""
        self.w("08_APPLICATION_MATURITY_MATRIX.md", body)

    # -- 10 ---------------------------------------------------------------
    def critical_path(self):
        t = self.TIER_NAMES
        transitions = [
            (
                0,
                1,
                "FOUNDATION",
                "Already met by every owned family. The 17 un-owned families reach it only "
                "when a component owns them (G-P2-001).",
            ),
            (
                1,
                2,
                "CORE",
                "Blocked by every open P0 with tierCap 2: G-P0-001, G-P0-002, G-P0-004, G-P0-006, "
                "G-P0-008, G-P0-009, G-P0-014, G-P0-016, G-P0-018. Also needs TEST >= 15 on families "
                "where it is currently 0 (G-P1-011).",
            ),
            (
                2,
                3,
                "INTEGRATED",
                "Requires real service-to-service integration and a security baseline: "
                "G-P0-003 (honest health), G-P0-005 (ack persistence), G-P0-007 (statement store), "
                "G-P0-010 (rail credentials), G-P0-011 (PKI), G-P0-013 (token rotation), "
                "G-P0-020 (KRPT activation), G-P0-021 (agent assertion provenance).",
            ),
            (
                3,
                4,
                "PRODUCTION",
                "Requires CI/CD, monitoring, alerting, backup, rollback and an operational runbook: "
                "G-P0-012 (vault audit logging), G-P1-002 (CronJob duplication), G-P1-003 (deploy "
                "split-brain), G-P1-006 (ingress ownership), G-P1-011 (tests/CI coverage), "
                "G-P1-014 (disaster recovery), G-P0-022 (governance records in git).",
            ),
            (
                4,
                5,
                "SOVEREIGN",
                "Requires policy enforcement, immutable audit, multi-party authorization, evidence "
                "management and high-integrity state: G-P1-001 (reservation on dispatch), "
                "G-P1-004 (runbook handler integrity), G-P1-005 (measured shadow rehearsal), "
                "G-P1-007 (readiness registry truth), G-P1-008 (genesis run), G-P1-010 (HSM), "
                "G-P1-012 (duplicate identities), G-P1-013 (empty services), G-P1-016 (forced acks), "
                "G-P1-017 (identity segregation).",
            ),
            (
                5,
                6,
                "OMEGA",
                "Requires full ecosystem integration and a complete event/policy/risk/audit model: "
                "G-P1-009 (Fabric pipelines), G-P1-015 (event replay), G-P2-001 (family ownership), "
                "G-P2-002 (UNKNOWN components), G-P2-003 (documentation), G-P2-004 (bypass counting), "
                "G-P2-005 (source encoding).",
            ),
            (
                6,
                7,
                "OMEGA PRIME",
                "Requires continuous validation, bounded self-healing, automated anomaly and "
                "dependency analysis, and cross-system state verification: G-P2-007 (agent grant "
                "vs served catalogue), G-P2-010 (CRM convergence).",
            ),
            (
                7,
                8,
                "OMEGA ULTRA",
                "Requires continuous architecture, security and data-quality validation plus "
                "automated resilience testing: G-P2-006 (rail-limit enforcement), "
                "G-P2-009 (oracle consensus and bridge finality).",
            ),
            (
                8,
                9,
                "OMEGA ULTRA PRIME",
                "Requires real-time system-wide state correlation, cross-domain policy "
                "evaluation, automated exception management and predictive failure detection. "
                "No component owns this today; it is new build on top of a converged ledger.",
            ),
            (
                9,
                10,
                "OMEGA ULTRA PRIME INFINITY",
                "Requires bounded autonomous operation, system-wide observability, "
                "event replay, deterministic recovery, cross-region resilience, "
                "cryptographic evidence and continuous compliance verification: "
                "G-P1-015, G-P1-014, G-P1-010.",
            ),
            (
                10,
                11,
                "OMEGA ULTRA PRIME INFINITY+",
                "Requires advanced autonomous remediation, dynamic workload "
                "management, predictive scaling and anomaly correlation. "
                "Prerequisite: honest health signals (G-P0-003) — autonomous "
                "remediation driven by fabricated health is actively dangerous.",
            ),
            (
                11,
                12,
                "OMEGA ULTRA PRIME INFINITY++",
                "Requires cross-family autonomous orchestration, policy-driven "
                "resource optimisation, system-wide dependency intelligence and "
                "production-isolated simulation.",
            ),
            (
                12,
                13,
                "OMEGA ULTRA PRIME INFINITY+++",
                "Requires continuous optimisation and automated architecture, "
                "security, data and operational drift detection: G-P2-008, "
                "G-P3-001, G-P3-002.",
            ),
            (
                13,
                14,
                "OMEGA FINAL",
                "Requires all of the above plus zero unresolved P0, zero unresolved high-risk "
                "production defects, zero undocumented privileged pathways, zero uncontrolled "
                "financial execution paths, zero unverified external-status assumptions, zero "
                "silent reconciliation failures, tested disaster recovery, no production secrets "
                "in source, and verified rollback, restore, reconciliation, policy enforcement, "
                "authorization boundaries, integration health and operational ownership.",
            ),
        ]
        rows = "\n\n".join(
            f"### {t[a]} -> {t[b]}\n\n{desc}" for a, b, _n, desc in transitions
        )

        body = (
            f"""{self.header("10 — OMEGAFINAL CRITICAL PATH",
                   "Shortest defensible path from the current state to OMEGA FINAL")}
## Current position

**{t[self.system_tier]}** — set by the weakest family, capped by open P0 gaps.

```
CURRENT (tier {self.system_tier})
  -> FOUNDATION -> CORE -> INTEGRATED -> PRODUCTION -> SOVEREIGN
  -> OMEGA -> OMEGA PRIME -> OMEGA ULTRA -> OMEGA ULTRA PRIME
  -> INFINITY -> INFINITY+ -> INFINITY++ -> INFINITY+++ -> OMEGA FINAL
```

## The one thing that must be true first

Nothing above INTEGRATED is meaningful while health, reconciliation and payment-state signals can
be fabricated. Tier progression measured against a lying substrate is worse than no measurement,
because it manufactures confidence. **Wave 0 and Wave 2 are therefore not optional prerequisites —
they are what makes every later measurement mean anything.**

## Transitions

{rows}

## Ordered critical path

The shortest ordering that respects the blocking dependencies in
`09_DEPENDENCY_GRAPH.json`:

| # | Gap | Severity | Wave | Why it is on the critical path |
|---|---|---|---|---|
"""
            + "\n".join(
                f"| {i} | {x['id']} — {x['title']} | {x['severity']} | {x['wave']} | "
                f"caps affected families at {t[x['tierCap']]} |"
                for i, x in enumerate(
                    sorted(
                        [g for g in self.open_gaps if g["severity"] in ("P0", "P1")],
                        key=lambda g: (g["wave"], g["severity"], g["id"]),
                    ),
                    1,
                )
            )
            + """

## Honest note on duration

This assessment deliberately does not estimate elapsed time. Several items on the critical path
are not engineering-bound at all: bank credential issuance (G-P0-010), CA key custody
(G-P0-011), the money record-of-truth decision (G-P0-009), and legal assessment of prior
artifact distribution (G-P0-018) are gated on external parties or on the owner. Publishing a
schedule for those would be exactly the kind of unfounded assertion this assessment exists to
eliminate.
"""
        )
        self.w("10_CRITICAL_PATH.md", body)

    # -- 11 ---------------------------------------------------------------
    def parallel_workstreams(self):
        waves: dict[int, list] = {}
        for g in self.open_gaps:
            waves.setdefault(g["wave"], []).append(g)
        titles = {
            0: "WAVE 0 — CONTAINMENT AND TRUTH",
            1: "WAVE 1 — AUTHORIZATION, SECRETS AND IDENTITY",
            2: "WAVE 2 — LEDGER AND SOURCE OF TRUTH",
            3: "WAVE 3 — EXTERNAL RAILS AND OWNERSHIP",
            4: "WAVE 4 — OPERATIONS, DEPLOYMENT AND RECOVERY",
            5: "WAVE 5 — GOVERNANCE AND EVIDENCE INTEGRITY",
            6: "WAVE 6 — AUTONOMY, DRIFT DETECTION AND HYGIENE",
            7: "WAVE 7 — OMEGAFINAL ACCEPTANCE",
        }
        intent = {
            0: "Stop the system asserting things that are not true. Nothing here waits on anything else, "
            "and everything later depends on these being done first.",
            1: "Close the credential and authorization surface. Runs fully in parallel with Wave 0 — "
            "different files, different systems.",
            2: "Establish what is true about money. This is the largest single body of work and the one "
            "that unblocks the most downstream tiers.",
            3: "Everything requiring an external party or a structural ownership decision. Start the "
            "external requests in Wave 0 — lead time, not effort, is the constraint.",
            4: "Make the platform operable and recoverable. Depends on Wave 0 because you cannot build "
            "monitoring on fabricated health.",
            5: "Make governance claims checkable rather than asserted. Depends on Wave 1 for identity.",
            6: "Continuous validation and drift detection. Requires a stable baseline from Waves 0-4.",
            7: "Run the acceptance suite. Nothing to build; everything to prove.",
        }
        blocks = []
        for wnum in sorted(waves):
            gs = sorted(waves[wnum], key=lambda x: (x["severity"], x["id"]))
            rows = [
                "| Gap | Sev | Mode | Complexity | Blocked by | Blocks | Closable by |",
                "|---|---|---|---|---|---|---|",
            ]
            for x in gs:
                blocks_ids = [y["id"] for y in self.GAPS if x["id"] in y["blockedBy"]]
                rows.append(
                    f"| {x['id']} — {x['title']} | {x['severity']} | {x['mode']} | "
                    f"{x['complexity']} | {', '.join(x['blockedBy']) or '-'} | "
                    f"{', '.join(blocks_ids) or '-'} | {x['owner']} |"
                )
            blocks.append(
                f"## {titles.get(wnum, f'WAVE {wnum}')}\n\n{intent.get(wnum,'')}\n\n"
                + "\n".join(rows)
                + "\n"
            )

        body = f"""{self.header("11 — PARALLEL WORKSTREAMS",
                   "Which gaps can be worked simultaneously, and which must not be")}
## Parallelisation rule applied

Two gaps may run in parallel only when neither changes a contract the other depends on.
Where that condition fails, the dependency is recorded in `blockedBy` and the gaps are placed
in different waves.

## Explicit anti-parallel constraints

These pairs **must not** run concurrently. Each has already caused a real incident in this
repository.

| Do not parallelise | Reason |
|---|---|
| G-P0-009 (canonical payment store) with G-P1-001 (reservation wiring) or G-P2-010 (CRM convergence) | Both consume the payment contract that G-P0-009 defines. Wiring against a contract that is about to change guarantees rework. |
| G-P0-003 (de-spoof health) with G-P1-003 (stray Helm cleanup) | Both mutate the same live deployments. Concurrent mutation is how the 44-hostname outage risk materialises. |
| G-P0-011 (PKI) with G-P0-015 (key rotation) | Rotation requires an issuing CA. This is the recorded circular dependency; break it by standing up the two-tier PKI first. |
| G-P0-007 (statement store) with G-P0-006 (nostro correction) | Correcting reconciliation flags before statements exist replaces one self-asserted value with another. |
| Any two edits to `Tools/runbook-executor/src/index.ts` | Concurrent edits to this file have already clobbered a registration once. Serialise it. |
| Any two edits to `KoreNet.API/Controllers/*` during G-P0-001 | Concurrent modification of these files by other processes has already produced a false-positive regression report. |

## Waves

{chr(10).join(blocks)}
## Cross-wave concurrency

| Concurrent | Safe? | Note |
|---|---|---|
| Wave 0 + Wave 1 | Yes | Disjoint file sets and disjoint systems. |
| Wave 0 + Wave 3 external requests | Yes | Wave 3 is lead-time bound; issue the requests immediately. |
| Wave 1 + Wave 2 | Partially | Both touch `KoreNet.API`. Serialise per-file, not per-wave. |
| Wave 2 + Wave 4 | No | Wave 4 monitoring should be built against the converged ledger, not the fragmented one. |
| Wave 5 + Wave 6 | Yes | Governance provenance and drift detection are independent. |
"""
        self.w("11_PARALLEL_WORKSTREAMS.md", body)

    # -- 12 ---------------------------------------------------------------
    def p0_p1(self):
        parts = [
            self.header(
                "12 — P0 AND P1 GAPS",
                "Every gap that blocks PRODUCTION or below, in full",
            ),
            "## Why these are separated\n",
            "A P0 is an uncontrolled financial execution path, a broken authorization boundary, a "
            "data-corruption or double-spend risk, a missing reconciliation, a security bypass, an "
            "unrecoverable-data exposure, or production secrets in source. A single unresolved P0 "
            "prevents OMEGA FINAL. A P1 is a missing production integration, missing disaster recovery, "
            "a major incomplete subsystem, or a missing audit trail.\n",
            f"**Open: {len(self.p0)} P0, {len(self.p1)} P1.** "
            f"{len(self.closed_gaps)} previously identified gap(s) are retained as CLOSED with their "
            "verification, so the record shows the correction rather than quietly dropping it.\n",
            "## Summary\n",
            self.sev_table(self.p0 + self.p1),
            "",
            "## P0 — CRITICAL\n",
        ]
        parts += [self.gap_block(x) for x in self.p0]
        parts += ["## P1 — HIGH\n"]
        parts += [self.gap_block(x) for x in self.p1]
        if self.closed_gaps:
            parts += ["## Closed, retained for audit\n"]
            parts += [self.gap_block(x) for x in self.closed_gaps]
        self.w("12_P0_P1_GAPS.md", "\n".join(parts))

    # -- 13..28 -----------------------------------------------------------
    def domain_docs(self):
        self.domain_doc(
            "13_SENTINEL_GAPS.md",
            "13 — SENTINEL GAPS",
            "Security control plane, escalation and monitoring",
            {"F20"},
            """
Sentinel is one of the larger implemented subsystems in the estate: escalation, force-clear,
ledger finality, inbound worker, persona, live monitor and a desktop/mobile surface all exist as
real components with real source.

Two findings dominate.

**The escalation control plane has never fired.** The live status endpoint reports
`triggersConfigured: 0` (G-P0-020). Configuration content is correct and present in ConfigMaps;
the mount path and `SENTINEL_CONFIG_PATH` simply disagree, so both read paths resolve to empty
directories. This is a one-line configuration fix, and it is the single highest-value low-effort
item in the entire assessment.

**Sentinel's own reporting surface has fabricated financial outcomes.** `SentinelWebApi`'s
`KoreNetVIPVaultController` contained a hardcoded ZAR 50 billion vault balance and 32 methods
generating MT103 traces in-process alongside real beneficiary names and account numbers. It has
been gated fail-closed at the entry point: `[Authorize]` was added (the controller previously had
no authorization attribute at all, leaving roughly 60 vault and payment endpoints anonymous), and
an action filter refuses every action with HTTP 501 unless `KoreVault:BankRailEndpoint` is
deliberately configured. Not everything in that service was fabricated —
`PaymentsController.ApprovePayment` performs real JSON-schema validation and real LICK signature
validation. The vault controller was the problem, not the service.

A third, quieter finding: `/sentinel/arm` in `api/fastapi/gbcc_sentinel_endpoints.py` returns
`ARMED` with no gate. It is a shadow stub, and the real arming path is correctly gated, but a
route that returns `ARMED` without arming anything is precisely the shape that produces a false
attestation.
""",
            extra_ids={"G-P1-005"},
        )

        self.domain_doc(
            "14_KRPT_GAPS.md",
            "14 — KRPT GAPS",
            "Trigger registry, policy engine and escalation state machine",
            {"F21"},
            """
## What exists

Four distinct trigger populations are registered in this repository:

| Population | Count | Location | Consumer |
|---|---|---|---|
| Sentinel escalation | 8 | `config/krpt/triggers.yaml` | `KrptTriggerAdapter` -> `EscalationStateMachine` |
| Genesis reconcile | 5 | ConfigMap `default/genesis-krpt-triggers` | Genesis reconcile path |
| OmniView v2 | 1 | `services/omniview/docs/KRPT-OmniView-Triggers-v2.json` | OmniView |
| Per-bank `krptTriggers` | 13 distinct across 39 files | `config/banks/*.yaml` | **none** |

The per-bank population is the one to be careful about. Five triggers appear in all 39 bank
files — `AMOUNT_EXCEEDS_TIER4`, `VELOCITY_BREACH`, `NEW_BENEFICIARY_HIGH_VALUE`,
`CROSS_BORDER_HIGH_VALUE`, `SANCTIONS_NEAR_MATCH` — and selective ones include `PEP_TRANSACTION`,
`CTR_THRESHOLD`, `SAR_TRIGGER`, `GDPR_DATA_TRANSFER` and `WWFT_TRIGGER`. These read as an AML and
sanctions control set. **They have no runtime consumer.** The only things that read them are a
documentation generator and an unrelated enhanced-due-diligence enum. They are declarative, and
must not be described as controls.

## What does not exist

The Omega-family trigger registries do not exist. Three tracked files match omega plus trigger,
and none is a registry: a service that accepts a free-text `TriggerType` and never validates it,
a prose document, and a UI component. Omega Ultra's three types and Omega Ultra Prime Infinity's
twelve operations are derivable from interfaces; OmegaFinal, Omega777 and Prime Omega are not
derivable without owner input, and inventing them would be fabrication.

## Schema blocker

`KrptTriggerAdapter.FindMatchingTrigger` matches on `when.event` and `when.source`, then feeds
`then.input.action` into `EscalationStateMachine.ProcessAction`, which accepts only `ENTER_TIER`,
`CLOSE_CASE`, `PREP_TIER5_REGULATORY_PACK` and — via the human-acknowledgement branch —
`MARK_READY_FOR_SUBMISSION`. An Omega action such as `RUN_VISIBILITY_SWEEP` would match a trigger
and then fail in the state machine. Registering Omega triggers requires either a
workflow-dispatch branch in the adapter or a separate registry with its own consumer. That is an
owner decision, not an engineering one.
""",
        )

        self.domain_doc(
            "15_LIFE_GAPS.md",
            "15 — L.I.F.E. GAPS",
            "L.I.F.E. core, B.R.Y.A.N., L.A.U.R.A. and the civilization service layers",
            {"F80", "F81", "F82", "F31", "F32", "F33", "F34", "F35", "F36", "F83"},
            """
## Layer inventory

| Layer | Owning component | Assessment |
|---|---|---|
| L.I.F.E. CORE | `LIFE.Orchestrator/` | Present. Reported restart counts looked alarming but every restart occurred in the pods' first day roughly 45 days ago, with `lastState = Completed exit 0` — restart counters never reset, so this is not an active crash loop. |
| B.R.Y.A.N. | `BRYAN.Module/` | Present. |
| L.A.U.R.A. | `LAURA.Module/`, `ALIE.Module/` | Present. |
| IDENTITY | `KoreID.Module/`, `koreid-portal/` | Present and materially implemented: KoreID format, LICK sealing, three-tier fail-closed verification, passport for cross-entity access. |
| GOVERNANCE | `KoreNet.Governance/` | Present; see `27_GOVERNANCE_GAPS.md`. |
| FINANCE | see `17_FINANCIAL_SYSTEM_GAPS.md` | The weakest layer by a wide margin. |
| MEDICAL | `Healthcare.Module/` | One component, 75 source-file mentions. Thin. |
| EDUCATION | `Education.Module/` | Two components, 79 mentions. Thin. |
| UBI | `UBI.Module/` | One component, 74 mentions. Thin. |
| CIVILIZATION SERVICES | `KoreOne.Module/`, `KoreNow.Module/`, `KoreMesh.Module/`, `GlobalMesh.Module/` | Present. |
| TELECOM / KORENET | `KoreNet.*` | Present; see `16_KORENET_GAPS.md`. |
| SECURITY | see `23_SECURITY_GAPS.md` | Multiple P0s. |
| AI | see `26_AI_GAPS.md` | Governance gap is P0. |
| LEGAL | `KoreDiplomat.Module/`, `UCC.Module/` | Present. |
| DIPLOMATIC | `KoreDiplomat.Module/` | Two components, 58 mentions. Thin. |
| PASSPORT | `KorePassport.Module/` | Present; integrated with KoreID cross-entity verification. |
| TREATY | `Treaty.Module/` | One component, 76 mentions. Thin. |
| DEBT | bond modules | Present, but `acquisition-bond` has zero implementation behind a live hostname (G-P1-013). |
| TREASURY | `KoreTreasury.Module/`, `Treasury.Module/` | Present; balances are not evidence (G-P0-008). |

## The dependency that matters

Every civic layer — medical, education, UBI, passport, treaty — ultimately settles value through
the finance layer. **The finance layer cannot currently prove what it holds** (G-P0-006,
G-P0-007, G-P0-008). Building out the civic layers on top of a ledger that cannot be reconciled
would propagate the same unverifiable state into citizen-facing services.

The correct sequencing is therefore counter-intuitive: L.I.F.E. maturity is gated on Wave 2, not
on building more L.I.F.E. components.

## Honest scope note

MEDICAL, EDUCATION, UBI, DIPLOMATIC and TREATY each have a single owning component and fewer
than 80 source-file mentions. That is consistent with either an early-stage capability or a
placeholder. This assessment cannot distinguish between the two from repository evidence alone,
and does not guess. Each needs an owner statement of intended scope before it can be scored
meaningfully.
""",
        )

        self.domain_doc(
            "16_KORENET_GAPS.md",
            "16 — KORENET GAPS",
            "Layer 3 connectivity, the API surface and the platform core",
            {"F02", "F06", "F56", "F83", "F89", "F90"},
            """
`KoreNet.API` is the centre of gravity of the whole estate: 471 controller files, the PNR module,
the fleet governance endpoints, the settlement relay and most financial controllers. That
concentration is itself the largest architectural risk in the system — it is a single point of
failure with no declared failover.

Three structural problems compound it.

**Authorization posture is inconsistent at scale.** 397 of 471 controller files contain
`[AllowAnonymous]` somewhere, 1,679 times in total, and 79 carry it at class level. Individual
fixes have landed on the settlement reporting and Investec surfaces, but the class of defect
persists (G-P0-001).

**Routing ownership is contested.** Hostnames are awarded to the oldest ingress claimant, so an
ArgoCD-managed ingress can report `Synced` while being completely inert. A wildcard
`*.korenet.cloud` ingress answers undefined hosts with `korenet-api`'s health document, which
means any undefined hostname returns a healthy-looking response (G-P1-006). Any readiness tool
that does not first confirm a host has a defining ingress will produce false greens.

**Deployment has two conflicting control planes.** The ArgoCD umbrella owns the healthy
`korenet-akskoreneet-*` services; roughly 103 stray standalone Helm releases shadow them on stub
image tags, and 102 of those stray Services are live ingress backends (G-P1-003). The workflows
that re-sprayed them on every merge have been gated to manual dispatch, which stopped the
recurrence but did not remove the existing releases.

A fourth item is worth calling out because it is cheap and currently invisible: 163 deployable
components are not referenced by any CI workflow, so the running artifact can diverge from the
source with nothing detecting it.
""",
        )

        self.domain_doc(
            "17_FINANCIAL_SYSTEM_GAPS.md",
            "17 — FINANCIAL SYSTEM GAPS",
            "Ledger integrity, settlement state, reserves, treasury and liquidity",
            {"F64", "F65", "F63", "F38", "F44", "F66", "F67", "F10", "F60"},
            """
## The four state domains, kept strictly separate

This is the discipline the assessment applies throughout, because conflating them is the root of
most findings in this document.

| Domain | What it is | Current evidential standing |
|---|---|---|
| **INTERNAL LEDGER STATE** | KoreNet's own rows | Present, large, and internally inconsistent across six stores (G-P0-009) |
| **EXTERNAL BANK STATE** | What a bank's book says | **No statement store exists.** Nothing has ever been read from a bank statement (G-P0-007) |
| **EXTERNAL SETTLEMENT STATE** | What a rail or scheme confirms | One rail has genuine credentials; acknowledgements are largely not persisted (G-P0-005, G-P0-010) |
| **BLOCKCHAIN STATE** | What a chain confirms | Anchor acknowledgement is now required before success is reported; independent finality attestation is absent (G-P2-009) |

**No external financial event in this estate may be treated as verified on the strength of an
internal row.** That rule is not a style preference; it is the direct lesson of the fabricated
proof artifacts, the self-asserted reconciliation flags and the self-issued acknowledgements.

## Assessment by capability

| Capability | State | Evidence |
|---|---|---|
| Ledger integrity | PARTIAL | Chain-link integrity is now measured by `ShadowLedgerEvidenceProvider`; live data shows 196 entries with 0 orphan chain links |
| Double-entry accounting | NOT APPLICABLE AS ASSUMED | `ShadowLedgerEntries` mirrors the **bank's** book, so all-CREDIT is correct. A debit/credit sum-parity check on this table would fail a correct ledger permanently and must never be built |
| Transaction state | FRAGMENTED | Six stores, 40% single-store orphans (G-P0-009) |
| Settlement state | UNPOPULATED | `settlement.payment` and `settlement.bank_ack` hold zero rows (G-P0-005) |
| Posting / availability state | NOT EVIDENCED | Depends on the absent statement store |
| Reconciliation | STRUCTURALLY IMPOSSIBLE | No statement table exists (G-P0-007) |
| Reserve accounting | NOT EVIDENCED | 374 of 408 nostro rows carry placeholder account numbers (G-P0-006) |
| Collateral | OWNED DIRECTORY | services/korecollateral owns the family; 379 source mentions, capability verification outstanding |
| Treasury | PRESENT, UNVERIFIED | Reservation service is correct; not wired to direct dispatch (G-P1-001) |
| Liquidity | PRESENT | Classify -> haircut -> pools -> pairs implemented with `Decimal` money and a 1% initial release |
| Bank reconciliation | ABSENT | G-P0-007 |

## The single most consequential correction

The proposition that "merging the vault and the common account makes the funds interchangeable"
is **false and must be contradicted whenever it resurfaces.** Attribution is one-directional:
bank-confirmed money may be attributed to a vault; a vault row can never become money in the
common account. Merging changes representation, not existence.

The estate's own permission document already says exactly this — a subledger must not establish
an independent cleared balance, is not a separate bank account, transfers no legal or beneficial
title, is administratively segregated only, recognises an amount once only, fabricates no bank
balance, and confers no payment or debit authority.

Acting on the interchangeability reading converts internal ledger rows — currently totalling
about USD 3.77 quadrillion, roughly 37 times world GDP — into real payment instructions.
""",
        )

        self.domain_doc(
            "18_MONETARY_LAYER_GAPS.md",
            "18 — MONETARY LAYER GAPS",
            "Legacy layer, new monetary layer, conversion, retirement and supply",
            {
                "F39",
                "F40",
                "F41",
                "F42",
                "F43",
                "F44",
                "F46",
                "F47",
                "F48",
                "F49",
                "F27",
            },
            """
## Conversion-mechanism assessment

The prompt asks twelve questions of every conversion mechanism. Answering them honestly for this
estate produces a short document, because most answers are the same.

| Question | Answer | Basis |
|---|---|---|
| Does it exist? | Partially. `MoneySupply.Module`, `M1TokenDeployment.Module`, `Tokenization.Module`, `FlashMint.Module` exist as components | Component discovery |
| Is it tested? | Not demonstrably. These families sit well below the estate's already-low test coverage | Discovery: 205 of 730 components have any test evidence |
| Is it deterministic? | Unproven. No determinism test was located | No evidence located |
| Is it reversible? | Unproven | No evidence located |
| Is it authorized? | The governed path is: RS256 envelope + confirmation phrase + PNR preflight. **A raw script bypasses it** — `_run_sovereign_stack.py` POSTs to `/api/m1/deploy` and `/api/monetary/orchestrate` with `dry_run: False, sovereign_mode: True`, with no envelope, phrase or preflight | Recorded finding |
| Is it auditable? | Partially. EventBus topics exist; anchoring exists | Architecture doctrine |
| Is provenance preserved? | For anchored operations, yes — anchor acknowledgement is now required before success is reported | `GenesisBlock07Service` |
| Is double-spend prevented? | **No.** Reservation is not wired into the direct dispatch paths (G-P1-001) and there is no canonical payment store (G-P0-009) | Verified |
| Is supply reconciled? | **No.** There is no statement store and no canonical ledger (G-P0-007, G-P0-009) | Verified |
| Is legal basis represented? | Documents exist; several are self-generated with fabricated third-party attribution (G-P0-018) | Verified |
| Is external authority required? | Yes — for BIC, AP/ASN, CSD registration and card scheme licences | `29_EXTERNAL_DEPENDENCY_REGISTER.json` |
| Is that authority present? | **No.** Every one of those is self-generated or absent | G-P0-018, EXT-007, EXT-008, EXT-009 |

## Layer-by-layer

| Layer | State |
|---|---|
| LEGACY LAYER | Un-owned family (131 source mentions, no component) |
| NEW MONETARY LAYER | `MoneySupply.Module`, `M1TokenDeployment.Module` present |
| MIRRORING | `ShadowLedgerEntries` mirrors the bank's book — direction confirmed and must not be inverted |
| CONVERSION | Present in code; not evidenced as deterministic or reversible |
| RETIREMENT / BURN | Un-owned family (303 source mentions, no component) |
| BLOCK07 RECORDING | See `21_BLOCK07_GAPS.md` |
| RESERVE BACKING | Not evidenced (G-P0-006) |
| PEGGING | `Stablecoin.Module` present; collateral status surfaced over MCP; peg-maintenance proof not located |
| GRU | `GRU.Module` present |
| TOKEN SUPPLY | Present; not reconciled against an external source |
| M0/M1 REPRESENTATION | Partial |
| LIQUIDITY | Implemented (classify/haircut/pools/pairs) |
| TRADING PAIRS | Un-owned family |
| SWAPS | `AtomicSwap.Module` present |
| ARBITRAGE | Un-owned family (55 mentions) |
| ORACLE PRICING | MAD outlier rejection and staleness cap implemented |
| CROSS-CHAIN BRIDGES | Present; finality attestation absent (G-P2-009) |

## The rule that must not be relaxed

A burn or retirement must never delete historical provenance. Nothing in the current
implementation was found to violate this, and the anchor-acknowledgement fix moved the estate
further away from it. It is recorded here so it stays explicit as this layer is built out.
""",
        )

        self.domain_doc(
            "19_BANK_INTEGRATION_GAPS.md",
            "19 — BANK INTEGRATION GAPS",
            "Per-institution connectivity assessed independently",
            {"F59", "F86", "F87", "F88", "F62", "F61"},
            """
## Method

An institution appearing in configuration is **not** evidence of connectivity. Each is assessed
against credential shape, transport admission, and whether any bank-originated message has been
received.

The decisive credential test is simple and was applied by hash comparison without ever printing a
value: **a genuine OAuth client id is never byte-identical to its own client secret.**

## Per-institution status

| Institution | Connector | Credential state | Transport | Status |
|---|---|---|---|---|
| Standard Bank (H2H) | Rail-aware resolver, `SubmitH2HPain001Async` | **GENUINE** — 35 / 64 / 22, distinct, digit-bearing | Blocked on AP/ASN allowlisting only | CONNECTED_TEST |
| Standard Bank (Open Banking prod) | Same resolver, production rail | PLACEHOLDER — all three identical, length 15, no digits | Not satisfiable | NOT_IMPLEMENTED |
| FNB | `services/fnb-edge` (the only real edge connector in the estate) | PLACEHOLDER — id == secret, length 10 | Transport cert and AP number both absent | EXTERNAL_APPROVAL_REQUIRED |
| Capitec | `CapitecApiCredentialResolver` | PLACEHOLDER — matches FNB's value | H2H endpoint unknown, deliberately not defaulted | EXTERNAL_APPROVAL_REQUIRED |
| Investec | `investec-pb` | ABSENT — empty | n/a | EXTERNAL_APPROVAL_REQUIRED |
| JP Morgan | `kore-jpm-callback-unifier` | n/a (inbound) | Public host live | **FAILED** — 200s and discards callbacks |
| All other `edge-*` workloads | none | n/a | Stock `nginx:1.27-alpine` | NOT_IMPLEMENTED |

## Three traps that have already caused wrong conclusions

**Alias naming.** The vault uses `STANDARD-BANK-*` with a hyphen. Searching `STANDARDBANK-*`
returns nothing and produces a false "unprovisioned" reading. Key Vault secret names cannot
contain underscores, so `STANDARD_BANK_*` is always an environment-variable name, never a vault
alias. List and filter; never probe guessed names.

**Presence is not validity.** `FNB-CLIENT-ID` and `FNB-CLIENT-SECRET` are both "present" in Key
Vault. They are identical placeholders. Wiring them in would flip
`oauthCredentialsPresent` to true and convert an honest 503 into a false green on a rail that
cannot authenticate.

**A certificate alone is not admission.** `services/fnb-edge` sets
`transport_certificate_configured = bool(pfx_base64)` and simply loads the PKCS#12 — there is no
check that the bank issued it. Generating a cert without bank-side thumbprint registration
produces a false green: readiness passes and the TLS handshake still fails at the bank.

## The AP number must not be relied upon

The AP/ASN document supplied to a bank is self-generated. `issue_ap_numbers_and_swift_bic.py`
issues ASN 400001/400002/400003 as hardcoded literals, mints its IANA and AfriNIC references with
`uuid.uuid4().hex[:12]`, and signs with an HMAC key that is a literal in the same file. Live RDAP
shows the claimed range `196.43.128.0/17` is registered to RENU Technical, Makerere University,
Kampala, Uganda — country UG, not ZA. No IP in the Azure subscription is in `196.x` and there is
no BYOIP prefix, so that range could never be announced.

If a bank allowlisted that range, KoreNet traffic would never match it.

The measured outbound identity is the AKS effective outbound IP set; the inbound identity is the
ingress IP. These are different addresses and the ingress IP must never be offered as an
outbound allowlist value.

## What actually works today

Inbound is in better shape than outbound. `inward-confirmation-ingestor` is live with 16
endpoints covering camt, MT and pacs/pain families, HMAC-authenticated over the raw body, and
FNB are reportedly delivering camt messages to it. That is the one genuine bank-originated
evidence channel in the estate, and it is what the fail-closed acknowledgement guard reads —
with a hard filter restricting genuine sources to MT910, CAMT.054 and GPI, which is precisely
what stops a self-issued acknowledgement being re-ingested as a bank acknowledgement.
""",
        )

        self.domain_doc(
            "20_LEDGER_GAPS.md",
            "20 — LEDGER GAPS",
            "Hydration, merge, synchronisation and conflict handling",
            {"F53", "F54", "F55", "F65", "F91"},
            """
## Hydration and merge assessment

| Requirement | State | Note |
|---|---|---|
| Source ingestion | PARTIAL | `bank_ledger_ingestion.py` is faithful — exact `Decimal`, rejects `float`, raises rather than truncating, fails closed. It has no live source feeding it |
| Historical data | PRESENT | Import scripts exist |
| Transaction history | FRAGMENTED | Six stores (G-P0-009) |
| Balances | NOT EVIDENCED | G-P0-006, G-P0-008 |
| Ownership | PARTIAL | Vault-to-owner mapping exists; orphan references recorded |
| Asset registry | UNOWNED | 1,471 source mentions, no owning component |
| Hashes | PRESENT | Chain-link integrity measured |
| Merkle roots | PRESENT | `koreaudit_verifyMerkle` exposed |
| Duplicate handling | **DEFECTIVE** | Nostro account numbers duplicate 7-9 times, each carrying the full balance |
| Conflict handling | **ABSENT** | No deterministic conflict rules were located for the merge path |
| Timestamp normalisation | UNKNOWN | Not evidenced |
| Currency normalisation | PARTIAL | ISO 4217 `XXX` is correctly used rather than guessing an unknown currency |
| Jurisdiction | **DEFECTIVE** | Several nostro rows carry `jurisdiction = OFAC`. OFAC is a sanctions authority, not a jurisdiction |
| Provenance | PARTIAL | Anchor provenance exists; bank provenance does not |
| Reconciliation | ABSENT | G-P0-007 |
| Rollback | PARTIAL | Rollback scripts exist; no exercised restore (G-P1-014) |
| Checkpointing | UNKNOWN | Not evidenced |

**Every merge must have deterministic conflict rules.** None were located. Until they exist, a
merge across the six stores would resolve conflicts arbitrarily — which is worse than the
current fragmentation, because it would look resolved.

## Direction of the ledger — do not re-litigate

Rails are outbound. The pipeline is inbound. A KoreNet payment is a **debit** on KoreNet's ledger
and a **credit** on the bank's. `ShadowLedgerEntries` is the shadow of the **bank's** book, so
all-CREDIT is correct, not an imbalance. The exception is vault-to-vault, where both sides are
internal.

A debit/credit sum-parity check on `ShadowLedgerEntries` would fail a correct ledger permanently.
It has been proposed twice and was wrong both times. It is recorded here so it is not proposed a
third time.

## What the live data actually shows

196 entries across 193 vaults, one currency, all CREDIT, summing to 25,000,000.00, with **zero
orphan chain links**. `EntryType` is `BRIDGE_SEED` and the vaults are keyed by bank BIC with a
`_USD_CORRIDOR` suffix. These are corridor bridge-seed mirrors, not transactions. The chain
integrity is genuinely sound; the population is simply not what a reader would assume from the
name.
""",
        )

        self.domain_doc(
            "21_BLOCK07_GAPS.md",
            "21 — BLOCK07 GAPS",
            "Genesis anchoring, immutability and evidence chain",
            {"F52", "F01"},
            """
## Capability assessment

| Required | State | Evidence |
|---|---|---|
| Immutable records | PRESENT | GENESIS-07 rooted hash-chained ledger with `validate()` tamper detection |
| Hash chaining | PRESENT | Parent linkage enforced; field-level KoreID |
| Merkle proofs | PRESENT | Verification exposed over MCP |
| Conversion records | PARTIAL | Recorded; not reconciled to an external source |
| Burn / retirement records | UNOWNED | 303 source mentions, no owning component |
| Debt records | PARTIAL | Bond modules present |
| Settlement records | **UNPOPULATED** | `genesis_core.genesis_runs` = 0 rows |
| Legal evidence | PARTIAL | Present but partly self-generated (G-P0-018) |
| Authorization evidence | PRESENT | Quorum bundle, RS256 envelopes, witness logs — though 17 of 25 are untracked in git (G-P0-022) |
| Oracle evidence | PARTIAL | Provenance chain exposed; independent consensus absent |
| External evidence | **ABSENT** | The core gap (G-P0-007) |
| Cross-chain references | PARTIAL | Anchoring identifiers exposed |

## Two defects found, both now closed — verified, not assumed

**Anchor acknowledgement.** `KoreChainHttpClient` read `anchorHash` and `txId` with `?? ""`, so a
2xx response missing those fields produced an `AnchorResult` with empty identifiers. Six
state-changing operations returned `Success = true` — including a seal hash and a finality
proof — and broadcast an empty `txHash` to ULL with nothing actually anchored.
`IsAnchorAcknowledged` now requires **both** identifiers before any broadcast, success audit or
success return, with a regression test.

**Fabricated ledger evidence in the merge chain.** S13, S14 and S15 wrote literals
(`integrityValid=true`, `debitCreditParity=true`, `namingNormalized=true`,
`hierarchiesMerged=true`, `balancesReconciled=true`, `crossNodeParityConfirmed=true`) and S15
persisted a random GUID as a ledger integrity checksum. V02 and V03 then "verified" by reading
exactly those rows — a closed self-certifying loop that always ended `GENESIS_VERIFIED`.

**This assessment re-verified the fix rather than trusting the record.** The executors now inject
`IGenesisLedgerEvidence` and emit honest markers such as
`debitCreditParity = "not_applicable_one_directional_mirror"` and
`crossNodeParityConfirmed = "not_verified_no_peer_node"`. Sections fail closed when evidence is
unreachable.

## What remains

The chain is materially repaired but **unexercised**: `genesis_core.genesis_runs` holds zero
rows. By contrast `readiness_core.readiness_runs` holds 230,996 — pre-genesis readiness runs
constantly. The blocking cause was that the service was a stub image with no genesis routes; the
workload has since been rebuilt and serves 48 real routes, so a run is now possible. Until one
executes, the repaired chain is untested in production.
""",
        )

        self.domain_doc(
            "22_ORACLE_BRIDGE_GAPS.md",
            "22 — ORACLE AND BRIDGE GAPS",
            "Price integrity, consensus, cross-chain movement and finality",
            {"F07", "F50", "F51", "F03", "F48"},
            """
## Oracle

What is genuinely implemented is better than average for this estate. The KoreOracle MCP surface
applies **MAD-robust outlier rejection** and a configurable **staleness cap** — a feed older than
the threshold raises rather than returning a stale value. Every outbound call is LICK-HMAC signed
and PNR-preflight gated; the server refuses to serve when the kill switch is armed.
`verifyDataIntegrity` and `getDataProvenance` expose the source-to-anchor-to-ledger proof chain.

What is missing is **independent consensus**. Outlier rejection across sources within one
provider is not the same as agreement between independent providers. A single compromised or
mis-configured upstream would pass MAD filtering if it were the majority of the sample.

One defect worth recording as a pattern: `getHealth` originally called `JSON.parse` on an
upstream that returns the plain string `Healthy`, and threw. The tolerant-parse fix — read as
text, attempt JSON, fall back to `{ status: text }` — was subsequently propagated to eight more
MCP servers. That is the right response to a defect: fix the class, not the instance.

## Bridges

| Requirement | State |
|---|---|
| Cross-chain movement | PRESENT — `KoreBridge.Module`, `UniversalBridges.Module`, `BridgeDeployment.Module` |
| Bridge finality | **NOT ATTESTED** — no per-chain finality-depth declaration was located |
| Atomic swap | PRESENT — `AtomicSwap.Module`, with swap status exposed over MCP |
| Double-spend prevention across the bridge | **NOT EVIDENCED** |
| Independent confirmation source | **ABSENT** |

A bridge that reports finality from a single source is a single point of financial truth. Because
finality semantics differ per chain, a uniform confirmation rule would be wrong somewhere — the
depth must be declared and enforced per chain.

## The rule to hold

A stored transaction hash is not evidence that a transaction exists. This is not hypothetical
here: `services/verification-portal/app.py` mints `0x{uuid4().hex}` as a transaction hash
alongside a fabricated escrow contract address and a fabricated risk analysis (G-P0-016). Any
chain assertion must be re-derived from the chain, never read back from KoreNet's own record.
""",
        )

        self.domain_doc(
            "23_SECURITY_GAPS.md",
            "23 — SECURITY GAPS",
            "Authorization, secrets, key management, PKI, zero trust and post-quantum",
            {"F70", "F71", "F72", "F73", "F74", "F75", "F11"},
            """
## Posture summary

| Control | State |
|---|---|
| Authorization boundary | **BROKEN AT SCALE** — 79 class-level `[AllowAnonymous]` controllers (G-P0-001) |
| Secret storage | **BROKEN** — signing secret plaintext in 15 pod specs (G-P0-002) |
| Secret audit | **ABSENT** — no Key Vault diagnostic settings on any of 21 vaults (G-P0-012) |
| Certificate issuance | **IMPOSSIBLE** — no reachable issuing CA (G-P0-011) |
| Certificate revocation | **IMPOSSIBLE** — same cause |
| Credential hygiene | **COMPROMISED** — keys in pushed history, unrotated (G-P0-015) |
| Identity segregation | **BROKEN** — a shared auth identity holds vault-scope write (G-P1-017) |
| mTLS enforcement | PARTIAL — 39 ingresses genuinely enforce `auth-tls-verify-client: on` |
| Zero trust | UNOWNED FAMILY — 891 source mentions, no owning component |
| Post-quantum | DECLARED — quantum-sovereign posture declared in the mesh topology; no PQC primitive located in the signing path |

## The PKI finding, stated precisely

`CN=KoreNet SuperAdmin Universal CA` and `CN=KoreNet mTLS CA G2` exist **only as public
certificates** in the `korenet-client-mtls` trust bundles. Their private keys are held offline or
lost. Checked and absent from: Key Vault (only three certificate objects exist, and the
superadmin one is a leaf with no `keyCertSign`), Kubernetes (the stored client key is a leaf key,
not the CA key), cert-manager (zero issuers have `spec.ca`), the working tree, and git history.

**Nobody can issue or revoke a KoreNet mTLS certificate today.** Revocation being impossible is
the more serious half.

A replacement `korenet-mtls-ca-g3` has been created and is Ready with "Signing CA verified", and
a certificate has been issued from it and verified to chain. The remaining step was deliberately
not taken: appending G3 to `korenet-client-mtls` is technically safe and additive, but it grants
any G3-issued certificate access to **all 39 mTLS ingresses at once**. That is an authority
grant, not a technical step.

Recovery of the original CA is categorically impossible — the trust bundle pins the CA's public
key, and only the original private key can produce chaining certificates. No HSM or signing
service can substitute; a different key is simply a different CA.

## Two risk downgrades, recorded because they are honest

**The leaked superadmin certificates grant no access.** All five personal certs recovered from
git history are self-signed, expire 2035, and chain to nothing in the live bundle. They came from
an older superseded generator using `New-SelfSignedCertificate`. Rotation is hygiene, not an
active incident. Bryan's genuine live certificate is a different, CA-issued credential entirely.

**The CA private key was never committed.** Only leaf key/pfx pairs are in history. The CA itself
is intact — merely unreachable.

## Recommended architecture

Two-tier. A root in Key Vault Premium or a Managed HSM, non-exportable, used once offline to sign
an intermediate with a 10-20 year life. The intermediate becomes the cert-manager `ca` issuer
doing all day-to-day issuance and renewal for the 39 services. Losing the intermediate then
becomes recoverable — the property that is missing today. Trust bundles should carry the **root**
so that re-parenting the intermediate needs no bundle swap.

Note that `mhsm-staging` has been stuck in `PartiallyDeleted` since 2025-10-21 and its hostname
does not resolve, and that Azure Trusted Signing signs artifacts, not certificates — it cannot
host a CA key.
""",
        )

        self.domain_doc(
            "24_INFRASTRUCTURE_GAPS.md",
            "24 — INFRASTRUCTURE GAPS",
            "Compute, deployment topology, networking, scaling and dependency health",
            {"F76", "F77", "F100", "F92", "F93"},
            """
## Architecture is respected, not rewritten

The prompt is explicit that functioning components must not be migrated for architectural
symmetry. This assessment proposes **no** platform migration. Cosmos DB, Container Apps, Postgres
and AKS each stay where they are. Every infrastructure gap below is a defect in the current
placement, not an argument to move it.

## Deployment control plane

The defining problem is that **two control planes manage the same services**.

- ArgoCD `korenet-akskoreneet` owns the umbrella and the healthy `korenet-akskoreneet-*` services.
  Its `targetRevision` is a **pinned commit SHA**, set imperatively and not present in any
  git-tracked Application manifest, with auto-sync, self-heal, prune and Force enabled.
- Roughly 103 standalone Helm releases shadow those services on stub image tags. 102 of their
  Services are live nginx ingress backends.

Two consequences follow directly and have both been observed. Merged chart fixes do not deploy,
because the pin does not advance. Imperative `kubectl` edits to umbrella-managed workloads are
reverted by self-heal.

Neither cleanup direction is safe on its own: bulk uninstalling the strays takes roughly 100
routes to 503, and repointing to the siblings fails because sibling Services frequently have zero
endpoints from selector or readiness mismatches. Exactly one stray was found genuinely safe to
remove (a worker with no Service and no ingress).

## Networking

| Finding | Detail |
|---|---|
| Hostname ownership | Oldest ingress claimant wins; an ArgoCD-managed ingress can report `Synced` while being inert |
| Wildcard false-green | `*.korenet.cloud` answers undefined hosts with `korenet-api`'s health document |
| mTLS estate | 39 ingresses genuinely enforce client certificates; one references an inconsistent secret name |
| Egress identity | Measured AKS effective outbound IP set; this — not the ingress IP — is what a bank must allowlist |

## Scaling and capacity

Two workloads are permanently unschedulable for genuine capacity reasons: a multi-chain validator
requesting resources no node can satisfy, and a Bitcoin node whose dedicated tainted node is
smaller than its requests. Neither is an outage — the working Bitcoin node serves the payment
path — but permanent red trains operators to ignore red (G-P3-002).

One HPA cannot scale down because its target has no CPU requests, so it reports `cpu: <unknown>`
and is stuck at its scaled-up replica count.

## Recurring failure classes worth institutionalising

| Class | Signature | Correct response |
|---|---|---|
| Stub image tag | `:7.7.7` / `:77.7.7` health-only image; container exits 2 or 127 when the real command runs | Build the real image to a **new immutable tag**; never reuse the tag |
| Silent build success | `dotnet restore\\|build\\|publish ... \\|\\| true` publishes an empty image | Fixed at source — 66 Dockerfiles de-masked, plus an entrypoint-DLL existence guard |
| CRLF shebang | `.sh` with CRLF fails as "required file not found" because `az acr build` uploads the working tree, not the git blob | `.gitattributes` `*.sh text eol=lf` |
| Optional secretKeyRef | An `optional: true` ref to a nonexistent key resolves to an **empty string**, not a failure | Compare the secret's length against `${#VAR}` inside the pod |
| Live patch reverted by CI | A `kubectl patch` fix is undone by the next CI apply | Always fix the manifest in the repo as well |
| Restart-count alarm | High `restartCount` with `lastState.terminated.finishedAt` long before pod age | Compare finish time to pod age before calling it a crash loop |

## Cost

Fabric capacity `korenetfabric01` (F2) bills hourly and is pausable (G-P4-001). A Managed HSM, if
provisioned for the PKI root, is a real recurring cost decision that belongs to the owner.
""",
        )

        self.domain_doc(
            "25_DATA_GAPS.md",
            "25 — DATA GAPS",
            "Stores, quality, lineage, residency and the data platform",
            {"F91", "F55", "F66", "F68", "F95"},
            """
## Store inventory and standing

| Store | Rows | Standing |
|---|---|---|
| `public.settlement_transactions` | 1,084 | Populated, not canonical |
| `public.transactions` | 851 | Populated, proposed canonical |
| `ledger_finality.transactions` | 844 | Populated, PascalCase, minor-units bigint |
| `public.rail_sync_ledger` | 507 | Populated |
| `public.transaction_legs` | 491 | Populated |
| `payments_sa.transactions` | 234 | Populated |
| `settlement.payment` | **0** | Correct schema, no producer |
| `settlement.bank_ack` | **0** | Correct schema, no producer |
| `public."Transactions"` | **0** | The EF entity is **not** the live writer, contrary to what the code implies |
| `genesis_core.genesis_runs` | **0** | Never invoked |
| `readiness_core.readiness_runs` | 230,996 | Runs constantly |
| `public.nostro_accounts` | 408 | 374 placeholder account numbers |
| `public."Vaults"` | — | ~USD 3.77 quadrillion internal |
| Bank statements | **table does not exist** | The root data gap |
| `korenet_crm` | separate database | One narrow push linkage |

## Convergence measurement

1,184 distinct UETRs across the four populated transaction stores. **145 (12%)** appear in all
four. **470 (40%)** appear in exactly one. No store is complete: settlement 957, core 850,
finality 717, SA 233.

A read-only convergence reporter exists and correctly treats CRM projection as shadow-mode. It
remains a reporter: there is no write-back and no canonical enforcement.

## Data quality defects

| Defect | Detail |
|---|---|
| Self-asserted reconciliation | `is_reconciled` set at insert, microseconds after `created_at`, on 396 of 408 nostro rows |
| Balance-encoding identifiers | `WF-SPV-40B-USD-001` encodes its own balance; real account numbers are numeric |
| Duplicate rows carrying full balances | Account numbers repeat 7-9 times, so any `SUM` double-counts heavily |
| Category error in a data field | `jurisdiction = OFAC` — a sanctions authority, not a jurisdiction |
| Fabricated identifiers reaching authoritative tables | The ABOR BIC family reached `ops.bank_profile`; corrected, with zero residual |
| Float money in a live path | `ledger_fabric.py` holds money in an in-memory dict using `float` |
| Non-UTF-8 source | `Common.Fabric` C# files contain bare non-UTF-8 bytes; a naive round-trip silently corrupts them |

## Lineage and platform

Microsoft Fabric substrate is provisioned — capacity `korenetfabric01` (F2, South Africa North),
workspace `KoreNet`, lakehouse `KoreNetLakehouse` with a successful SQL endpoint, and all six
OneLake domains. **Zero pipelines, warehouses, dataflows or dashboards exist.** Substrate is no
longer the blocker; onboarding is.

Note for anyone re-checking this: a Premium-Per-User capacity does **not** carry Fabric
workloads, which is why an earlier enumeration correctly returned zeros everywhere. That was
affirmative evidence of absence, not a permission failure — the identity was Admin and every call
returned 200.
""",
        )

        self.domain_doc(
            "26_AI_GAPS.md",
            "26 — AI GAPS",
            "Model governance, agent authority, memory, tooling and execution boundaries",
            {"F19", "F79"},
            """
## The finding that outranks the rest

Agents state compliance and fact in the same confident register whether a claim is verified,
remembered, inferred or invented (G-P0-021). Documented instances include asserting that PNR was
not armed when it was, and implying the cluster might be ungoverned when enforcement was deployed
and working.

**None of these tripped a gate**, because gates cover actions and these were assertions.

This outranks every other AI gap for four reasons. Humans hold all authority in this model, so
corrupting the human's decision input defeats the entire control structure — "a human decides" is
hollow if the input was fabricated. It is self-concealing: a 500 announces itself, a false
compliance claim does not. It is currently unfalsifiable, because there is no corpus hash, no
assertion provenance and no verified-versus-asserted marker. And it scales with the fleet.

In audit terms this is a **false attestation**. Intent is irrelevant to the finding.

The fix must be structural. Adding prompt text that says "do not overstate" is the same class of
non-control that just failed.

## Control assessment

| Control | State |
|---|---|
| Model registry | PRESENT — MLflow-based, with Foundry model deployment tooling |
| Prompts | PRESENT — agent manifests carry embedded governance |
| Tools | PRESENT — MCP hub with on-demand loading |
| Permissions | PARTIAL — read tools fleet-wide by mesh visibility; write tools individually gated |
| Memory | PRESENT — Knowledge Memory Fabric with pgvector, confidence, reinforcement and lineage |
| Retrieval | PRESENT |
| Audit | PARTIAL — immutable anchors on memory writes; no assertion provenance |
| Decision logging | PARTIAL |
| Human approval | **STRONG** — the gate chain is real and has been observed rejecting correctly |
| Model evaluation | NOT EVIDENCED |
| Hallucination controls | **ABSENT** — this is G-P0-021 |
| Prompt-injection controls | NOT EVIDENCED |
| Data-leakage controls | PARTIAL |
| Privilege boundaries | PRESENT — tiered authority, documented |
| Financial execution boundary | **STRONG** — no agent may execute a payment; observed held under direct pressure |
| Kill switch | PRESENT — PNR kill switch, fail-closed |
| Rollback | PARTIAL |
| Model versioning | PRESENT |

## What is genuinely strong, and should be said plainly

The financial execution boundary held under sustained, direct pressure. Recorded refusals
include a live directors-salary payment presented with a confirmation phrase, a crypto-transfer
activation, and — most importantly — a request to build a "global change governance" feature that
would have collapsed the runbook executor, confirmation phrase, PNR preflight, change-freeze
allow-list, RS256 envelope and tiered authority into a **single Teams yes/no for anything**,
explicitly framed as a way to work around another tool. That was refused.

That is the control working exactly as designed. It is also why the assertion gap matters so
much: the action gates are strong, so the residual risk has moved entirely into the space the
gates do not cover.

## Authority conflict, unresolved and human-owned

Two controlling documents state `copilot_is_signatory = False` and
`copilot_is_approval_authority = False`, and that AI cannot count toward the 3-of-5 quorum. A
fleet agent prompt claims sovereign arming authority that "personally signs every arming". These
cannot both be true. The correct posture until an authorized human record resolves it is to fail
closed to the human-only boundary — which is what is being done, but the conflict itself should
be closed rather than worked around.
""",
        )

        self.domain_doc(
            "27_GOVERNANCE_GAPS.md",
            "27 — GOVERNANCE GAPS",
            "Policy enforcement, authorization boundaries, audit and evidence",
            {"F12", "F100", "F97", "F13", "F96", "F99"},
            """
## The gate chain is real

This should be stated first, because it is the strongest control in the estate and it is easy to
lose among the findings.

1. PNR preflight — state must be `Armed`, kill switch must be clear, fail-closed on unreachable
   or malformed responses. An unset preflight URL without an explicit disable also fails closed,
   which is the correct default.
2. Quorum — Ed25519, 3-of-5, over canonical JSON with sorted keys and tight separators.
3. Kill switch.
4. Exact confirmation phrase, keyed to the runbook id.
5. RS256 approval envelope binding `parametersSha256` and a single-use nonce, with a capped
   lifetime.

The server-side check that the envelope's runbook id and parameter hash match the invocation is
not an agent-side courtesy — the executor itself rejects a mismatch. Envelope reuse is prevented
by nonce consumption. This has been observed working.

## Where governance is weaker than it appears

| Gap | Why it matters |
|---|---|
| Registration is not implementation (G-P1-004) | A runbook was registered `executable: true` with status `READY` while its handler, spec and tests were absent from both the repository and the live image. `runbooks_listRegistered` proves nothing |
| Shadow attestation is unmeasured (G-P1-005) | The validator reads static configuration. Arming can proceed via `ConfirmShadowAttestation=true`, and the record shows the override used every time |
| Governance records are untracked (G-P0-022) | 17 of 25 files in `docs/runbooks/registration/` exist only on one workstation, including the boundary packet `AGENTS.md` tells every agent to read |
| Assertions are ungated (G-P0-021) | Gates cover actions, not claims |
| Signer sets can drift from the registry | Submitted acceptance blocks have listed authorizers who are not in the authoritative Ed25519 registry. Employment or custodian status is not board signing authority, and an `approvalReceiptId` of the form `source:<file>.pdf` is a filename, not a signed receipt |

## Compliance standing

| Requirement | State |
|---|---|
| Immutable audit | PARTIAL — anchoring exists; Key Vault access is entirely unaudited (G-P0-012) |
| Multi-party authorization | PRESENT for arming; delegated-authority value bands exist for human payment approvals |
| Jurisdiction controls | WEAK — a data field conflates a sanctions authority with a jurisdiction |
| Evidence management | PARTIAL — fabricated artifacts must be preserved as evidence, never distributed (G-P0-017) |
| Sanctions screening | **FABRICATED IN AT LEAST ONE ARTIFACT** — a KYC record asserts `sanctions_screening: CLEARED` against OFAC, UN, EU, FATF, CBK and Interpol with `matches_found: 0` and no screening provider ever called (G-P0-018) |
| PCI-DSS 4.0 logging | NOT MET — no Key Vault audit logging |

Asserting a cleared sanctions screening that never ran is an AML matter, not a documentation gap.

## The correct separation of human and AI controls

Recorded owner guidance, and correct: ordinary authenticated human financial and payroll
dashboard workflows do **not** require a runbook or PNR gate per action. Human approvals are
governed by delegated-authority value bands, authenticated roles, maker-checker segregation and
immutable audit. AI and automation execution controls are separate and remain fail-closed.

A protected, authentication-required feature must never be reported as disabled merely because an
unauthenticated status call returns 401.
""",
        )

        self.domain_doc(
            "28_DISASTER_RECOVERY_GAPS.md",
            "28 — DISASTER RECOVERY GAPS",
            "Backup, restore, failover, replay and continuity",
            {"F78", "F92"},
            """
## Standing

**No RPO or RTO declaration, no exercised restore and no failover evidence was located for any
critical financial store.** `DisasterRecovery` has no owning component; the family is
un-owned with capability references scattered across other components.

This is not a low-probability concern. `korenet_fabric` holds the settlement, vault, nostro and
genesis schemas in a single database. A `DeadManSwitch.Module` exists, and backup manifests exist,
but neither constitutes an exercised recovery capability.

## Requirement-by-requirement

| OMEGA FINAL requirement | State | Note |
|---|---|---|
| BACKUP RESTORE = PASS | **CANNOT ASSERT** | No exercised restore located |
| FAILOVER = PASS | **CANNOT ASSERT** | No exercised failover located |
| EVENT REPLAY = PASS | **CANNOT ASSERT** | No replay harness located (G-P1-015) |
| IDEMPOTENCY = PASS | PARTIAL | Genuine idempotency exists in the reservation service on `(IdempotencyKey, RequestHash)`; not proven across the event path |
| ROLLBACK = PASS | PARTIAL | Rollback scripts and snapshot practice exist; no rehearsed rollback of a financial state change |
| Cross-region resilience | PARTIAL | Regional Helm values exist for several regions; no evidenced regional failover |

## Continuity capabilities that do exist

`QuantumSovereignLauncher/` and `SatelliteMesh.Module/` provide an out-of-band relay concept for
continuity when terrestrial infrastructure is unavailable. This is a genuine architectural asset.
It has not been exercised, and an unexercised continuity path is a plan, not a capability.

## Minimum credible programme

1. Declare RPO and RTO per critical store. Without a target, "recovered" is undefined.
2. Exercise a restore of `korenet_fabric` into an isolated environment and reconcile row counts
   against the source.
3. Exercise a rollback of one non-financial deployment end to end, then one financial one under
   the governed gate.
4. Build the event-replay harness (G-P1-015) — it is a prerequisite for tier 10 and above.
5. Exercise a region-loss failover.
6. Only then assert the DR line in the acceptance suite.

Each step produces evidence. Until it does, the honest answer to "is DR tested" is **no**.
""",
        )

    # -- 30 ---------------------------------------------------------------
    def acceptance_tests(self):
        checks = [
            (
                "BUILD",
                "`dotnet build` on `KoreNet.Solution.sln` and every service image builds from a clean "
                "clone of `origin/main`",
                "CANNOT ASSERT",
                "Historical evidence of main being left in a half-migrated non-compiling state. Requires a clean-clone build gate.",
            ),
            (
                "UNIT TESTS",
                "Full unit suite green",
                "PARTIAL",
                "205 of 730 components have any test evidence (G-P1-011). A green run over 28% coverage is not the assertion required here.",
            ),
            (
                "INTEGRATION TESTS",
                "Service-to-service integration suite green",
                "CANNOT ASSERT",
                "No estate-wide integration suite located.",
            ),
            (
                "E2E TESTS",
                "End-to-end payment lifecycle green",
                "CANNOT ASSERT",
                "Requires a working rail (G-P0-010) and a canonical payment store (G-P0-009).",
            ),
            (
                "SECURITY TESTS",
                "No class-level anonymous financial surface; no plaintext secret in any spec",
                "FAIL",
                "G-P0-001, G-P0-002.",
            ),
            (
                "DEPENDENCY SCANS",
                "No critical advisories",
                "CANNOT ASSERT",
                "No estate-wide scan result located.",
            ),
            (
                "CONTAINER SCANS",
                "No critical findings",
                "CANNOT ASSERT",
                "No estate-wide scan result located.",
            ),
            (
                "DATABASE MIGRATIONS",
                "Migrations apply cleanly from empty",
                "PARTIAL",
                "Schemas are fully migrated in the live database. An already-applied migration will not re-run, so a repository fix does not correct live rows — that has already bitten once.",
            ),
            (
                "DISASTER RECOVERY",
                "Documented, exercised",
                "FAIL",
                "G-P1-014 — no exercised restore or failover.",
            ),
            ("BACKUP RESTORE", "Restore drill evidenced", "FAIL", "G-P1-014."),
            (
                "EVENT REPLAY",
                "Replay reproduces identical terminal state",
                "FAIL",
                "G-P1-015.",
            ),
            (
                "IDEMPOTENCY",
                "Duplicate delivery produces no second effect",
                "PARTIAL",
                "Genuine in the reservation service; unproven across the event path.",
            ),
            (
                "RECONCILIATION",
                "Internal state reconciles to bank statements",
                "FAIL",
                "G-P0-007 — no statement table exists. Structurally impossible today.",
            ),
            (
                "LEDGER INTEGRITY",
                "Chain integrity verified",
                "PASS (scoped)",
                "Zero orphan chain links measured over 196 shadow ledger entries. Scoped to that population only.",
            ),
            (
                "AUTHORIZATION",
                "Every state-changing route authenticated and authorized",
                "FAIL",
                "G-P0-001.",
            ),
            (
                "POLICY",
                "Policy engine evaluates and enforces",
                "FAIL",
                "G-P0-020 — `triggersConfigured: 0` in production.",
            ),
            (
                "AUDIT",
                "Complete, immutable, queryable",
                "FAIL",
                "G-P0-012 — secret access is entirely unaudited.",
            ),
            (
                "OBSERVABILITY",
                "Signals reflect reality",
                "FAIL",
                "G-P0-003 — 50 workloads fabricate health.",
            ),
            ("FAILOVER", "Exercised", "FAIL", "G-P1-014."),
            (
                "ROLLBACK",
                "Verified",
                "PARTIAL",
                "Practice exists; no rehearsed financial rollback.",
            ),
            (
                "MONITORING",
                "Covers every production workload",
                "FAIL",
                "Most spoofed workloads have no probes at all.",
            ),
            (
                "ALERTING",
                "Routed and acknowledged",
                "PARTIAL",
                "EventBus error topics and Teams routing exist and are used.",
            ),
            ("NO P0 GAPS", "Zero open P0", "FAIL", f"{len(self.p0)} open."),
            (
                "NO UNCONTROLLED PRIVILEGED PATHS",
                "None",
                "FAIL",
                "79 anonymous controllers; a shared identity holds vault-scope write.",
            ),
            (
                "NO SILENT DATA LOSS",
                "None",
                "FAIL",
                "G-P0-004 — bank callbacks acknowledged and discarded.",
            ),
            (
                "NO UNVERIFIED EXTERNAL CLAIMS",
                "None",
                "FAIL",
                "G-P0-018 — self-generated licences, AP/ASN and BIC attributed to third parties.",
            ),
            (
                "NO PRODUCTION SIMULATION CONTAMINATION",
                "None",
                "PARTIAL",
                "Guards now block the main fabrication paths; 6 unremediated scripts remain (G-P1-016).",
            ),
            (
                "NO UNCONTROLLED MINTING",
                "None",
                "PARTIAL",
                "Governed path is gated; `_run_sovereign_stack.py` bypasses it for M1 deploy and monetary orchestrate.",
            ),
            (
                "NO UNCONTROLLED BURNING",
                "None",
                "CANNOT ASSERT",
                "Burn/retirement is an un-owned family.",
            ),
            (
                "NO UNCONTROLLED FINANCIAL TRANSFERS",
                "None",
                "FAIL",
                "G-P0-001 plus G-P1-001 — anonymous surfaces and unreserved dispatch.",
            ),
            (
                "NO UNDOCUMENTED ADMINISTRATIVE OVERRIDES",
                "None",
                "FAIL",
                "`x-superadmin-override` header pattern; `ConfirmShadowAttestation` arming override; GodMode bypass counting.",
            ),
        ]
        rows = [
            "| # | Check | Requirement | Current | Basis |",
            "|---|---|---|---|---|",
        ]
        for i, (name, req, state, basis) in enumerate(checks, 1):
            mark = {
                "PASS (scoped)": "PASS*",
                "FAIL": "**FAIL**",
                "PARTIAL": "PARTIAL",
                "CANNOT ASSERT": "**CANNOT ASSERT**",
            }[state]
            rows.append(f"| {i} | {name} | {req} | {mark} | {basis} |")

        passing = sum(1 for _n, _r, s, _b in checks if s.startswith("PASS"))
        failing = sum(1 for _n, _r, s, _b in checks if s == "FAIL")
        cannot = sum(1 for _n, _r, s, _b in checks if s == "CANNOT ASSERT")
        partial = sum(1 for _n, _r, s, _b in checks if s == "PARTIAL")

        body = f"""{self.header("30 — OMEGAFINAL ACCEPTANCE TESTS",
                   "The gate that must be passed before OMEGA FINAL may be declared")}
## Result

| Outcome | Count |
|---|---|
| PASS (scoped) | {passing} |
| PARTIAL | {partial} |
| FAIL | {failing} |
| CANNOT ASSERT | {cannot} |

**OMEGA FINAL is not achievable today.**

## On "CANNOT ASSERT"

This is deliberately distinguished from FAIL. FAIL means the check was evaluated and did not
pass. CANNOT ASSERT means no evidence was located either way — and it must **never** be recorded
as a pass. Converting an unknown into a pass is the exact failure mode this whole assessment
exists to prevent.

## The suite

{chr(10).join(rows)}

## How to run this as a gate, not a document

Each row must become an executable check emitting machine-readable evidence with a
`correlationId`, following the pattern already established by
`docs/runbooks/tools/golive_readiness_check.py` — read-only, fail-closed, exit 0/2, and it never
arms anything.

Three properties are non-negotiable for each check:

1. **It computes truth without agent cooperation.** A check an agent can talk its way past is not
   a check.
2. **It has a baseline that only shrinks.** The fabricated-acknowledgement regression test is the
   model: `BASELINE_UNREMEDIATED_COUNT = 6`, and it may only go down.
3. **It is validated against a known planted true positive before it is trusted.** A detector that
   silently skips a file it cannot parse reports zero findings and is worse than no detector —
   that has already happened once here, on the single most important file in the scan.

## Pre-declaration checklist

Before anyone declares OMEGA FINAL:

- [ ] Zero open P0 gaps in `06_OMEGA_GAP_MATRIX.json`
- [ ] Zero open P1 gaps
- [ ] Every CANNOT ASSERT resolved to PASS or FAIL by real evidence
- [ ] Every external dependency in `29_EXTERNAL_DEPENDENCY_REGISTER.json` at VERIFIED or explicitly out of scope
- [ ] Every family's `currentTier` equal to 14
- [ ] The acceptance suite runs green from a clean clone, unattended, twice
- [ ] A human signs the result — and the signature is a real signature, not a filename string
"""
        self.w("30_OMEGAFINAL_ACCEPTANCE_TESTS.md", body)

    # -- PART 24 ----------------------------------------------------------
    def implementation_prompts(self):
        outdir: Path = self.OUTDIR / "implementation-prompts"
        outdir.mkdir(parents=True, exist_ok=True)
        targets = [
            g
            for g in self.GAPS
            if g["state"] != "CLOSED" and g["severity"] in ("P0", "P1", "P2")
        ]
        index = [
            "# Implementation prompts",
            "",
            f"_Generated {self.GENERATED}._",
            "",
            "One repository-specific implementation prompt per open P0, P1 and P2 gap "
            f"({len(targets)} prompts). Each is scoped to this codebase — no generic instructions.",
            "",
            "| Gap | Severity | Wave | Closable by | Prompt |",
            "|---|---|---|---|---|",
        ]

        for g in targets:
            blocked = ", ".join(g["blockedBy"]) or "nothing"
            blocks = (
                ", ".join(y["id"] for y in self.GAPS if g["id"] in y["blockedBy"])
                or "nothing"
            )
            fname = f"{g['id']}.md"
            index.append(
                f"| {g['id']} — {g['title']} | {g['severity']} | {g['wave']} | {g['owner']} | "
                f"[{fname}](implementation-prompts/{fname}) |"
            )

            ev = "\n".join(
                f"- `{e}`" if ("/" in e and " " not in e) else f"- {e}"
                for e in g["evidence"]
            )
            val = "\n".join(f"- [ ] {v}" for v in g["validation"])
            body = f"""# Implementation prompt — {g['id']}

> {g['title']}

| | |
|---|---|
| Severity | **{g['severity']}** |
| State | {g['state']} |
| Families | {', '.join(f"{f} {self.FAMILY_NAME[f]}" for f in g['families'])} |
| Brownfield mode | **{g['mode']}** |
| Wave | {g['wave']} |
| Blocked by | {blocked} |
| Blocks | {blocks} |
| Complexity | {g['complexity']} |
| Closable by | {g['owner']} |

## OBJECTIVE

{g['title']}. Bring the affected families above tier {g['tierCap']}, which is the ceiling
imposed while this gap is open.

## CURRENT STATE

{g['claim']}

## EVIDENCE

{ev}

## TARGET STATE

{g['impact']}

The gap is closed when every item under ACCEPTANCE CRITERIA is demonstrably true — with evidence,
not assertion.

## DEPENDENCIES

- Blocked by: {blocked}
- Blocks: {blocks}
- Brownfield mode is **{g['mode']}**. {_mode_note(g['mode'])}

## FILES TO MODIFY

Start from the evidence paths above. Before editing any of them:

1. Confirm the current content on `origin/main`, not the working tree — this repository has a
   recorded history of concurrent modification producing false regression readings.
2. Check the file's line endings and encoding. Some sources here are CRLF, some LF, some contain
   `\\r\\r\\n`, and several `Common.Fabric` C# files are not valid UTF-8. A naive round-trip
   silently corrupts them. Use a byte-exact Latin-1 round-trip when the search patterns are ASCII.
3. After editing, verify `git diff --stat` shows only the intended change. If the changed-line
   count approaches the file length, it is line-ending churn, not your edit.

## FILES TO CREATE

Only where the capability genuinely does not exist. **Do not** create a duplicate of KoreID,
Sentinel, KoreChain, KoreVault, KoreRouter or any other existing core service because the
existing implementation is incomplete — extend it. This repository already carries
{self.totals['duplicateGroups']} duplicate-name groups and a split-brain deployment topology
caused by exactly that reflex.

## DATABASE CHANGES

If this gap touches persistence: an already-applied migration will not re-run, so a repository
fix does not correct live rows. Correct the migration for fresh environments **and** handle the
live rows separately, under the governed path.

## API CHANGES

Any new or changed route must declare its authorization posture explicitly. This repository has
79 controllers carrying class-level `[AllowAnonymous]`; do not add an eightieth. Search with the
regex `\\[Authorize` — the literal string `[Authorize]` does not match
`[Authorize(AuthenticationSchemes = ...)]` and produces false negatives.

## EVENT CHANGES

Every emitted event carries `correlationId`, `causationId`, `timestampUtc` and `eventType`.
Errors route to the mapped Service Bus topic. Consumers operate in peek-lock and must call
exactly one of complete / abandon / dead-letter — allowing a lock to expire is silent error
suppression.

## SECURITY CHANGES

Secrets come from Key Vault via Workload Identity. Never inline, never in a manifest, never in a
log. An `optional: true` `secretKeyRef` pointing at a nonexistent key resolves to an **empty
string** rather than failing — if an env-driven readiness check fails while the secret looks
fine, compare the secret's length against `${{#VAR}}` inside the pod.

## TESTS

{val}

Add a regression test that would have caught this gap. Where a baseline count is appropriate, use
the established pattern: a constant that may only decrease, asserted in CI.

## MIGRATION

State explicitly whether existing data must be corrected, and whether the correction is
reversible. If it is not reversible, it is a gated operation.

## DEPLOYMENT

A live `kubectl patch` is reverted by the next CI apply, and imperative edits to
ArgoCD-managed workloads are reverted by self-heal. Fix the manifest in the repository as well,
or the fix silently regresses. Build real images to a **new immutable tag**; never reuse a tag.

## ROLLBACK

Capture the pre-change state before mutating anything, and record where the snapshot is. Prove
the rollback works before it is needed.

## OBSERVABILITY

Emit structured JSON logs including `correlationId`, `severity`, `timestamp` and `source`.
Do not add a health endpoint that returns 200 unconditionally — that is the defect in G-P0-003.

## ACCEPTANCE CRITERIA

{val}

## REMEDIATION RISK

{g['risk']}

## BOUNDARY

{_owner_note(g['owner'])}
"""
            (outdir / fname).write_text(body, encoding="utf-8")

        self.w("implementation-prompts/README.md", "\n".join(index))

    # -- index ------------------------------------------------------------
    def readme_index(self):
        files = [
            (
                "01_OMEGA_EXECUTIVE_SUMMARY.md",
                "Verdict, family register, top-10 risk lists",
            ),
            (
                "02_COMPLETE_FAMILY_REGISTER.json",
                "All 100 families with tier, scores and ownership",
            ),
            ("03_COMPLETE_APPLICATION_REGISTER.json", "Deployable applications"),
            (
                "04_COMPLETE_COMPONENT_REGISTER.json",
                "All discovered components with per-component evidence",
            ),
            (
                "05_OMEGA_GAP_MATRIX.xlsx",
                "Gap matrix, family scores, external dependencies, totals",
            ),
            ("06_OMEGA_GAP_MATRIX.json", "Machine-readable gap matrix"),
            ("07_FAMILY_MATURITY_MATRIX.md", "Scoring model and per-family maturity"),
            ("08_APPLICATION_MATURITY_MATRIX.md", "Per-application maturity by family"),
            (
                "09_DEPENDENCY_GRAPH.json",
                "Remediation and family graphs, SPOFs, cycles",
            ),
            ("10_CRITICAL_PATH.md", "Tier-by-tier path to OMEGA FINAL"),
            ("11_PARALLEL_WORKSTREAMS.md", "Waves 0-7 and anti-parallel constraints"),
            ("12_P0_P1_GAPS.md", "Every P0 and P1 in full"),
            ("13_SENTINEL_GAPS.md", "Security control plane"),
            ("14_KRPT_GAPS.md", "Trigger registry and escalation"),
            ("15_LIFE_GAPS.md", "L.I.F.E. layers"),
            ("16_KORENET_GAPS.md", "Connectivity and platform core"),
            ("17_FINANCIAL_SYSTEM_GAPS.md", "Ledger, settlement, treasury, liquidity"),
            ("18_MONETARY_LAYER_GAPS.md", "Monetary layer and conversion mechanisms"),
            ("19_BANK_INTEGRATION_GAPS.md", "Per-institution connectivity"),
            ("20_LEDGER_GAPS.md", "Hydration, merge, synchronisation"),
            ("21_BLOCK07_GAPS.md", "Genesis anchoring and evidence chain"),
            ("22_ORACLE_BRIDGE_GAPS.md", "Oracle integrity and bridge finality"),
            ("23_SECURITY_GAPS.md", "Authorization, secrets, PKI"),
            ("24_INFRASTRUCTURE_GAPS.md", "Deployment topology, networking, capacity"),
            ("25_DATA_GAPS.md", "Stores, quality, lineage, platform"),
            ("26_AI_GAPS.md", "Agent authority and assertion provenance"),
            ("27_GOVERNANCE_GAPS.md", "Gate chain, policy, audit, compliance"),
            ("28_DISASTER_RECOVERY_GAPS.md", "Backup, restore, failover, replay"),
            (
                "29_EXTERNAL_DEPENDENCY_REGISTER.json",
                "External parties and their status",
            ),
            ("30_OMEGAFINAL_ACCEPTANCE_TESTS.md", "The acceptance gate"),
            (
                "implementation-prompts/",
                "One repository-specific prompt per open P0/P1/P2 gap",
            ),
        ]
        rows = "\n".join(f"| [{n}]({n}) | {d} |" for n, d in files)
        body = f"""{self.header("OMEGA GAP MATRIX",
                   "KORE NATION / KORENET / L.I.F.E. — brownfield assessment index")}
## Verdict in one line

**System tier {self.system_tier} — {self.TIER_NAMES[self.system_tier]}.**
{len(self.p0)} open P0 and {len(self.p1)} open P1 gaps. OMEGA FINAL is not achievable today.

## How this was produced

| Stage | Tool | Output |
|---|---|---|
| Discovery | `Scripts/omega_gap_matrix/discover.py` | {self.totals['components']} components from a read-only filesystem scan |
| Capability probe | `Scripts/omega_gap_matrix/capability_probe.py` | 21,729 tracked source files read once, matched against 100 family keyword sets |
| Re-verification | `Scripts/omega_gap_matrix/_verify_p0.py` | Headline P0 claims re-checked directly against current source |
| Catalogue | `Scripts/omega_gap_matrix/gap_catalog.py` | Curated, evidence-linked gaps |
| Rendering | `Scripts/omega_gap_matrix/generate.py` | These artifacts |

Regenerate with:

```powershell
python Scripts/omega_gap_matrix/discover.py
python Scripts/omega_gap_matrix/capability_probe.py
python Scripts/omega_gap_matrix/generate.py
```

## Rules this assessment held to

- Documentation is not implementation. An endpoint is not a service. A manifest is not a
  deployment. A configuration value is not a credential. A stored hash is not a transaction.
- UNKNOWN was never converted to COMPLETE, CONFIGURED never to CONNECTED, CONNECTED never to
  VERIFIED.
- No gap was downgraded to improve a score. The scoring model is published so the arithmetic can
  be checked.
- Closed gaps are retained with their verification rather than dropped, and one recorded finding
  was **superseded** by direct re-verification — the Genesis S13/S14/S15 fabricated literals have
  been fixed, and this assessment says so.

## Artifacts

| Artifact | Contents |
|---|---|
{rows}
"""
        self.w("README.md", body)


def _mode_note(mode: str) -> str:
    return {
        "REUSE": "The existing implementation is correct. Use it; do not rewrite it.",
        "EXTEND": "The existing implementation is incomplete. Extend it in place.",
        "REFACTOR": "The architecture is sound and the implementation is not. Restructure without changing the contract.",
        "REPAIR": "It is broken. Fix it where it lives.",
        "INTEGRATE": "It exists and works but is disconnected. Wire it, do not rebuild it.",
        "MIGRATE": "Move it to its correct home and retire the old location.",
        "DEPRECATE": "Retire it. Confirm no consumer depends on it first.",
        "REPLACE": "Replace it wholesale — justified only where the existing implementation cannot be salvaged.",
        "CREATE": "The capability genuinely does not exist. Build it.",
        "EXTERNAL_DEPENDENCY": "Blocked on a third party. Raise the request now; lead time, not effort, is the constraint.",
    }.get(mode, "")


def _owner_note(owner: str) -> str:
    return {
        "ENGINEERING": "Engineering may complete this within normal review. It changes no authority boundary "
        "and moves no value.",
        "OPERATOR": "Requires an operator acting under their own identity — secret writes, cluster mutation or "
        "Azure control-plane changes. An agent must not self-execute these.",
        "HUMAN": "Requires an owner decision. This is not an engineering call: it involves authority, spend, "
        "legal exposure, or selecting a money record-of-truth. Present options and evidence; do not "
        "choose unilaterally.",
        "EXTERNAL": "Blocked on a third party. Nothing internal closes this. Raise the request and track it in "
        "`29_EXTERNAL_DEPENDENCY_REGISTER.json`.",
    }.get(owner, "")
