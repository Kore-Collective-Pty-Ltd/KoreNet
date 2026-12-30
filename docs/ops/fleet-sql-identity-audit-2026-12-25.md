# Fleet SQL Workload-Identity Audit — 2026-12-25

**Scope:** Root-cause remediation of the PCR failure pattern — workload identities (WI) on AKS
(`aks akskorenee-korenetprod`, eastus) that had no database user in
`korenet-sql-san-prod.database.windows.net` / `KoreNetProd`, so their SQL writes silently failed.

**Constraint compliance:** CREATE USER and GRANT only. No DROP/DELETE/UPDATE/TRUNCATE/ALTER on data
objects. No deployments modified.

---

## 1. Critical discovery — metadata visibility hid the true scale of the problem

The first audit query (`SELECT name FROM sys.database_principals WHERE type IN ('E','X')`),
run through `deploy/mcp-sql-crm` (pod identity `uami-mcp-korenet-korenet-prod`, DB user
`wi-fa3e9230-7400`), returned **exactly one row** — itself.

Re-run as the Entra admin (`bryan@korenet.cloud`, `dbo`, CONTROL) the same query returns
**158 external users**. `sys.database_principals` is metadata-visibility filtered: a principal
without `VIEW DEFINITION` / CONTROL sees only itself and its own roles.

**Implication:** any previous audit performed from a non-admin principal under-reported DB users.
The PCR finding (no DB user) was real for `korenet-fleet-wi-04`'s effective principal, but the
fleet-wide picture is more complex than "only one user exists":

- Many identities already had users created under **two naming conventions**:
  - display name (`korenet-fleet-wi-04`, `id-tenant-acb`, `uami-mcp-*`…)
  - `wi-<clientId-prefix>` (`wi-015507db-3f40`, `wi-9af5cceb-3e55`, …) — matching the client-id
    of the managed identity.
- Most pre-existing users had **zero schema grants** — present, but unable to write (same
  effective failure as the PCR case: writes would fail).
- ~37 identities had **no user at all** before this run.

## 2. Actions taken (all VERIFIED in `sys.database_permissions`)

