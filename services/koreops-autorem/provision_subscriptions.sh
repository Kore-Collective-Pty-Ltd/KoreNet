#!/usr/bin/env bash
# Provision the Service Bus subscriptions the koreops-autorem worker consumes.
# Idempotent: each create is skipped if the subscription already exists.
#
# These are independent fan-out subscriptions — creating them does not steal
# or affect messages on any existing consumer's subscription.
set -euo pipefail

NAMESPACE="${SB_NAMESPACE:-korenet-servicebus-premium}"
RESOURCE_GROUP="${SB_RESOURCE_GROUP:-}"
if [ -z "$RESOURCE_GROUP" ]; then
  RESOURCE_GROUP=$(az servicebus namespace list --query "[?name=='${NAMESPACE}'].resourceGroup" -o tsv)
fi

TOPICS=(
  korenet-infrastructure-errors
  korenet-ops-events
  bank-escalations
  sentinel-escalations
  gbcc-ops-events
  korenet.sentinel.escalated
  korenet-payment-errors
  korenet-settlement-errors
)

for topic in "${TOPICS[@]}"; do
  exists=$(az servicebus topic subscription show \
    --namespace-name "$NAMESPACE" --resource-group "$RESOURCE_GROUP" \
    --topic-name "$topic" --name koreops-autorem \
    --query name -o tsv 2>/dev/null || true)
  if [ -n "$exists" ]; then
    echo "exists: $topic/koreops-autorem"
    continue
  fi
  az servicebus topic subscription create \
    --namespace-name "$NAMESPACE" --resource-group "$RESOURCE_GROUP" \
    --topic-name "$topic" --name koreops-autorem \
    --max-delivery-count 5 --output none
  echo "created: $topic/koreops-autorem"
done
