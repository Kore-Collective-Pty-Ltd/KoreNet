#!/bin/bash


set -e

echo "=== DEPLOYING KORENET TO ALL REGIONAL CLUSTERS ==="

echo "=== DEPLOYING TO australiaeast CLUSTER ==="
kubectl config use-context akskoreneet-australiaeast
helm upgrade --install korenet ./korenet-umbrella \
  --namespace=korenet --create-namespace \
  --values=./korenet-umbrella/values.yaml \
  --values=./prod-values-australiaeast.yaml \
  --timeout=25m --wait --atomic

echo "=== DEPLOYING TO WESTEUROPE CLUSTER ==="
kubectl config use-context akskoreneet-westeurope
helm upgrade --install korenet ./korenet-umbrella \
  --namespace=korenet --create-namespace \
  --values=./korenet-umbrella/values.yaml \
  --values=./prod-values-westeurope.yaml \
  --timeout=25m --wait --atomic

echo "=== DEPLOYING TO SOUTHAFRICANORTH CLUSTER ==="
kubectl config use-context akskoreneet-southafricanorth
helm upgrade --install korenet ./korenet-umbrella \
  --namespace=korenet --create-namespace \
  --values=./korenet-umbrella/values.yaml \
  --values=./prod-values-southafricanorth.yaml \
  --timeout=25m --wait --atomic

echo "=== DEPLOYING TO australiasoutheast CLUSTER ==="
kubectl config use-context akskoreneet-australiasoutheast
helm upgrade --install korenet ./korenet-umbrella \
  --namespace=korenet --create-namespace \
  --values=./korenet-umbrella/values.yaml \
  --values=./prod-values-australiasoutheast.yaml \
  --timeout=25m --wait --atomic

echo "=== VERIFYING DEPLOYMENTS ACROSS ALL CLUSTERS ==="

echo "=== australiaeast CLUSTER PODS ==="
kubectl --context akskoreneet-australiaeast get pods -n korenet

echo "=== WESTEUROPE CLUSTER PODS ==="
kubectl --context akskoreneet-westeurope get pods -n korenet

echo "=== SOUTHAFRICANORTH CLUSTER PODS ==="
kubectl --context akskoreneet-southafricanorth get pods -n korenet

echo "=== australiasoutheast CLUSTER PODS ==="
kubectl --context akskoreneet-australiasoutheast get pods -n korenet

echo "=== MULTI-REGIONAL KORENET DEPLOYMENT COMPLETE ==="
