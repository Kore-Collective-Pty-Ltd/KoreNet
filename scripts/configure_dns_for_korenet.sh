#!/bin/bash
#
#
#

set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

RESOURCE_GROUP="korenetprod"
DNS_ZONE="korenet.cloud"
INGRESS_IP="4.157.37.241"

echo "================================================================================"
echo "KoreNet DNS Configuration Script"
echo "================================================================================"
echo ""
echo "This script will configure DNS A records for korenet.cloud domains"
echo "to point to the Kubernetes ingress LoadBalancer IP: ${INGRESS_IP}"
echo ""

if ! az account show &>/dev/null; then
    echo -e "${RED}Error: Not logged in to Azure CLI${NC}"
    echo "Please run: az login"
    exit 1
fi

echo -e "${GREEN}✓ Azure CLI authenticated${NC}"

if ! az network dns zone show -g "$RESOURCE_GROUP" -n "$DNS_ZONE" &>/dev/null; then
    echo -e "${YELLOW}⚠ DNS zone $DNS_ZONE does not exist in resource group $RESOURCE_GROUP${NC}"
    echo ""
    echo "DNS Management Options:"
    echo "1. Create Azure DNS zone (recommended for production)"
    echo "2. Configure DNS at your domain registrar (GoDaddy, etc.)"
    echo ""
    echo "For Option 1 (Azure DNS):"
    echo "  az network dns zone create -g $RESOURCE_GROUP -n $DNS_ZONE"
    echo ""
    echo "For Option 2 (External DNS):"
    echo "  Configure the following A records at your DNS provider:"
    echo ""
    print_dns_records
    exit 0
fi

echo -e "${GREEN}✓ DNS zone $DNS_ZONE found${NC}"
echo ""

create_or_update_record() {
    local record_name="$1"
    local ip="$2"
    
    echo -n "Configuring A record: ${record_name}.${DNS_ZONE} -> ${ip} ... "
    
    if az network dns record-set a create-or-update \
        -g "$RESOURCE_GROUP" \
        -z "$DNS_ZONE" \
        -n "$record_name" \
        --ttl 300 \
        --target-resource-id "" \
        --ipv4-address "$ip" \
        &>/dev/null; then
        echo -e "${GREEN}✓${NC}"
        return 0
    else
        echo -e "${RED}✗${NC}"
        return 1
    fi
}

print_dns_records() {
    cat <<EOF
A Records to configure:
-----------------------
api.korenet.cloud           -> ${INGRESS_IP}
fabric.korenet.cloud        -> ${INGRESS_IP}
fabric.data.korenet.cloud   -> ${INGRESS_IP}
hooks.korenet.cloud         -> ${INGRESS_IP}
openbanking.korenet.cloud   -> ${INGRESS_IP}
settlement.korenet.cloud    -> ${INGRESS_IP}
sentinel.korenet.cloud      -> ${INGRESS_IP}
vault.korenet.cloud         -> ${INGRESS_IP}

Or use a wildcard record:
*.korenet.cloud             -> ${INGRESS_IP}
EOF
}

declare -a RECORDS=(
    "api"
    "fabric"
    "fabric.data"
    "hooks"
    "openbanking"
    "settlement"
    "sentinel"
    "vault"
    "lick"
    "pulse"
    "ids"
    "id"
    "values"
    "control"
    "onboarding"
    "auth"
    "chain"
    "watchdog"
    "doctor"
    "ledger"
    "verify"
    "explorer"
    "audit"
    "bond"
    "crypto"
    "one"
    "governance"
    "compliance"
    "security"
    "quest"
    "korehq"
    "flashloan"
)

echo "Creating/Updating DNS A records..."
echo ""

SUCCESS_COUNT=0
FAIL_COUNT=0

for record in "${RECORDS[@]}"; do
    if create_or_update_record "$record" "$INGRESS_IP"; then
        ((SUCCESS_COUNT++))
    else
        ((FAIL_COUNT++))
    fi
done

echo ""
echo "================================================================================"
echo "DNS Configuration Summary"
echo "================================================================================"
echo -e "Successfully configured: ${GREEN}${SUCCESS_COUNT}${NC} records"
echo -e "Failed: ${RED}${FAIL_COUNT}${NC} records"
echo ""

if [ $FAIL_COUNT -eq 0 ]; then
    echo -e "${GREEN}✓ All DNS records configured successfully!${NC}"
    echo ""
    echo "DNS propagation may take a few minutes. You can verify with:"
    echo "  dig api.korenet.cloud +short"
    echo "  nslookup api.korenet.cloud"
    echo ""
    echo "Test gRPC connectivity with:"
    echo "  cd /home/ubuntu/repos/KoreNet"
    echo "  python3 scripts/verify_grpc_fabric_connectivity.py"
else
    echo -e "${YELLOW}⚠ Some records failed to configure${NC}"
    echo "Please check Azure permissions and try again"
    exit 1
fi

echo ""
echo "================================================================================"
echo "Next Steps"
echo "================================================================================"
echo "1. Wait 2-5 minutes for DNS propagation"
echo "2. Verify DNS resolution: dig api.korenet.cloud +short"
echo "3. Test gRPC connectivity: python3 scripts/verify_grpc_fabric_connectivity.py"
echo "4. Test API endpoint: curl -k https://api.korenet.cloud/health"
echo ""
