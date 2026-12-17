#!/usr/bin/env bash
# =============================================================================
# Scripts/fcmo_env.sh
# KoreNet FCMO (Full Chain Master Orchestrator) environment loader.
# Sources all sovereign genesis env vars from Azure Key Vault: koreconfigsa
#
# Usage:
#   source Scripts/fcmo_env.sh
#   python Scripts/load_fcmo_env.py --load-env   # cross-platform equivalent
#   python3 -m korenet_infrastructure.sovereign.real_rails_master_runner \
#       --genesis-mode FULL --print-result
#
# Prerequisites:
#   - az login (or managed identity on AKS node)
#   - kubectl context set to akskoreneet
#   - kubectl port-forwards active (see comments below)
# =============================================================================

set -euo pipefail

VAULT_NAME="koreconfigsa"
AKV_BASE="az keyvault secret show --vault-name ${VAULT_NAME} --query value -o tsv --name"

echo "[fcmo_env] Loading sovereign env from vault: ${VAULT_NAME} ..."

# ---------------------------------------------------------------------------
# Helper: resolve or die
# ---------------------------------------------------------------------------
_kv() {
    local secret_name="$1"
    local value
    value=$(${AKV_BASE} "${secret_name}" 2>/dev/null) || {
        echo "[fcmo_env] FATAL: Could not resolve secret: ${secret_name}" >&2
        return 1
    }
    echo "${value}"
}

# ---------------------------------------------------------------------------
# LICK signing key
# ---------------------------------------------------------------------------
export LICK_HMAC_KEY=$(_kv "LICK-HMAC-KEY")

# ---------------------------------------------------------------------------
# Arming control-plane
# ---------------------------------------------------------------------------
export ARMING_BEARER_TOKEN=$(_kv "ARMING-BEARER-TOKEN")

# ---------------------------------------------------------------------------
# KoreBTC / Bitcoin RPC (signet, port 38332)
# ---------------------------------------------------------------------------
export KOREBTC_BITCOIND_RPC_USER=$(_kv "KOREBTC-RPC-USER")
export KOREBTC_BITCOIND_RPC_PASSWORD=$(_kv "KOREBTC-RPC-PASSWORD")
# Port-forward: kubectl port-forward svc/korebtc-node 38332:38332 -n korebtc
export KOREBTC_BITCOIND_RPC_URL="http://127.0.0.1:38332"

# ---------------------------------------------------------------------------
# KoreChain Besu (Clique PoA, chainId 7777)
# ---------------------------------------------------------------------------
export KORECHAIN_DEPLOYER_KEY=$(_kv "KORECHAIN-DEPLOYER-KEY")
export KORECHAIN_SIGNER_KEY=$(_kv "KORECHAIN-SIGNER-KEY")
# Port-forward: kubectl port-forward pod/korechain-besu-0 18545:8545 -n korenetprod
export KORECHAIN_RPC_URL="http://127.0.0.1:18545"
export KORECHAIN_CHAIN_ID="7777"

# ---------------------------------------------------------------------------
# Federation
# ---------------------------------------------------------------------------
export KOREBTC_FEDERATION_PUBKEYS=$(_kv "KOREBTC-FEDERATION-PUBKEYS")
export KOREBTC_FEDERATION_THRESHOLD="2"

# ---------------------------------------------------------------------------
# Arming / Sentinel / GBCC endpoints
# Port-forward: kubectl port-forward svc/arming-control-plane 18080:8080 -n korenetprod
# ---------------------------------------------------------------------------
export ARMING_ENDPOINT="http://127.0.0.1:18080"
export SENTINEL_ARM_ENDPOINT="http://127.0.0.1:18080/sentinel/arm"
export SENTINEL_STATE_ENDPOINT="http://127.0.0.1:18080/sentinel/state"
export GBCC_ARM_ENDPOINT="http://127.0.0.1:18080/gbcc/arm"
export GBCC_STATE_ENDPOINT="http://127.0.0.1:18080/gbcc/state"
export GOVERNANCE_STATE_ENDPOINT="http://127.0.0.1:18080/governance/state"

# ---------------------------------------------------------------------------
# Service Bus + Event Hub (korenet-servicebus-premium)
# ---------------------------------------------------------------------------
_kv_optional() {
    local secret_name="$1"
    ${AKV_BASE} "${secret_name}" 2>/dev/null || true
}

SB_CONN=$(_kv_optional "ServiceBus-ConnectionString")
if [[ -z "${SB_CONN}" ]]; then SB_CONN=$(_kv_optional "SERVICEBUS-CONNECTION-STRING"); fi
if [[ -z "${SB_CONN}" ]]; then SB_CONN=$(_kv_optional "sb-connection-string"); fi
if [[ -n "${SB_CONN}" ]]; then
    export SERVICE_BUS_CONNECTION_STRING="${SB_CONN}"
    export SERVICEBUS_CONNECTION_STRING="${SB_CONN}"
    export AZURE_SERVICEBUS_CONNECTION_STRING="${SB_CONN}"
    export BOND_SERVICEBUS_CONNECTION_STRING="${SB_CONN}"
    export OPS_SERVICEBUS_CONNECTION_STRING="${SB_CONN}"
fi
export SERVICE_BUS_NAMESPACE_FQDN="korenet-servicebus-premium.servicebus.windows.net"
export SERVICE_BUS_NAMESPACE="korenet-servicebus-premium"
export AZURE_SERVICEBUS_NAMESPACE="korenet-servicebus-premium.servicebus.windows.net"

EH_CONN=$(_kv_optional "EVENTHUB-CONNECTION-STRING")
if [[ -n "${EH_CONN}" ]]; then
    export KORENET_EVENTHUB_CONNECTION_STRING="${EH_CONN}"
    export EVENTHUB_CONNECTION_STRING="${EH_CONN}"
fi
export KORENET_EVENTHUB_NAME="${KORENET_EVENTHUB_NAME:-korenet-infrastructure-errors}"

# ---------------------------------------------------------------------------
# FCMO genesis parameters
# ---------------------------------------------------------------------------
export GENESIS_MODE="FULL"
export SOVEREIGN_DEPLOY_SKIP="true"
export ECOSYSTEM_DEPLOY_REGISTRY="KoreNet.Blockchain/deployments/ecosystem-korechain.json"

# ---------------------------------------------------------------------------
# Evidence output
# ---------------------------------------------------------------------------
export SOVEREIGN_EVIDENCE_DIR="deployments/sovereign_evidence"
export SOVEREIGN_EVIDENCE_RUNS_DIR="deployments/sovereign_evidence/full_chain_runs"

# ---------------------------------------------------------------------------
# Azure / Cluster
# ---------------------------------------------------------------------------
export AZURE_KEYVAULT_URL="https://koreconfigsa.vault.azure.net"
export ACR_REGISTRY="korenetsacr.azurecr.io"

echo "[fcmo_env] All sovereign env vars loaded."
echo ""
echo "[fcmo_env] Required port-forwards (run in separate terminals):"
echo "  kubectl port-forward svc/arming-control-plane 18080:8080 -n korenetprod"
echo "  kubectl port-forward pod/korechain-besu-0 18545:8545 -n korenetprod"
echo "  kubectl port-forward svc/korebtc-node 38332:38332 -n korebtc"
echo ""
echo "[fcmo_env] Run FCMO:"
echo "  python3 -m korenet_infrastructure.sovereign.real_rails_master_runner \\"
echo "      --genesis-mode FULL --print-result"
