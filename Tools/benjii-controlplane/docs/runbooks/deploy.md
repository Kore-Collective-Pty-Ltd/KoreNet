# Runbook: Deploy the Benjii control-plane host

**Gated.** Requires approval on the protected GitHub Environment
`benjii-controlplane-production`. Self-hosted runners + OIDC only.

## Preconditions

- GitHub `vars` set: `CONTROLPLANE_UAMI_CLIENT_ID`, `SERVICE_BUS_NAMESPACE_FQDN`,
  `KEY_VAULT_URL`, `AKS_RESOURCE_GROUP`.
- GitHub `secrets` set: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`.
- Key Vault holds per-agent LICK HMAC keys (`agents-<id>-lick-hmac-key`) and JWT
  signing public keys (`jwt-signing-public-<kid>`); the UAMI has *get* on secrets.
- `MSTeamsNotification.Module/fleet-registry.json` is current (regenerate via
  `python Scripts/generate_agent_registry.py`).

## Steps

1. Run the workflow **Benjii control-plane deploy (gated)** →
   `.github/workflows/benjii-controlplane-deploy.yml`.
   - `action = build-only` first to validate the image builds.
2. Re-run with `action = build-and-deploy`. Approve the
   `benjii-controlplane-production` environment when prompted.
3. The pipeline substitutes the manifest placeholders, creates the
   `benjii-controlplane-fleet-registry` ConfigMap, applies
   `deploy/k8s.yaml`, waits for rollout, and runs a `/health` check.

## Verify

```bash
kubectl -n default get deploy benjii-controlplane
kubectl -n default get pods -l app=benjii-controlplane
kubectl -n default exec deploy/benjii-controlplane -- \
  node -e "require('http').get('http://localhost:8080/api/v1/controlplane/bindings',r=>{let d='';r.on('data',c=>d+=c);r.on('end',()=>console.log(d))})"
```

## Rollback

See [rollback.md](rollback.md).
