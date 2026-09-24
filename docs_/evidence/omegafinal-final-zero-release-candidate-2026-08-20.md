# OmegaFinal Final-Zero Release Candidate Evidence

Status: BLOCKED
Recorded: 2026-08-20

## Reviewed Behavior Baseline

- Source revision: `8b3eb68e76b8e68274e22efdbe41b3aa6002b974`
- KCM1 image: `korenetsacr.azurecr.io/kcm1-launch@sha256:ba13189ed31c818e561d85daf6dc68d64a1e7935908bee15cff361544574f292`
- Sentinel OmniView image: `korenetsacr.azurecr.io/sentinel-omniview@sha256:ca56aeddb4ad3b7f4f7e95f33628d7de9031638576229670babc65165821df4a`
- Banking image: `korenetsacr.azurecr.io/banking-portal@sha256:3b40a5ef02e0e8c521c0e03384e0de7597e23692e34ac9cb9e1e96c385584769`
- Banking policy is projected from Azure Key Vault through Secrets Store CSI.
- The enabled Banking ingress is owned by the umbrella release.
- NGINX overwrites `X-Forwarded-For` and `X-Real-IP` with its observed client address before Banking evaluates the exact IP allowlist.

## Validation

- Banking chart Helm lint: PASS
- Banking chart render as release `korenet-akskoreneet` in namespace `korenet`: PASS
- Focused OmegaFinal workload contracts: 4 passed
- Argo immutable release contracts: 31 passed at the preceding release-contract revision
- Runbook executor image `sha256:a4e6f547c0de519962d377371140dd6f860296e9e3a7b09ea6f06c246b4cc05d`: 2/2 updated, ready, and available

## Blocking Operator Inputs

The following Key Vault objects were absent when checked on 2026-08-20:

- `BANKING-AUTHORIZED-EMAILS`
- `BANKING-WHITELISTED-IPS`

Production release must remain blocked until an authorized operator supplies the exact access scope and approval metadata, provisions both objects in `koreconfigsa`, and a read-only metadata check confirms their presence. Secret values must not be committed to Git or included in release evidence.
