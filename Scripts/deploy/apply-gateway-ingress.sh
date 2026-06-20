#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${REPO_ROOT}"

kubectl apply -f Infrastructure/k8s/korenet-fastapi-service-bridge.yaml
kubectl apply -f Infrastructure/k8s/korenet-infrastructure-fastapi-default-service.yaml
kubectl apply -f Infrastructure/k8s/ingress/api-health-fastapi-routes.yaml
kubectl apply -f Infrastructure/k8s/ingress/api-rails-fastapi-routes.yaml
kubectl apply -f Infrastructure/k8s/ingress/api-bank-doc-fastapi-routes.yaml
kubectl apply -f Infrastructure/k8s/ingress/bankconnector-fastapi-routes.yaml
kubectl apply -f Infrastructure/k8s/ingress/orchestrator-wave1-fastapi-routes.yaml
kubectl apply -f Infrastructure/k8s/ingress/api-visibility-routes.yaml
kubectl apply -f Infrastructure/k8s/ingress/api-operator-onboarding-routes.yaml
kubectl apply -f Infrastructure/k8s/ingress/api-sovereign-csharp-routes.yaml
kubectl annotate ingress korenet-api -n default --overwrite \
  nginx.ingress.kubernetes.io/enable-modsecurity=false \
  nginx.ingress.kubernetes.io/auth-tls-verify-client=off \
  nginx.ingress.kubernetes.io/modsecurity-snippet='SecRuleEngine Off'

echo "Gateway ingress routes applied"
