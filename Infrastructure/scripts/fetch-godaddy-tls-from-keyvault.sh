#!/usr/bin/env bash
# Download GoDaddy *.korenet.cloud TLS key + build full-chain tls.crt (leaf + intermediate).
# Writes tls.crt and tls.key in current directory.
#
# Usage:
#   cd /tmp && bash Infrastructure/scripts/fetch-godaddy-tls-from-keyvault.sh
#   TLS_PFX_PASSWORD= ./Infrastructure/scripts/fetch-godaddy-tls-from-keyvault.sh
#
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

KV_VAULT="${KV_VAULT:-korenet-kv}"
KV_CERT="${KV_CERT:-wildcardcloudcert4f0cf0a3-e0bb-478b-9662-f57498140f54}"
KV_SECRET_FALLBACK="${KV_SECRET_FALLBACK:-korenetcloud2a355947-4abf-421a-88e0-80df83a72a94}"
KV_CONFIG_VAULT="${KV_CONFIG_VAULT:-koreconfigsa}"
PFX_PASSWORD="${TLS_PFX_PASSWORD:-${CERT_PFX_PASSWORD:-}}"

WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT

fetch_pfx() {
  local vault="$1" name="$2" out="$3"
  if az keyvault certificate show --vault-name "$vault" -n "$name" >/dev/null 2>&1; then
    az keyvault certificate download --vault-name "$vault" --name "$name" --encoding PFX --file "$out"
    return 0
  fi
  if az keyvault secret show --vault-name "$vault" -n "$name" >/dev/null 2>&1; then
    local val
    val="$(az keyvault secret show --vault-name "$vault" -n "$name" --query value -o tsv)"
    printf '%s' "$val" | base64 -d >"$out" 2>/dev/null || printf '%s' "$val" >"$out"
    return 0
  fi
  return 1
}

PFX="$WORKDIR/cert.pfx"
if ! fetch_pfx "$KV_VAULT" "$KV_CERT" "$PFX"; then
  echo "Trying $KV_VAULT/$KV_SECRET_FALLBACK ..."
  fetch_pfx "$KV_VAULT" "$KV_SECRET_FALLBACK" "$PFX" || true
fi
if [[ ! -s "$PFX" ]]; then
  echo "Trying $KV_CONFIG_VAULT/$KV_SECRET_FALLBACK ..."
  fetch_pfx "$KV_CONFIG_VAULT" "$KV_SECRET_FALLBACK" "$PFX"
fi
[[ -s "$PFX" ]] || { echo "ERROR: could not download GoDaddy PFX from Key Vault" >&2; exit 1; }

openssl pkcs12 -in "$PFX" -clcerts -nokeys -out "$WORKDIR/leaf.crt" -passin pass:"$PFX_PASSWORD"
openssl pkcs12 -in "$PFX" -nocerts -nodes -out "$WORKDIR/tls.key" -passin pass:"$PFX_PASSWORD"

if [[ -f "$REPO_ROOT/complete_chain.crt" ]]; then
  cp "$REPO_ROOT/complete_chain.crt" "$WORKDIR/tls.crt"
else
  cp "$WORKDIR/leaf.crt" "$WORKDIR/tls.crt"
fi

issuer="$(openssl x509 -in "$WORKDIR/leaf.crt" -noout -issuer)"
echo "Leaf issuer: $issuer"
echo "$issuer" | grep -qi 'Go Daddy' || { echo "ERROR: leaf is not GoDaddy (got private CA or wrong cert)" >&2; exit 1; }
echo "$issuer" | grep -qi 'Kore Collective' && { echo "ERROR: Kore Collective private CA [byte 0x97] browsers will reject" >&2; exit 1; }

leaf_mod="$(openssl x509 -in "$WORKDIR/leaf.crt" -noout -modulus | openssl md5 | awk '{print $2}')"
key_mod="$(openssl rsa -in "$WORKDIR/tls.key" -noout -modulus | openssl md5 | awk '{print $2}')"
[[ "$leaf_mod" == "$key_mod" ]] || { echo "ERROR: key does not match GoDaddy leaf certificate" >&2; exit 1; }

cp "$WORKDIR/tls.crt" ./tls.crt
cp "$WORKDIR/tls.key" ./tls.key
echo "OK: tls.crt (GoDaddy full chain) + tls.key written to $(pwd)"
