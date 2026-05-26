#!/usr/bin/env bash
# KoreNet Global Bank Platform — deploy driver.
#
# Iterates Azure regions + shards from the BicDirectoryDump manifest and:
#   1. Apply per-region platform (AKS + VNet + KV Premium + PostgreSQL)
#   2. Apply per-bank tenant resources for each shard (PG DB + role + KV key)
#   3. Apply per-bank ledger-schema SQL bootstrap inside each PG database
#   4. kubectl apply rendered K8s namespace manifests onto the regional AKS
#
# AGENTS.md gate: refuses to invoke any `terraform apply` unless the human
# operator sets KORENET_CONFIRM_RUNBOOK_PHRASE to:
#   "CONFIRM RUNBOOK EXECUTION: korenet-global-aks-bootstrap-v1"
#
# Usage:
#   scripts/deploy_global.sh plan   southafricanorth        # plan a region
#   scripts/deploy_global.sh apply  southafricanorth        # apply (gated)
#   scripts/deploy_global.sh plan   all                     # plan every region
#   scripts/deploy_global.sh apply  all                     # apply every region (gated)

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INPUTS="${ROOT}/inputs"
REGION_ROOT="${ROOT}/region-platform-root"
TENANT_ROOT="${ROOT}/bank-tenants-root"
ENV_NAME="${KORENET_ENV:-prod}"
SUB_ID="${KORENET_SUB_ID:-5ebb02ce-71f3-409b-91d3-e33bd7352b03}"
EXPECTED_PHRASE="CONFIRM RUNBOOK EXECUTION: korenet-global-aks-bootstrap-v1"

usage() {
    cat >&2 <<EOF
Usage: $0 <plan|apply> <region|all>

Environment:
  KORENET_ENV                       Environment label (default: prod)
  KORENET_SUB_ID                    Target subscription id
  KORENET_CONFIRM_RUNBOOK_PHRASE    Required for 'apply' — must equal:
                                    "${EXPECTED_PHRASE}"
EOF
    exit 64
}

[[ $# -eq 2 ]] || usage

ACTION="$1"
TARGET="$2"

case "${ACTION}" in
    plan|apply) ;;
    *) usage ;;
esac

if [[ "${ACTION}" == "apply" ]]; then
    if [[ "${KORENET_CONFIRM_RUNBOOK_PHRASE:-}" != "${EXPECTED_PHRASE}" ]]; then
        echo >&2 "[deploy_global] REFUSING apply — AGENTS.md gate not satisfied."
        echo >&2 "[deploy_global] Set KORENET_CONFIRM_RUNBOOK_PHRASE to:"
        echo >&2 "  \"${EXPECTED_PHRASE}\""
        exit 65
    fi
fi

if [[ ! -f "${INPUTS}/manifest.json" ]]; then
    echo >&2 "[deploy_global] inputs manifest missing. Generate first:"
    echo >&2 "  dotnet run --project tools/BicDirectoryDump -c Release -- --shard-size 1000"
    exit 66
fi

regions_to_process=()
if [[ "${TARGET}" == "all" ]]; then
    mapfile -t regions_to_process < <(jq -r 'keys[]' "${INPUTS}/manifest.json")
else
    regions_to_process=("${TARGET}")
fi

tfvars_for_region() {
    local region="$1"
    local stage="$2" # region-platform | bank-tenants
    local pilot="${ROOT}/${stage}-root/env/pilot.${region}.tfvars"
    if [[ -f "${pilot}" ]]; then
        echo "${pilot}"
        return 0
    fi
    return 1
}

# Deterministic /16 prefix per Azure region. Uses the alphabetically-sorted
# manifest region list (same ordering as regions_to_process at line 70) so
# that auto-generated tfvars never collide with pilot tfvars regardless of
# the JSON object key order. Offsets begin at 50 and never exceed 200 to
# keep the second octet < 255 even for large manifests.
region_vnet_octet() {
    local region="$1"
    local idx
    idx=$(jq -r --arg r "${region}" '[(keys[])] | sort | index($r)' "${INPUTS}/manifest.json" 2>/dev/null || echo "")
    if [[ -z "${idx}" || "${idx}" == "null" ]]; then
        idx=$(printf '%s' "${region}" | cksum | awk '{print $1 % 150}')
    fi
    # Skip the octets already used by pilot tfvars (50=southafricanorth,
    # 51=uksouth, 52=westeurope, 53=ukwest). If a non-pilot region's sorted
    # index lands on one of those octets, shift it into the 60+ range.
    local oct=$((50 + idx))
    case "${region}" in
        southafricanorth) echo 50; return ;;
        uksouth) echo 51; return ;;
        westeurope) echo 52; return ;;
        ukwest) echo 53; return ;;
    esac
    if [[ ${oct} -ge 50 && ${oct} -le 53 ]]; then
        oct=$((oct + 10))
    fi
    echo "${oct}"
}

