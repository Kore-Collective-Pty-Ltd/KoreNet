# KoreNet Hyperledger Fabric test network (fabric-test namespace)

Real, verified Hyperledger Fabric 2.5.9 network — single-pod reference
deployment: one raft orderer + one Org1 peer + cli sidecar sharing an
`emptyDir` volume. Channel `omegachannel`; Go KV chaincode running as
chaincode-as-a-service (ccaas) via the stock `ccaas_builder` external builder.

**Verified end-to-end 2026-12-26:** `put omega=live-7777` endorsed and
committed in block 4; `get omega` returned `live-7777` from the ledger.

## Files

| File | Purpose |
|---|---|
| `fabric-net-deployment.live.yaml` | The deployment exactly as running in-cluster (exported + cleaned) — TLS enabled, PVC-backed, `Recreate` strategy, orderer symlink command, hostAliases, peer identity MSP = the **peer** (not admin — LifecycleEndorsement requires OU=peer) |
| `fabric-config.live.yaml` | cryptogen config + configtx with FQDN consenter endpoints (matches TLS cert SANs) |
| `bootstrap.sh` | Full bootstrap: osnadmin channel join, peer join, kv chaincode compile, ccaas packaging, install, server start, approve+commit |
| `install-anchor.sh` | Builds + deploys the `docanchor` chaincode (KoreNet document anchoring, mirrors KoreChain `DocumentSetAnchored` semantics: immutable, idempotent-failing, event emission) |
| `install-gateway.sh` | Builds + starts the Fabric REST gateway (`fabgw`, peer gateway API, port 8085): `POST /anchor` / `GET /verify/{docId}` / `GET /health` — makes the anchor rail consumable by any HTTP client |
| `recover.sh` | Post-restart recovery: restarts chaincode server processes + the REST gateway, verifies both chaincodes |
| `fabric-test-network.original.yaml` | Original single-file manifest (pre-TLS, pre-PVC iteration) — historical reference only |

## Durability architecture (hardened 2026-12-26, restart-verified)

All state now lives on a single Azure Disk PVC (`fabric-data`, `managed`
storage class, RWO, 5Gi) mounted at `/shared`:

- Crypto material, channel genesis, orderer block ledger, peer ledger,
  chaincode binaries and package IDs — directly on the PVC.
- **etcdraft WAL/snapshot** — the orderer container command symlinks
  `/var/hyperledger/production/orderer` → `/shared/orderer-prod` before
  exec'ing the orderer. Without this, the WAL stays on container fs even when
  `ORDERER_FILELEDGER_LOCATION` is overridden (it only moves the block
  ledger) and the raft node CANNOT re-elect after a pod restart — the single
  most dangerous gotcha in this stack.
- The init container is idempotent: it skips cryptogen/configtxgen when
  existing state is found.
- Deployment strategy is `Recreate` — required because the Azure Disk is RWO;
  the default RollingUpdate deadlocks (new pod can't mount while old runs).

**Verified restart proof:** pod deleted after writing data; on recreation the
raft node found its WAL, self-elected (term 3), pre-restart kv values and
anchor records read back intact, and new writes committed with status 200.

**Verified REST gateway (2026-12-26):** `POST /anchor` committed tx
`2657d6f6…`; `GET /verify` read the record back; pre-restart anchors readable
through the API; duplicate anchors correctly rejected at endorsement.

~~After any restart, run ONE command~~ — **superseded 2026-12-30 by the
self-healing watchdog.** The cli container no longer runs `sleep infinity`;
it runs a 30s watchdog loop that detects missing kvserver/docanchor/fabgw
processes and invokes `/shared/recover.sh` automatically. Pod recreations now
self-heal with zero manual intervention (verified live 2026-12-30: fresh pod,
watchdog fired once, `get omega` and the REST gateway both served correctly
with no operator command). Manual recovery remains available as a fallback:

```
kubectl --context akskoreneet -n fabric-test exec <pod> -c cli -- sh /shared/recover.sh
```

`recover.sh` restarts kvserver/docanchor with their recorded package IDs and
verifies both chaincodes answer. Watchdog evidence lands in
`/shared/cc/watchdog.log`, last recovery output in `/shared/cc/recover-last.log`.
Full re-bootstrap is only needed if the PVC itself is lost.

## Original emptyDir notes (pre-hardening, historical)

- ~~`emptyDir` wipes on every pod recreation~~ — superseded by the PVC
  architecture above.
- Orderer uses the channel-participation API (`osnadmin channel join`) — there
  is no system channel.
- TLS is enabled end-to-end (peer↔orderer, deliver, lifecycle). The plaintext
  readiness probes produce benign `TLS handshake EOF` log noise.
- Chaincode server binds `0.0.0.0:9999`; connection.json points at
  `127.0.0.1:9999` (same-pod loopback). Do NOT use `localhost` in
  connection.json — the peer resolves it to `::1` while the server binds IPv4.
- Package-ID extraction must strip the trailing ` Label: kv_1` from
  `queryinstalled` output — a malformed package id was the cause of a
  historical ENDORSEMENT_POLICY_FAILURE/launch-timeout debugging loop.
- `CORE_CHAINCODE_EXTERNALBUILDERS` env does not reliably unmarshal into
  viper's struct list — the stock `ccaas_builder` (already in the peer image
  at `/opt/hyperledger/ccaas_builder`) is used instead of a custom builder.

## Images

`korenetsacr.azurecr.io/fabric-{tools,orderer,peer}:2.5.9` (imported from
`hyperledger/fabric-*:2.5.9`).
