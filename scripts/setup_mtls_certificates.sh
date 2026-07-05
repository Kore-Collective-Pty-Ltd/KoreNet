#!/bin/bash

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}KoreNet mTLS Certificate Setup${NC}"
echo -e "${GREEN}========================================${NC}"

CERT_DIR="/opt/korenet/certs"
KEYVAULT_NAME="korenet-kv"
KEYVAULT_URL="https://${KEYVAULT_NAME}.vault.azure.net"

CLIENT_CERT_SECRET="korenet-client-cert"
CLIENT_KEY_SECRET="korenet-client-key"
CA_BUNDLE_SECRET="korenet-ca-bundle"

CLIENT_CERT_PATH="${CERT_DIR}/client.crt"
CLIENT_KEY_PATH="${CERT_DIR}/client.key"
CA_BUNDLE_PATH="${CERT_DIR}/ca_bundle.pem"

echo -e "${YELLOW}Creating certificate directory...${NC}"
sudo mkdir -p "${CERT_DIR}"
sudo chmod 755 "${CERT_DIR}"

if ! command -v az &> /dev/null; then
    echo -e "${RED}Error: Azure CLI is not installed${NC}"
    echo "Please install Azure CLI: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli"
    exit 1
fi

echo -e "${YELLOW}Checking Azure authentication...${NC}"
if ! az account show &> /dev/null; then
    echo -e "${YELLOW}Not logged in to Azure. Attempting login...${NC}"
    az login
fi

retrieve_secret() {
    local secret_name=$1
    local output_path=$2
    
    echo -e "${YELLOW}Retrieving ${secret_name} from Key Vault...${NC}"
    
    if az keyvault secret show --vault-name "${KEYVAULT_NAME}" --name "${secret_name}" &> /dev/null; then
        az keyvault secret show \
            --vault-name "${KEYVAULT_NAME}" \
            --name "${secret_name}" \
            --query "value" \
            --output tsv | sudo tee "${output_path}" > /dev/null
        
        echo -e "${GREEN}✓ Retrieved ${secret_name}${NC}"
        return 0
    else
        echo -e "${RED}✗ Failed to retrieve ${secret_name}${NC}"
        return 1
    fi
}

if retrieve_secret "${CLIENT_CERT_SECRET}" "${CLIENT_CERT_PATH}"; then
    sudo chmod 644 "${CLIENT_CERT_PATH}"
else
    echo -e "${YELLOW}Warning: Client certificate not found in Key Vault${NC}"
    echo -e "${YELLOW}You can generate a new certificate using:${NC}"
    echo -e "  openssl req -x509 -newkey rsa:4096 -keyout client.key -out client.crt -days 365 -nodes"
fi

if retrieve_secret "${CLIENT_KEY_SECRET}" "${CLIENT_KEY_PATH}"; then
    sudo chmod 600 "${CLIENT_KEY_PATH}"
else
    echo -e "${YELLOW}Warning: Client key not found in Key Vault${NC}"
fi

if retrieve_secret "${CA_BUNDLE_SECRET}" "${CA_BUNDLE_PATH}"; then
    sudo chmod 644 "${CA_BUNDLE_PATH}"
else
    echo -e "${YELLOW}Warning: CA bundle not found in Key Vault${NC}"
    echo -e "${YELLOW}Using system CA bundle as fallback${NC}"
fi

echo -e "${YELLOW}Verifying certificates...${NC}"

if [ -f "${CLIENT_CERT_PATH}" ]; then
    if openssl x509 -in "${CLIENT_CERT_PATH}" -noout -text &> /dev/null; then
        echo -e "${GREEN}✓ Client certificate is valid${NC}"
        
        echo -e "${YELLOW}Certificate details:${NC}"
        openssl x509 -in "${CLIENT_CERT_PATH}" -noout -subject -issuer -dates
    else
        echo -e "${RED}✗ Client certificate is invalid${NC}"
    fi
else
    echo -e "${YELLOW}⚠ Client certificate not found${NC}"
fi

if [ -f "${CLIENT_KEY_PATH}" ]; then
    if openssl rsa -in "${CLIENT_KEY_PATH}" -check -noout &> /dev/null 2>&1; then
        echo -e "${GREEN}✓ Client key is valid${NC}"
    else
        echo -e "${RED}✗ Client key is invalid${NC}"
    fi
else
    echo -e "${YELLOW}⚠ Client key not found${NC}"
fi

echo -e "${YELLOW}Setting environment variables...${NC}"

cat << EOF | sudo tee /etc/profile.d/korenet_certs.sh > /dev/null
export CLIENT_CERT_PATH="${CLIENT_CERT_PATH}"
export CLIENT_KEY_PATH="${CLIENT_KEY_PATH}"
export CA_BUNDLE_PATH="${CA_BUNDLE_PATH}"
EOF

sudo chmod 644 /etc/profile.d/korenet_certs.sh

echo -e "${GREEN}✓ Environment variables configured${NC}"

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Certificate Setup Complete${NC}"
echo -e "${GREEN}========================================${NC}"
echo -e "Certificate directory: ${CERT_DIR}"
echo -e "Client certificate: ${CLIENT_CERT_PATH}"
echo -e "Client key: ${CLIENT_KEY_PATH}"
echo -e "CA bundle: ${CA_BUNDLE_PATH}"
echo ""
echo -e "${YELLOW}To use these certificates, source the environment:${NC}"
echo -e "  source /etc/profile.d/korenet_certs.sh"
echo ""
echo -e "${YELLOW}Or set them manually:${NC}"
echo -e "  export CLIENT_CERT_PATH=${CLIENT_CERT_PATH}"
echo -e "  export CLIENT_KEY_PATH=${CLIENT_KEY_PATH}"
echo -e "  export CA_BUNDLE_PATH=${CA_BUNDLE_PATH}"
