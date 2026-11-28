# Estate Health Delta — 2026-11-26

Session outcome for the KoreNet 7.7.7 estate remediation pass. Supersedes nothing;
additive to `PRODUCTION-VALIDATION-2026-11-22.md`.

## Runbook executions (all owner-approved, signed envelopes)

| Runbook | Result | Evidence |
|---|---|---|
| RB-KRN-JWT-SECRET-ROTATION-001 | COMPLETED | corr `9e6f8061` — 13 consumers rolled out |
| RB-KRN-FLEET-SECRET-ROTATION-002 | COMPLETED | corr `615f0b72`, receipt `execution_summary_20261126T094413Z.json` (09:44Z) |
| RB-BLOCKCHAINMONITOR-IMAGE-BUILD-001 | Image built | `blockchainmonitor` in ACR (runbook receipt timed out; image verified present) |
| RB-FX-IMAGE-BUILD-001 | Image built | `fx` in ACR (same caveat) |
| RB-ESCROW-IMAGE-BUILD-001 | COMPLETED | `escrow:df6939d7`, workflow green |

Fleet rotation detail: 679 consumers restarted and rollout-verified in ~24 min;
`korenet-secrets:jwt-secret` rotated and mirror re-asserted estate-wide; 9
KV-governed keys excluded; 14 deployments excluded (priorly-broken set).

## Fixes landed this session

- #8546 — executor dispatchers + evidence-path fixes
- #8549 — `pg_baseline.txt` regenerated post-#8551
- #8551/#8561/#8564/#8566 — NuGet lock-file / Azure.Identity / Escrow Dockerfile restore fixes
- #8592 — rollout retry-on-settle + 7200s executor budget
- #8595 — GitHub API retry for image-build runbooks
- #8609 — `excludeDeployments` param
- #8611 — parallel rollout waits (24 workers) + restart workers
- #8614 — `excludeKeys` param for KV-governed secrets (merged `fd4e88a8a2`)

Executor live image: `mcp/runbook-executor@sha256:3b3857da…` (contains all of the above).

## Key root causes found

1. Sequential `kubectl rollout status` over ~840 consumers exceeded every executor
   budget → parallel waits (#8611).
2. **KV-authoritative secrets**: `UNIVERSAL_LICK_HMAC_KEY`, `KORE_LICK_HMAC_KEY`,
   `SENTINEL_LICK_MASTER_SECRET`, `korevault-jwt-secret`, `korevault-hmac-key`,
   `VECTOR_ZULU_*` are rewritten every 5 min from Key Vault by
   `default/lick-key-sync` (identity `koreconfigsa`). Secret patches revert before
   verification → rotation of these must happen at `az keyvault secret set`.
   Rotating `KORE-LICK-HMAC-KEY` invalidates all fleet LICK auth — owner-directed
   KV rotation required.
3. ~15 `korenet`-ns deployments carry Npgsql connstrings targeted for elimination
   by epic #7978; mass restarts force fresh starts that hit pre-existing failures.
   The excluded set self-recovered; `korenet-akskoreneet-migration-runner` remains
   CrashLoopBackOff (`dotnet-ef` tool install fails in-image — #7978 scope).

## Estate state at close (2026-11-26 ~10:00Z)

- ~7,086 pods Running; 1 CrashLoopBackOff (known migration-runner, excluded set)
- 198 Completed (job pods, normal)
- Service Bus throttling (error 50009) subsided after restart storm drained

## Open items (owner decisions required)

- KV-level rotation of the 9 excluded keys — fleet-wide LICK auth impact
- 5 operator-provided key values: `newOvexJwtToken`, `newPaylockxApiKey`,
  `newEncryptionKey` (+opt-in), `newKorenetProdToken`, `newKoreApiKey`
  (last two secrets not present in any namespace)
- 7.7.7 package: only `00_INSTALL_GO_LIVE_README.md` found locally; manifest,
  zips, JSONs, xlsx absent. M365 Graph token lacks Files.Read.All/Sites.Read.All
  — needs re-consent to search OneDrive/SharePoint
- Image-build runbook receipt bug: scripts poll 1500s < ~30min ACR build;
  images land but receipt records failure (residual, low priority)
- #7978 PG→MSSQL migration fallout: ~15 services still on Npgsql connstrings
