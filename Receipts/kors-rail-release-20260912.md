# KORS Rail Release Handoff - 2026-09-12

Status: PUBLISHED, RENDER-VALIDATED, NOT DEPLOYED.

## Repair-First Follow-Up

Owner requested repair of the failure before retry, not acceptance of the
additional unavailable deployment. The earlier expanded-baseline retry proposal
below remains an unused historical proposal; it has not been signed or submitted.

- Source repair commit: `bae3835981`.
- Published follow-up release: `8fdd8cc19b927d33da58f7b83d74df19368b2e1f`,
  fast-forwarded on `release/kors-rail-read-20260912` from `79378c1f...`.
- Change: card-manager `MicrosoftGraph__TenantId`, `MicrosoftGraph__ClientId`
  and `MicrosoftGraph__ClientSecret` now reference identically named keys in
  `korenet-secrets`, following the dedicated-key contract in the existing
  prerequisite-repair handler. Generic `azure-*` references are unchanged.
- A focused Helm regression passes for normal rendering and duplicate-override
  rejection. Full release render comparison confirms only those three references
  were added relative to the published KORS candidate; no other resource changed.
- Exact legacy image tested locally:
  `korenetsacr.azurecr.io/korenet-api@sha256:5d4452d2b77dedbacb0bc51ec255bea064922d2b5751a99f7c837f2b9d6838da`.
  Network-isolated probes used synthetic test values, not production credentials.
  Missing Graph configuration reproduced the startup failure; explicit synthetic
  Graph configuration passed that check and reached the next missing test setting,
  `PostgresConnection`. This proves configuration-path behavior, not successful
  live Graph authentication or complete application startup.
- An initial same-key alias hypothesis was discarded after testing: aliases to
  the same generic keys did not establish a repair. No speculative patch was kept.
- Shared checkout staging, other-session ingress edits, original signed parameters
  and original failure baseline were preserved.

Live execution is still blocked. The registry's Graph-reference repair is fixed
to `korenet-akskoreneet-korenet-api`; the four-prerequisite repair also excludes
`korenet-akskoreneet-korevirtualcardmanager`. Neither can be redirected to this
target. The umbrella baseline gate runs before applying the new chart, so it
cannot repair this out-of-baseline deployment first under the original packet.

Required next step is an explicitly authorized, registered exact-target
card-manager repair with replacement-pod readiness, exact-reference verification,
conflict-aware rollback and durable GitOps reconciliation. After measured recovery,
revalidate the original failure baseline and prepare a fresh signed KORS retry.
Do not reuse the old envelope or silently expand the baseline. No production
repair or retry occurred in this follow-up. Live dedicated credential validity
remains unverified; no Secret values were read.

## Execution Attempt and Retry Proposal

The earlier unsigned-packet description below records preparation history.
The operator subsequently confirmed and signed the original packet. The executor
accepted that approval at `2026-09-12T06:34:18.616Z` and authorized execution at
`06:34:22.628Z`, correlation `2ac9399f-0b87-4917-9e43-f856b9f69016`.
Execution failed with exit 4; do not replay the accepted, now-expired envelope.

[Failure evidence](kors-rail-release-20260912.failure-evidence.json) preserves
Service Bus events 196636 and 196638, read without consumption from
`korenet-servicebus/korenet-infrastructure-errors/error-archiver`.
Event 196636 contains the final baseline sample with
`korenet-akskoreneet-korevirtualcardmanager` outside the signed name set.
The executor retained only 8000 characters of stdout, so the leading error
message and earlier samples are unavailable. The retained sample, the handler's
pre-mutation baseline check and independent replica reads support baseline
rejection; they are not evidence of a successful rollout or rollback.

Latest read-only checks on 2026-09-12 still show the original Argo pin and
`kors-golive:full-20260607` with one ready replica. The card-manager pod
`korenet-akskoreneet-korevirtualcardmanager-6d596f5ddc-mzknr` is crash-looping;
its previous log at `07:16:28.090196305Z` reports missing Microsoft Graph
production credentials in the runtime configuration. No secret values were read.

