# Fabric-data deployment recovery (2026-05-21)

**correlationId:** `SOV-FIX-VAULT-FABRIC-20260521`

## Symptom

- `GET /api/vault/{vaultId}/aggregated-balance` ? 400 with `Connection refused` on Fabric gRPC subchannel
- `POST /api/Transfer/vault-to-vault` ? 500 (same gRPC failure)

## Root cause

1. **Wrong container image** - `default/fabric-data` and `korenet/korenet-akskoreneet-fabric-data` ran `korenet/api` or `korenet-api` images. Those binaries expose HTTP/FastAPI on 8080/8000, not `Fabric.Data` gRPC on **50051**.
2. **Broken tag** - `korenet/fabric-data:7.7.7` crashes at startup (`MissingMethodException` entry point). Working tag: `livefix-20260506-1045`.
3. **DNS gap in korenet** - `korenet-akskoreneet-korenet-api` env `GrpcServices__FabricData=http://fabric-data.korenet.svc.cluster.local:50051` but no `fabric-data` Service existed in `korenet` (only `korenet-akskoreneet-fabric-data`).

## Fix applied (cluster)

```powershell
./Scripts/ops/ensure-fabric-data-deployment.ps1
```

Manual steps performed *(historical record — superseded by
`./Scripts/ops/ensure-fabric-data-deployment.ps1` above, which is the scripted
path for this fix; retained below as the exact commands the script wraps)*:

```powershell
kubectl set image deployment/fabric-data fabric-data=korenetsacr.azurecr.io/korenet/fabric-data:livefix-20260506-1045 -n default
kubectl set image deployment/korenet-fabric-data fabric-data=korenetsacr.azurecr.io/korenet/fabric-data:livefix-20260506-1045 -n default
kubectl set image deployment/korenet-akskoreneet-fabric-data fabric-data=korenetsacr.azurecr.io/korenet/fabric-data:livefix-20260506-1045 -n korenet
# ExternalName alias in korenet namespace -> default/fabric-data
kubectl apply -f (fabric-data ExternalName service manifest)
```

## Verification

| Check | Result |
|-------|--------|
| `grpcurl -plaintext fabric-data.default.svc.cluster.local:50051 list` | **PASS** - `fabricdata.FabricData` listed |
| `GET https://api.korenet.cloud/api/vault/KRAKEN-TREASURY-VAULT-20B/aggregated-balance` | **PASS (infra)** - `Vault not found` (gRPC OK; data/seed issue separate) |
| Prior error | `Connection refused` - **resolved** |

## Helm / config follow-up

- `Infrastructure/helm/KoreNet-umbrella/charts/fabric-data/values.yaml` - image must be `korenetsacr.azurecr.io/korenet/fabric-data`, not `korenet-api`
- `KoreNet.API/appsettings.Production.json` - `GrpcServices:FabricData` must use port **50051**, not port 80
- `Infrastructure/helm/KoreNet-umbrella/charts/korenet-api/values.yaml` - keep `http://fabric-data.default.svc.cluster.local:50051` for default API

## Smoke (in-cluster)

```bash
kubectl run grpc-fabric --rm -i --restart=Never -n default --image=fullstorydev/grpcurl:latest -- \
  -plaintext fabric-data.default.svc.cluster.local:50051 list
```

```bash
curl -s https://api.korenet.cloud/api/vault/KRAKEN-TREASURY-VAULT-20B/aggregated-balance
# Expect JSON business error, not "Connection refused"
```
