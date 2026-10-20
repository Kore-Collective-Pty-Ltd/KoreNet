# Gate 2 — immutableImage

> Requirement: Reviewed source SHA bound to signed image digest, SBOM, and provenance.

**Status: PARTIAL**

## Evidence produced

### Digest-pinned images already bound (verified live or in config)

| Image | Digest | Source of truth |
|---|---|---|
| `universal-validator` | `sha256:422b14db...` | `universal-node-runtime.omegafinal.yaml` |
| `universal-node` | `sha256:…(registry config)` | `universal-node-runtime.omegafinal.yaml` |
| `korenet/ethereum-geth` | `sha256:ab1df117...` | `ethereum-node` chart values |
| `korebtc-node` | `sha256:2f660dd3...` | `bitcoin-node` chart values + live imageID match |
| `korechain-validators` | `sha256:cb793acc...` | live pod imageID |

### Bound 2026-10-13 (imagetools index digests — platform-independent)

All 12 references resolved and bound: bsc, bor, heimdall, java-tron
(corrected to `tronprotocol/java-tron:GreatVoyage-v4.8.2.2`), avalanchego,
nitro (corrected to `v3.11.5-7d41882` — `v3.6.5-a787eed` never existed),
agave (corrected to `anzaxyz/agave:v2.3.13` — `solanalabs/solana` stops at
v1.18.x), cardano-node, xrpld (corrected to `xrplf/xrpld:3.4.1` — the renamed
official image), polkadot, quorum, besu.

### Still missing

All 11 `native-chain-node` overlays pin a named upstream release tag only.
`image.digest: ""` is intentional — a fabricated digest would be worse than an
honest empty one. Bound at rollout time by the immutable-image procedure below.

- bsc, polygon (bor + heimdall), tron, avalanche, arbitrum-nitro, solana,
  cardano, ripple, polkadot, quorum, hyperledger-besu

## Missing

- No SBOM artifact (`*.spdx.json` / `*.cyclonedx.json`) exists for any fleet image.
- No provenance/attestation (SLSA / cosign) exists.
- No cosign verification policy enforced in-cluster.

## Binding procedure (run per image before governed rollout)

```bash
# 1. Resolve upstream release -> digest
crane digest <repo>:<tag>          # or: docker buildx imagetools inspect
# 2. Bind into overlay
#    image.digest: sha256:<resolved>
# 3. Generate SBOM at build/promotion time
syft <repo>@sha256:<digest> -o spdx-json > sbom/<image>.spdx.json
# 4. Sign + attest (cosign keyless or AKV-backed key)
cosign sign --key azure-kv://koreconfigsa/<key> <repo>@sha256:<digest>
cosign attest --predicate sbom/<image>.spdx.json --type spdx <repo>@sha256:<digest>
# 5. Record binding in this gate's evidence table + render-report
```

## Acceptance criteria

- [ ] Every Tier-1-chain workload image referenced by `digest`, not tag (rendered manifests + live imageID match)
- [ ] Source SHA ↔ digest mapping recorded per image (build receipt or release note)
- [ ] SBOM present per image, attested
- [ ] Signature verification passes: `cosign verify` for each bound digest
- [ ] Cluster admission policy (e.g. ratify/kyverno) rejects unsigned digests — verified by a negative test
