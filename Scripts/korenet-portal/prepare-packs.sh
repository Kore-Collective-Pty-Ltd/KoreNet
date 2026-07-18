#!/usr/bin/env bash
#
# prepare-packs.sh — hydrate redacted packs_meta placeholders from Azure Key Vault
# ahead of `az acr build` for the korenet-portal container image.
#
# Usage: ./scripts/korenet-portal/prepare-packs.sh <tenant>
#
# Keys expected in Azure Key Vault `koreconfigsa`:
#   portal-<tenant>-client-secret
#   portal-<tenant>-jwt-signing-secret
#   portal-<tenant>-jwt-bearer-token
#   portal-<tenant>-pfx-passphrase

set -euo pipefail

TENANT="${1:-}"
if [[ -z "$TENANT" ]]; then
  echo "usage: $0 <tenant>   (tenant in: sarb absa investec vector-zulu)" >&2
  exit 2
fi

VAULT="${KEY_VAULT:-koreconfigsa}"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$HERE/../.." && pwd)"
SRC_DIR="${REPO_ROOT}/korenet_portal/packs_meta/${TENANT}"
STAGE_DIR="${STAGE_DIR:-$(mktemp -d)/korenet_portal_build}"

if [[ ! -d "$SRC_DIR" ]]; then
  echo "ERROR: no packs_meta for tenant '$TENANT' at $SRC_DIR" >&2
  exit 2
fi

fetch() {
  local key="$1"
  az keyvault secret show --vault-name "$VAULT" --name "$key" --query value -o tsv 2>/dev/null || {
    echo "ERROR: could not read key '$key' from vault '$VAULT'." >&2
    return 1
  }
}

CLIENT_SECRET="$(fetch "portal-${TENANT}-client-secret")"
JWT_SIGNING_SECRET="$(fetch "portal-${TENANT}-jwt-signing-secret")"
JWT_BEARER="$(fetch "portal-${TENANT}-jwt-bearer-token")"
PFX_PASSPHRASE="$(fetch "portal-${TENANT}-pfx-passphrase")"

mkdir -p "$STAGE_DIR/packs_meta/${TENANT}"
cp -a "$SRC_DIR/." "$STAGE_DIR/packs_meta/${TENANT}/"

for f in "$STAGE_DIR/packs_meta/${TENANT}/CREDENTIALS.txt" \
         "$STAGE_DIR/packs_meta/${TENANT}/client_config.yaml"; do
  [[ -f "$f" ]] || continue
  python3 - "$f" <<PY
import pathlib, sys
p = pathlib.Path(sys.argv[1])
txt = p.read_text()
txt = txt.replace("REDACTED_PROVIDED_AT_BUILD_FROM_KEY_VAULT", "__NEEDS_SPLIT__")
# Split-once substitution: the four placeholders are identical, so we
# substitute per-line based on which field header is present.
lines = []
for ln in txt.splitlines():
    low = ln.lower()
    if "__needs_split__" in low:
        if "client_secret" in low or "client secret" in low:
            ln = ln.replace("__NEEDS_SPLIT__", "${CLIENT_SECRET}")
        elif "pfx_passphrase" in low or "pfx passphrase" in low:
            ln = ln.replace("__NEEDS_SPLIT__", "${PFX_PASSPHRASE}")
        elif "signing_secret" in low or "signing secret" in low or "jwt_signing_secret" in low:
            ln = ln.replace("__NEEDS_SPLIT__", "${JWT_SIGNING_SECRET}")
    if "REDACTED.JWT.BEARER_TOKEN_PROVIDED_AT_BUILD" in ln:
        ln = ln.replace("REDACTED.JWT.BEARER_TOKEN_PROVIDED_AT_BUILD", "\${JWT_BEARER}")
    lines.append(ln)
p.write_text("\n".join(lines))
PY
  CLIENT_SECRET="$CLIENT_SECRET" \
  JWT_SIGNING_SECRET="$JWT_SIGNING_SECRET" \
  JWT_BEARER="$JWT_BEARER" \
  PFX_PASSPHRASE="$PFX_PASSPHRASE" \
  envsubst < "$f" > "${f}.hydrated" && mv "${f}.hydrated" "$f"
done

echo "==> hydrated packs_meta/${TENANT} at ${STAGE_DIR}"
echo "    (use with: CONTEXT=${STAGE_DIR} ./scripts/korenet-portal/build.sh <version>)"
