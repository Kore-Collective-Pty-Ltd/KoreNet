# RB-KORENET-JWT-SECRET-ROTATION-001 — KoreNet JWT signing-key rotation (operator runbook)

> **Status:** OPERATOR RUNBOOK (human-executed). **The agent does not execute this and
> never handles the secret value.** Generated after an incident where an inline
> `kubectl set env … KORENET_JWT_SECRET='<new value>'` on 3 deployments broke auth
> (placeholder set literally) and a `rollout undo` recovered it.
>
> **Why this is fleet-wide:** the JWT HMAC signing secret is shared by **hundreds** of
> deployments across multiple secrets and keys. For a token to validate on any pod that
> serves it, **every store below must hold the SAME value**. A partial update (e.g. one
> deployment via inline `set env`) breaks cross-service auth.

## 0. Pre-req: understand the token contract
- Alg **HS256**, `iss = korenet.cloud`, `aud ∈ { korenet-sovereign, api.korenet.cloud }`.
- Validation uses the HMAC secret below. Rotating means replacing that secret everywhere
  and restarting every consumer.

## 1. Secret stores that hold the JWT signing value (ALL must match)

**Blast radius: 5 namespaces** — `default`, `korenet`, `korenet-copilot`, `korenet-life`,
`korenetprod` — and Kubernetes secrets are **namespaced**, so `korenet-secrets` exists
*independently* in `korenet`, `korenet-life`, and `korenetprod` and must be patched in
**each**.

### 1a. HS256 signing-secret keys actually consumed (must all hold the SAME value)

| Store (ns) | Key | Consumed as | Example consumers |
|---|---|---|---|
| `korenet-secrets` (korenet, korenet-life, korenetprod) | `jwt-secret` | `JWT__SecretKey` | fleet default (~200 services) |
| `korenet-secrets` (korenet, korenetprod) | `jwt-secret-key` | `KORENET_JWT_SECRET` / `JWT__SecretKey` | `korenet-api`, `korenet-akskoreneet-korenet-api`, `korenet-akskoreneet-wise`, `korenet-api-abnamro`, `koreswiftnet`, `licksovereign`, `bank-onboarding`, `blockchain-monitor`, `cqo`, `korenet-banking`, `korenet-network-token-service` |
| `korenet-secrets` (korenet) | `JWT__SecretKey` | `KORENET_JWT_SECRET` / `JWT__SecretKey` | `credit-reconciler`, `credit-settlement`, `korenet-infrastructure-fastapi`, `korenet-customer-portal` (korenetprod) |
| `korenet-secrets` (korenet) | `JWT_SECRET_KEY` | `KORENET_JWT_SECRET` | `credit-reconciler` |
| `korenet-secrets` (korenet, korenetprod) | `JWT-API-KEY` | `JWT_SECRET_KEY` | `korenet-akskoreneet-elite-bank`, `korenet-elite-bank` |
| `korenet-portal-auth` (korenet) | `KORENET_JWT_SECRET` | `KORENET_JWT_SECRET` / `JWT_SECRET_KEY` | ~12 dashboards/portals: `command-dashboard`, `compliance-dashboard`, `dex-dashboard`, `governance-dashboard`, `ledger-dashboard`, `onboarding-portal`, `one-dashboard`, `sentinel-dashboard`, `settlements-dashboard`, `superadmin-dashboard`, `korenet-akskoreneet-admin-portal`, `korenet-akskoreneet-banking`, `korenet-akskoreneet-customer-portal` |
| `elite-bank-secrets` (korenet) | `JWT_SECRET_KEY` | `JWT_SECRET_KEY` | `elite-bank` |
| `chat-gateway-secrets` (korenet-copilot) | `KORENET_JWT_SECRET` | `KORENET_JWT_SECRET` | `chat-gateway` |
| `korenet-api-jwt` (korenet-copilot) | `jwt-secret` | `KORENET_JWT_SECRET` | `mcp-control-plane` |
| **inline** (default) | — | `KORENET_JWT_SECRET` | `default/korenet-api` (+ enumerate others, step 2a) |
| **inline** (korenet) | — | `JwtValidation__SecretKey` | `koreoracle`, `korenet-akskoreneet-koreoracle` |
| **Key Vault** `koreconfigsa` | `jwt-secret` | source-of-record | recovery/reference |