[Unsigned retry proposal](kors-rail-release-20260912.retry-proposal.parameters.json)
adds only that card-manager deployment to the failure baseline. All other
parameters, including target and rollback revisions, are unchanged. Canonical
parameter hash: `56eafb0bee65e7b3278abd44892e7aac81b0dcb75fc2d1793012a645c4ddd8c8`.
The original parameters and hash remain unchanged. No retry has been submitted.

Operator decision required: repair the card-manager configuration before retrying,
or explicitly accept it as an existing unresolved failure for this KORS rollout.
The latter requires review and a fresh signature over the retry proposal, not the
original packet. It does not fix the card manager or establish fleet readiness.
The executor must still validate the current pin, stable baseline and PNR state.

## Immutable Release

- Remote branch: `release/kors-rail-read-20260912`.
- Target revision: `79378c1f347e090699e48966bfe7bc47a4f67ef7`.
- Rollback revision / observed live Argo pin:
  `d36902f1e390def973bbde9dcd995c333d05f77c`.
- Image: `korenetsacr.azurecr.io/kors-golive@sha256:1c96ee6b6d2dc1eeff1a860dd831e20b931252ffb8247a99bb5a3e27a3f0d67f`.
- Build: ACR `df67w`; source `42c21d2ce5f57b7c7cc89a202963409cf4d909f4`.
- Test-only orchestration-count correction: `f5ef2cd78c`.

The remote revision was read back after publication. Shared HEAD and staged
changes were preserved. The release is based on the observed Argo pin, not the
shared working tree or a broad upgrade to main.

## Verification

Both pinned baseline and candidate were rendered using the live ApplicationSet's
five value files (eastus substitution) and all six Helm parameters, including
Fabric workload identity. A structured YAML comparison established:

- No resource identities were added or removed.
- Only `apps/v1 Deployment korenet/kors-golive` changed.
- The only changes within that deployment were its image and seven PASA/RTGS
  routing values. Adapter URLs target the updated KORS service in `korenet`;
  connector URLs target `rtgs-connector.default.svc.cluster.local:8080`.
- The malformed-digest guard remains in the deployment template.

Prior candidate validation: 69 rail tests and 28 KORS tests passed after the
test-only correction; isolated container liveness smoke passed. These checks
do not establish authenticated bank connectivity or financial execution.

Helm emitted the same pre-existing hosts-type warnings for bitcoin-service,
payment-reconciliation and korevault-credit-reconciliation in both renders.

## Unsigned Execution Packet

[Parameters](kors-rail-release-20260912.parameters.json)

- Runbook: `RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001`.
- Parameter SHA-256 (executor canonicalization):
  `ebfecf19f1e8c852425c90f27cd6feace6af21cf4287fbc31896d17305cff6e9`.
- Pure local `validate_parameters` passed; no runbook execution occurred.
- The packet requests execution, but is UNSIGNED and was NOT submitted.
- The baseline contains 171 exact unavailable-deployment names from a bounded
  replica read in `akskoreneet/korenet`. This is observed existing failure,
  not a health attestation or an owner-approved exception list.

The live application was OutOfSync and Degraded with a Running operation.
The registered release handler handles active-operation transition, stable
baseline checks and rollback. Although the rendered source delta is limited to
KORS, an umbrella sync can reconcile existing drift elsewhere. Review that risk
and the named failure baseline before signing. The executor must reject a
changed rollback pin or an unacceptable changed baseline.

## Required Operator Action

Review the parameters, then provide a fresh context-bound RS256 approval and:

`CONFIRM RUNBOOK EXECUTION: RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001`

The existing operator helper can sign the exact file when ready:

```powershell
& ./Scripts/mint-golive-arm-approval.ps1 -SigningKeyName rb-approval-bryan-maiden -VaultName koreconfigsa -RunbookId RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001 -ParametersJson (Get-Content -Raw ./receipts/kors-rail-release-20260912.parameters.json) -LifetimeSeconds 240
```

Do not sign until the executor handoff is ready. Do not reuse expired approvals.
The assistant did not run this signing command. Post-execution verification must
check Argo revision, rollout result, exact running image digest, gateway reads
and the approved failure baseline. No funds were moved during this preparation.