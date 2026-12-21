# DEPLOY-MODULES — Wave 27 Standalone Module Rollout

**Date:** 2026-11-27 (UTC) · **Agent:** deploy-module-wave27 (owner-instructed deploy)  
**Cluster:** `akskoreneet` / context `akskoreneet-admin` · **Registry:** `korenetsacr.azurecr.io`

## Executive result

All seven standalone module images were rebuilt on **.NET 10** base images, tagged
`20261127-wave27`, pushed to ACR, and rolled out to every located standalone module deployment.

- **20 deployment/container targets patched** across `default` and `korenet`.
- **20/20 rollout-status checks passed** in the final verification sweep.
- **29/29 module containers Running and Ready** after rollout, **0 restarts**, 0 bad pods.
- **18/18 HTTP health probes passed** for modules that expose HTTP health.
- **OmniView is running and rolled out**, but it is a worker service with no HTTP `/health`
  listener; log evidence is below and shows two non-crashing runtime issues to remediate.
- No `bank-*` or `edge-node` namespace was touched. No money-movement operation was invoked.

## Images built

All Dockerfiles used `mcr.microsoft.com/dotnet/sdk:10.0` for build and
`mcr.microsoft.com/dotnet/aspnet:10.0` for runtime. No dotnet 11 base was used.

| Module | Image tag | ACR run | Duration | Digest |
|---|---|---:|---:|---|
| PayLocksX | `korenetsacr.azurecr.io/paylocksx:20261127-wave27` | `dfbew` | 3m25s | `sha256:ebdce9f7dd485a502197cc95da30f5f06d076f63206b1abeb1ba36dc2a044b9e` |
| OnOffRamp | `korenetsacr.azurecr.io/onofframp:20261127-wave27` | `dfbex` | 3m40s | `sha256:0fbcad34dda18b17e756b15eea9d0c3b2a182ee5eac6b654f643c817330ca272` |
| Stablecoin | `korenetsacr.azurecr.io/stablecoin:20261127-wave27` | `dfbey` | 3m26s | `sha256:964fcffd33860401df20a2279704ec0f56d16f3a252016462ba5b307d2ede77c` |
| KoreTunnel | `korenetsacr.azurecr.io/koretunnel:20261127-wave27` | `dfbf0` | 3m18s | `sha256:d4d5e1ccc1867a0ce267e663bd67b8eb7ffcef9b57c41e8b480621f759f4d39d` |
| GlobalMesh | `korenetsacr.azurecr.io/globalmesh:20261127-wave27` | `dfbf1` | 3m20s | `sha256:250e052560520a37c2019f9cc7d8ffb5d5b345ad6dd0db9c0b906fb8c7da710b` |
| Treasury | `korenetsacr.azurecr.io/treasury:20261127-wave27` | `dfbf2` | 3m32s | `sha256:a52c88d4785d27dc4e8f8fb56e835ae5998e7330e9568f5793c4ee8fabb26cf3` |
| OmniView | `korenetsacr.azurecr.io/omniview:20261127-wave27` | `dfbf3` | 3m08s | `sha256:6141bd85a2848dc8b224dd30e1dfe457c573a5f3210b20c2a07e490261c02f67` |

Pod `imageID` values were verified to resolve to these exact digests for every module.

### Build-context note

`.wave26-ctx` is a valid full wave-27 source context, but packing it once per module was wasteful
(two initial attempts were cancelled before upload while still packing). Minimal per-module contexts
were therefore assembled under `.wave27-modctx/<module>/` from `.wave26-ctx`, with generated
`Dockerfile.wave27` files. Module source content was compared with the repo: module code matches;
differences observed were package-lock churn and unrelated OmniView job/listener files not needed by
`OmniView.Service`.

The OmniView Azure CLI log stream hit a Windows CP1252 `UnicodeEncodeError` while streaming pip output,
but the ACR run itself **succeeded** (`az acr task list-runs` showed `dfbf3 linux Succeeded 00:03:08`),
the tag exists, and the image is running in cluster.

## Rollout targets and final status

Final verification is preserved in:

- `Scripts/wave27-module-targets-final.txt`
- `Scripts/wave27-module-rollout-verify.log`
- `Scripts/wave27-module-smoke.log`

| Module | Deployments patched | Final rollout | Health evidence |
|---|---|---|---|
| `globalmesh` | `default/globalmesh`, `default/korenet-globalmesh`, `korenet/globalmesh` | all successfully rolled out | 3/3 `/health` HTTP 200, e.g. `{"status":"healthy","module":"GlobalMesh","version":"7.7.7","state":"omega-celestial-sovereign"}` |
| `koretunnel` | `default/korenet-koretunnel`, `default/koretunnel`, `korenet/koretunnel` | all successfully rolled out | 3/3 `/health` HTTP 200, `module:"KoreTunnel"` |
| `omniview` | `default/omniview`, `korenet/omniview` | all successfully rolled out; default HPA currently spec/ready **8/8**, korenet **2/2** | no HTTP listener by design; worker containers Ready/Running. See runtime caveat below. |
| `onofframp` | `default/korenet-onofframp` (2 replicas), `default/onofframp`, `korenet/korenet-akskoreneet-onofframp`, `korenet/onofframp` | all successfully rolled out | 4/4 `/health` HTTP 200, `module:"OnOffRamp"` |
| `paylocksx` | `default/paylocksx`, `default/paylockx-monitor`, `korenet/korenet-akskoreneet-paylocksx`, `korenet/korenet-akskoreneet-paylockx-monitor` | all successfully rolled out | 4/4 `/health` HTTP 200 `Healthy` |
| `stablecoin` | `default/korenet-stablecoin`, `default/stablecoin`, `korenet/stablecoin` | all successfully rolled out | 3/3 `/health` HTTP 200, `module:"Stablecoin"` |
| `treasury` | `default/treasury` | successfully rolled out | 1/1 `/health` HTTP 200, `module:"Treasury"` |

