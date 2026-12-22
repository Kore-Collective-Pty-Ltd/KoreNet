# M02 — Canonical API Unification Design (for owner approval)

Status: DESIGN PROPOSAL — no implementation until owner approves.
Mission: K-ALEF M02. Input evidence: `docs/drift/M01-SPLIT-BRAIN-VERIFICATION-2026-12-21.md`,
`docs/drift/PRODUCTION-API-DRIFT-ANALYSIS-2026-12-11.md`.
Owner pain (verbatim): "why are we having different api versions — I continually
insist it be a single version."

## 1. Problem restated

- `api.korenet.cloud` is served by 6 competing Ingress objects / 399 path rules
  routing to 2 different mutable-tag .NET builds (`9113cf2b`, `c9f6f40c`), 2 Python
  FastAPI implementations, a sovereign-gateway proxy, and 3 specialist services.
- 5+ distinct .NET digests run cluster-wide; `korenet/api` (different ACR repo path)
  also exists. Behavior for the same URL family depends on ingress ordering and on
  when a pod last restarted.
- Receipts are non-reproducible: mutable date tags + `imagePullPolicy: Always` mean
  the running build can change with no deploy record.
- FastAPI intelligence surface (88 `/snapshot` + intel paths) has no formal API
  version contract — it is neither versioned nor folded into the .NET API.

## 2. Target architecture

```
                        partners/public
                              |
                 gateway.korenet.cloud (APIM)   <-- canonical external entry
                              |
                    APIM backend: korenet-api   (single canonical build)
                              |
        +---------------------+---------------------+
        |                     |                     |
   .NET canonical        FastAPI intel API      specialist services
   korenet-api           (versioned /intel/v1)  (bank-core-gateway,
   (ALL banking,         behind APIM as a       corebanking-connectors,
    fleet, vault,        separate APIM API      sentinel-krpt) keep
    settlement paths)    with its own spec      their own hostnames
```

- ONE canonical .NET build: single source (`KoreNet.API`), single CI pipeline,
  digest-pinned immutable image. `korenet-api` and `korenet-korenet-api` converge
  to ONE deployment name (`korenet-api`, 2+ replicas) — the duplicate deployment
  is retired, not merely re-tagged.
- FastAPI: formally split into a separate versioned API surface `intel.korenet.cloud`
  (or `api.korenet.cloud/intel/v1/`) with its own OpenAPI spec and ownership. It is
  NOT folded into .NET (its snapshot/inventory intelligence endpoints are read-only
  observability with different scaling and release cadence); formal versioning is
  the cheaper honest contract.
- nginx fanout: reduced to a thin pass-through — ONE ingress object for
  api.korenet.cloud, path-prefix rules only for the surviving backends, generated
  from a single source-of-truth YAML in `config/convergence/fanout-trunks.yaml`
  (already exists — becomes the generator input, not hand-maintained drift).
- APIM (gateway.korenet.cloud) becomes the canonical external entry over a
  migration window; api.korenet.cloud remains for legacy/internal callers until
  cutover, then redirects.

## 3. Migration phases (each independently reversible)

| Phase | Content | Risk | Rollback |
|---|---|---|---|
| P0 | Freeze: both .NET deployments pinned to the SAME verified digest of the newest build; no new mutable-tag deploys | low | re-pin previous digest |
| P1 | Build provenance: single CI lane producing `korenet-api` immutable images (git-sha tag + digest pin in git-tracked manifests); delete `korenet/api` repo-path lineage | low | n/a |
| P2 | Merge `korenet-korenet-api` into `korenet-api`: diff env/config, port missing config, scale canonical deployment, retire duplicate | medium | duplicate deployment manifest retained 30d, instant re-apply |
| P3 | Fanout reduction: single ingress object generated from fanout-trunks.yaml; 6 competing objects consolidated; conflicting duplicate paths resolved by precedence table | medium-high | old ingress YAMLs archived; kubectl re-apply |
| P4 | FastAPI formal versioning: `/intel/v1` prefix contract, OpenAPI published, APIM API entry | low | additive only |
| P5 | APIM canonization: external callers migrated to gateway.korenet.cloud; api.korenet.cloud pass-through only | medium | DNS/ingress revert |
| P6 | Cleanup: retire client/abnamro/ecb duplicate .NET API deployments or reclassify them | low | — |

## 4. Decisions required from owner

1. **FastAPI disposition**: formally versioned separate API (RECOMMENDED) vs folded
   into .NET over time. Folding = large porting program; versioning = honest contract now.
2. **Canonical deployment name**: `korenet-api` (recommended — fewer references to
   change) vs `korenet-korenet-api`.
3. **Cutover authority for external partners** to gateway.korenet.cloud — timing
   and comms (partner base URL `/settlement` already exists there).
4. **The `korenet/api:7.7.7` lineage in namespace korenet** — confirm it is
   superseded and may be retired in P6.
5. Principal class for orchestrator callers (from drift analysis Finding 2) —
   needed before mutating endpoint repair regardless of unification.

## 5. Acceptance criteria

- Exactly ONE .NET digest serves all .NET paths of api.korenet.cloud (verified by
  pod imageID enumeration across all replicas).
- Exactly ONE ingress object claims host api.korenet.cloud.
- Every image reference in `default`/`korenet` API deployments is a digest pin or
  an immutable git-sha tag; zero mutable date tags on the request path.
- Probe matrix re-run: the 399 path families return consistent behavior across
  restarts (kill both replicas, re-probe, compare).
- GO LIVE gate G03 passes against the pinned digest.

## 6. What this design deliberately does NOT do

- Does not implement the missing onboarding endpoint families (drift Finding 1) —
  that is the separate multi-week implementation program; unification decides WHERE
  they land (canonical .NET API) so they are built once.
- Does not move any money-path behavior; routing only. All money movement remains
  owner-gated exactly as today.
