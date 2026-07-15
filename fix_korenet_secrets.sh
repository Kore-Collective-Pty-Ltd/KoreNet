#!/bin/bash
set -euo pipefail

# Fix korenet-secrets for actual deployment usage
# The deployment uses korenet-secrets, not korenet-config for these keys

echo "=========================================="
echo "Fixing korenet-secrets Connection Strings"
echo "=========================================="
echo ""

# Backup
echo "[1/4] Backing up korenet-secrets..."
kubectl get secret korenet-secrets -n korenet-prod -o yaml > /tmp/korenet-secrets-backup-$(date +%Y%m%d-%H%M%S).yaml
echo "✓ Backup saved"
echo ""

# Update secrets
echo "[2/4] Updating korenet-secrets connection strings..."

# Get passwords from existing secrets
REDIS_PASSWORD=$(kubectl get secret korenet-redis -n korenet-prod -o jsonpath='{.data.redis-password}' | base64 -d)
RABBITMQ_PASSWORD=$(kubectl get secret korenet-rabbitmq -n korenet-prod -o jsonpath='{.data.rabbitmq-password}' | base64 -d)
RABBITMQ_USER="korenet"

# Redis connection string for StackExchange.Redis (Azure Cache for Redis, managed)
REDIS_CONN="korenet-redis.redis.cache.windows.net:6380,password=${REDIS_PASSWORD},ssl=True,abortConnect=False"
kubectl patch secret korenet-secrets -n korenet-prod --type='json' \
  -p="[{\"op\": \"replace\", \"path\": \"/data/redis-connection-string\", \"value\": \"$(echo -n "${REDIS_CONN}" | base64 -w 0)\"}]"
echo "  ✓ Updated redis-connection-string"

# RabbitMQ connection string (AMQP URI format)
RABBITMQ_CONN="amqp://${RABBITMQ_USER}:${RABBITMQ_PASSWORD}@korenet-rabbitmq:5672/"
kubectl patch secret korenet-secrets -n korenet-prod --type='json' \
  -p="[{\"op\": \"replace\", \"path\": \"/data/rabbitmq-connection-string\", \"value\": \"$(echo -n "${RABBITMQ_CONN}" | base64 -w 0)\"}]"
echo "  ✓ Updated rabbitmq-connection-string"

# Also update rabbitmq-connection for consistency
kubectl patch secret korenet-secrets -n korenet-prod --type='json' \
  -p="[{\"op\": \"replace\", \"path\": \"/data/rabbitmq-connection\", \"value\": \"$(echo -n "${RABBITMQ_CONN}" | base64 -w 0)\"}]"
echo "  ✓ Updated rabbitmq-connection"

# Update redis-connection for consistency
kubectl patch secret korenet-secrets -n korenet-prod --type='json' \
  -p="[{\"op\": \"replace\", \"path\": \"/data/redis-connection\", \"value\": \"$(echo -n "${REDIS_CONN}" | base64 -w 0)\"}]"
echo "  ✓ Updated redis-connection"
echo ""

# Restart deployment
echo "[3/4] Restarting korenet-api deployment..."
kubectl rollout restart deployment/korenet-api -n korenet-prod
kubectl rollout status deployment/korenet-api -n korenet-prod --timeout=120s
echo "  ✓ Deployment restarted"
echo ""

# Verify
echo "[4/4] Verifying connections..."
sleep 5
kubectl logs -n korenet-prod deployment/korenet-api --tail=50 | grep -i "rabbitmq connection established\|redis" || echo "  Check logs manually"
echo ""

echo "=========================================="
echo "✓ korenet-secrets updated successfully!"
echo "=========================================="
echo ""
echo "Updated connection strings:"
echo "  - redis-connection-string: korenet-redis.redis.cache.windows.net:6380,password=***,ssl=True"
echo "  - rabbitmq-connection-string: amqp://korenet:***@korenet-rabbitmq:5672/"
echo ""