`paylockx-monitor` spellings are intentional: those deployments run the same `paylocksx` image even
though the original enumeration grep (`paylocks`) did not surface them.

## Required JWT compatibility patch

The new fail-closed JWT behavior exposed missing env configuration in several legacy standalone
deployments. Their pods were Running but `/health` returned HTTP 500 because authentication-handler
construction threw before even the anonymous health endpoint could execute:

```text
FAIL-CLOSED: no JWT signing secret is configured ... Configure ... KORENET_JWT_SECRET / JWT__SecretKey
```

To complete the owner-instructed rollout, existing secret **references** were added; no secret value
was printed or written anywhere:

| Deployment | Env added | Secret reference |
|---|---|---|
| `default/onofframp`, `default/korenet-onofframp` | `JWT__SecretKey` | `korenet-secrets/jwt-secret` |
| `default/stablecoin`, `default/korenet-stablecoin` | `JWT__SecretKey` | `korenet-secrets/jwt-secret` |
| `default/korenet-globalmesh`, `korenet/globalmesh` | `Jwt__Key` | `korenet-secrets/jwt-secret` |

`default/globalmesh` already had `Jwt__Key`. After these patches and rollout, all affected health
endpoints returned HTTP 200.

## OmniView runtime caveat / follow-up

OmniView rollout itself is healthy at the Kubernetes level: all target containers are Ready/Running
with zero restarts. However `OmniView.Service` is a .NET Worker, not a web service: it does not bind
port 8080 or expose `/health`, despite the old Dockerfile exposing port 8080 and defining a curl
healthcheck. Smoke evidence therefore used worker logs.

Current logs show successful ingestion cycles, e.g.:

```text
Ingestion completed. TotalTransactions: 0, SuccessfulSources: 31, FailedSources: 1
```

They also show two recurring non-crashing issues:

1. `ExpectedChainId must be explicitly configured as a positive decimal chain ID` from
   `EthereumChainAdapter` — configuration missing/invalid.
2. `'OmniView.Ingestion.Adapters.ServiceBus.AzureServiceBusAdapter' type only implements
   IAsyncDisposable. Use DisposeAsync to dispose the container.` at
   `OmniViewVisibilityWorker.ProcessVisibilityEnforcementCycleAsync` — the worker uses
   `CreateScope()`/`using`; it likely needs `CreateAsyncScope()`/`await using`.

These did not block rollout, but OmniView should be treated as **degraded pending code/config
remediation**, not fully clean.

## Intentionally skipped / untouched

- `Common.Fabric` and `Fabric.Data`: libraries, not services.
- Monolith-hosted module deployments already running wave-27 monolith digest
  `sha256:81052557...` (for example several `korenet-akskoreneet-*` umbrella deployments).
- Adjacent but distinct treasury services: `koretreasury`, `koretreasury-foundation`,
  `korefx-treasury`, `treasury-assert`, treasury dashboards, treasury MCP/omega services.
- Adjacent but distinct OmniView services: `omniview-krpt-listener`, `sentinel-omniview`,
  `mcp/omniview`.
- `bank-*` and `edge-node` namespaces.
- ExternalName services without backing standalone deployments (for example `korenet/paylocksx`
  and `default/korenet-paylocksx`).

## Operational artifacts

- `Scripts/wave27-module-rollout.py` — target enumeration, patch, rollout verification.
- `Scripts/wave27-module-smoke.py` — port-forward health smoke probes / OmniView log evidence.
- `Scripts/wave27-priority-rollout.log` — PayLocksX + OnOffRamp rollout output.
- `Scripts/wave27-remaining-rollout.log` — remaining module rollout output.
- `Scripts/acr-build-<module>-wave27.log` — ACR build logs.
- `.wave27-modctx/` — minimal net10 build contexts used for the seven images.

## Residual risks

1. These deployments are Helm/GitOps-shaped but were patched imperatively. If ArgoCD/Helm re-applies
   old values, image tags and the JWT env compatibility patch may drift back. GitOps source should be
   updated to the `20261127-wave27` tags and the JWT secret references.
2. The image tag is mutable by convention. Cluster imageID verification showed the intended digests
   above at verification time; for long-term pinning, use digest references in GitOps.
3. OmniView runtime caveats above remain open.
