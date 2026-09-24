# NCD Post-Deployment Verification

## Scope

Read-only follow-up for `RB-NCD-PORTAL-STATEFULSET-ROLLOUT-001`.
Approval correlation: `f00aae30-5035-4f65-907d-ed2826c6c786`.
Target: `akskoreneet`, namespace `default`, StatefulSet `ncd-portal`.
This record is not a signed executor completion receipt or sovereign certification.

## Source Evidence

- [Successful hosted image build](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34724690065).
- [Downloaded image receipt](../.tmp/ncd-build-34724690065-adadda76/ncd-portal-build-receipt.json).
- [Live rollout parameters](ncd-rollout-ce9b5d5f.live.parameters.json).
- [Dry-run parameters](ncd-rollout-ce9b5d5f.prepared-dry-run.parameters.json).
- Executor provenance query returned an integrity-valid approval acceptance at
  `2026-09-13T02:05:07.246Z`, bound to parameter hash
  `5789bac519b9e3219d8f30aa2330743375fc1fc0de068ea04af0c00bfabcb9fd`.

## Observed Deployment

Kubernetes rollout status reported completion at revision `ncd-portal-8669c889c7`.
Subsequent read-only pod inspection returned:

| Pod | NCD ready | Sidecar ready | NCD restarts | Sidecar restarts |
| --- | --- | --- | --- | --- |
| ncd-portal-0 | true | true | 0 | 0 |
| ncd-portal-1 | true | true | 0 | 0 |

Both NCD image IDs matched the build receipt:
`korenetsacr.azurecr.io/korenet/ncd-portal@sha256:89800b975a322ee856af1792f2a2f55078cff316c61c1b5db106e33507a208aa`.
Source commit: `ce9b5d5f9ac512d8cb9ff22776084cf8fd3af350`.
Both sidecars retained digest
`sha256:6dab73a11c81d97f25d0363bd0da11aab29a29c11f1258aa99d05063f138a54e`.

Fresh HTTP checks returned:

- `/health`: `status=healthy`, service `ncd-portal---ncd-korenet-cloud`,
  timestamp `2026-09-13T04:10:20.385248+02:00`,
  correlation `23ef3c37fc0a12c54f86e335afed41dc`.
- `/ready`: `status=ready`, `migration_ok=true`, `registry_instruments=404`.
  This is the endpoint's reported count, not independent validation of records.
- Earlier post-rollout asset checks returned PNG responses for the logo and seal.
- `/branding/korenation-crest.png` redirected an unauthenticated request to
  `/auth/login?next=/branding/korenation-crest.png`. Signed-in rendering was not checked.

## Limits And Next Verification

- Available executor logs did not contain the live completion receipt, and no
  matching local receipt was found under `Receipts` during this check.
  Approval acceptance alone is not proof of execution success; the deployment
  conclusion above is based on Kubernetes image IDs and HTTP observations.
- Broker/Teams delivery of the completion event remains unverified.
- No instrument edit, issuance, payment, settlement or provider-backed financial
  verification was performed. Health and branding do not certify those capabilities.
- Do not replay the consumed approval to recover missing audit evidence.
- Next steps are retrieval of the original signed completion receipt and a
  read-only signed-in portal check. Neither requires another deployment.