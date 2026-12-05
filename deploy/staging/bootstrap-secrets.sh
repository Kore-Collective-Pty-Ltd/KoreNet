#!/usr/bin/env bash
# =============================================================================
# KoreNet Staging — Secrets Bootstrap
#
# Copies the SECRET STRUCTURE (names + keys) from production to staging.
# VALUES must be set separately via Key Vault or az keyvault secret show.
#
# NEVER copies production secret values directly to staging.
# All staging secrets should use staging-specific credentials.
#
# Usage:
#   bash deploy/staging/bootstrap-secrets.sh
# =============================================================================
set -euo pipefail

PROD_CTX="akskoreneet"
STAGE_CTX="akskoreneetstage"
NAMESPACES=("default" "korenet" "korenet-copilot" "lick" "sentinel")

# Staging secret overrides — populate these before running
# These are the ENV VAR names the operator must set before bootstrapping
REQUIRED_STAGING_VARS=(
  "STAGING_SQL_CONNECTION_STRING"
  "STAGING_REDIS_CONNECTION_STRING"
  "STAGING_SERVICEBUS_CONNECTION_STRING"
  "STAGING_STORAGE_CONNECTION_STRING"
  "STAGING_LICK_HMAC_KEY"
  "STAGING_JWT_SECRET"
  "STAGING_SIGNING_KEY"
  "STAGING_ADMIN_PASSWORD"
)

echo "=== Validating staging secret vars ==="
for v in "${REQUIRED_STAGING_VARS[@]}"; do
  if [[ -z "${!v:-}" ]]; then
    echo "  MISSING: ${v}" >&2
    MISSING=1
  else
    echo "  OK: ${v}"
  fi
done
if [[ "${MISSING:-0}" == "1" ]]; then
  echo "ERROR: Missing required staging secret vars. Aborting." >&2
  exit 1
fi

echo "=== Bootstrapping korenet-secrets in each namespace ==="
for ns in "${NAMESPACES[@]}"; do
  kubectl --context "${STAGE_CTX}" create secret generic korenet-secrets \
    --namespace="${ns}" \
    --from-literal="database-connection-string=${STAGING_SQL_CONNECTION_STRING}" \
    --from-literal="KORENET_SQL_CONNECTION_STRING=${STAGING_SQL_CONNECTION_STRING}" \
    --from-literal="ConnectionStrings__FabricDb=${STAGING_SQL_CONNECTION_STRING}" \
    --from-literal="ConnectionStrings__Redis=${STAGING_REDIS_CONNECTION_STRING}" \
    --from-literal="ConnectionStrings__ServiceBus=${STAGING_SERVICEBUS_CONNECTION_STRING}" \
    --from-literal="Azure__Storage__ConnectionString=${STAGING_STORAGE_CONNECTION_STRING}" \
    --from-literal="KORENET_LICK_KEY=${STAGING_LICK_HMAC_KEY}" \
    --from-literal="KORE_LICK_HMAC_KEY=${STAGING_LICK_HMAC_KEY}" \
    --from-literal="LICK_HMAC_KEY=${STAGING_LICK_HMAC_KEY}" \
    --from-literal="KORENET_JWT_SECRET=${STAGING_JWT_SECRET}" \
    --from-literal="KORENET_SIGNING_KEY=${STAGING_SIGNING_KEY}" \
    --from-literal="KORENET_ADMIN_PASSWORD=${STAGING_ADMIN_PASSWORD}" \
    --from-literal="KORENET_PRODUCTION=" \
    --dry-run=client -o yaml \
    | kubectl --context "${STAGE_CTX}" apply -f -
  echo "  created korenet-secrets in namespace ${ns}"
done

echo "=== Copying non-sensitive config secrets from prod ==="
# Copy secrets that are safe to replicate (non-credential config)
SAFE_SECRETS=(
  "korenet-tls-config"
  "azure-ad-config"
  "korenet-feature-flags"
)
for ns in "${NAMESPACES[@]}"; do
  for sname in "${SAFE_SECRETS[@]}"; do
    if kubectl --context "${PROD_CTX}" get secret "${sname}" -n "${ns}" &>/dev/null; then
      kubectl --context "${PROD_CTX}" get secret "${sname}" -n "${ns}" -o json \
        | jq 'del(.metadata.resourceVersion, .metadata.uid, .metadata.creationTimestamp, .metadata.annotations, .metadata.managedFields)
              | .metadata.namespace = "'${ns}'"' \
        | kubectl --context "${STAGE_CTX}" apply -f - 2>/dev/null && \
          echo "  copied ${sname} to ${ns}" || true
    fi
  done
done

echo "=== Done: staging secrets bootstrapped ==="
echo "  Next: verify secrets then run: kubectl --context akskoreneetstage apply -k deploy/staging/overlays/"
