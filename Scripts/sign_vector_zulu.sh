#!/usr/bin/env bash
# =============================================================================
# RB-MTLS-ISSUE-VECTORZULU — sign a Vector Zulu mTLS client CSR off a KoreNet
# issuing CA selected BY SubjectKeyIdentifier (never by name), and verify the
# issued leaf actually chains to the intended trust anchor.
#
#   G1  = CN=KoreNet Issuing CA G1  SKI 7D:D7:53:C0:31:4A:1B:A3:DB:63:0F:23:75:F5:D2:90:0C:2A:EE:E5
#         trust store: korenet/ca-secret
#   G2  = CN=KoreNet mTLS CA G2     SKI B9:91:59:F7:4C:8D:57:C4:E9:EB:E2:92:4A:AC:00:22:91:C8:07:FE
#         trust store: default/korenet-client-mtls (enforced by api.korenet.cloud)
#
# SECURITY / INFRASTRUCTURE ONLY. No payment / settlement / ledger / nostro /
# treasury mutation. Fail-closed at every step. Runs as the granted signer
# (KoreNet-Deploy SP: Key Vault Administrator + Certificate User on korenet-kv).
# The CA private key is exported ONLY into the ephemeral GitHub-hosted runner,
# masked, and shredded on exit. The counterparty's private key is NEVER handled
# — we sign their CSR and emit a public leaf + chain only.
# =============================================================================
set -Eeuo pipefail

VAULT="${VAULT:-korenet-kv}"
EXPECTED_CA_SKI="${EXPECTED_CA_SKI:?EXPECTED_CA_SKI is required (target CA SubjectKeyIdentifier)}"
CSR_PATH="${CSR_PATH:?CSR_PATH is required}"
EXT_PATH="${EXT_PATH:?EXT_PATH is required}"
DEPLOYED_CA_PATH="${DEPLOYED_CA_PATH:?DEPLOYED_CA_PATH is required (trust anchor bundle to verify against)}"
CA_LABEL="${CA_LABEL:-ca}"
OUT_DIR="${OUT_DIR:-out}"
DAYS="${DAYS:-397}"
CORRELATION_ID="${CORRELATION_ID:-$(cat /proc/sys/kernel/random/uuid 2>/dev/null || echo gh-$RANDOM)}"

WORK="$(mktemp -d)"
CA_KEY="$WORK/ca.key"
CA_CRT="$WORK/ca.crt"
CA_PFX="$WORK/ca.pfx"
CA_SECRET="$WORK/ca.secret"
cleanup() { shred -u "$CA_KEY" "$CA_PFX" "$CA_SECRET" 2>/dev/null || true; rm -rf "$WORK" 2>/dev/null || true; }
trap cleanup EXIT

log() { printf '  %s\n' "$*"; }
fail() { printf '::error::RB-MTLS-ISSUE-VECTORZULU FAIL: %s\n' "$*" >&2; exit 1; }

norm_ski() { tr 'a-f' 'A-F' | tr -cd '0-9A-F'; }   # -> AABBCC... (no colons)
EXPECTED_HEX="$(printf '%s' "$EXPECTED_CA_SKI" | norm_ski)"

mkdir -p "$OUT_DIR"
[ -s "$CSR_PATH" ] || fail "CSR not found or empty: $CSR_PATH"
[ -s "$EXT_PATH" ] || fail "ext config not found: $EXT_PATH"
[ -s "$DEPLOYED_CA_PATH" ] || fail "trust anchor bundle not found: $DEPLOYED_CA_PATH"

log "=== [0] validate CSR (signature + subject) ==="
openssl req -in "$CSR_PATH" -noout -verify >/dev/null 2>&1 || fail "CSR self-signature invalid"
CSR_SUBJ="$(openssl req -in "$CSR_PATH" -noout -subject 2>/dev/null | sed 's/^subject=//')"
log "CSR subject: $CSR_SUBJ"

log "=== [1] discover $CA_LABEL CA object in $VAULT by SKI $EXPECTED_CA_SKI (never by name) ==="
CA_OBJ=""
while IFS= read -r name; do
  [ -n "$name" ] || continue
  cer_ski="$(az keyvault certificate show --vault-name "$VAULT" --name "$name" --query cer -o tsv --only-show-errors 2>/dev/null \
    | base64 -d 2>/dev/null | openssl x509 -inform DER -noout -ext subjectKeyIdentifier 2>/dev/null \
    | grep -Eo '([0-9A-Fa-f]{2}:){10,}[0-9A-Fa-f]{2}' | head -n1 | norm_ski || true)"
  if [ "$cer_ski" = "$EXPECTED_HEX" ]; then CA_OBJ="$name"; break; fi
done < <(az keyvault certificate list --vault-name "$VAULT" --query "[].name" -o tsv --only-show-errors)
[ -n "$CA_OBJ" ] || fail "no certificate object in $VAULT matches $CA_LABEL SKI $EXPECTED_CA_SKI (grant/identity or vault wrong)"
log "matched $CA_LABEL CA object: $CA_OBJ"
echo "::add-mask::$CA_OBJ"

log "=== [2] export $CA_LABEL CA cert+key into ephemeral runner (masked) ==="
az keyvault secret show --vault-name "$VAULT" --name "$CA_OBJ" --query value -o tsv --only-show-errors > "$CA_SECRET" 2>/dev/null \
  || fail "cannot read backing secret for $CA_OBJ (need Secrets get on the cert's key)"
