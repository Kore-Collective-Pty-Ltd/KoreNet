# Regional service spine — westus2

Replicates the eastus shared-service spine so `korenet`-ns workloads that call
the platform spine (`ull`, `lick`, `koreorchestrator`, `koresettlement`,
`gbcc`, `escrow`, `koreguard`, `korechain-api`, `compliance`, `posting`,
`omnibridge`, `globalpassport`, `koredex`, `cryptohostservice`, etc.) resolve
in-region instead of only on `akskoreneet` (eastus).

Architecture mirrors eastus:

- `korenet` ns: 22 deployments backing the spine services, plus the
  `ExternalName` alias services that forward `korenet`-ns lookups into
  `default` ns (`compliance`, `koresettlement`, `korenet-clearing-sa`,
  `globalpassport`, `koredex`, `omnibridge`, `korenet-posting`).
- `default` ns: the canonical backend deployments + ClusterIP services.

Notes:
- No PVCs / CSI volumes in the spine — all state is ConfigMap/Secret-based.
- `compliance` and `korenet-clearing-sa` have no endpoints on eastus either
  (parity — aliases replicate the same dead state).
- `gbcc` env references `gbcc-config`/`gbcc-secrets` which do not exist on
  eastus (optional refs); `korenet-gbcc-config` is included for parity.
- Regional clusters currently cannot provision new PVCs (csi-*-controller
  deployments absent) — do not add PVC-backed workloads here until fixed.
- File prefixes: `k-` = korenet namespace, `d-` = default namespace.

Apply order: `k-cm-*` `k-secret-*` `k-sa-*` `k-svc-*` `k-deploy-*`, then the
`d-*` equivalents into `default`. Applied live 2026-10-03 (correlation
`ac82c081` follow-up).

Secrets (`k-secret-*`, `d-secret-*`) and ServiceAccounts (`*-sa-*`) are NOT
checked in — they were exported from `akskoreneet` and applied live. Re-export
from the source cluster or re-materialize from Key Vault (`koreconfigsa`)
when replicating to further regions.

Inline env values in the deploy manifests are inherited verbatim from the
live eastus specs. Scan (2026-10-03) found only public material: on-chain
contract/deposit addresses (0x…, Solana base58) and a host-only Redis
endpoint string (no credentials). No private keys, passwords, or
connection credentials are checked in.