### 1b. Keys present in `korenet-secrets` but NOT observed as the validation secret — DO NOT touch without confirming
`jwt-bearer`, `jwt-key`, `korevault-jwt-secret`, `OVEX_JWT_TOKEN` — these exist in the
secret but no deployment was seen mounting them as the JWT *validation* key. They are
likely distinct credentials (bearer tokens / component keys). Verify ownership before
altering; rotating them blindly may break unrelated integrations.

> **⚠️ Unverified:** whether all keys in 1a currently hold the *same* value is NOT
> confirmed (values were never extracted, by policy). If they differ today, cross-service
> tokens are already partially broken; this rotation is the moment to unify them.
> *(automation-gap: parity can be checked without exposing values — a script that
> SHA-256s each `korenet-secrets` JWT key's base64 payload per namespace and compares
> digests, printing only MATCH/DIFFER — blocked on authoring/reviewing
> `Scripts/operations/compare_jwt_secret_parity.ps1`. Until then, proceed on the
> assumption values may differ and unify them in this rotation rather than asking
> the ops owner to attest a fact neither side can read.)*

## 2. Rotation procedure (operator runs; keep `$NEW` local, never share it)

*(mandatory: secret custody — the signing value routes only through the operator's
own terminal, never through an agent or a command an agent runs (§5); role:
operator; resume automation: none for the value itself — the surrounding steps
(patch, restart, verify) may run agent-side because they never see `$NEW`.)*

> **🛑 CRITICAL — `korenet-secrets` is GitOps-managed and will FIGHT a runtime patch.**
> `korenet-secrets` (korenet ns) is Helm-managed **and** ArgoCD-tracked
> (`argocd.argoproj.io/tracking-id: korenet-akskoreneet:/Secret:korenet/korenet-secrets`).
> A raw `kubectl patch secret korenet-secrets …` is **auto-reverted by ArgoCD within
> seconds** — the rotation looks applied but silently rolls back and the fleet keeps the
> old key. The **only durable path** for the ArgoCD-tracked store is GitOps:
> 1. Rotate the value in **Key Vault** (`koreconfigsa` / and the chart's `JWT-SECRET-KEY`
>    KV entry — the chart templates the secret from KV, values live there not in Git).
> 2. Force an ArgoCD re-sync (`argocd app sync korenet-akskoreneet`) so `korenet-secrets`
>    re-templates from KV — **or** temporarily disable auto-sync/self-heal, patch, roll
>    pods, then reconcile Git.
> 3. Verify the b64 length actually changed (if it snaps back to the original length, the
>    patch was reverted / never applied).
>
> Stores that are **NOT** ArgoCD-tracked (verify per-store first) can be patched directly.
> Confirm each store's `argocd.argoproj.io/tracking-id` annotation before choosing patch
> vs. GitOps. Do not assume; check.

