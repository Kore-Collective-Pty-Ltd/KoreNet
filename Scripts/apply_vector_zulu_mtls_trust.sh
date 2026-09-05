#!/usr/bin/env bash
#
# Register Vector Zulu mTLS trust (vz-clean.crt / KoreNet Issuing CA G1) on the
# nginx ingress auth-tls-secret without displacing other trust anchors already
# present in the bundle.
#
# Background
# ----------
# api.korenet.cloud enforces client-cert verification via:
#
#   nginx.ingress.kubernetes.io/auth-tls-secret: korenet/ca-secret
#   nginx.ingress.kubernetes.io/auth-tls-verify-client: on
#
# Vector Zulu presents leaf CN=vector.korenet.cloud signed by KoreNet Issuing
# CA G1. If that CA is missing from ca-secret, nginx returns HTTP 400 before
# the request reaches KoreNet API.
#
# vz-clean.crt is the canonical repo copy of KoreNet Issuing CA G1 (same bytes
# as korenet-issuing-ca.crt). Nginx needs the CA in the trust bundle — not the
# client leaf and not the client private key.
#
# Usage
# -----
#   ./Scripts/apply_vector_zulu_mtls_trust.sh              # merge + apply
#   ./Scripts/apply_vector_zulu_mtls_trust.sh --dry-run    # print bundle only
#   ./Scripts/apply_vector_zulu_mtls_trust.sh --full-repair
#       # delegate to repair_ca_secret_bundle.sh (rebuild from KV + CA G1)
#
# Requires: kubectl (prod AKS context), openssl
#
# After apply:
#   kubectl -n ingress-nginx rollout restart deploy ingress-nginx-controller
#
# Verify:
#   openssl verify -CAfile <(kubectl -n korenet get secret ca-secret \
#       -o jsonpath='{.data.ca\.crt}' | base64 -d) \
#       welcome-packs/vector-zulu/certificates/vector-zulu-client.crt

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VZ_CA="${REPO_ROOT}/welcome-packs/vector-zulu/certificates/vz-clean.crt"
SECRET_NS="${KORENET_CA_SECRET_NS:-korenet}"
SECRET_NAME="${KORENET_CA_SECRET_NAME:-ca-secret}"
DRY_RUN=""
FULL_REPAIR=""

for arg in "$@"; do
    case "${arg}" in
        --dry-run) DRY_RUN=1 ;;
        --full-repair) FULL_REPAIR=1 ;;
        -h|--help)
            sed -n '2,/^set -euo/p' "$0" | sed 's/^# \?//'
            exit 0
            ;;
        *)
            echo "unknown arg: ${arg}" >&2
            exit 2
            ;;
    esac
done

if [ -n "${FULL_REPAIR}" ]; then
    exec "${REPO_ROOT}/Scripts/repair_ca_secret_bundle.sh" ${DRY_RUN:+--dry-run}
fi

if [ ! -r "${VZ_CA}" ]; then
    echo "ERROR: missing ${VZ_CA}" >&2
    exit 1
fi

VZ_FP="$(openssl x509 -in "${VZ_CA}" -noout -fingerprint -sha256 | cut -d= -f2)"

WORK="$(mktemp -d -t vz-mtls-trust.XXXXXX)"
trap 'rm -rf "${WORK}"' EXIT

EXISTING="${WORK}/existing-ca.crt"
MERGED="${WORK}/ca-bundle.crt"

# Pull current bundle when the secret exists; otherwise start empty.
if kubectl -n "${SECRET_NS}" get secret "${SECRET_NAME}" &>/dev/null; then
    echo "==> Reading existing ${SECRET_NS}/${SECRET_NAME}"
    kubectl -n "${SECRET_NS}" get secret "${SECRET_NAME}" \
        -o jsonpath='{.data.ca\.crt}' | base64 -d > "${EXISTING}"
else
    echo "==> No existing ${SECRET_NS}/${SECRET_NAME}; creating fresh bundle"
    : > "${EXISTING}"
fi

# Split existing bundle into individual certs.
SPLIT_DIR="${WORK}/split"
mkdir -p "${SPLIT_DIR}"
awk -v dir="${SPLIT_DIR}" '
    /-----BEGIN CERTIFICATE-----/ { n++; out = dir "/" n ".pem"; printing = 1 }
    printing { print > out }
    /-----END CERTIFICATE-----/   { printing = 0 }
' "${EXISTING}"

# Drop any prior copy of the same CA (by SHA-256 fingerprint).
KEPT=0
for f in "${SPLIT_DIR}"/*.pem; do
    [ -f "${f}" ] || continue
    fp="$(openssl x509 -in "${f}" -noout -fingerprint -sha256 2>/dev/null | cut -d= -f2 || true)"
    if [ "${fp}" = "${VZ_FP}" ]; then
        echo "    removing duplicate CA G1 entry"
        rm -f "${f}"
        continue
    fi
    KEPT=$((KEPT + 1))
done

# Prepend vz-clean.crt so Vector Zulu trust is always present.
{
    echo "# KoreNet ingress mTLS trust bundle"
    echo "# Vector Zulu CA registered by Scripts/apply_vector_zulu_mtls_trust.sh on $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "# Source: welcome-packs/vector-zulu/certificates/vz-clean.crt (KoreNet Issuing CA G1)"
    echo
    cat "${VZ_CA}"
    echo
    for f in "${SPLIT_DIR}"/*.pem; do
        [ -f "${f}" ] || continue
        cat "${f}"
        echo
    done
} > "${MERGED}"

CERT_COUNT="$(grep -c -- '-----BEGIN CERTIFICATE-----' "${MERGED}")"
echo "==> Bundle contains ${CERT_COUNT} certificate(s)"
echo "==> Subjects:"
awk -v dir="${WORK}/subjects" '
    /-----BEGIN CERTIFICATE-----/ { n++; out = dir "/" n ".pem"; printing = 1; system("mkdir -p " dir) }
    printing { print > out }
    /-----END CERTIFICATE-----/   { printing = 0 }
' "${MERGED}"
for f in "${WORK}/subjects"/*.pem; do
    [ -f "${f}" ] || continue
    openssl x509 -in "${f}" -noout -subject 2>/dev/null | sed 's/^/    /'
done

echo "==> Verifying vector-zulu-client.crt chains to bundle"
openssl verify -CAfile "${MERGED}" \
    "${REPO_ROOT}/welcome-packs/vector-zulu/certificates/vector-zulu-client.crt"

if [ -n "${DRY_RUN}" ]; then
    echo
    echo "(dry-run) Would apply to ${SECRET_NS}/${SECRET_NAME}:"
    cat "${MERGED}"
    exit 0
fi

echo "==> Applying ${SECRET_NS}/${SECRET_NAME}"
if ! kubectl config current-context &>/dev/null; then
    echo "ERROR: kubectl has no cluster context. Run:" >&2
    echo "  az aks get-credentials -g korenetprod -n akskoreneet" >&2
    exit 1
fi

kubectl -n "${SECRET_NS}" create secret generic "${SECRET_NAME}" \
    --from-file=ca.crt="${MERGED}" \
    --dry-run=client -o yaml \
    | kubectl apply --validate=false -f -

echo
echo "==> DONE. Restart ingress-nginx to reload the trust bundle:"
echo "    kubectl -n ingress-nginx rollout restart deploy ingress-nginx-controller"
echo "    kubectl -n ingress-nginx rollout status  deploy ingress-nginx-controller --timeout=120s"
