# KoreChain, Amadeus, and Osmosis Integration

## Implemented Local Boundary

`korenet_infrastructure.bridges.checkpoint_preparation` prepares deterministic,
unsigned checkpoint evidence from local JSON records. It never connects to a
node, signs, deploys, broadcasts, transfers assets, or writes to a ledger.

Run from the repository root with Python 3.11 or later:

```powershell
python -m korenet_infrastructure.bridges.checkpoint_preparation <evidence-json-path>
```

Successful output is JSON on stdout. Invalid input fails with a nonzero process
exit; callers must not treat failure as a prepared checkpoint. This offline tool
does not deliver EventBus or Teams events. A future service adapter must implement
structured error routing and audit delivery before operational use.

### Input Contract

| Field | Required value |
| --- | --- |
| `correlationId`, `causationId` | UUID strings supplied by the caller |
| `timestampUtc` | Capture metadata with explicit UTC offset or `Z` |
| `expectedChainId` | Positive integer selected by the operator |
| `expectedGenesisHash` | Independently pinned genesis block hash |
| `blockNumber` | Positive integer, the same requested height for all sources |
| `minimumDescendants` | Positive integer depth policy, not a finality guarantee |
| `observations` | At least two observations with distinct source labels |

Each observation contains:

| Field | Source |
| --- | --- |
| `sourceId` | Non-sensitive label, 1-64 ASCII letters, digits, underscores, dots or hyphens |
| `chainId` | Result of `eth_chainId`, canonical lowercase hex quantity |
| `genesisHash` | `hash` of `eth_getBlockByNumber("0x0", false)` |
| `syncing` | Result of `eth_syncing`, must be the boolean `false` |
| `headNumber` | Result of `eth_blockNumber`, canonical lowercase hex quantity |
| `block` | Result of `eth_getBlockByNumber` for the selected height; requires `number`, `hash`, `parentHash`, `stateRoot` |

All hashes must be lowercase `0x`-prefixed 32-byte hex strings. Values are not
silently normalized. Preserve full RPC responses separately as source evidence;
the observations are projections, not raw responses. Never include credentials
or personal data in input. No sample genesis hash is supplied here: the operator
must select and verify the authoritative chain. Chain ID alone is insufficient.

The preparer rejects duplicate JSON fields, duplicate source labels, mismatched
chain identity, conflicting checkpoints, malformed quantities, syncing nodes,
and insufficient reported depth. It hashes the canonical checkpoint for a stable
`checkpointId` and separately hashes the parsed evidence using compact, sorted-key
JSON encoded as UTF-8. The evidence digest is not a raw-file checksum.

`UNSIGNED_UNPUBLISHED` means only that the input passed these checks. It is not
proof of publication, a bridge receipt, or evidence of available funds. Distinct
source labels do not establish independent operators. All header hashing,
ancestry, consensus, freshness, and source-independence verification flags remain
false. A future publisher must not equate this result with permission to publish.

### Captured JSON-RPC Bundles

The importer accepts full captured request/response objects, avoiding manual
projection of result fields:

```powershell
python -m korenet_infrastructure.bridges.checkpoint_preparation <rpc-bundle-path> --rpc-bundle
```

Keep the same top-level identity pins and metadata, but replace `observations`
with `captures`. Each capture contains `sourceId` and an `exchanges` object with
exactly these keys. Every exchange contains `request` and `response` JSON objects.

| Exchange key | Request method | Request params |
| --- | --- | --- |
| `chainId` | `eth_chainId` | `[]` |
| `genesis` | `eth_getBlockByNumber` | `["0x0", false]` |
| `syncing` | `eth_syncing` | `[]` |
| `head` | `eth_blockNumber` | `[]` |
| `block` | `eth_getBlockByNumber` | `[hex(blockNumber), false]`, using a canonical lowercase quantity |

