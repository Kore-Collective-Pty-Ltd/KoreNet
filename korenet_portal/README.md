# KoreNet Tenant Portal

Sovereign tenant-facing portal served at `https://korenet.cloud` / `https://www.korenet.cloud` / `https://tenant.korenet.cloud` from the `akskoreneet` (eastus) cluster, `korenet` namespace.

Surfaces:

- Public: sovereign landing, welcome-pack index (`/packs`), OIDC discovery (`/.well-known/openid-configuration`), `/healthz`.
- Authenticated (OAuth2 client_credentials against this portal's `/signin`): `/dashboard`, `/credentials`, `/certificates`, `/vault`, `/ncd`, `/sentinel`, `/rotation`.

Full Kubernetes manifests live at `Infrastructure/k8s/korenet-portal/`; build + apply scripts at `scripts/korenet-portal/`.

## Packs (`packs_meta/`)

The source tree ships **redacted** pack metadata — `client_secret`, JWT bearer tokens, JWT signing secrets and PFX passphrases are replaced with `REDACTED_PROVIDED_AT_BUILD_FROM_KEY_VAULT` placeholders. **Real credentials must never be committed.**

Before running `Scripts/korenet-portal/build.sh`, prepare the build context by hydrating placeholders from Azure Key Vault (`koreconfigsa`):

```bash
# Scripts/korenet-portal/prepare-packs.sh <tenant>
./Scripts/korenet-portal/prepare-packs.sh sarb
./Scripts/korenet-portal/prepare-packs.sh absa
./Scripts/korenet-portal/prepare-packs.sh investec
./Scripts/korenet-portal/prepare-packs.sh vector-zulu
```

This copies `korenet_portal/packs_meta/<tenant>/` into a staging dir, pulls each credential from `koreconfigsa` under the key naming convention `portal-<tenant>-<field>` (e.g. `portal-sarb-client-secret`, `portal-sarb-jwt-signing-secret`, `portal-sarb-pfx-passphrase`), substitutes the placeholders, and then invokes `az acr build` against the staging directory.

The running cluster image (`korenetsaacr.azurecr.io/korenet-portal:7.7.7`) was built from a non-redacted working copy outside this repository; it continues to serve the live `korenet.cloud` apex without rebuild. Rebuilds must use the prepare-pack flow above.

## Local dev

```bash
pip install "fastapi[standard]==0.115.2" "uvicorn[standard]==0.32.0" \
            "jinja2==3.1.4" "python-multipart==0.0.12" \
            "itsdangerous==2.2.0" "pyyaml==6.0.2"
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

Sign-in will fail against redacted creds — either run `prepare-packs.sh` locally (requires Azure CLI + Key Vault read) or drop non-redacted `CREDENTIALS.txt` files into `packs_meta/<tenant>/` (gitignored paths — do not commit).
