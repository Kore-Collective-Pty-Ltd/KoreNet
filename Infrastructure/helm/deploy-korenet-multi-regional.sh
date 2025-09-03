#!/bin/bash


set -e

echo "=== DEPLOYING KORENET TO ALL REGIONAL CLUSTERS ==="

echo "=== DEPLOYING TO EASTUS CLUSTER ==="
kubectl config use-context akskoreneet-eastus
helm upgrade --install korenet-enterprise ./korenet-umbrella \
  --namespace=korenet --create-namespace \
  --values=./korenet-umbrella/values.yaml \
  --values=./prod-values-eastus.yaml \
  --timeout=25m --wait --atomic

echo "=== DEPLOYING TO WESTEUROPE CLUSTER ==="
kubectl config use-context akskoreneet-westeurope
helm upgrade --install korenet-enterprise ./korenet-umbrella \
  --namespace=korenet --create-namespace \
  --values=./korenet-umbrella/values.yaml \
  --values=./prod-values-westeurope.yaml \
  --timeout=25m --wait --atomic

echo "=== DEPLOYING TO SOUTHAFRICANORTH CLUSTER ==="
kubectl config use-context akskoreneet-southafricanorth
helm upgrade --install korenet-enterprise ./korenet-umbrella \
  --namespace=korenet --create-namespace \
  --values=./korenet-umbrella/values.yaml \
  --values=./prod-values-southafricanorth.yaml \
  --timeout=25m --wait --atomic

echo "=== DEPLOYING TO EASTUS2 CLUSTER ==="
kubectl config use-context akskoreneet-eastus2
helm upgrade --install korenet-enterprise ./korenet-umbrella \
  --namespace=korenet --create-namespace \
  --values=./korenet-umbrella/values.yaml \
  --values=./prod-values-eastus2.yaml \
  --timeout=25m --wait --atomic

echo "=== VERIFYING DEPLOYMENTS ACROSS ALL CLUSTERS ==="

echo "=== EASTUS CLUSTER PODS ==="
kubectl --context akskoreneet-eastus get pods -n korenet

echo "=== WESTEUROPE CLUSTER PODS ==="
kubectl --context akskoreneet-westeurope get pods -n korenet

echo "=== SOUTHAFRICANORTH CLUSTER PODS ==="
kubectl --context akskoreneet-southafricanorth get pods -n korenet

echo "=== EASTUS2 CLUSTER PODS ==="
kubectl --context akskoreneet-eastus2 get pods -n korenet

echo "=== MULTI-REGIONAL KORENET DEPLOYMENT COMPLETE ==="
