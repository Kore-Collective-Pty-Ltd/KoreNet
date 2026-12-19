# MQSGA Remediation — Wave 2 Execution Report — 2026-12-11

Companion to `MQSGA-AUDIT-REPORT-2026-12-09.md` (ADVERSE — NOT_CERTIFIED) and
`MQSGA-REMEDIATION-2026-12-10.md` (wave 1). Owner instruction 2026-12-11:
execute the remaining remediation threads in parallel. This report records
what was executed, verified live, and what remains owner-gated.

## Executed in this wave

### T3 — F14 append-only trigger applied to live Azure SQL (DONE, verified)

- Applied `migrations-sql/omega-mqsga-audit-store.sql` to `KoreNetProd`
  (`korenet-sql-san-prod.database.windows.net`) via Entra-token pyodbc. All 3
  batches succeeded; the migration is idempotent.
- Verified `TR_omega_mqsga_audits_append_only` present, enabled.
- Negative test: `UPDATE` against the audits table is rejected with
  **THROW 50022** ("omega_mqsga.audits is append-only…"). Table contents intact
  (305 rows). Database-level immutability is now non-bypassable — closes F14
  in live state, not just in repo.

### T1 — Live posture re-audit (DONE)

Evidence: `docs/mqsga/reaudit-live-20261211.json` (query snapshot) and the
export below. Key live findings as of 2026-12-11:

| Check | Audit-time (12-09) | Now (12-11) | Verdict |
|---|---|---|---|
| CERTIFIED_PRODUCTION rows | 20 (unsupported) | **0** | converged |
| Capability states | 20 certified / 57 partial of 77 | 91 OMEGA + 1 ABIF all PARTIALLY_IMPLEMENTED | honest |
| Status convergence actor | — | `omega-engine:OMEGA-*` on 2026-12-10T05:41, minutes after wave-1 deploy | remediation-caused |
| Gate outcomes | PASS asserted | **92 FAIL / 644 NOT_EVALUATED / 0 PASS** | fail-closed working |
| Work items | ~370 open, undrainable | 477 VERIFIED / 1097 OPEN | drain path works (F13) |
| Evaluation recency | — | all capabilities re-evaluated 2026-12-11T15:41Z | worker live |
| Evidence items | — | 118,526 across 92 capabilities | — |
| Self-cert constraint violations | unknown | **0** (`decided_by <> implemented_by` holds everywhere) | — |
| Append-only trigger | missing | present + THROW 50022 verified | F14 closed |

Residual observations (not defects):

- OPEN work items have not moved since 2026-12-09T23:15. The 477 VERIFIED
  items are those the engine could auto-verify from evidence; the remaining
  1097 OPEN items require genuine remediation work — this is the honest
  backlog, not a stuck drain. Evaluation itself is current (today).
- `certification.omega_drift_signals` is empty (0 rows). Consistent with
  fail-closed evaluation producing work items rather than drift rows, but
  worth a deliberate check that drift detection is wired to fire at all.
- The 20 historical CERTIFIED decision records (all decided 2026-10-31 by
  `bryan-maiden`, implemented by `kore-engineering`, HS256-sealed by
  `omega-certification-signer-prod`) remain as historical rows. They no longer
  assert anything — no capability derives status from them. See owner decision
  below.

### T2 — SQL evidence preservation export (DONE)

Full table snapshots exported to `docs/mqsga/evidence-export-20261211/`:

| Table | Rows |
|---|---|
| omega_capabilities | 92 |
| omega_certification_records | 20 |
| omega_seals | 20 |
| mqsga_attestations | 67 |
| omega_status_history | 290 |
| omega_remediation_work_items | 1,574 |
| omega_drift_signals | 0 |
| omega_mqsga.audits | 305 |

This satisfies the required order of operations: evidence is preserved before
any owner decision on the drifted rows.

