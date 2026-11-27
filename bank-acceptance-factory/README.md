# Bank Integration & Acceptance Factory

Reusable control center for KoreNet's global bank integration and acceptance
rollout. South African remediation first, then Netherlands, UK, USA, Canada,
Bangladesh, wider Europe, and other eligible banks.

## What it does

- **Overview** — corridor rollout readiness, verified / pending-claim / unverified counts
- **Factory Pipeline** — bank-by-bank onboarding stage (registered → evidence → verification → acceptance → activation)
- **Banks** — per-bank detail: evidence register, MT910/camt.054/equivalent confirmation status, UETR/TRN traceability, dependencies, blockers, decisions required, next actions
- **Evidence & Provenance** — global evidence register filtered by tier and provenance (bank-side vs KoreNet-hosted), plus a missing-confirmations list
- **Traceability** — UETR/TRN coverage and production-only flags
- **Decisions & Blockers** — aggregated cross-bank coordination view
- **Unresolved** — tentative/unattributed items preserved without guessing

## Data model

`site/registry.json` is the single source of truth (schema `1.0.0`). Update it
to add banks, evidence, or status changes — no code changes needed.

Evidence tiers: `verified` (independently verifiable bank-side evidence),
`pending-claim` (artifact claims bank confirmation, unverified),
`unverified` (internal record only), `unknown`.

Provenance: `bank-side`, `korenet-hosted`, `third-party`, `unknown`.

Reviewers can save per-bank status overrides and notes in the UI; these persist
in localStorage and are merged into the file downloaded by **Export registry**.
Commit the exported JSON back over `site/registry.json` to persist permanently.

## Deploy

```bash
docker build -t korenetsacr.azurecr.io/bank-acceptance-factory:<ver> .
docker push korenetsacr.azurecr.io/bank-acceptance-factory:<ver>
kubectl apply -f k8s/k8s.yaml
```

Site: https://bankfactory.korenet.cloud (AKS `akskoreneet`, namespace `default`,
nginx ingress, wildcard `*.korenet.cloud` TLS).
