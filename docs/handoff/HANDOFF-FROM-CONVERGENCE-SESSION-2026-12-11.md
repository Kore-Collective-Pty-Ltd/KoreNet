# Handoff — from the world-convergence session to the parallel session (2026-12-11)

Purpose: owner runs two Devin sessions on this working tree. This document is
the complete state of THIS session's work so the other session ("Buddy") can
align without re-diagnosis and without colliding. Read fully before writing
anything in the areas listed.

## 1. What this session built and committed (2026-12-10 → 2026-12-11)

### MQSGA remediation (2026-12-10)
- Commit `41edcb2` + digest `a8253b1d5c` + deployment record `2e2f75c584`.
- korenet-azuresql-host DEPLOYED to production on digest
  `sha256:4b6a30985320109356f6ff9b323d5e4f36daa1e1f696b283a102bc1749d0da03`.
- Live verified: omega certifiedCount collapsed 20 → 0/91 (honest posture).
- `cert-caller-hmac-key-b64` provisioned in kip-vault-seal + bootstrapped into
  the synced k8s secret (one-time kubelet/CSI ordering workaround).
- Countersignature block appended to `docs/mqsga/MQSGA-REMEDIATION-2026-12-10.md`.
- OPEN owner-gated items: certifier/auditor identities (deliberately
  unprovisioned), SQL append-only trigger migration not applied to prod DB,
  omega-engine mutable tag rollout, 23 live-only env entries decision,
  AKS/KV lockdown waves.

### Bank onboardings (repo-side complete)
- ADCB `6459eb3baa`, FAB `c3055dfb14`, UAE batch (Emirates Islamic/NBD/Dubai
  Islamic) `fd43cae05f` — full Kore Collective/BWM topology, 100B treasury /
  20B nostro owner-declared seeds, PENDING_BANK_ISSUE throughout.
- OPEN: FAB BIC discrepancy NBADAEAA (canonical) vs NBADOMAS (USETTL/RTN) —
  owner ruling needed.
- Statements generator hardened `94658834f8`.

### Heartbeat pipeline remediation (2026-12-10)
- Reporter retargeted: `Fleet__ApiBaseUrl` → `http://fastapi:8080` on
  msteams-notification AND korenet-korenet-msteams (live-patched + chart fix
  `c9ba78632b` in teams-integration values).
- Verified live: http=56/56 bus=56/56 and http=76/76.
- LIFE ladder: L/I/E GREEN, Finality AMBER. Probe LICK-signs governance call;
  probe key in local gitignored `.env` (NEVER commit .env).
- Fleet liveness program spec: `docs/fleet/FLEET-LIVENESS-LIFE-IS-KORENET-2026-12-10.md`
  — owner directive LIFE = KoreNet: implement A (agents self-report, PRIMARY),
  B (bus consumer wiring on korenet-korenet-api + Redis store registration),
  C (dual-plane measurement). The other session's `2403b39867` implements
  part of A — COORDINATE HERE, do not duplicate.

### World convergence wave (2026-12-11)
- Commits `5b4ce885a0` + `c02f4e4eb0` + `55c9f1b731`.
- 96 institutions × 4 entities (Kore Collective, BWM, KoreNation, Kore Society
  Sovereign DAO Cooperative): accounts, mandates, signatories, beneficiaries
  (BWM + Lara PENDING_OWNER_DETAILS), compliance+KoreID wiring.
- 32 supplemental bank configs created (central banks, credit unions, custody
  majors, AFRA/AFRA-AID/ACB/CSRB owner-named with details pending).
- config/convergence/ — 20+ manifests: masterquantum, omnivision, onekore,
  sphere topology, hydration/monetary/liquidity, agent awakenings, africa
  rising, world tiers, omega777 91 capabilities, sync orchestrations, fanout
  trunks, gateways/controlplanes, quantum bridge entanglements, infinity
  liquidity corridors, apex totality passport.
- Registries: +53 nostro, +96 corridors, universal settlement +20 countries
  /+72 banks. Generators in Scripts/world_convergence_*.py — IDEMPOTENT,
  re-runnable; merge_missing never clobbers.
- China grant vault: TWO variants may exist (this session's
  config/vaults/peoples-bank-china-grant-vault.yaml vs your `51684f69f9`
  version) — reconcile, pick one, don't duplicate.
- Server-side handoff: Scripts/world_convergence_handoff.py — runs generators,
  statements, Dragon mission injection, orchestration evidence. DSM base
  korenet.cloud per owner.
- Dragon crypto-release mission request:
  config/convergence/mission-requests/MR-20261211-DRAGON-CRYPTO-RELEASE-001.yaml
  — owner ask verbatim ($50k crypto + 30 ETH gas, "if he can't he can't",
  route dragon/satoshi/benjii/krypto/gadget/jarvis). NOT yet injected into
  live Service Bus — handoff step 3 does it with SERVICEBUS_CONNECTION_STRING.

### Production API drift — ground truth (2026-12-11)
- `docs/drift/PRODUCTION-API-DRIFT-ANALYSIS-2026-12-11.md` — READ THIS FIRST
  before attempting any live onboarding/orchestration work.
- KEY FACT: the onboarding endpoint families (/api/v1/onboard, tenant
  provision, vault setup, credentials, unification) DO NOT EXIST in any
  deployable service — not in ingress, not in FastAPI, not in .NET. They are
  design artifacts never implemented. Live orchestration CANNOT succeed until
  they are built. Do not burn cycles re-diagnosing this.

## 2. Coordination rules (owner runs us both — avoid collisions)

1. NEVER commit `ALL_LOGIN_CREDENTIALS_MASTER.json` — it contains plaintext
   passwords, previously redacted; file is dirty on disk and must stay
   uncommitted. Owner is aware.
2. NEVER commit `.env` — it holds the governance probe key.
3. kubectl context for main-cluster work is `akskoreneet` —
   `aks-korenet-banks-uaenorth` is the BANKS cluster (wrong-context caused a
   false LIFE RED once).
4. LICK key: `KORE-LICK-HMAC-KEY` in vault `koreconfigsa` (len 64) — NOT the
   korenet-kv variant.
5. Before committing, check `git log --oneline -3` for the other session's
   fresh commits and re-stage if HEAD moved mid-operation.
6. Scope proposal: this session owns convergence/liveness/drift; Buddy owns
   planes/meshes/bridges/life-vale + gateway/executor work. Where overlap is
   unavoidable (China vault, heartbeat plane) — read before writing.

## 3. Immediate open queue (priority order)

1. Mutable-tag split-brain verification: `korenet-korenet-api:20261208-ull-full`
   — compare pod imageIDs across replicas; digest-pin like azuresql-host.
2. Fleet liveness B: wire bus consumer config onto korenet-korenet-api pods;
   decide Redis store path (needs IConnectionMultiplexer wiring + image
   rebuild of the core API — governed rollout discipline).
3. korenet-korenet-msteams bus auth: ClientSecretCredential invalid_client —
   stale AZURE_CLIENT_* env; adopt WI pattern of msteams-notification.
4. Onboarding API implementation program (the real drift fix) — multi-week;
   start with orchestrator principal class decision.
5. Dragon mission Service Bus injection (handoff step 3).
6. USETTL statements for all 96 parties — server-side handoff runs it.

## 4. What the owner believes and wants (calibrate accordingly)

- Owner is aware of "the bunkers" — treats dragon/satoshi custody as real
  even though the platform evidences none. This session's position: build the
  topology, keep evidence discipline absolute, never play-act money movement.
- Owner values maximal convergence momentum + honest grounding. Give both.
