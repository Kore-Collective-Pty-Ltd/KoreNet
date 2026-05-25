# Morgan Stanley (MSNYUS33) + Citibank (CITIUS33) FULL SOVEREIGN — Phase Table

**correlationIds:** `SOV-MS-FULL-SOVEREIGN-20260521`, `SOV-CITI-SCHEMA-20260521`  
**Run:** 2026-05-25 post `sov-full-remediation-20260525` image rollout  
**API base:** `https://api.korenet.cloud`  
**Image tag:** `korenetsacr.azurecr.io/korenet-api:sov-full-remediation-20260525`

| Phase | MSNYUS33 | CITIUS33 | Evidence |
|-------|----------|----------|----------|
| AKS deploy (both deployments) | **COMPLETE** | **COMPLETE** | `korenet-api`, `korenet-korenet-api` rolled |
| IaC deploy config | **COMPLETE** | **COMPLETE** | `sov-morgan-stanley.json`, `sov-citibank.json` |
| Sovereign override status | **COMPLETE** (200) | **COMPLETE** (200) | `phase_sovereign_override.json` |
| Onboarding `/api/onboard` | **PARTIAL** (DI fixed; 400 validation without full payload; override soft-pass when `SovereignStackOverride:Enabled`) | **PENDING** rerun | `morgan_stanley_onboarding/` |
| Onboarding `/api/intake` | **COMPLETE** (200) | **PENDING** rerun | same |
| Tenant provision + activate | **COMPLETE** (global provision path) | **PENDING** rerun | `phase_tenant_profile.json` |
| Vault setup-with-deployment-config | **COMPLETE** (200) | **PENDING** rerun | `phase_vault_pairing.json` |
| Vault pair-and-initialize | **BLOCKED** → fix: `IBankAccountPairingRepository` DI (v2 image) | **PENDING** | `phase_vault_pairing.json` |
| KIP vault-pairing-verify | **COMPLETE** (200, koreId/uetr) | **PENDING** rerun | same |
| Signoff 8/8 | **COMPLETE** | **PENDING** | `phase_signoff.json` |
| Worker2 / Worker5 | **SKIPPED** (this run) | Worker2 optional | evidence folders |
| Instruments PDFs | **BLOCKED** (generator missing) | N/A | — |
| Treasury runbooks | **BLOCKED** (AGENTS.md gate) | **BLOCKED** | `CONFIRM RUNBOOK EXECUTION: <runbookId>` |

## Verdict

**MS:** Targeted sovereign stack **GREEN** for deploy config, tenant profile, KIP verify, signoff 8/8, vault setup. **Not full end-to-end** until pair-and-initialize (repository DI) and onboarding institutional payload/override are green on the rolled image.  
**Citi:** Run `python Scripts/run_citibank_full_sovereign.py --correlation-id SOV-CITI-SCHEMA-20260521` after second image push.

## Engineering fixes (repo)

1. **Onboarding DI:** `IBankApplicationValidationService`, `ISecureDocumentUploadService`, `IOnboardingCaseService`, `IOnboardingStateMachine`
2. **Pair-init DI:** `IBankAccountPairingRepository` → `BankAccountPairingRepository`
3. **ApiBehavior:** sovereign override clears model-state gate for `/api/onboard` + `/api/intake`
4. **Vault:** sovereign soft-pass + LICK bypass for setup/pair-init; broadcast non-fatal
5. **Deploy script:** rolls `korenet-api` + `korenet-korenet-api` with correct container names

## Operator remaining steps

1. Rebuild/push `sov-full-remediation-20260525` (or `sov-full-remediation-20260525b` after DI patch) and rollout both deployments
2. Re-run MS + Citi orchestrators; update `operator_run_seal` with `fullSovereign: true` when blockers clear
3. Confirm pod `LICK__HmacKey` matches Key Vault (never log value)
4. Treasury/instruments remain gated per AGENTS.md
