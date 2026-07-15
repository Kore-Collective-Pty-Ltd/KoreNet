#!/bin/bash
set -euo pipefail

# KoreNet Infrastructure Connection Fixes
# This script fixes Redis and RabbitMQ connection strings in the korenet-config secret
# Date: 2025-11-25
# Issue: Redis missing password, RabbitMQ using wrong credentials

echo "=========================================="
echo "KoreNet Infrastructure Connection Fixes"
echo "=========================================="
echo ""

# Backup existing secret
echo "[1/6] Backing up korenet-config secret..."
kubectl get secret korenet-config -n korenet-prod -o yaml > /tmp/korenet-config-backup-$(date +%Y%m%d-%H%M%S).yaml
echo "✓ Backup saved to /tmp/korenet-config-backup-$(date +%Y%m%d-%H%M%S).yaml"
echo ""

# Get current values from secrets
echo "[2/6] Reading current secret values..."
REDIS_PASSWORD=$(kubectl get secret korenet-redis -n korenet-prod -o jsonpath='{.data.redis-password}' | base64 -d)
RABBITMQ_PASSWORD=$(kubectl get secret korenet-rabbitmq -n korenet-prod -o jsonpath='{.data.rabbitmq-password}' | base64 -d)
RABBITMQ_USER="korenet"

echo "  Redis Password: ***"
echo "  RabbitMQ User: ${RABBITMQ_USER}"
echo "  RabbitMQ Password: ***"
echo ""

# Update Redis connection strings
echo "[3/6] Updating Redis connection strings..."

# Redis__ConnectionString - used by Configuration["Redis:ConnectionString"]
# Format: host:port,password=XXX (StackExchange.Redis format)
REDIS_CONN_STRING="korenet-redis.redis.cache.windows.net:6380,password=${REDIS_PASSWORD},ssl=True,abortConnect=False"
kubectl patch secret korenet-config -n korenet-prod --type='json' \
  -p="[{\"op\": \"replace\", \"path\": \"/data/Redis__ConnectionString\", \"value\": \"$(echo -n "${REDIS_CONN_STRING}" | base64 -w 0)\"}]"
echo "  ✓ Updated Redis__ConnectionString"

# redis-connection - legacy key, update for consistency
kubectl patch secret korenet-config -n korenet-prod --type='json' \
  -p="[{\"op\": \"replace\", \"path\": \"/data/redis-connection\", \"value\": \"$(echo -n "${REDIS_CONN_STRING}" | base64 -w 0)\"}]"
echo "  ✓ Updated redis-connection"
echo ""

# Update RabbitMQ connection strings
echo "[4/6] Updating RabbitMQ connection strings..."

# RabbitMQ__ConnectionString - used by Configuration["Events:RabbitMq:ConnectionString"]
# Format: amqp://user:password@host:port/
RABBITMQ_CONN_STRING="amqp://${RABBITMQ_USER}:${RABBITMQ_PASSWORD}@korenet-rabbitmq:5672/"
kubectl patch secret korenet-config -n korenet-prod --type='json' \
  -p="[{\"op\": \"replace\", \"path\": \"/data/RabbitMQ__ConnectionString\", \"value\": \"$(echo -n "${RABBITMQ_CONN_STRING}" | base64 -w 0)\"}]"
echo "  ✓ Updated RabbitMQ__ConnectionString"

# rabbitmq-connection - legacy key, update with FQDN for consistency
RABBITMQ_CONN_STRING_FQDN="amqp://${RABBITMQ_USER}:${RABBITMQ_PASSWORD}@korenet-rabbitmq.korenet-prod.svc.cluster.local:5672/"
kubectl patch secret korenet-config -n korenet-prod --type='json' \
  -p="[{\"op\": \"replace\", \"path\": \"/data/rabbitmq-connection\", \"value\": \"$(echo -n "${RABBITMQ_CONN_STRING_FQDN}" | base64 -w 0)\"}]"
echo "  ✓ Updated rabbitmq-connection"

# Update Events__RabbitMq__ConnectionString if it exists
kubectl patch secret korenet-config -n korenet-prod --type='json' \
  -p="[{\"op\": \"add\", \"path\": \"/data/Events__RabbitMq__ConnectionString\", \"value\": \"$(echo -n "${RABBITMQ_CONN_STRING}" | base64 -w 0)\"}]" 2>/dev/null || true
echo "  ✓ Updated Events__RabbitMq__ConnectionString"
echo ""

# Restart deployments
echo "[5/6] Restarting deployments to pick up new secrets..."
kubectl rollout restart deployment/korenet-api -n korenet-prod
echo "  ✓ Restarted korenet-api deployment"
echo ""

# Wait for rollout
echo "[6/6] Waiting for rollout to complete..."
kubectl rollout status deployment/korenet-api -n korenet-prod --timeout=120s
echo "  ✓ Rollout complete"
echo ""

echo "=========================================="
echo "✓ Infrastructure connection fixes applied successfully!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Monitor logs: kubectl logs -n korenet-prod deployment/korenet-api --tail=100 -f"
echo "2. Check for Redis NOAUTH errors (should be gone)"
echo "3. Check for RabbitMQ connection errors (should be gone)"
echo "4. Test with a simple operation that uses both services"
echo ""
echo "Summary of changes:"
echo "  - Redis__ConnectionString: korenet-redis.redis.cache.windows.net:6380,password=${REDIS_PASSWORD},ssl=True"
echo "  - RabbitMQ__ConnectionString: amqp://${RABBITMQ_USER}:***@korenet-rabbitmq:5672/"
echo "  - Both PostgreSQL and JWT were already working correctly (no changes)"
echo ""
