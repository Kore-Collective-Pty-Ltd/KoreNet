# Customer-Portal Rollout Closure — 2026-05-31

## Scope

- Service: `customer-portal` (default namespace)
- Related public hosts:
  - `https://cards.korenet.cloud`
  - `https://cards.korenet.cloud/health`
  - `https://portal.korenet.cloud`
  - `https://cardportal.korenet.cloud/health`

## Final confirmed state

- Deployment image:
  - `korenetsacr.azurecr.io/customer-portal:7.7.8-wavea-20260531`
- Pod health:
  - customer-portal pod ready with 0 restarts during final checks.
- Public endpoint health:
  - all listed endpoints returned HTTP 200 during final verification.

## Runtime compatibility env aliases (customer-portal container)

Confirmed present in live deployment for container `customer-portal`:

- `JWT_SECRET_KEY`
- `JWT__SecretKey`
- `LICK_HMAC_KEY`
- `KORE_LICK_HMAC_KEY`
- `LICK_HMAC_SECRET`

Note: these aliases are expected on the `customer-portal` container; they are not required on sidecars.

## Helm template hardening

Template file updated to include secret-backed compatibility aliases:

- `Infrastructure/helm/KoreNet-umbrella/charts/customer-portal/templates/deployment.yaml`

Added mappings:

- JWT aliases -> `korenet-portal-auth:KORENET_JWT_SECRET`
- LICK aliases -> `korenet-portal-auth:KORENET_SERVICE_SECRET`

## Verification evidence (session)

- Helm subchart render showed alias names in output.
- Live deployment env inspection confirmed aliases on `customer-portal` container.
- Endpoint probes returned HTTP 200 for cards/portal/cardportal checks.

## Known repo caveat (independent of this closure)

Umbrella-wide `helm upgrade` can fail due to unrelated pre-existing env/valueFrom conflicts and broad chart debt. This did not block the targeted customer-portal runtime fix and verification.

## Safe rollback pointer

If needed, rollback target for customer-portal remains previous known-good image:

- `korenetsacr.azurecr.io/customer-portal:7.7.7`

## Operator quick-check commands used

- Render subchart:
  - `helm template customer-portal .\Infrastructure\helm\KoreNet-umbrella\charts\customer-portal`
- Check deployment image:
  - `kubectl get deploy customer-portal -n default -o custom-columns=NAME:.metadata.name,IMAGE:.spec.template.spec.containers[1].image`
- Check live env aliases by container:
  - `kubectl get deploy customer-portal -n default -o json`
- Probe public endpoints:
  - `Invoke-WebRequest https://cards.korenet.cloud`
  - `Invoke-WebRequest https://cards.korenet.cloud/health`
  - `Invoke-WebRequest https://portal.korenet.cloud`
  - `Invoke-WebRequest https://cardportal.korenet.cloud/health`
