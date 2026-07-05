#!/bin/bash

set -euo pipefail

NAMESPACE="${KOREVAULT_NAMESPACE:-korenet}"
CONFIGMAP_NAME="${KOREVAULT_CONFIGMAP:-korevault-configmap}"
OUTPUT_DIR="${DIGEST_OUTPUT_DIR:-/tmp}"

echo "=== KoreVault: Consolidated Compliance Digest ==="
echo "Generated: $(date)"
echo "Namespace: $NAMESPACE"
echo "ConfigMap: $CONFIGMAP_NAME"
echo ""

if ! command -v kubectl &> /dev/null; then
    echo "❌ Error: kubectl is not installed or not in PATH"
    exit 1
fi

if ! kubectl get configmap "$CONFIGMAP_NAME" -n "$NAMESPACE" &> /dev/null; then
    echo "❌ Error: ConfigMap '$CONFIGMAP_NAME' not found in namespace '$NAMESPACE'"
    echo "Available ConfigMaps:"
    kubectl get configmap -n "$NAMESPACE" 2>/dev/null || echo "No ConfigMaps found"
    exit 1
fi

echo "📄 Loading vault data from ConfigMap..."
configmap_data=$(kubectl get configmap "$CONFIGMAP_NAME" -n "$NAMESPACE" -o jsonpath='{.data.vaults}' 2>/dev/null)

if [ -z "$configmap_data" ]; then
    echo "❌ Error: No vault data found in ConfigMap '$CONFIGMAP_NAME'"
    exit 1
fi

IFS=$'\n' read -d '' -r -a vault_entries <<< "$configmap_data" || true

if [ ${#vault_entries[@]} -eq 0 ]; then
    echo "❌ Error: No vault entries found in ConfigMap data"
    exit 1
fi

echo "✅ Found ${#vault_entries[@]} vault entries"
echo ""

digest_file="$OUTPUT_DIR/korevault_compliance_digest_$(date +%Y%m%d_%H%M%S).txt"

{
  echo "=== KoreVault: Consolidated Compliance Digest ==="
  echo "Generated: $(date)"
  echo "Source: ConfigMap '$CONFIGMAP_NAME' in namespace '$NAMESPACE'"
  echo "Total Vaults: ${#vault_entries[@]}"
  echo ""

  synced_count=0
  pending_count=0
  blocked_count=0

  for entry in "${vault_entries[@]}"; do
    [[ -z "$entry" || "$entry" =~ ^[[:space:]]*# ]] && continue
    
    if [[ "$entry" =~ ^([^=]+)=([^:]+):(.+)$ ]]; then
      vault_name="${BASH_REMATCH[1]}"
      status="${BASH_REMATCH[2]}"
      local_ids="${BASH_REMATCH[3]}"
    else
      echo "⚠ Warning: Skipping malformed entry: $entry"
      continue
    fi

    case "$status" in
      "SYNCED") 
        status_text="✅ Fully Synced & Bank ID Assigned"
        ((synced_count++))
        ;;
      "PENDING_BANK_ID") 
        status_text="🟡 Synced but Pending Bank ID"
        ((pending_count++))
        ;;
      "BLOCKED_SIGNATURES") 
        status_text="🔴 Not Fully Synced / No Bank ID"
        ((blocked_count++))
        ;;
      *) 
        status_text="⚠ Unknown status: $status"
        ;;
    esac

    echo "Vault: $vault_name"
    echo "Local ID(s): $local_ids"
    echo "Status: $status_text"
    echo ""
  done

  echo "=== Summary ==="
  echo "✅ Synced Vaults: $synced_count"
  echo "🟡 Pending Bank ID: $pending_count"
  echo "🔴 Blocked Signatures: $blocked_count"
  echo ""
  echo "Generated at: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"
  echo "ConfigMap Source: kubectl get configmap $CONFIGMAP_NAME -n $NAMESPACE"
  
} > "$digest_file"

echo "📄 Compliance digest saved to: $digest_file"
echo ""
echo "=== Quick Summary ==="
echo "✅ Synced: $synced_count | 🟡 Pending: $pending_count | 🔴 Blocked: $blocked_count"
echo ""
echo "To view the digest:"
echo "cat $digest_file"
echo ""
echo "To update ConfigMap:"
echo "kubectl edit configmap $CONFIGMAP_NAME -n $NAMESPACE"
