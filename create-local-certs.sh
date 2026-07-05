#!/bin/bash

set -e

YELLOW='\033[1;33m'
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}🔐 Creating local wildcard certificates for development${NC}"

NAMESPACE=${1:-korenet}
CERT_DIR="/tmp/korenet-certs"

mkdir -p $CERT_DIR

echo -e "${YELLOW}📝 Generating wildcard certificate for *.korenet.local${NC}"

openssl genrsa -out $CERT_DIR/korenet-local.key 2048

cat > $CERT_DIR/korenet-local.conf <<EOF
[req]
distinguished_name = req_distinguished_name
req_extensions = v3_req
prompt = no

[req_distinguished_name]
C = ZA
ST = Western Cape
L = Cape Town
O = KoreNet Local Development
OU = IT Department
CN = *.korenet.local

[v3_req]
keyUsage = keyEncipherment, dataEncipherment
extendedKeyUsage = serverAuth
subjectAltName = @alt_names

[alt_names]
DNS.1 = *.korenet.local
DNS.2 = korenet.local
DNS.3 = api.korenet.local
DNS.4 = vault.korenet.local
DNS.5 = settlement.korenet.local
DNS.6 = openbanking.korenet.local
DNS.7 = command.korenet.local
DNS.8 = treasury.korenet.local
DNS.9 = monitor.korenet.local
EOF

openssl req -new -x509 -key $CERT_DIR/korenet-local.key -out $CERT_DIR/korenet-local.crt -days 365 -config $CERT_DIR/korenet-local.conf -extensions v3_req

echo -e "${YELLOW}🔑 Creating Kubernetes TLS secrets${NC}"

kubectl create secret tls korenet-api-tls \
  --cert=$CERT_DIR/korenet-local.crt \
  --key=$CERT_DIR/korenet-local.key \
  --namespace=$NAMESPACE \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl create secret tls paylockx-monitor-tls \
  --cert=$CERT_DIR/korenet-local.crt \
  --key=$CERT_DIR/korenet-local.key \
  --namespace=$NAMESPACE \
  --dry-run=client -o yaml | kubectl apply -f -

echo -e "${GREEN}✅ Local certificates created successfully${NC}"

rm -rf $CERT_DIR

echo -e "${YELLOW}📋 TLS secrets created:${NC}"
kubectl get secrets -n $NAMESPACE | grep tls
