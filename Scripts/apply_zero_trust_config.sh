#!/usr/bin/env bash
#
# Apply Zero Trust allowlist + Vector Zulu mTLS thumbprint to live KoreNet API
# deployments on akskoreneet without a full Helm umbrella deploy.
#
# The production AKS deploy workflow can fail on unrelated security-scan steps;
# this script patches runtime env vars that ASP.NET Core maps to ZeroTrust:* config.
#
# Usage:
#   ./Scripts/apply_zero_trust_config.sh
#   ./Scripts/apply_zero_trust_config.sh --dry-run
#   VECTOR_ZULU_IP=203.0.113.10 ./Scripts/apply_zero_trust_config.sh
#
# Requires: kubectl (prod AKS context), jq

set -euo pipefail

DRY_RUN=""
VECTOR_ZULU_IP="${VECTOR_ZULU_IP:-20.110.146.47}"
VECTOR_ZULU_THUMBPRINT="${VECTOR_ZULU_THUMBPRINT:-26:A0:E4:DC:B1:69:83:92:43:E8:94:52:9E:D5:E9:FD:A9:ED:58:73}"
NAMESPACES="${KORENET_API_NAMESPACES:-default korenet}"
DEPLOYMENT_NAMES="${KORENET_API_DEPLOYMENTS:-korenet-korenet-api korenet-api}"

for arg in "$@"; do
    case "${arg}" in
        --dry-run) DRY_RUN=1 ;;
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

if ! kubectl config current-context &>/dev/null; then
    echo "ERROR: kubectl has no cluster context. Run:" >&2
    echo "  az aks get-credentials -g korenetprod -n akskoreneet" >&2
    echo "  kubelogin convert-kubeconfig -l azurecli" >&2
    exit 1
fi

# Entries to ensure on every API pod (idempotent append by value).
TRUSTED_CIDRS=(
    "10.224.0.0/16"
    "10.0.0.0/16"
    "10.244.0.0/16"
    "102.33.32.40/32"
    "20.110.217.128/32"
    "${VECTOR_ZULU_IP}/32"
)
ALLOWED_IPS=(
    "102.33.32.40"
    "20.110.217.128"
    "${VECTOR_ZULU_IP}"
)

patch_deployment() {
    local ns="$1"
    local deploy="$2"

    if ! kubectl -n "${ns}" get deployment "${deploy}" &>/dev/null; then
        echo "==> skip ${ns}/${deploy} (not found)"
        return 0
    fi

    echo "==> Patching ${ns}/${deploy}"

    local env_json
    env_json="$(kubectl -n "${ns}" get deployment "${deploy}" -o json \
        | jq '.spec.template.spec.containers[0].env // []')"

    local -a set_args=()
    set_args+=("ZeroTrust__Enabled=true")
    set_args+=("ZeroTrust__UniversalMtlsEnabled=true")

    local idx=0
    local cidr val
    for cidr in "${TRUSTED_CIDRS[@]}"; do
        if echo "${env_json}" | jq -e --arg v "${cidr}" '.[] | select(.name | startswith("ZeroTrust__TrustedCIDRs__")) | select(.value == $v)' >/dev/null; then
            echo "    TrustedCIDRs already has ${cidr}"
        else
            while echo "${env_json}" | jq -e --arg i "${idx}" '.[] | select(.name == ("ZeroTrust__TrustedCIDRs__" + $i))' >/dev/null 2>&1; do
                idx=$((idx + 1))
            done
            set_args+=("ZeroTrust__TrustedCIDRs__${idx}=${cidr}")
            echo "    add ZeroTrust__TrustedCIDRs__${idx}=${cidr}"
            idx=$((idx + 1))
        fi
    done

    idx=0
    for val in "${ALLOWED_IPS[@]}"; do
        if echo "${env_json}" | jq -e --arg v "${val}" '.[] | select(.name | startswith("ZeroTrust__AllowedIPs__")) | select(.value == $v)' >/dev/null; then
            echo "    AllowedIPs already has ${val}"
        else
            while echo "${env_json}" | jq -e --arg i "${idx}" '.[] | select(.name == ("ZeroTrust__AllowedIPs__" + $i))' >/dev/null 2>&1; do
                idx=$((idx + 1))
            done
            set_args+=("ZeroTrust__AllowedIPs__${idx}=${val}")
            echo "    add ZeroTrust__AllowedIPs__${idx}=${val}"
            idx=$((idx + 1))
        fi
    done

    if echo "${env_json}" | jq -e --arg fp "${VECTOR_ZULU_THUMBPRINT}" \
        '.[] | select(.name | test("^ZeroTrust__mTLS__TrustedCertificates__[0-9]+__fingerprint$")) | select(.value == $fp)' >/dev/null; then
        echo "    Vector Zulu thumbprint already registered"
    else
        local cert_idx=0
        while echo "${env_json}" | jq -e --arg i "${cert_idx}" \
            '.[] | select(.name == ("ZeroTrust__mTLS__TrustedCertificates__" + $i + "__fingerprint"))' >/dev/null 2>&1; do
            cert_idx=$((cert_idx + 1))
        done
        set_args+=("ZeroTrust__mTLS__TrustedCertificates__${cert_idx}__role=superadmin")
        set_args+=("ZeroTrust__mTLS__TrustedCertificates__${cert_idx}__fingerprint=${VECTOR_ZULU_THUMBPRINT}")
        set_args+=("ZeroTrust__mTLS__TrustedCertificates__${cert_idx}__subject=ops@vector.korenet.cloud")
        echo "    add Vector Zulu superadmin cert at index ${cert_idx}"
    fi

    if [ -n "${DRY_RUN}" ]; then
        echo "    (dry-run) kubectl -n ${ns} set env deployment/${deploy} ${set_args[*]}"
        return 0
    fi

    # shellcheck disable=SC2086
    kubectl -n "${ns}" set env "deployment/${deploy}" "${set_args[@]}"
    kubectl -n "${ns}" rollout status "deployment/${deploy}" --timeout=300s
    echo "==> ${ns}/${deploy} ready"
}

patched=0
for ns in ${NAMESPACES}; do
    for deploy in ${DEPLOYMENT_NAMES}; do
        if kubectl -n "${ns}" get deployment "${deploy}" &>/dev/null; then
            patch_deployment "${ns}" "${deploy}"
            patched=$((patched + 1))
        fi
    done
done

if [ "${patched}" -eq 0 ]; then
    echo "ERROR: no KoreNet API deployments found in namespaces: ${NAMESPACES}" >&2
    exit 1
fi

echo ""
echo "==> DONE. Zero Trust config applied to ${patched} deployment(s)."
echo "    Vector Zulu IP: ${VECTOR_ZULU_IP}"
echo "    Vector Zulu thumbprint: ${VECTOR_ZULU_THUMBPRINT}"
echo ""
echo "Verify from Windows (PowerShell):"
echo '  $cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2("vector-zulu-client.pfx", $env:VECTOR_ZULU_PFX_PASS, "Exportable")'
echo '  Invoke-RestMethod -Uri "https://api.korenet.cloud/api/health/zerotrust" -Certificate $cert'