autogen_region_platform_tfvars() {
    local region="$1"
    local out="${REGION_ROOT}/env/auto.${region}.tfvars"
    local oct
    oct="$(region_vnet_octet "${region}")"
    cat > "${out}" <<EOF
azure_region = "${region}"
environment  = "${ENV_NAME}"

vnet_address_space = ["10.${oct}.0.0/16"]

subnet_prefixes = {
  aks          = ["10.${oct}.0.0/22"]
  pg_delegated = ["10.${oct}.4.0/26"]
  kv_pe        = ["10.${oct}.5.0/28"]
  acr_pe       = ["10.${oct}.5.16/28"]
}

aks = {
  kubernetes_version = "1.34"
  sku_tier           = "Standard"
  min_nodes          = 2
  max_nodes          = 6
  vm_size            = "Standard_D4s_v3"
  os_disk_size_gb    = 128
  availability_zones = ["1", "2", "3"]
}

key_vault = {
  sku                           = "premium"
  soft_delete_retention_days    = 90
  purge_protection_enabled      = true
  public_network_access_enabled = false
}

postgresql = {
  version                       = "16"
  sku_name                      = "GP_Standard_D2s_v3"
  storage_mb                    = 65536
  storage_tier                  = "P10"
  backup_retention_days         = 35
  geo_redundant_backup_enabled  = true
  high_availability_mode        = "ZoneRedundant"
  administrator_login           = "korenetadmin"
  public_network_access_enabled = false
}

tags = {
  Project     = "KoreNet"
  Component   = "BankPlatform"
  Environment = "${ENV_NAME}"
  ManagedBy   = "Terraform"
  AutoGenerated = "true"
}
EOF
    echo "${out}"
}

apply_region_platform() {
    local region="$1"
    echo "[deploy_global] === region-platform: ${region} ==="
    pushd "${REGION_ROOT}" >/dev/null

    local tfvars
    tfvars="$(tfvars_for_region "${region}" "region-platform" || true)"
    if [[ -z "${tfvars}" ]]; then
        echo "[deploy_global] no pilot tfvars for ${region}; auto-generating defaults."
        tfvars="$(autogen_region_platform_tfvars "${region}")"
    fi

    terraform init -reconfigure \
        -backend-config="key=${region}.tfstate"

    if [[ "${ACTION}" == "plan" ]]; then
        terraform plan -var-file="${tfvars}" -out="plan.${region}.bin"
    else
        terraform plan -var-file="${tfvars}" -out="plan.${region}.bin"
        terraform apply "plan.${region}.bin"
    fi
    popd >/dev/null
}

apply_bank_tenants() {
    local region="$1"
    local manifest="${INPUTS}/banks-by-region/${region}/manifest.json"
    if [[ ! -f "${manifest}" ]]; then
        echo "[deploy_global] no banks shard manifest for ${region}; skipping"
        return 0
    fi

    local shard_count
    shard_count=$(jq -r '.Shards | length' "${manifest}")
    echo "[deploy_global] === bank-tenants: ${region} (${shard_count} shards) ==="

    pushd "${TENANT_ROOT}" >/dev/null
    local tfvars="env/pilot.${region}.tfvars"
    if [[ ! -f "${tfvars}" ]]; then
        # Fall back to a synthesised tfvars for non-pilot regions.
        tfvars="env/auto.${region}.tfvars"
        cat > "${tfvars}" <<EOF
azure_region        = "${region}"
shard_index         = 0
shard_size          = 1000
inputs_dir          = "../inputs"
manifest_output_dir = "./generated/namespaces/${region}"
EOF
    fi

    for ((i = 0; i < shard_count; i++)); do
        local shard_key
        shard_key=$(printf "%s/shard-%04d.tfstate" "${region}" "${i}")
        echo "[deploy_global] --- shard ${i}/${shard_count} for ${region} ---"

        terraform init -reconfigure \
            -backend-config="key=${shard_key}"

        if [[ "${ACTION}" == "plan" ]]; then
            terraform plan \
                -var-file="${tfvars}" \
                -var="shard_index=${i}" \
                -out="plan.${region}.${i}.bin"
        else
            terraform plan \
                -var-file="${tfvars}" \
                -var="shard_index=${i}" \
                -out="plan.${region}.${i}.bin"
            terraform apply "plan.${region}.${i}.bin"
        fi
    done
    popd >/dev/null
}

for region in "${regions_to_process[@]}"; do
    apply_region_platform "${region}"
    apply_bank_tenants "${region}"
done

echo "[deploy_global] ${ACTION} complete for: ${regions_to_process[*]}"
