# RB-ESTATE-DEPLOY-WAVE-001 — wave-params evidence prep (worker contract)

Each worker owns a fixed set of estate units flagged `missing-deployed` in
`estate/estate_gap_register.json`. For EACH assigned unit:

1. Locate its deployment evidence. Search (in order): the unit's `path` in the
   register, `<path>/k8s.yaml|k8s.yml|deployment.yaml|manifests/|charts/`,
   `Infrastructure/helm/korenet-umbrella/charts/<name>/`,
   `deploy_packages/<name>/`, `manifests/<name>` — pick the strongest authored
   manifest set (prefer the one whose Deployment metadata.name best matches a
   plausible AKS workload name).
2. Compute `manifestSha256` = sha256 of the concatenated bytes of every file in
   the chosen manifest set, sorted by relative path (hash the raw bytes, not
   normalized text).
3. Record `imageRef` = every `image:` value found in the manifests. If an
   `az acr repository show-manifests -n korenetsacr` lookup resolves a
   sha256 digest quickly, record it as `imageDigest`; otherwise null.
4. Write EXACTLY ONE file: `estate/wave-001-params/units/<safe-name>.json`
   (safe-name = name lowercased, non-[a-z0-9] collapsed to `-`).

Schema:
{
  "name": "<register name>",
  "kind": "<module|fleet-agent|service-app>",
  "registerPath": "<path from register>",
  "manifestPath": "<repo-relative manifest dir or null>",
  "hasK8s": true|false,
  "manifestSha256": "<hex or null>",
  "imageRef": ["repo:tag", ...],
  "imageDigest": "sha256:... or null",
  "verdict": "WAVE-READY|NO-MANIFEST|NO-IMAGE|AMBIGUOUS",
  "notes": "<one line>"
}

Rules: READ-ONLY on the repo except your own units/*.json outputs. NO git
mutations (no add/commit/reset/checkout). NO kubectl apply, NO deploys, NO
secrets. If a unit is junk (test dir, archive, docs tree, duplicate) say so
in notes with verdict NO-MANIFEST or AMBIGUOUS — honesty over coverage.
