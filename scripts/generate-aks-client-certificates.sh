#!/bin/bash
set -euo pipefail


SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CERTS_DIR="${SCRIPT_DIR}/../.aks-certificates"
CA_DIR="${CERTS_DIR}/ca"
CLIENTS_DIR="${CERTS_DIR}/clients"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

if [ $# -lt 2 ]; then
    log_error "Usage: $0 <username> <email>"
    log_error "Example: $0 bryan bryan@korenet.cloud"
    exit 1
fi

USERNAME="$1"
EMAIL="$2"

log_info "Generating AKS client certificate for user: ${USERNAME} (${EMAIL})"

mkdir -p "${CA_DIR}"
mkdir -p "${CLIENTS_DIR}/${USERNAME}"

if [ ! -f "${CA_DIR}/ca.key" ]; then
    log_info "Generating Certificate Authority (CA)..."
    
    openssl genrsa -out "${CA_DIR}/ca.key" 4096
    
    openssl req -x509 -new -nodes -key "${CA_DIR}/ca.key" \
        -sha256 -days 3650 -out "${CA_DIR}/ca.crt" \
        -subj "/C=ZA/ST=Gauteng/L=Johannesburg/O=KoreNet/OU=Infrastructure/CN=KoreNet AKS CA"
    
    log_info "CA certificate generated: ${CA_DIR}/ca.crt"
    log_info "CA private key: ${CA_DIR}/ca.key"
    log_warn "IMPORTANT: Keep ca.key secure! This is the root of trust for all client certificates."
else
    log_info "Using existing CA certificate: ${CA_DIR}/ca.crt"
fi

log_info "Generating client certificate for ${USERNAME}..."

CLIENT_DIR="${CLIENTS_DIR}/${USERNAME}"

openssl genrsa -out "${CLIENT_DIR}/${USERNAME}.key" 2048

openssl req -new -key "${CLIENT_DIR}/${USERNAME}.key" \
    -out "${CLIENT_DIR}/${USERNAME}.csr" \
    -subj "/C=ZA/ST=Gauteng/L=Johannesburg/O=KoreNet/OU=Engineering/CN=${USERNAME}/emailAddress=${EMAIL}"

openssl x509 -req -in "${CLIENT_DIR}/${USERNAME}.csr" \
    -CA "${CA_DIR}/ca.crt" -CAkey "${CA_DIR}/ca.key" \
    -CAcreateserial -out "${CLIENT_DIR}/${USERNAME}.crt" \
    -days 365 -sha256

openssl pkcs12 -export -out "${CLIENT_DIR}/${USERNAME}.p12" \
    -inkey "${CLIENT_DIR}/${USERNAME}.key" \
    -in "${CLIENT_DIR}/${USERNAME}.crt" \
    -certfile "${CA_DIR}/ca.crt" \
    -passout pass:

log_info "Client certificate generated successfully!"
log_info ""
log_info "Certificate files:"
log_info "  - Certificate: ${CLIENT_DIR}/${USERNAME}.crt"
log_info "  - Private Key: ${CLIENT_DIR}/${USERNAME}.key"
log_info "  - PKCS#12 Bundle: ${CLIENT_DIR}/${USERNAME}.p12"
log_info ""

log_info "Generating kubeconfig configuration..."

CLUSTER_NAME="akskoreneet"
CLUSTER_SERVER=$(az aks show --resource-group korenetprod --name akskoreneet --query 'fqdn' -o tsv)

cat > "${CLIENT_DIR}/kubeconfig-${USERNAME}.yaml" <<EOF
apiVersion: v1
kind: Config
clusters:
- cluster:
    certificate-authority-data: $(base64 -w 0 "${CA_DIR}/ca.crt")
    server: https://${CLUSTER_SERVER}:443
  name: ${CLUSTER_NAME}
contexts:
- context:
    cluster: ${CLUSTER_NAME}
    user: ${USERNAME}
  name: ${CLUSTER_NAME}-${USERNAME}
current-context: ${CLUSTER_NAME}-${USERNAME}
users:
- name: ${USERNAME}
  user:
    client-certificate-data: $(base64 -w 0 "${CLIENT_DIR}/${USERNAME}.crt")
    client-key-data: $(base64 -w 0 "${CLIENT_DIR}/${USERNAME}.key")
EOF

log_info "Kubeconfig generated: ${CLIENT_DIR}/kubeconfig-${USERNAME}.yaml"
log_info ""

cat > "${CLIENT_DIR}/README-${USERNAME}.md" <<EOF


- \`${USERNAME}.crt\` - Client certificate
- \`${USERNAME}.key\` - Client private key (KEEP SECURE!)
- \`${USERNAME}.p12\` - PKCS#12 bundle (for importing into browsers/tools)
- \`kubeconfig-${USERNAME}.yaml\` - Kubeconfig file for kubectl



\`\`\`bash
export KUBECONFIG="${CLIENT_DIR}/kubeconfig-${USERNAME}.yaml"

kubectl get nodes
\`\`\`


\`\`\`bash
cp ~/.kube/config ~/.kube/config.backup

KUBECONFIG=~/.kube/config:${CLIENT_DIR}/kubeconfig-${USERNAME}.yaml kubectl config view --flatten > ~/.kube/config.new
mv ~/.kube/config.new ~/.kube/config

kubectl config use-context ${CLUSTER_NAME}-${USERNAME}

kubectl get nodes
\`\`\`


For tools that support PKCS#12 (e.g., Lens, K9s):

1. Import \`${USERNAME}.p12\` into your tool
2. Use the CA certificate from \`ca.crt\`
3. Connect to: https://${CLUSTER_SERVER}:443


- **NEVER commit these files to git!** They are already in .gitignore
- Store your private key (\`${USERNAME}.key\`) securely
- Certificate is valid for 365 days (expires: $(date -d "+365 days" +%Y-%m-%d))
- If compromised, contact infrastructure team immediately for revocation



This means the certificate hasn't been added to the AKS cluster yet. Contact the infrastructure team to:
1. Upload the CA certificate to AKS
2. Configure RBAC permissions for your user


Request a new certificate by running:
\`\`\`bash
./generate-aks-client-certificates.sh ${USERNAME} ${EMAIL}
\`\`\`


- Date: $(date)
- User: ${USERNAME}
- Email: ${EMAIL}
- Cluster: ${CLUSTER_NAME}
- Server: https://${CLUSTER_SERVER}:443
EOF

log_info "Documentation generated: ${CLIENT_DIR}/README-${USERNAME}.md"
log_info ""
log_info "✅ Certificate generation complete!"
log_info ""
log_warn "NEXT STEPS:"
log_warn "1. Upload CA certificate to AKS cluster (requires admin access)"
log_warn "2. Configure RBAC permissions for ${USERNAME}"
log_warn "3. Securely distribute certificate files to ${USERNAME}"
log_warn "4. Test connection with: export KUBECONFIG=${CLIENT_DIR}/kubeconfig-${USERNAME}.yaml && kubectl get nodes"