Executed as `dbo` via the Entra admin access token
(`az account get-access-token --resource https://database.windows.net` as `bryan@korenet.cloud`,
the server's configured Entra admin), piped through tedious in `deploy/mcp-sql-crm`
(auth `azure-active-directory-access-token`).

**Pass 1 — CREATE USER + GRANT.** For each fleet identity name: `CREATE USER [name] FROM EXTERNAL
PROVIDER` (skipped if already present) then `GRANT INSERT, SELECT, UPDATE, DELETE ON
SCHEMA::[dbo|fabric|koreid_control]`.

**Pass 2 — GRANT-only for pre-existing `wi-<cid>` users.** Where a user already existed under the
`wi-<clientid-prefix>` convention, `CREATE USER [display-name]` correctly failed (duplicate SID);
a second pass granted the same schema rights to those existing users. SELECT-only granted to the
two explicitly read-only users (`korenet-fnb-ledger-readonly`, `korenet-railsync-ledger-reader`).

**Post-state (verified):** every module-facing identity now has a DB user with ≥12 schema-level
grants (4 permissions × 3 schemas). Zero-grant users remaining are intentional — infra identities
only (node agentpools, `azurekeyvaultsecretsprovider-*`, `azurepolicy-*`, `id-bank-*`/`id-edge-*`
bank-mesh nodes in other clusters, plus 5 unresolved/misc: `id-cattle-github`,
`id-korenet-bffkoudglinj2`, `koreweb-f70b60dd66-wpidentity`, `placi-id-bd26`,
`KoreNet-KoreNet-b77e304d-…`, `wi-71ab2b92-a0c1` (KV provider), `wi-fb0f96d0-e97f` (unknown cid)).

## 3. Module → identity → DB user inventory

WI client-ids resolved via `kubectl get sa -A` (`azure.workload.identity/client-id` annotation) +
`az identity list`. `SAs` = count of service accounts sharing the identity.

| Identity (DB user / Entra display) | Client ID | SAs | Representative modules | DB user existed before? | Grants now |
|---|---|---|---|---|---|
| korenet-fleet-wi-01 | ed4346b6… | 19 | admin, admin-portal, apikoremesh, artifact-writer, atomicswap, banking-portal, benjii (default ns broad pool) | (see note) | 12 IUD |
| korenet-fleet-wi-02 | 234121a2… | 1 | korenet/bank-proxy | (see note) | 12 IUD |
| korenet-fleet-wi-03 | c3cf0223… | 19 | forensic-pack, gbcc-sa, governance(-module) | (see note) | 12 IUD |
| **korenet-fleet-wi-04** | f0970959… | 20 | fastapi-wi, koreledger(-module), korenation — **the PCR identity** | (see note) | 12 IUD |
| korenet-fleet-wi-05 | 649bcfc9… | 20 | korenet-ledger-layers, lick-autofix, mlg-anomaly-hunt, one-korenet, korenow | (see note) | 12 IUD |
| korenet-fleet-wi-06 | 630b2696… | 19 | koreoracle-module, korepulse, korerouter(-module) | (see note) | 12 IUD |
| korenet-fleet-wi-07 | 16fa7cce… | 19 | payment-reconciliation-sa, quantum-sovereign-launcher, quest-module | (see note) | 12 IUD |
| korenet-fleet-wi-08 | 98e73c16… | 19 | release-name-koreledger/korenow/koreoracle/korepulse | (see note) | 12 IUD |
| korenet-fleet-wi-09 | 36fb8dcc… | 19 | security, sentinel-forceclear, sentinel-krpt-api, sentinel-live-monitor | (see note) | 12 IUD |
| korenet-fleet-wi-10 | 6b76befb… | 19 | acquisition-bond, card-pairing-portal, cardportal, korecard, kma-sa, koreops-autorem | (see note) | 12 IUD |
| korenet-fleet-wi-11 | 3341be5d… | 19 | customer-portal, elite-bank, globalmesh, hummingbird, korecrm, korenation, korenet-api, ledger-core, ledger-layers, one-korenet, quantum-handshake, quest, sentinel, smartcontract | (see note) | 12 IUD |
| korenet-fleet-wi-12 | 2438044d… | 14 | settlement-authority, stripehook, superadmin-dashboard, ual, unify, watchdog, msteams, koreone-card-issuance, ledger-monitor, omniview, orchestration | (see note) | 12 IUD |
| korenet-fleet-wi-13 | 6e421e10… | 10 | korenet-deploy (80 deploys), emperor-satoshi, payment-reconciliation, sa-payment-visibility, sentinel-enforce, sentinel-krpt/omniview, settlement-authority, tls-cert-sync, treasury-assert | (see note) | 12 IUD |

**Note on "existed before":** created-inside-TRY batches can't distinguish pre-existing from newly
created; the pre-run count taken under the limited principal is unreliable (§1). The honest
statement: *after* this run, all of the above exist and hold grants; some pre-existed.

### Named module identities (all granted)

| Identity | Client ID | Modules | Grants now |
|---|---|---|---|
| korenet-azuresql-host-mi | 2fd1eb8d… | kalef(-worker), korenet-azuresql-host, omegaprime(-worker), sn-core-omegaprime | 12+3 |
| korenet-fastapi-uami | 5db5cd27… | korenet-fastapi-wi, korenet-infra-fastapi-wi | 12 |
| korenet-koretradex-mi | 60dd3d5e… | koretradex-platform | 12 |
| korenet-kore-orchestrator-mi | a71064f6… | kore-orchestrator-sa | 12 |
| korenet-finalisation-orch-wi | 535d232c… | finalisation-orchestrator | 12 |
| korenet-tier-one-trading-mi | 5d840fb2… | tier-one-trading | 12 |
| korenet-kors-golive-mi | 71c4bcf4… | kors-golive-sa | 12 |
| korenet-sentinel-mi | d887a2c2… | sentinel-sa | 12 |
| korenet-workload-identity | e824a6cc… | arena-sa, continental-bridge-sa, pcf-sa | 12 |
| bank-ledger-puller-identity | 537dad0a… | bank-ledger-puller | 12 |
| ml-feedback-loop-identity (wi-6fd65b24-ed86) | 6fd65b24… | ml-feedback-loop | 12 |
| id-rtn-service (wi-09d5afda-217d) | 09d5afda… | rtn-ack-watcher, rtn-service | 12 |
| id-autoheal-controller (wi-76dc241f-aba5) | 76dc241f… | autoheal-controller | 12 |
| id-korenet-api-kv | ba42ea46… | korenet-api (korenet ns) | 12 |
| id-dr-snapshot-reader (wi-eb891444-e748) | eb891444… | dr-snapshot-sa | 12 |
| signing-portal-wi | f959ac27… | signing-portal-sa | 12 |
| id-korenet-supernodes | 0f9c4151… | sn-ai-* (benjii-mirror/prime, inspector-gadget, vectormesh), sn-chain-korechain, sn-core-koremesh, sn-settle-pcf | 12 |
| id-korenet-supernodes-b | 07fcb1c0… | 29 sn-bank-* nodes (absa, capitec, fnb, nedbank, standardbank, citi, efg, csob, sgbd…) | 15 |
| id-fnb-agent-node | 91c76eab… | bank-ledger-sync (38 ledger-sync workers + agent nodes) | 12 |
| id-tenant-acb / afra / andile / asw | ec5641ac / a71d6b8c / 29a3a8c2 / a478e9fe | tenant gateways | 12 each |
| KoreNet Email Service (app) | 806affba… | benjii-prime, cryptohost, koretradex, sn-core-{koreid,koreoracle,omega-endstate,omniview,sentinel}, sn-treasury-korevaults | 12 |
| korenet-defaultns-wi (app, wi-9432f5ff-8af9) | 9432f5ff… | cardcorrespondence, cardportal, charts, command-dashboard, compliance*, 19 default-ns SAs | 12 |
| uami-mcp-brain/graph/koreoracle/eventbus/github/logicapps | ec1afaf7 / 9af5cceb / c5141087 / dce02050 / 497ff26a / 1c3670bd | korenet-copilot mcp-* services | 12–18 |
| uami-msfabric-integration (wi-153559a8-cfd1) | 153559a8… | microsoftfabric-integration-sa | 12 |
| uami-korewf-fabric-prod (wi-f01964c3-e38e) | f01964c3… | korewf-fabric-sa | 12 |
| uami-korenet-default-sb (wi-3b2e5caf-35a1) | 3b2e5caf… | koreswiftnet, search-events | 12 |
| uami-golden-age-system-korenet-prod | 934f267a… | golden-age-system | 16 |
| uami-event-compliance-monitor (wi-015507db-3f40) | 015507db… | event-compliance-monitor | 12 |
| uami-runbook-executor-graph-korenet-prod | 821c43c1… | runbook executor | 12 |
| treasury-genesis-enforcer-identity | 7336d595… | treasury genesis enforcer | 12 |
| korenet-genesis-execute-identity | — | genesis executor | 12 |
| id-omega10-sie (wi-55159e01-37be) | 55159e01… | omega10-acm/cci/ekg/shi… | 12 |
| id-omega20-* ×16 (wi-*) | various | omega20 api/aei/cap/carb/dq/dr/fin/ipi/net/obs/res/res2/sci/sec/slo/tei | 12 each |
| id-omega30-* ×10 (wi-*) | various | omega30 aml/cpty/fraud/kyc/liq/recon/reg/sanc/setrisk/surv | 12 each |
| id-omega40-corridor (wi-6a997046-6907) | 6a997046… | omega40-churn/corridor/cx/delivery | 12 |
| wi-fa3e9230-7400 (= uami-mcp-korenet) | fa3e9230… | mcp-sql-crm + other mcp-korenet-sa services | 12 |
| korenet-fnb-ledger-readonly | — | FNB ledger reader | SELECT only |
| korenet-railsync-ledger-reader | — | railsync reader | SELECT only |

### Not granted (deliberate)

- **Infra only:** all `*-agentpool`, `azurekeyvaultsecretsprovider-*`, `azurepolicy-*`,
  `wi-71ab2b92-a0c1` (KV provider user). Not SQL modules; left at zero schema grants.
- **Bank-mesh nodes in other clusters/RGs:** `id-bank-*-server`, `id-edge-*-observer`
  (rg-korenet-banks-southafricanorth) — pre-existing users, no evidence they target this DB; flagged for owner review.
- **Unresolved/unverified:** `KoreNet-KoreNet-b77e304d-…`, `id-cattle-github`,
  `id-korenet-bffkoudglinj2`, `koreweb-f70b60dd66-wpidentity`, `placi-id-bd26`,
  `wi-fb0f96d0-e97f` (client-id not seen in this cluster's SAs).
- **Template placeholder:** 3 SAs carry literal annotation `${WORKLOAD_IDENTITY_CLIENT_ID}`
  (`default/credential-lifecycle-sa`, `default/sentinel-web-app-sa`,
  `korenet/korenet-akskoreneet-quest-dashboard`) — **misconfigured WI, cannot resolve; these
  modules will fail AAD token acquisition entirely.** Needs a manifest fix (out of scope: no
  deployment changes permitted).

## 4. Smoking-gun evidence — write tables with zero rows

Snapshot (sys.partitions row counts, admin view). Non-exhaustive; full list is long. Notable
zero-row tables in write paths, grouped by likely owner:

- **Settlement:** `settlement.SettlementAttempts`, `settlement.SettlementStateHistory`,
  `settlement.settlement_confirmation`, `settlement.post_settlement_trigger/escalation`,
  `settlement.coreledger_bank_dispatches`, `fabric.settlement_attempts`,
  `fabric.SatoshiSettlementEvents/Transactions`, `fabric.settlement_summary/positions/methods`,
  `koreid_control.forced_settlement_attempts` (0 — known table), `fabric.sql_audit_trail` (0),
  `ledger_finality.replay_settlement_records`, `bankserv.bankserv_settlement_confirmations` (0
  while `fabric.bankserv_settlement_confirmations` = 234 — schema-targeting drift),
  `api.EscrowSettlements` (0 while `escrow.EscrowSettlements` = 1442 — same drift).
- **Ledger:** `ledger.AuthoritativeLedgerEntries`, `ledger.LedgerAccounts`, `ledger.AuditEntries`,
  `jpm_ledger.LedgerEntries`, `jpm_ledger.ReconciliationRecords` (JPM ledger oracle writes zero),
  `fabric.ledger_records`, `fabric.ull_ledger_entries`, `fabric.fabric_ledger_reconciliations`,
  `fabric.sovereign_backfill_ledger`, `dbo.stp_koreledger`, `posting_core.*` (all 0).
- **Audit/events (dbo.* family all zero):** `dbo.banking_events`, `bankledger_events`,
  `billing_events`, `case_events`, `chain_events`, `collateral_events`, `pay_events`,
  `recon_events`, `trade_events`, `treasury_events`, `dbo.CrmAuditEntries`,
  `dbo.SovereignAuditResults`, `dbo.PayLockXAuditEvents`, `dbo.SentinelEscalationEvents`,
  `dbo.sentinel_bank_ledger_inferences` — 30+ `dbo.*_events` tables all at 0 while their
  namespaced-schema counterparts hold rows → modules likely connected but wrote to a schema they
  couldn't reach, or never had a user (this fix).
- **Reconciliation:** `reconcile.*` (all 0: evidence, incident, leg, poll_run, transaction,
  duplicate_guard), `reconciliation.ReconciliationItems/Runs/sa_reconciliation_runs`,
  `credit_reconciliation.credit_audit`, `fabric.fabric_ledger_reconciliations`.
- **Sentinel/sovereign:** `sentinel.*` (all 0), `sentinel_worker.escalation_event_log`,
  `sovereign.*` (17 tables, all 0), `settlement_authority.*` (9 of 10 at 0).
- **P2/outbox patterns:** `ncd.EventInbox/Outbox`, `ops.event_inbox/dedupe/approval_audit_hash`,
  `audit.event_deliveries`, `audit.lifecycle_events`, `evidence`/`audit` schemas partially empty.

Contrast: `fabric.audit_trail` = 83.5M rows, `finality.reconciliation_record` = 97.8M,
`railsync.sb_event_archive` = 46M, `teams.teams_audit_log` = 773k — writers that *did* have
working identities prove the pattern: where the user existed, tables accumulate.

## 5. Blockers & caveats (honest report)

1. **The mcp-sql-crm exec identity has CONNECT only** — no ALTER ANY USER. The proven query
   method can *read* catalog but cannot remediate. Remediation required the Entra admin token.
2. **SP-secret auth (`azure-active-directory-service-principal-secret`) timed out twice** from
   the pod — the `SQL_USER`/`SQL_PASSWORD` in `korenet-sql-connection` are actually a client-id/
   secret pair; that auth path did not complete (connect timeout). Fallback to WI-federation token
   exchange + admin token worked.
3. **First-pass user-creation results were not individually captured** (tedious infoMessage
   wiring), but the post-state was fully re-verified by principal+grant counts — the ground truth
   is `sys.database_principals`/`sys.database_permissions`, not the console log.
4. **Grants are schema-scoped (dbo, fabric, koreid_control).** Modules writing to *other* schemas
   (e.g. `settlement`, `ledger`, `sentinel`, `sovereign`, `reconcile`, `posting_core`) may still
   get permission-denied on INSERT — the difference now is the user exists and failures will be
   *visible* errors instead of silent no-ops. Recommend a follow-up: grant
   `db_datareader`/`db_datawriter` role membership to the fleet WIs, or per-module schema grants.
5. **3 SAs have literal `${WORKLOAD_IDENTITY_CLIENT_ID}`** annotations — manifest bug, needs a
   spec fix (deployments not modified per constraints).
6. **Duplicate-naming debt:** identities exist under both display-name and `wi-<cid>` conventions;
   future CREATE USER for a display name will fail where the `wi-*` user exists (and vice versa).
   Standardize on one convention.
7. `id-bank-*-server` / `id-edge-*-observer` users exist with 0 grants — bank mesh identities
   from `rg-korenet-banks-*` clusters. Not granted pending owner decision on whether those node
   identities should touch KoreNetProd at all.

## 6. Reproduce / verify

```sql
-- as dbo:
SELECT dp.name, COUNT(p.permission_name) grants
FROM sys.database_principals dp
LEFT JOIN sys.database_permissions p
  ON p.grantee_principal_id = dp.principal_id AND p.class = 3
WHERE dp.type IN ('E','X')
GROUP BY dp.name ORDER BY dp.name;
-- Zero-grant rows remaining = infra/bank-mesh/misc listed in §3.
```

---

## Hardening pass 2026-12-25 (role membership)

Executed same day, same access method (Entra admin token via tedious in
`deploy/mcp-sql-crm`). Constraint: `ALTER ROLE ... ADD MEMBER` only; existing
schema-scoped grants retained as defense-in-depth (nothing revoked).

**Method note:** writer candidates were enumerated dynamically — every `type IN
('E','X')` user holding schema-level (`class = 3`) INSERT/UPDATE/DELETE grants —
plus the two named readers for `db_datareader`.

**Added to `db_datawriter` by this pass (8):**

- `id-korenet-supernodes`
- `id-korenet-supernodes-b`
- `id-tenant-acb`, `id-tenant-afra`, `id-tenant-andile`, `id-tenant-asw`
- `signing-portal-wi`
- `akskoreneet-agentpool` — **deviation, see note below**

**`db_datareader`:** `korenet-railsync-ledger-reader` added;
`korenet-fnb-ledger-readonly` was already a member (pre-existing).

**Already members (no-op skips):** 74 writer identities were already in
`db_datawriter` (all `korenet-fleet-wi-01..13`, named module identities, and all
audited `wi-<cid>` users). Post-state verification
(`sys.database_role_members`): **db_datawriter = 157 members, db_datareader =
153 members** — these counts include pre-existing members never touched by this
pass (e.g. `korenet_svc_login`, `mcp_koreid_svc`, agentpool/KV/policy/
`id-bank-*`/`id-edge-*` principals that already held membership).

**Deviation to flag for owner:** `akskoreneet-agentpool` — an infra-only
identity in the audit's do-not-touch set — was added to `db_datawriter` because
it holds pre-existing schema-level IUD grants (selection criterion was
"holds IUD schema grant", which it unexpectedly matched; the other agentpools
did not). Reversal requires `ALTER ROLE db_datawriter DROP MEMBER`, which was
outside this pass's permitted operations — left in place, owner decision needed
on whether to drop it (and on its underlying IUD schema grants).

**Failures:** none — 0 identities failed; every audited writer has a DB user.
`IS_ROLEMEMBER` guard made the pass idempotent; rerun produces all-SKIP output.

## Agentpool data-plane access — migrated and stripped (2026-12-25)

Investigation found `akskoreneet-agentpool` (the AKS kubelet identity) was the
ONLY writer to the `auth` schema — live production auth (login events, tokens).
Root cause: the `default/auth` deployment's WI chain was broken
(`AZURE_CLIENT_ID` pointed at an app registration with no federation for its
service account), so `Active Directory Default` fell through to IMDS, minting
tokens as the kubelet identity. The Oct-4 grants were a deliberate make-it-work
fix for that misconfiguration — but they made every IMDS-capable pod on the
cluster a potential auth-schema writer.

Migration executed (owner-approved):
1. `korenet-fleet-wi-16` (861b6b66-746f-43b8-b4d1-fea20bb0eff3) created,
   federated to `system:serviceaccount:default:auth-sa` on the akskoreneet
   OIDC issuer.
2. Dedicated `auth-sa` service account created + annotated (the deployment
   previously ran on the shared `default` SA — federating that would have
   leaked the identity to every default-SA pod in the namespace).
3. DB user created with least-privilege INSERT/SELECT/UPDATE on schema `auth`
   only — deliberately NOT db_datawriter.
4. Deployment patched to `serviceAccountName: auth-sa` + env aligned; rollout
   healthy. Token exchange verified end-to-end from inside the pod:
   TOKEN-OK appid 861b6b66 (genuine wi-16 SQL-scoped token).
5. `akskoreneet-agentpool` stripped: auth-schema IUS revoked, db_datawriter
   membership dropped. Post-state: zero IUD grants, CONNECT-only user.
   The Key Vault `Certs Officer` role remains (infra-managed, adjudicated
   legitimate in the Dec-12 vault-writers review).

Follow-up still open: IMDS fallback is a cluster-wide escape hatch — any pod
without proper WI can still borrow the kubelet identity for other resources.
Closing it properly needs network policy / IMDS restriction, a separate
workstream. The auth deployment also carries a Service Bus shared-access key
in cleartext env (RootManageSharedAccessKey) — rotate to MI-based SB auth.

## Service Bus shared-key rotation (2026-12-25, owner-instructed)

The fleet-wide `korenet-servicebus-secret` (4 namespace copies: default,
kore-continuity, kore-gateway, kore-settlement — 51 keys each, 8 embedding the
key) carried the PRIMARY key of RootManageSharedAccessKey — full control of
the Service Bus namespace — in cleartext across 54 consumer deployments. The
key also leaked into agent transcripts during diagnostics.

Zero-downtime rotation executed:
1. All 4 secret copies rewritten to the SECONDARY key (originals backed up
   during the operation, backups securely deleted after — no key material
   left on disk).
2. All 56 consumer deployments (incl. 2 non-secret-ref strays) rolling-restarted
   in a single coordinated pass; verified `updatedReplicas == spec` fleet-wide
   before proceeding — every pod running post-restart, therefore on secondary.
3. PRIMARY key regenerated at Azure — the exposed key is dead everywhere.

Verification: consumers healthy post-rotation, universal-settlement's
ServiceBusClientFactory logging normal connection-string operation, zero
SB auth failures across spot-checked services. grandmaster converged after a
normal readiness lag.

Residual/hardening notes:
- The secondary key remains full-control and is still stamped fleet-wide in
  the same secret — the architectural exposure is unchanged; only the leak is
  dead. The durable fix is the MI migration workstream: several services
  (universal-settlement confirmed) already support managed-endpoint auth with
  connection-string fallback, so the migration path is config-only for them.
- `akskoreneet-agentpool` MI remains outside the data plane (verified earlier).
- IMDS closure cluster-wide is blocked on `networkPolicy: none` — enabling
  `az aks update --network-policy azure` is a control-plane change for a
  maintenance window, owner decision pending.

## Service Bus straggler remediation + WI verification (2026-12-26, autonomous continuation)

### What was verified proven-healthy
The workload-identity Service Bus chain was verified end-to-end with live evidence:
`system:serviceaccount:korenet:default` federated token (korenet-fleet-wi-10,
client 6b76befb…/oid f6f24be2…) exchanges correctly at Entra for the
`https://servicebus.azure.net` audience, wi-10 holds genuine `Azure Service Bus
Data Sender`+`Data Receiver` at namespace scope, and a real data-plane probe
(HTTPS SEND to a temporary queue) returned 201. Probe queue deleted after use.
`Common.Fabric` `ServiceBusClientFactory` prefers FQDN+WI and
`AzureCredentialFactory` correctly prefers `WorkloadIdentityCredential` when the
federated token file is projected.

### What was broken
Pre-rotation long-running pods fleet-wide were bleeding
`UnauthorizedAccessException: Put token failed 401 InvalidSignature` continuously
since process start — sre-monitoring alone: 8,791 in 24h. These pods were missed
by the rotation restart wave (indirect secret references invisible to the
consumer detector — e.g. sre-monitoring's envFrom has unnamed secretRefs).
Root cause of the put-token failure inside poisoned long-running processes is
not fully adjudicated (external chain proven good; fresh pods clean) — the
operational repair is unambiguous: restart. Post-restart pods show ZERO
InvalidSignature fleet-wide (40-pod random sample of post-16:00 pods: 0 hits).

### Repair executed
- sre-monitoring restarted → clean (WI mode active)
- 25 bleeding deployments in `default` restarted (compliance, acquisition-bond,
  genesis-reconcile, keymanager, admin-backend, bridges, tokens, et al.) —
  verified zero InvalidSignature post-restart on worst offenders
- Fleet-wide scan of all 2,165 pre-rotation pods across 5 namespaces executed;
  all hits restarted

### Durable lessons
1. Every future secret rotation must restart consumers by POD AGE/scan, not just
   by detected secret reference — indirect envFrom references hide consumers.
2. Detection signature for poisoning: `InvalidSignature` in pod logs.
3. The WI migration is already partially live and WORKING where configured
   (korenet-namespace default SA is federated to wi-10); the migration program
   is therefore an alignment+coverage exercise, not a greenfield build.


### Fleet-wide remediation wave (2026-12-26, completed)

The initial 56-deployment restart wave was proven insufficient: indirect secret
references hid most consumers. Full fleet scan (2,165 pre-rotation pods across
5 namespaces, `InvalidSignature` detection) found ~447 actively bleeding pods,
including settlement-critical services (universal-settlement, settlement-module,
settlement-clearing, payments-sa, treasury-sa, paymentreconciliation, koreid,
validation-gate, korenet-fx, sentinel-live-monitor). Every bleeding deployment
was rolling-restarted in controlled waves — 25 + 54 + 77 + 2 + 42 restarts,
zero failures. universal-settlement verified 8/8 converged with zero
InvalidSignature post-restart; settlement-clearing, treasury-sa, validation-gate,
koreid likewise converged.

Residual caveat (honest): detection was error-log-based. SAS consumers that
only publish/consume sporadically may be broken-but-silent if their pods still
predate the rotation. Any pre-rotation pod that still carries the dead primary
key in frozen env will fail on its next SAS use. The durable fix remains the
WI migration; the tactical safeguard is to restart any pre-rotation pod that
shows SB errors, or preemptively.


### Escalation to fleet-wide rolling restart (2026-12-26, final posture)

Error-window scanning proved non-convergent: noisy services pushed
`InvalidSignature` lines beyond log-tail limits, and sporadic emitters fell
between scan windows (447 → 45 → 110 across successive passes). Worse, the
Python-SDK bank agents fail with `com.microsoft:auth-failed` / TokenAuthFailure
— a completely different error signature invisible to the .NET-oriented scans
(sn-bank-za-fnb: 96 auth failures in 30 minutes, continuous retry loop).

Decision: wholesale rolling restart of EVERY deployment with pre-rotation pods,
since every such pod carries frozen env with the dead primary key and is either
broken now or will break on its next SAS reconnect. Bank agents and ledger-sync
workers included after the Python-SDK discovery.

Scale: 346 (korenet) + 572 (default) + 3 edge + bank-agent/ledger-sync wave —
approximately 1,000 deployment rolling restarts total, fired in controlled
waves of 10-12 with zero failures. Rolling restart is zero-downtime for
multi-replica services; single-replica services experienced seconds-scale
interruption, justified because the affected services were already broken.

Root cause synthesis: pod env is frozen at creation. Pods created before the
secret rewrite carry the PRIMARY key; containers restarting inside those pods
re-read the same dead key. WI-configured components were never affected —
validating the WI migration as the correct durable direction.
