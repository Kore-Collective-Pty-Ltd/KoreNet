#!/usr/bin/env bash
set -euo pipefail

# This script prepares Azure NSG allow rules for Fabric gRPC access.
# It detects this VM's public IP and fetches GitHub meta CIDRs, then prints az commands (idempotent by unique rule names).
# Validate and run the printed commands in your environment with az login and correct subscription/resource group/NSG names.

RG="${AZ_RESOURCE_GROUP:-MC_KoreNet-RG_korenet-cluster_australiaeast}"
NSG="${AZ_NSG_NAME:-aks-agentpool-30761937-nsg}"
PRIORITY_START="${AZ_NSG_PRIORITY_START:-3000}"

OUTDIR="$HOME/artifacts/wf_truist_1m"
mkdir -p "$OUTDIR"

echo "Detecting VM public IP..."
if VM_IP=$(curl -s --fail --max-time 5 ifconfig.me); then
  echo "$VM_IP" | tee "$OUTDIR/devin_vm_public_ip.txt" >/dev/null
else
  echo "Failed to detect public IP via ifconfig.me" >&2
  exit 1
fi

echo "Fetching GitHub meta CIDRs..."
if GH_META=$(curl -s --fail --max-time 10 https://api.github.com/meta); then
  echo "$GH_META" > "$OUTDIR/github_meta.json"
else
  echo "Failed to fetch GitHub meta" >&2
  exit 1
fi

extract_cidrs() {
  echo "$GH_META" | jq -r '.actions[]?, .hooks[]?, .web[]?, .git[]? // empty' | sort -u
}

CIDRS=($(extract_cidrs))
if [ ${#CIDRS[@]} -eq 0 ]; then
  echo "No GitHub CIDRs found in meta response" >&2
  exit 1
fi

TS=$(date +%s)

PORTS=("443" "80")

CMD_FILE="$OUTDIR/azure_allowlist_commands_${TS}.sh"
echo "#!/usr/bin/env bash" > "$CMD_FILE"
echo "set -euo pipefail" >> "$CMD_FILE"
echo "" >> "$CMD_FILE"

PRI=$PRIORITY_START

for PORT in "${PORTS[@]}"; do
  RULE="allow-fabric-${PORT}-vm-${TS}"
  echo "az network nsg rule create \\" >> "$CMD_FILE"
  echo "  --resource-group \"$RG\" \\" >> "$CMD_FILE"
  echo "  --nsg-name \"$NSG\" \\" >> "$CMD_FILE"
  echo "  --name \"$RULE\" \\" >> "$CMD_FILE"
  echo "  --priority $PRI \\" >> "$CMD_FILE"
  echo "  --direction Inbound \\" >> "$CMD_FILE"
  echo "  --access Allow \\" >> "$CMD_FILE"
  echo "  --protocol Tcp \\" >> "$CMD_FILE"
  echo "  --source-address-prefixes \"$VM_IP\" \\" >> "$CMD_FILE"
  echo "  --source-port-ranges '*' \\" >> "$CMD_FILE"
  echo "  --destination-address-prefixes '*' \\" >> "$CMD_FILE"
  echo "  --destination-port-ranges \"$PORT\"" >> "$CMD_FILE"
  echo "" >> "$CMD_FILE"
  echo "az network nsg rule show --resource-group \"$RG\" --nsg-name \"$NSG\" --name \"$RULE\" >/dev/null" >> "$CMD_FILE"
  echo "" >> "$CMD_FILE"
  PRI=$((PRI+1))
done

for CIDR in "${CIDRS[@]}"; do
  for PORT in "${PORTS[@]}"; do
    RULE="allow-fabric-${PORT}-gh-$(echo "$CIDR" | tr './:' '-' )-${TS}"
    echo "az network nsg rule create \\" >> "$CMD_FILE"
    echo "  --resource-group \"$RG\" \\" >> "$CMD_FILE"
    echo "  --nsg-name \"$NSG\" \\" >> "$CMD_FILE"
    echo "  --name \"$RULE\" \\" >> "$CMD_FILE"
    echo "  --priority $PRI \\" >> "$CMD_FILE"
    echo "  --direction Inbound \\" >> "$CMD_FILE"
    echo "  --access Allow \\" >> "$CMD_FILE"
    echo "  --protocol Tcp \\" >> "$CMD_FILE"
    echo "  --source-address-prefixes \"$CIDR\" \\" >> "$CMD_FILE"
    echo "  --source-port-ranges '*' \\" >> "$CMD_FILE"
    echo "  --destination-address-prefixes '*' \\" >> "$CMD_FILE"
    echo "  --destination-port-ranges \"$PORT\"" >> "$CMD_FILE"
    echo "" >> "$CMD_FILE"
    echo "az network nsg rule show --resource-group \"$RG\" --nsg-name \"$NSG\" --name \"$RULE\" >/dev/null" >> "$CMD_FILE"
    echo "" >> "$CMD_FILE"
    PRI=$((PRI+1))
  done
done

chmod +x "$CMD_FILE"

echo "Prepared Azure NSG allowlist commands:"
echo "  $CMD_FILE"
echo "Resource group: $RG"
echo "NSG name:       $NSG"
echo "Ports:          ${PORTS[*]}"
echo "VM IP saved:    $OUTDIR/devin_vm_public_ip.txt"
echo "GitHub meta:    $OUTDIR/github_meta.json"
echo "Next: run the script above in an Azure-authenticated shell to apply rules, then test grpcurl to fabric.korenet.cloud:443."
