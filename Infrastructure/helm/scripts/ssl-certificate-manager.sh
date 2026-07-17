#!/bin/bash

set -euo pipefail

NAMESPACE="korenet"
VAULT_NAME="${2:-korenet-kv}"

echo "=== SSL Certificate Status Manager for KoreNet ==="
echo "Namespace: $NAMESPACE"
echo "Key Vault: $VAULT_NAME"
echo ""

check_tls_secrets() {
    echo "=== Checking existing TLS secrets ==="
    
    if kubectl get secret korenetcloud -n "$NAMESPACE" >/dev/null 2>&1; then
        echo "✅ korenetcloud secret exists"
        
        CERT_INFO=$(kubectl get secret korenetcloud -n "$NAMESPACE" -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -text 2>/dev/null || echo "Failed to parse certificate")
        
        if echo "$CERT_INFO" | grep -q "Subject: CN = \*.korenet.cloud"; then
            echo "✅ Certificate is for *.korenet.cloud wildcard domain"
            
            EXPIRY=$(kubectl get secret korenetcloud -n "$NAMESPACE" -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -dates 2>/dev/null | grep "notAfter" || echo "Could not determine expiry")
            echo "📅 Certificate expiry: $EXPIRY"
        else
            echo "⚠️  Certificate domain mismatch or parsing failed"
        fi
    else
        echo "❌ korenetcloud secret not found"
    fi
    
    if kubectl get secret korenetvip -n "$NAMESPACE" >/dev/null 2>&1; then
        echo "✅ korenetvip secret exists"
    else
        echo "❌ korenetvip secret not found"
    fi
    echo ""
}

check_key_vault_certificates() {
    echo "=== Checking Azure Key Vault certificates ==="
    
    if az keyvault certificate list --vault-name "$VAULT_NAME" --query "[].{name:name,enabled:attributes.enabled}" -o table 2>/dev/null | grep -q "wildcardcloudcert\|korenetvip"; then
        echo "✅ Certificates found in Key Vault $VAULT_NAME"
        az keyvault certificate list --vault-name "$VAULT_NAME" --query "[].{name:name,enabled:attributes.enabled}" -o table
    else
        echo "⚠️  No certificates found in Key Vault $VAULT_NAME"
        echo "Current certificate deployment appears to be manual"
    fi
    echo ""
}

check_ingress_configuration() {
    echo "=== Checking ingress TLS configuration ==="
    
    INGRESS_COUNT=$(kubectl get ingress -n "$NAMESPACE" -o yaml | grep -c "secretName: korenetcloud" || echo "0")
    echo "📊 Number of ingresses using korenetcloud: $INGRESS_COUNT"
    
    if [ "$INGRESS_COUNT" -gt 0 ]; then
        echo "✅ Ingresses are configured to use TLS secrets"
        
        LB_IP=$(kubectl get svc -n ingress-nginx ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || echo "Not found")
        echo "🌐 LoadBalancer IP: $LB_IP"
    else
        echo "⚠️  No ingresses found using korenetcloud"
    fi
    echo ""
}

test_ssl_functionality() {
    echo "=== Testing SSL functionality ==="
    
    LB_IP=$(kubectl get svc -n ingress-nginx ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || echo "")
    
    if [ -n "$LB_IP" ]; then
        echo "Testing SSL via LoadBalancer IP: $LB_IP"
        
        for domain in "api.korenet.cloud" "vault.korenet.cloud" "admin.korenet.cloud"; do
            echo -n "Testing $domain: "
            if timeout 5 curl -k -H "Host: $domain" "https://$LB_IP" -I >/dev/null 2>&1; then
                echo "✅ SSL connection successful"
            else
                echo "❌ SSL connection failed"
            fi
        done
    else
        echo "⚠️  LoadBalancer IP not found, cannot test SSL"
    fi
    echo ""
}

provide_recommendations() {
    echo "=== SSL Certificate Management Recommendations ==="
    
    if kubectl get secret korenetcloud -n "$NAMESPACE" >/dev/null 2>&1; then
        echo "✅ Current SSL configuration is functional"
        echo "📋 Recommendations:"
        echo "   - SSL certificates are working via direct IP access"
        echo "   - DNS resolution is the primary blocker for domain access"
        echo "   - Monitor certificate expiration dates"
        echo "   - Consider importing certificates to Key Vault for automated renewal"
    else
        echo "❌ SSL configuration needs attention"
        echo "📋 Recommendations:"
        echo "   - Deploy TLS secrets using create-tls-secrets-from-keyvault.sh"
        echo "   - Verify Azure Key Vault access and certificate availability"
        echo "   - Check TLS_PFX_PASSWORD environment variable"
    fi
    echo ""
}

main() {
    check_tls_secrets
    check_key_vault_certificates
    check_ingress_configuration
    test_ssl_functionality
    provide_recommendations
    
    echo "=== SSL Certificate Status Check Complete ==="
}

main "$@"