Both sides require `jsonrpc: "2.0"`. Request IDs must be nonempty strings or
integers, unique within each source capture; response IDs must match in type and
value. Responses must contain a non-null result and no error field. The genesis
response must identify block zero. Other methods, latest-block selectors, missing
or extra exchanges, and mismatched replies are rejected. Existing checkpoint
agreement and identity checks then run on the projected results.

`rpcBundleSha256` binds the parsed capture bundle using the same canonical JSON
encoding as the evidence digest. `rpcExchangeStructureValidated` indicates only
structural validation. `transportProvenanceVerified` remains false: a local bundle
can be fabricated, and the importer does not contact or authenticate its sources.
Do not include authorization headers or credential-bearing URLs in captures.

## Amadeus Path

First-party sources examined on 2026-09-14:

- [Protocol technical reference](https://github.com/amadeusprotocol/node/blob/main/DOCS.md): WASM contracts and links to the SDK and contract samples.
- [Contract authoring guide](https://github.com/amadeusprotocol/node/blob/main/contract_samples/GETTINGSTARTED.md): storage and caller-context host interfaces; recommends checking implementation for current behavior.
- [Replicas](https://www.ama.one/updates/replicas): availability for an Amadeus validator identity, not arbitrary Besu-chain hosting.

### Local WASM Prototype

The [checkpoint registry](../Infrastructure/korechain-anchoring/amadeus/checkpoint.ts)
implements `configure`, `submit`, `get`, and `latest` against the pinned
[Amadeus host ABI](https://github.com/amadeusprotocol/node/blob/effe188a006875db3a7a532aa67362221c1ed61c/ex/native/rdb/src/consensus/bic/wasm.rs).
The [deployment implementation](https://github.com/amadeusprotocol/node/blob/effe188a006875db3a7a532aa67362221c1ed61c/ex/native/rdb/src/consensus/bic/contract.rs)
stores bytecode on the deploying account and has an optional initialization call.
This prototype expects deployment without an initialization hook, followed by a
separate authenticated self-call to `configure(chainId, genesisHash)`. No deployment
is performed by the tooling here.

Write calls require the runtime's transaction signer and immediate caller to
both equal the current contract account (48-byte identity). Use a dedicated
Amadeus identity, never KoreChain validator or deployer keys. Attached nonzero
amounts are rejected. Chain ID and genesis become immutable within this code;
contract-account bytecode replacement remains a platform-level trust boundary.
The registry is not claimed to be immutable against its account owner.

`submit` accepts one UTF-8 argument, with eight `|`-separated fields:

```text
chainId|genesisHash|blockNumber|blockHash|parentHash|stateRoot|correlationId|causationId
```

Integers are positive canonical decimal uint64 strings; hashes are lowercase
32-byte `0x` values; correlation metadata uses lowercase UUID syntax. New heights
must increase. Exact replays are idempotent; any change at an existing height,
including changed correlation metadata, is a conflict. Height gaps are allowed:
this is a checkpoint registry, not an ancestry verifier. `get(height)` and
`latest()` return stored records, or an empty string when absent. Successful new
submissions log correlation metadata with `consensusVerified: false`.

The contract cannot call EventBus or Teams. A future operational adapter must
enrich chain events with observation time, source, severity and tenant context,
and route failures through the existing audit infrastructure. Tests exercise
in-memory transactional storage and runtime-injected identities, not real
cryptographic authentication, network consensus, gas metering or Amadeus receipts.

The Python preparer can produce the exact call arguments from validated input:

```powershell
python -m korenet_infrastructure.bridges.checkpoint_preparation <rpc-bundle-path> --rpc-bundle --amadeus-call
```

The additional `amadeusCallTemplate` has `transactionBuilt: false` and deliberately
contains no contract destination, nonce, fee or signature. Its source evidence
remains unverified for consensus and transport provenance.

Compile and run the isolated WASM harness from the repository root. It requires
Node.js with `node:test`, npm, and Python 3.11 or later on PATH. Set
`AMADEUS_TEST_PYTHON` to an explicit interpreter path when needed. The harness
also passes synthetic evidence through the Python encoder into the compiled WASM.

```powershell
$env:AMADEUS_CHECKPOINT_WASM = Join-Path $env:TEMP 'korenet-amadeus-checkpoint.wasm'
npm exec --yes --package=assemblyscript@0.27.31 --call "asc Infrastructure/korechain-anchoring/amadeus/checkpoint.ts --optimize --disable bulk-memory --exportStart runtimeStart --transform ./Infrastructure/korechain-anchoring/amadeus/explicit-start.mjs --importMemory --memoryBase 65536 --runtime stub --initialMemory 2 --maximumMemory 30 --outFile `"$env:AMADEUS_CHECKPOINT_WASM`""
if ($LASTEXITCODE) { throw 'WASM compilation failed' }
node --test tests/bridges/amadeus_checkpoint.test.mjs
if ($LASTEXITCODE) { throw 'WASM tests failed' }
```

The compiler version is pinned; npm resolves its dependencies through its cache,
not a repository lockfile. This is a development build, not a release provenance
artifact. Tests instantiate the compiled WASM with fresh two-page memory per
call and the host's argument/storage scratch area at byte 10000.

The explicit-start compiler transform wraps each public function with the
compiler-generated initialization function and removes its public export.
Amadeus rejects automatic WASM start sections. Merely exporting startup without
these wrappers leaves allocator globals uninitialized; resetting the allocator
alone is also insufficient. Assertions must remain enabled.

### Native Validation Evidence

On 2026-09-14, the [native validation hook](../tests/bridges/amadeus_native_validation.ex)
ran against the published Amadeus `v1.6.0` executable in a temporary Docker
container. The downloaded executable's SHA-256 matched the digest recorded by
the [GitHub release API](https://api.github.com/repos/amadeusprotocol/node/releases/tags/v1.6.0):
`5fb41b85b1efb7fe06f8674f568157ff52769555b529360100eecae2a9da27cf`.
This is digest matching, not independent release-signature or source-build verification.

The container used Ubuntu image
`sha256:224a1869083a311ef3f13648a154ba79832fbef6364d31493642ca03082da254`,
no network, no published ports, UID/GID 1000, dropped capabilities, a read-only
root filesystem, and temporary state on tmpfs. Its local testnet generated its
own disposable identities and blocks. No production secrets were mounted.

After a generated block was available, `API.Contract.validate` returned
`%{error: "ok", logs: []}`. The hook accepted only `"ok"` or `:ok` and emitted:

```text
KORENET_NATIVE_VALIDATION_PASS sha256=c9dc3fc6f1e900f0739ff4126254c7560fd83649daa035aeff723a9b5433e478
```

The host independently hashed the tested WASM and required the same digest in
the marker plus a zero container exit code. Earlier untransformed bytecode was
rejected with `wasmparser_start_section_not_allowed`; the corrected build passed.
The runtime warns that `timedatectl` is absent in the container. This test does
not attest production clock synchronization. Validation used a generated block
because the bootstrap genesis caused a decoder error at this API boundary.

The container was automatically removed, including its disposable test state.
That first receipt proves native module validation only. Function behavior is
also covered by 14 compiled-WASM host tests, including the Python-to-WASM handoff.

### Isolated Deployment Rehearsal

The same hook now supports `KORENET_LOCAL_DEPLOY_TEST=true` for a disposable local
testnet deployment. Before signing any local test transaction it requires that
`/sys/class/net` contains only `lo`. It uses runtime-generated test identities,
not production identities. Its helper calls insert transactions into the local
pool without network broadcast. All state disappears when the container exits.

The original artifact passed validation but its first checkpoint submission
failed with `exec_insufficient_exec_budget`. Compiling with `--disable bulk-memory`
lowers bulk operations to ordinary instructions, avoiding the runtime's large
fixed charges for those opcodes. Runtime execution limits and all contract
assertions remain unchanged. The corrected artifact produced:

```text
KORENET_NATIVE_VALIDATION_PASS sha256=dbc084c7966ec5bba7eafea1003cb1f1c6a5d75c914a32ed48bf95327005c53f
KORENET_LOCAL_STEP_PASS deploy
KORENET_LOCAL_STEP_PASS configure
KORENET_LOCAL_STEP_PASS submit
KORENET_LOCAL_STEP_PASS replay
KORENET_LOCAL_STEP_PASS unauthorized
KORENET_LOCAL_STEP_PASS conflict
KORENET_LOCAL_DEPLOYMENT_PASS sha256=dbc084c7966ec5bba7eafea1003cb1f1c6a5d75c914a32ed48bf95327005c53f
```

The tests require actual receipt success for deploy/configure/submit/replay,
failed receipts containing the specific `unauthorized` and `checkpoint_conflict`
reasons for invalid writes, and exact storage readback after successful and
rejected submissions. The host independently checks the marker against the
artifact hash and requires zero exit status. These checks passed on a fresh
isolated Amadeus v1.6.0 testnet on 2026-09-14.

This is local-runtime execution evidence only, not a shared-testnet or mainnet
deployment, a KoreChain consensus proof, or evidence of economic backing. The
checkpoint fields are synthetic fixtures. No external assets moved and no
deployed endpoint was left running.

**Still unimplemented/unverified:** external network deployment, consensus verifier,
publisher, operational audit adapter, deployment, or live checkpoint. A stored
record would be an account-owner attestation, not proof of KoreChain consensus
or spendable assets.

### External Deployment Blockers

The owner confirmed both Amadeus testnet and mainnet as intended targets on
2026-09-14 and supplied the following public account for both on 2026-09-15:

```text
7o4qL28vfAMCmAUZLetZ2NvA9iDx1aWtTzjCGo64WF5Tgqkdye2mvKMjtYo57kYN7v
```

Base58 syntax and decoded length (48 bytes) were checked locally. This is only
encoding validation, not curve/subgroup validation or proof of ownership,
funding, signing-service access, or deployment. Treat testnet and mainnet as
separate deployment records even though the supplied account is identical.
Check existing account bytecode separately on each network before deployment;
the account may already host a contract that must not be overwritten implicitly.
Testnet verification must precede any mainnet promotion. Supplying a public
account does not supply an exact runbook execution confirmation.

The live runbook catalog retrieved during this task contained no Amadeus,
Osmosis, or checkpoint deployment entry. Searches of `config/**` and
`Infrastructure/helm/**` found no Amadeus blockchain signing-service or public
account reference; unrelated Amadeus corporate names are not blockchain identities.
This scoped search does not establish absence from the wider estate.

The owner selected operator wallet signing, not agent custody of a seed or private
key. Wallet connection and transaction review/signing remain owner actions. The
wallet integration has not yet been implemented or verified.

On 2026-09-18, read-only `POST /api/contract/get` requests used the raw key
`account:` + decoded 48-byte public account + `:attribute:bytecode` against both
documented endpoints. Both initial requests and separate repeat requests returned
HTTP 200 with the literal JSON body `null`:

| Endpoint | Repeat observation (UTC) | Result |
| --- | --- | --- |
| `https://testnet-rpc.ama.one` | `2026-09-18T15:15:54.979Z` | Endpoint reports no bytecode |
| `https://nodes.amadeus.bot` | `2026-09-18T15:15:55.308Z` | Endpoint reports no bytecode |

Initial correlation IDs were `3861a109-b782-4980-8594-0dcba2bf065c` (testnet) and
`ae8dea61-6d62-4ae0-ab68-fc87df054b2e` (mainnet). The response-body SHA-256 was
`74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b` for both.
The [documented read endpoint](https://docs.ama.one/http-api/contract.md) and
[v1.6.0 handler](https://github.com/amadeusprotocol/node/blob/v1.6.0/ex/lib/http/multiserver.ex)
were checked: the handler reads the supplied storage key and JSON-encodes its value.
Repeated readings verify response consistency, not independent provider consensus.
No state proof, deployed server version, account ownership, balance or funding
was verified. Repeat these checks immediately before any proposed deployment;
do not treat historical null responses as permission to overwrite code.

Still required: a verified operator wallet-signing integration,
authoritative KoreChain RPC/genesis selection and authenticated evidence access,
and an Osmosis asset/provider selection. The unauthenticated read-only request to
`https://rpc.korenet.cloud` returned HTTP 401 (correlation ID
`88d58dab-74e0-41ac-9795-aa4fb465dfe5`); it supplied no chain ID or genesis evidence.
No mainnet or shared-testnet deployment has occurred. External publication requires
a reviewed registered handler and its existing signed-approval, confirmation and
PNR controls.

## Osmosis Path

First-party sources examined on 2026-09-14:

- [Connect with Osmosis](https://docs.osmosis.zone/integrate/list-asset/transfer/): ICS20 for IBC zones; bridges for non-Cosmos ecosystems, including EVM assets. Names Axelar and other integrated providers.
- [Asset onboarding](https://docs.osmosis.zone/integrate/list-asset/): transfer route, metadata registration, liquidity, pool creation, and frontend verification are separate steps.
- [Relayer guide](https://docs.osmosis.zone/validate/relayer-guide/): Hermes operation assumes configured compatible chains and IBC channels.

Proposed topology: KoreChain -> bridge explicitly supporting KoreChain -> Osmosis.
Do not configure Hermes against a Besu JSON-RPC endpoint as though that creates an
IBC client. EVM compatibility alone does not establish provider support for the
chain, its genesis, or its Clique consensus.

Provider compatibility remains **UNVERIFIED**, including Axelar. Before selecting
a provider, obtain a supported-chain listing or explicit onboarding acceptance
for the pinned KoreChain network and consensus; validate both transfer directions
in an isolated test environment. Specify the asset contract, decimals, origin,
backing, redemption rules, denomination trace, replay protection, finality policy,
limits, pause/recovery procedures, and reconciliation before any value transfer.
Do not create a speculative channel ID, bridge address, or token representation.

### Axelar Catalog Check

On 2026-09-14, the public [mainnet catalog](https://github.com/axelarnetwork/axelar-contract-deployments/blob/3a9076b3426646d2a20f750d1f97d8aef5f0fb01/axelar-chains-config/info/mainnet.json)
and [testnet catalog](https://github.com/axelarnetwork/axelar-contract-deployments/blob/3a9076b3426646d2a20f750d1f97d8aef5f0fb01/axelar-chains-config/info/testnet.json)
were inspected at commit `3a9076b3426646d2a20f750d1f97d8aef5f0fb01`.
Parsed `chains` entries contained no KoreChain/KoreNet name or entry whose
`chainId` string representation was `7777`. An independent case-insensitive text
check also found neither name in either full document.

This is high-confidence evidence about those specific catalog snapshots only.
It does not establish whether private onboarding exists, whether another provider
supports KoreChain, or whether subsequent catalogs have changed. No supported
KoreChain-to-Osmosis route is established by this check.

**Not implemented:** Osmosis route, bridge contracts, client/channel, token
registration, pool, relayer, or asset transfers. Provider onboarding and an
operator-selected asset remain prerequisites, not defaults supplied by this tool.

## Verification

```powershell
uv run --isolated --no-project --python 3.11 --with pytest python -m pytest tests/bridges/test_checkpoint_preparation.py --noconftest -o addopts= -q
```

Tests use synthetic offline fixtures. Passing these tests does not verify a live
chain, an Amadeus deployment, or an Osmosis bridge. Live read-only evidence capture
must preserve authentication and tenant boundaries; subsequent publication and
financial operations retain their applicable approval and execution controls.