```powershell
# 2a. (first) enumerate ALL inline JWT consumers so none is missed:
kubectl get deploy -A -o json | ConvertFrom-Json | %{ $_.items } | %{ $d=$_; $d.spec.template.spec.containers[0].env |
  ? { $_.name -in 'KORENET_JWT_SECRET','JWT__SecretKey','JWT_SECRET_KEY','JwtValidation__SecretKey' -and $_.value } |
  %{ "$($d.metadata.namespace)/$($d.metadata.name) $($_.name)=<inline>" } }

# 2b. generate the new value (stays in your shell):
$chars=(48..57)+(65..90)+(97..122); $NEW=-join(1..64|%{[char]($chars|Get-Random)})

# 2c. patch korenet-secrets JWT keys to the SAME value IN EVERY NAMESPACE that has it:
#     ⚠️ korenet-secrets (korenet ns) is ArgoCD-tracked — a raw patch is auto-reverted.
#     Use the GitOps path (KV rotate + argocd app sync) for it; see the CRITICAL block above.
foreach($ns in 'korenet','korenet-life','korenetprod'){
  foreach($k in 'jwt-secret','jwt-secret-key','JWT__SecretKey','JWT_SECRET_KEY','JWT-API-KEY'){
    kubectl patch secret korenet-secrets -n $ns --type merge -p (@{stringData=@{$k=$NEW}}|ConvertTo-Json) 2>$null
  }
}
# 2d. portal / elite-bank / copilot stores:
kubectl patch secret korenet-portal-auth  -n korenet         --type merge -p (@{stringData=@{'KORENET_JWT_SECRET'=$NEW}}|ConvertTo-Json)
kubectl patch secret elite-bank-secrets   -n korenet         --type merge -p (@{stringData=@{'JWT_SECRET_KEY'=$NEW}}|ConvertTo-Json)
kubectl patch secret chat-gateway-secrets -n korenet-copilot --type merge -p (@{stringData=@{'KORENET_JWT_SECRET'=$NEW}}|ConvertTo-Json)
kubectl patch secret korenet-api-jwt      -n korenet-copilot --type merge -p (@{stringData=@{'jwt-secret'=$NEW}}|ConvertTo-Json)

# 2e. inline consumers (default/korenet-api + any from 2a; koreoracle x2):
kubectl set env deploy/korenet-api                    -n default KORENET_JWT_SECRET="$NEW"
kubectl set env deploy/koreoracle                     -n korenet JwtValidation__SecretKey="$NEW"
kubectl set env deploy/korenet-akskoreneet-koreoracle -n korenet JwtValidation__SecretKey="$NEW"

# 2f. Key Vault source-of-record:
az keyvault secret set --vault-name koreconfigsa --name jwt-secret --value "$NEW" --output none

# 2g. restart EVERY consumer so pods reload — across ALL namespaces:
foreach($ns in 'korenet','korenet-life','korenetprod','korenet-copilot'){ kubectl rollout restart deploy -n $ns }
kubectl rollout restart deploy/korenet-api -n default
Remove-Variable NEW   # drop the value
```

> Prefer converting `default/korenet-api` from an **inline** `KORENET_JWT_SECRET` to a
> `secretRef → korenet-secrets[jwt-secret-key]` (edit-only manifest change) so future
> rotations are a KV/secret patch + restart with **no plaintext in any deployment spec**.
> The agent can prepare that manifest PR.

## 3. Verification (agent can run these read-only, no secret access)
- `kubectl rollout status` on `korenet-api` (both ns) → complete, pods Ready.
- `GET https://api.korenet.cloud/api/v1/approvals/queue` **without** a token → **401**
  (auth pipeline healthy). With a freshly-minted `$NEW`-signed token → **200**.
- Spot-check a portal (`superadmin.korenet.cloud`) and a settlement service still authenticate.

## 4. Rollback
- Per-deployment: `kubectl rollout undo deploy/<name> -n <ns>` (reverts pod template +
  secret source to prior revision — this is what recovered the incident).
- Secret values: restore from KV `koreconfigsa/jwt-secret` prior version if needed.

## 5. Safety rules (learned the hard way)
- **Never** paste a real secret to the agent or into a command the agent runs; secrets
  route only through the operator's own terminal.
- **Never** run `set env … KEY='<placeholder>'`; substitute the real value first.
- **Never** name a helper `H`/`h` etc. — collides with the `Get-History` alias and can
  echo a secret passed as an argument (see repo memory `pwsh-alias-collision-secret-leak`).
- Rotate **all** stores + restart **all** consumers atomically; a partial rotation breaks
  cross-service tokens.
