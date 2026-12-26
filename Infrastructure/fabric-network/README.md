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
| `fabric-net-deployment.live.yaml` | The deployment exactly as running in-cluster (exported + cleaned) — TLS enabled, hostAliases `orderer.example.com`/`peer0.org1.example.com` → 127.0.0.1, peer identity MSP = the **peer** (not admin — LifecycleEndorsement requires OU=peer) |
| `fabric-config.live.yaml` | cryptogen config + configtx with FQDN consenter endpoints (matches TLS cert SANs) |
| `bootstrap.sh` | Full idempotent bootstrap: osnadmin channel join, peer join, Go chaincode compile, ccaas packaging, install, server start, approve+commit. Re-run after any pod recreation |
| `fabric-test-network.original.yaml` | Original single-file manifest (pre-TLS iteration) — historical reference only, use the `.live` pair |

## Critical operational facts

- **`emptyDir` wipes on every pod recreation** — crypto material, ledgers and
  chaincode are all lost. After ANY rollout/restart: re-run `bootstrap.sh`
  inside the cli container:
  `kubectl -n fabric-test exec <pod> -c cli -- sh /shared/bootstrap.sh`
  (push it first if the volume is empty: `cat bootstrap.sh | kubectl -n fabric-test exec -i <pod> -c cli -- sh -c 'cat > /shared/bootstrap.sh'`)
- Any spec change (env, volumes, image) triggers a recreate → full re-bootstrap.
  For production use this must move to PVCs — this is a test/reference network.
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