if grep -q 'BEGIN' "$CA_SECRET"; then
  openssl pkey  -in "$CA_SECRET" -out "$CA_KEY" 2>/dev/null || fail "no private key in PEM secret"
  openssl x509  -in "$CA_SECRET" -out "$CA_CRT" 2>/dev/null || fail "no cert in PEM secret"
else
  base64 -d "$CA_SECRET" > "$CA_PFX" 2>/dev/null || fail "secret is neither PEM nor base64 PKCS12"
  openssl pkcs12 -in "$CA_PFX" -nocerts -nodes  -passin pass: -out "$CA_KEY" 2>/dev/null || fail "PKCS12 key extract failed"
  openssl pkcs12 -in "$CA_PFX" -clcerts -nokeys -passin pass: -out "$CA_CRT" 2>/dev/null || fail "PKCS12 cert extract failed"
fi
chmod 600 "$CA_KEY"

log "=== [3] re-verify exported CA is the intended anchor (SKI guard before signing) ==="
GOT_SKI="$(openssl x509 -in "$CA_CRT" -noout -ext subjectKeyIdentifier 2>/dev/null | grep -Eo '([0-9A-Fa-f]{2}:){10,}[0-9A-Fa-f]{2}' | head -n1 | norm_ski)"
[ "$GOT_SKI" = "$EXPECTED_HEX" ] || fail "exported CA SKI $GOT_SKI != expected $EXPECTED_HEX"
CA_SUBJ="$(openssl x509 -in "$CA_CRT" -noout -subject | sed 's/^subject=//')"
log "signing CA: $CA_SUBJ (SKI OK)"

LEAF="$OUT_DIR/vector-zulu-client-${CA_LABEL}.crt"
FULL="$OUT_DIR/vector-zulu-client-${CA_LABEL}.fullchain.pem"

log "=== [4] sign CSR off $CA_LABEL with client-auth v3 extensions (<= $DAYS days) ==="
openssl x509 -req -in "$CSR_PATH" -CA "$CA_CRT" -CAkey "$CA_KEY" -CAcreateserial \
  -extfile "$EXT_PATH" -days "$DAYS" -sha256 -out "$LEAF" 2>/dev/null || fail "signing failed"
cat "$LEAF" "$CA_CRT" > "$FULL"

log "=== [5] verify issued leaf (fail-closed gates) ==="
openssl verify -CAfile "$DEPLOYED_CA_PATH" -untrusted "$CA_CRT" "$LEAF" >/dev/null 2>&1 \
  || fail "leaf does NOT chain to the intended trust anchor ($DEPLOYED_CA_PATH)"
openssl x509 -in "$LEAF" -noout -ext extendedKeyUsage 2>/dev/null | grep -q 'TLS Web Client Authentication' \
  || fail "leaf missing clientAuth EKU"
openssl x509 -in "$LEAF" -noout -ext basicConstraints 2>/dev/null | grep -q 'CA:FALSE' \
  || fail "leaf missing CA:FALSE"
openssl x509 -in "$LEAF" -noout -ext subjectAltName 2>/dev/null | grep -q 'vector.korenet.cloud' \
  || fail "leaf missing SAN vector.korenet.cloud"
openssl x509 -in "$LEAF" -noout -ext subjectAltName 2>/dev/null | grep -q 'api.korenet.cloud' \
  || fail "leaf missing SAN api.korenet.cloud"
LEAF_AKI="$(openssl x509 -in "$LEAF" -noout -ext authorityKeyIdentifier 2>/dev/null | grep -Eo '([0-9A-Fa-f]{2}:){10,}[0-9A-Fa-f]{2}' | head -n1 | norm_ski)"
[ "$LEAF_AKI" = "$EXPECTED_HEX" ] || fail "leaf AKI $LEAF_AKI != $CA_LABEL SKI $EXPECTED_HEX"

SERIAL="$(openssl x509 -in "$LEAF" -noout -serial | sed 's/^serial=//')"
NOT_AFTER="$(openssl x509 -in "$LEAF" -noout -enddate | sed 's/^notAfter=//')"

log "=== [6] AUDIT (RB-MTLS-ISSUE-VECTORZULU / $CA_LABEL) ==="
log "correlationId : $CORRELATION_ID"
log "counterparty  : Vector Zulu"
log "subject       : $CSR_SUBJ"
log "issuing CA    : $CA_SUBJ"
log "issuer SKI    : $EXPECTED_CA_SKI ($CA_LABEL)"
log "serial        : $SERIAL"
log "notAfter      : $NOT_AFTER"
log "leaf          : $LEAF"
log "fullchain     : $FULL"
log "CA private key: exported to ephemeral runner only, shredded on exit"
echo "correlation_id=$CORRELATION_ID" >> "${GITHUB_OUTPUT:-/dev/null}"
echo "serial=$SERIAL"                 >> "${GITHUB_OUTPUT:-/dev/null}"
echo "not_after=$NOT_AFTER"           >> "${GITHUB_OUTPUT:-/dev/null}"
log "OK — Vector Zulu leaf issued off $CA_LABEL and verified against its trust anchor."
