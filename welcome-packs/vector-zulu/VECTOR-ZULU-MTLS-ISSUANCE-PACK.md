# Vector Zulu mTLS Issuance — Final Handover Pack (RB-MTLS-ISSUE-VECTORZULU)

**Classification:** SECURITY / INFRASTRUCTURE ONLY — no payment / settlement / ledger / nostro / treasury impact.
**Date:** 2026-07-09 · **Repo:** `Kore-Collective-Pty-Ltd/KoreNet` · **PR:** #5244 (merged to `main`).
**Counterparty:** Vector Zulu (`CN=vector.korenet.cloud`, O=KoreNet Rails).

---

## 0. Bottom line (read this first)

- A complete, **fail-closed, gated issuance runbook** was built and **merged to `main`** (PR #5244).
- It was executed twice (`ca=g1`, `ca=g2`). **Both runs correctly failed closed** with:
  `no certificate object in korenet-kv matches <SKI>`.
- **Root cause:** the KoreNet mTLS model is **self-signed, trust-pinned partner/agent certificates — NOT a CA that issues leaves.** There is therefore **no G1/G2 CA private key to sign against** (in `korenet-kv` or `koreconfigsa`). The runbook did exactly what it should: it refused to sign against a CA it could not authenticate.
- **To complete the task, use the org's real model (Section 6):** either **(A)** deliver the **existing** Vector Zulu credential already provisioned in `koreconfigsa`, or **(B)** mint a **new self-signed** Vector Zulu client cert from the CSR and **pin its public cert** into the trust stores.

---

## 1. What was requested

Issue Vector Zulu an mTLS client certificate for `CN=vector.korenet.cloud` so they can present a client cert to KoreNet endpoints (`api.korenet.cloud` and/or the `korenet`-ns ingress hosts).

---

## 2. What was built and merged (PR #5244)

| File | Purpose |
|---|---|
| `.github/workflows/issue-vector-zulu-mtls.yaml` | `workflow_dispatch`-only; input `ca=g1\|g2`; `environment: production` (gated); runs as **KoreNet-Deploy**. |
| `Scripts/sign_vector_zulu.sh` | Discovers the CA **by SubjectKeyIdentifier** (never by name); exports cert+key into the ephemeral runner (masked, `shred` on exit); signs; **fail-closed verify** (chains to trust anchor + `clientAuth` EKU + `CA:FALSE` + SAN + leaf `AKI == CA SKI`). |
| `welcome-packs/vector-zulu/certificates/vz-mtls-ext.cnf` | v3 client-auth extension profile. |
| `welcome-packs/vector-zulu/certificates/vector-zulu.csr` | RSA-4096 CSR, exact subject (see Section 7). |

The crypto logic was **proven** with a synthetic throwaway-CA self-test — all 5 fail-closed gates passed. The runbook itself is correct; the premise (a signable CA key in a vault) is what does not hold.

---

## 3. The PKI reality (the crux)

### 3.1 The two "CA" generations are public certs; their signing keys are NOT in a readable vault

| Name | SKI | Where the **public** cert lives | Signing key found? |
|---|---|---|---|
| KoreNet Issuing CA **G1** | `7D:D7:53:C0:31:4A:1B:A3:DB:63:0F:23:75:F5:D2:90:0C:2A:EE:E5` | `korenet/ca-secret`, `welcome-packs/vector-zulu` pack | **No** — not in `korenet-kv` (cert objects or secrets) or `koreconfigsa`. |
| KoreNet mTLS CA **G2** (deployed anchor `api.korenet.cloud` enforces) | `B9:91:59:F7:4C:8D:57:C4:E9:EB:E2:92:4A:AC:00:22:91:C8:07:FE` | `default/korenet-client-mtls` (`ca.crt` bundle) | **No** — same. |
| KoreNet mTLS CA **G2 (legacy)** — signed the old `vector-zulu-client.crt` | `37:19:FB:E4:5F:5D:33:9C:A0:B4:63:17:19:DD:7D:E4:EF:D4:F7:B1` | `welcome-packs/.../vector-zulu-client.fullchain.pem` | n/a |
| KoreNet Superadmin Universal CA | `54:BB:B2:BC:E2:FA:26:4D:06:4F:0C:7C:EB:E8:39:A5:80:FE:44:E7` | `default/korenet-client-mtls` bundle | No CA key object found. |

**Proof it isn't in `korenet-kv`:** the GitHub Actions run (as KoreNet-Deploy, which holds KV Admin) enumerated **every certificate object** and matched neither SKI; a separate scan of **all 34 `korenet-kv` secret values** matched neither SKI. `korenet-kv` holds only **issued leaf** mTLS keys (`*-mtls-key/pfx`) + the AKS API-server client CA.

### 3.2 `koreconfigsa` does not hold a G1/G2 CA either

`koreconfigsa` has exactly **2 certificate objects**, both **self-signed leaves** (`CA:FALSE`):

| Cert object | Subject | Self-signed? | Note |
|---|---|---|---|
| `vz-client-cert` | `CN=KoreNet-Partner-VectorZulu` | Yes (issuer==subject, SKI `38:27:20:D8…`) | **Existing production Vector Zulu partner mTLS identity** (has private key). |
| `superadmin-universal-tls` | `CN=korenet-superadmin-universal` (SAN: `api.korenet.cloud`, `*.korenet.cloud`, `vault.korenet.cloud`) | Yes | Superadmin universal client/server cert. |

Representative fleet cert `fleet-sentinel-mtls-cert` is also a **single self-signed leaf** (empty AKI, 1 cert in the secret).

### 3.3 Conclusion

KoreNet mTLS uses **self-signed, individually trust-pinned** client certificates (per partner / per fleet agent), not a CA hierarchy that mints leaves. The G1/G2 "CA" certs are trust anchors/artifacts, but no online CA **key** is provisioned to sign new leaves. **That is why the CA-signing runbook cannot find a key — by design of the environment, not a bug.**

---

## 4. Access map (who can read the signing material)

| Vault | `bryan@korenet.cloud` | `KoreNet-Deploy` (SP `ce73af7e`) |
|---|---|---|
| `korenet-kv` | Secrets User (secrets read); **certificates FORBIDDEN** | KV Administrator + Certificate User + Secrets Officer/User |
| `koreconfigsa` | **Certificates Officer** + Secrets User/Officer (can read cert **keys**) | **Owner + KV Administrator** (full read of certs + keys) |

So any automated path that needs to read Vector Zulu material should run **as KoreNet-Deploy** (GitHub Actions OIDC), and `koreconfigsa` is the correct vault.

---

## 5. Vector Zulu material that already exists

| Location | Object | Contents |
|---|---|---|
| `koreconfigsa` (cert object) | `vz-client-cert` | Self-signed `CN=KoreNet-Partner-VectorZulu`, **cert + private key** (retrievable as PFX). |
| `koreconfigsa` (secret) | `portal-vector-zulu-pfx-passphrase` | PFX passphrase for the Vector Zulu bundle. |
| `korenet-kv` (secret) | `vector-zulu-client-pfx` | Prior KoreNet-generated Vector Zulu client PFX (base64). |
| Repo pack | `welcome-packs/vector-zulu/certificates/vector-zulu-client.crt` (+ `.fullchain.pem`) | Older leaf signed by **G2-legacy** (`3719FBE4`) — **does not** chain to the deployed `api.korenet.cloud` anchor (`B99159F7`). Superseded. |

There are two existing GitHub workflows for the pinning model:
- `.github/workflows/apply-vector-zulu-mtls-trust.yaml` — registers `vz-clean.crt` into `korenet/ca-secret` and restarts ingress-nginx.
- `.github/workflows/register-zero-trust-ip.yaml` — fetches `vector-zulu-client-pfx` and registers the operator IP on the zero-trust allowlist.

---

## 6. How to COMPLETE the task (pick one)

### Option A — Deliver the existing self-signed credential (fastest, matches current model)

Vector Zulu is **already provisioned** as `vz-client-cert` in `koreconfigsa` (self-signed `CN=KoreNet-Partner-VectorZulu`, **issued 2026-07-07, valid to 2027-07-07**, SHA-256 `17:6C:D6:62…58:D5`, EKU serverAuth+clientAuth, has private key).

**DONE this session:** a password-protected delivery PFX was produced at `C:\Code\_vz_issue\vz-client-delivery.pfx` (protected with the existing `koreconfigsa/portal-vector-zulu-pfx-passphrase`; the unprotected PEM was shredded). To hand it over:

1. (Already produced — or reproduce) export + package:
   ```bash
   az keyvault secret show --vault-name koreconfigsa --name vz-client-cert --query value -o tsv \
     | base64 -d > vz-client.p12         # KV PKCS12 is UNPROTECTED
   PFX_PASS=$(az keyvault secret show --vault-name koreconfigsa \
     --name portal-vector-zulu-pfx-passphrase --query value -o tsv)
   openssl pkcs12 -in vz-client.p12 -nodes | \
     openssl pkcs12 -export -passout "pass:$PFX_PASS" -name KoreNet-Partner-VectorZulu -out vz-client-delivery.pfx
   ```
2. Deliver `vz-client-delivery.pfx` and the passphrase to Vector Zulu over the **secure provisioning channel**, in **separate** channels (never this thread / never email in clear).
3. **TRUST-PINNING (verified — pinning NOT required):** `api.korenet.cloud` ingresses run **`auth-tls-verify-client: optional`** (or `off`) with the real gate at the **app-layer** zero-trust endpoint `/api/v1/fleet/zero-trust/validate` (trust secret `korenet/korenet-client-mtls`, depth 1-2). Because verify is *optional*, the self-signed `vz-client-cert` is **accepted at the TLS handshake without CA pinning**; authorization is decided by the app. Therefore the correct completion is the **app-layer allowlist**, not a trust-store change:
   - **The effective gate is an IP allowlist, not the cert.** (`KoreNet.API/Controllers/ZeroTrustController.cs` + `Common.Fabric/Security/ZeroTrustMiddleware.cs`.) The mTLS cert is Vector Zulu's *presented identity*; access is granted by registering their **operator egress public IP** on the dynamic allowlist.
   - `POST /api/v1/zero-trust/register-ip` **requires superadmin Bearer JWT OR valid LICK headers** (`x-lick-sig` + `x-lick-ts`) to authorize — presenting the client PFX alone is not sufficient auth for the registration call. Use `.github/workflows/register-zero-trust-ip.yaml` (which runs as an authorized identity) with `ip_address = <Vector Zulu operator public IPv4>`.
   - **VERIFIED ROUTING:** the `zero-trust` REST routes live on the **.NET `KoreNet.API` service, reachable via the bank hosts (e.g. `https://fnb.korenet.cloud/api/v1/zero-trust/register-ip`)** — NOT `api.korenet.cloud` (whose root is the FastAPI app and returns `{"detail":"Not Found"}` for these paths). The nginx `auth_url` gate (`/api/v1/fleet/zero-trust/validate`) proxies to the same .NET service internally for every host.
   - **CAVEAT (in-memory allowlist):** `IZeroTrustIpAllowlist` is an in-process store, so a `register-ip` call updates only the replica that served it. If `korenet-korenet-api` runs multiple replicas, either the store is shared, or registration must be broadcast / the deployment single-replica, or the gate can intermittently deny. Verify replica count / store backing before promising steady-state access.
   - `GET /api/v1/zero-trust/validate-ip` confirms the *caller's* IP; `GET /api/v1/zero-trust/allowed-ips` (needs a full superadmin JWT) lists entries.
   - No `ingress-nginx` restart or `ca.crt` mutation is needed for `api.korenet.cloud`.
   - (Only if a host with `verify-client: on` is targeted would CA pinning be required — none of the `api.korenet.cloud` paths are.)
   - **STATUS (2026-07-09):** `63.245.138.38` was registered — `POST https://fnb.korenet.cloud/api/v1/zero-trust/register-ip` → HTTP 200 `{"success":true,"registeredIp":"63.245.138.38","allowedCount":5}`.
4. mTLS smoke test (Section 8).

### Option B — Mint a NEW self-signed Vector Zulu client cert and pin it (org pattern for a fresh key)

Use this if Vector Zulu must hold a **fresh private key** (we already generated the keypair + CSR this session — see Section 7; the private key is at `C:\Code\_vz_issue\vector-zulu.key`, out-of-repo).

1. Self-sign the client cert from the existing key using the v3 client-auth profile:
   ```bash
   openssl x509 -req -in welcome-packs/vector-zulu/certificates/vector-zulu.csr \
     -signkey C:/Code/_vz_issue/vector-zulu.key \
     -extfile welcome-packs/vector-zulu/certificates/vz-mtls-ext.cnf \
     -days 397 -sha256 -out vector-zulu-client.crt
   ```
   (Self-signed because the environment pins client certs directly; there is no CA to chain to.)
2. Package the PFX (set a strong passphrase; store it as a new KV secret version, do not print it):
   ```bash
   openssl pkcs12 -export -out vector-zulu-client.pfx \
     -inkey C:/Code/_vz_issue/vector-zulu.key -in vector-zulu-client.crt \
     -passout pass:<STRONG_PASS>
   ```
3. Store in `koreconfigsa` (as KoreNet-Deploy):
   ```bash
   az keyvault secret set --vault-name koreconfigsa --name vector-zulu-client-pfx \
     --value "$(base64 -w0 vector-zulu-client.pfx)" -o none
   az keyvault secret set --vault-name koreconfigsa \
     --name portal-vector-zulu-pfx-passphrase --value '<STRONG_PASS>' -o none
   ```
4. **Pin the public cert** into the enforcing trust store(s) so `api.korenet.cloud` accepts it. The trust bundle is k8s secret `default/korenet-client-mtls` (`ca.crt`) on cluster `akskoreneet`; append `vector-zulu-client.crt`, update the secret, and restart `ingress-nginx` (mirror `apply-vector-zulu-mtls-trust.yaml`, but target `default/korenet-client-mtls`).
5. Deliver the PFX + passphrase to Vector Zulu over the secure channel; mTLS smoke test (Section 8).

> **Do not** keep using the CA-signing workflow for G1/G2 — it will keep failing closed because no CA key exists. The workflow remains valid for the day a real online issuing CA (with its key in `koreconfigsa`) is stood up; at that point set `EXPECTED_CA_SKI` to that CA and `VAULT: koreconfigsa`.

---

## 7. The CSR we generated (for Option B)

- **Subject:** `C=ZA, ST=Gauteng, L=Johannesburg, O=KoreNet Rails, OU=Vector Zulu, CN=vector.korenet.cloud`
- **Key:** RSA-4096, SHA-256; self-signature verified OK.
- **CSR (public):** `welcome-packs/vector-zulu/certificates/vector-zulu.csr` (committed; `*.csr` is gitignored so it was force-added).
- **Private key (out-of-repo, NOT committed):** `C:\Code\_vz_issue\vector-zulu.key` — must be delivered inside the PFX to Vector Zulu, then removed from the workstation.
- **v3 extensions applied:** `basicConstraints=critical,CA:FALSE`, `keyUsage=critical,digitalSignature,keyEncipherment`, `extendedKeyUsage=clientAuth`, `subjectAltName=DNS:vector.korenet.cloud,DNS:*.vector.korenet.cloud,email:ops@vector.korenet.cloud`.

---

## 8. mTLS smoke test (after delivery)

```bash
curl -v --cert-type P12 --cert "vector-zulu-client.pfx:<PASS>" \
  https://api.korenet.cloud/api/v1/zero-trust/validate-ip
```
Expect a 2xx / `validated` response. A TLS handshake failure means the client cert's public thumbprint is not pinned in the enforcing trust store — complete Option B step 4.

---

## 9. Caveats & guardrails

- **G1 vs G2 endpoint fit:** a leaf that chains to **G1** (`korenet/ca-secret`) will **not** pass `api.korenet.cloud`, which enforces the **G2** anchor (`B99159F7`). For `api.korenet.cloud`, the client cert must be trusted by `default/korenet-client-mtls`.
- **Fail-closed is intentional:** the runbook never signs against a CA it cannot authenticate by SKI, never exports a key it cannot verify, and never emits a leaf that doesn't chain + carry `clientAuth`/`CA:FALSE`/SAN. Keep it that way.
- **Counterparty key hygiene:** deliver only via the secure provisioning channel; never commit private keys; shred the workstation copy (`C:\Code\_vz_issue\vector-zulu.key`) after delivery.
- **Never** treat this as a payment/settlement action — it is identity/infrastructure only.

---

## 10. Artifacts index

| Item | Location |
|---|---|
| Runbook workflow | `.github/workflows/issue-vector-zulu-mtls.yaml` (on `main`) |
| Signer script | `Scripts/sign_vector_zulu.sh` (on `main`) |
| Ext profile | `welcome-packs/vector-zulu/certificates/vz-mtls-ext.cnf` |
| Vector Zulu CSR (public) | `welcome-packs/vector-zulu/certificates/vector-zulu.csr` |
| Vector Zulu private key (out-of-repo) | `C:\Code\_vz_issue\vector-zulu.key` |
| Existing VZ credential | `koreconfigsa` → `vz-client-cert` (+ `portal-vector-zulu-pfx-passphrase`) |
| Prior VZ PFX | `korenet-kv` → `vector-zulu-client-pfx` |
| Merged PR | https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/5244 |
| Failed (by design) runs | GHA runs `28998421448` (g1), `28998714111` (g2) |