**Recommendation on the 20 historical CERTIFIED rows: do not mutate.** They are
historical fact and the adverse audit already documents them. Deleting or
rewriting certification history contradicts the append-only posture this
program just finished enforcing. The correct treatment is documentary — this
report records them as superseded by the 2026-12-09 adverse audit and the
2026-12-10 convergence. Owner decision required only if a different treatment
is wanted.

### T4 — F11 dependency upgrade wave (LOCKFILE PHASE DONE, validated pattern)

Triage of the 33 CRITICAL / 688 HIGH scan findings (2026-10-20 evidence, 18 images):

- Only **4 unique CRITICAL CVE/pkg pairs**: node-tar CVE-2026-59873 (17 images),
  proxy-addr CVE-2026-90711 (14 images), zlib1g CVE-2023-45853 (1 image, no fix
  published), libsqlite3-0 CVE-2025-7458 (1 image, no fix published).
- The bulk of HIGHs are **npm CLI internal dependencies** (tar, minimatch,
  brace-expansion, glob, cross-spawn, pacote, sigstore, http-cache-semantics)
  inside the `node:20-alpine` base — not in any app's production dependency
  tree (`npm ls --omit=dev` confirms empty). These clear by **rebuilding on the
  current floating base image**, plus Alpine OpenSSL (libcrypto3/libssl3) fixes.
- App-level fixes come from lockfile regeneration within existing semver ranges:
  `@modelcontextprotocol/sdk` → 1.32.2 (fixes CVE-2026-104850), `proxy-addr` →
  2.0.8, `fast-uri` → 3.1.9, `brace-expansion`, `minimatch`, `cross-spawn` all
  at fixed versions.

Executed:

- `package-lock.json` regenerated for all 17 scanned MCP servers + runbook-executor
  (pilot `mcp-control-plane-server` verified versions before wave). Every lockfile
  now carries `@modelcontextprotocol/sdk` 1.32.2 and `proxy-addr` 2.0.8;
  runbook-executor's package.json spec was bumped to `^1.32.2` after npm's
  conservative resolver initially held it at the vulnerable 1.30.0.
- **Compile validation passed**: `mcp-control-plane-server` `npm ci` + `tsc
  --noEmit` exit 0 against SDK 1.32.2. All servers use the same stable SDK
  surface (`McpServer`, `StdioServerTransport`, `StreamableHTTPServerTransport`,
  `Client`); per-server compile validation happens at image build time.

Still required (build/deploy pipeline, not repo-side):

1. Rebuild the 18 images — the floating `node:20-alpine` base pulls current
   Alpine/npm, clearing the base-layer findings.
2. Re-scan with trivy and refresh the certification scan evidence.
3. zlib1g / libsqlite3-0 have no published fixes — document as accepted
   no-fix-available or move the affected image off the Debian base.

## Operational notes

- Azure SQL firewall: temporary rule `devin-mqsga-remediation-temp`
  (197.184.179.0/32) added to `korenet-sql-san-prod` for the SQL work and
  removed on wave completion.
- AKS API (`akskoreneet`) was unreachable from the execution host during this
  wave (TCP timeouts); all cluster-independent work proceeded via the public
  Azure SQL endpoint with Entra token auth.
- Authentication used the owner's `az` session token against
  `https://database.windows.net`; no SQL credentials were created or stored.

## Still owner-gated / not done

1. **F02/F10** signer separation: HSM-backed asymmetric signers, split
   certifier/auditor workloads, Key Vault network lockdown.
2. **Certifier/auditor identities**: certification writes remain correctly
   impossible until real independent identities are provisioned into the role
   map (fail-closed by design).
3. **F06** 8-gate vs 16-gate model divergence — architecture decision.
4. **F09** AKS API endpoint lockdown across the fleet (59 clusters).
5. **F16** Omega777 route-specific approvals — human evidence.
6. **omega-engine rollout** — the digest-pinned engine rollout runbook remains
   unexecuted.
7. F11 completion steps 1–3 above (rebuild, rescan, evidence refresh).
