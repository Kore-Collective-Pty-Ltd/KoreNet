#!/bin/bash


set -e

echo "=== KORENET MULTI-REGIONAL CLUSTER DEPLOYMENT ==="
echo "Target: 17 nodes across 4 regions (eastus:6, westeurope:5, southafricanorth:3, eastus2:3)"
echo "Note: Limited by vCPU quotas - will scale up after quota increases"

echo "=== AUTHENTICATING WITH AZURE ==="
az login --service-principal \
  --username "ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288" \
  --password "w6T8Q~sslHWYof15drNEcOxKTzHgH5UkmwyDvaW6" \
  --tenant "c44685be-fd01-4433-a3b6-c46d3e11b82c" || {
  echo "Service principal auth failed, exiting..."
  exit 1
}

az account set --subscription "5ebb02ce-71f3-409b-91d3-e33bd7352b03"

echo "=== CREATING CLUSTER 1: EASTUS (6 NODES) ==="
az aks create \
  --resource-group korenetprod \
  --name akskoreneet-eastus \
  --location eastus \
  --node-count 6 \
  --min-count 6 \
  --max-count 20 \
  --enable-cluster-autoscaler \
  --node-vm-size Standard_B2s \
  --network-plugin azure \
  --enable-managed-identity \
  --generate-ssh-keys \
  --zones 1 2 3 \
  --tier standard \
  --no-wait

echo "=== CREATING CLUSTER 2: WESTEUROPE (5 NODES) ==="
az aks create \
  --resource-group korenetprod \
  --name akskoreneet-westeurope \
  --location westeurope \
  --node-count 5 \
  --min-count 5 \
  --max-count 10 \
  --enable-cluster-autoscaler \
  --node-vm-size Standard_B2s \
  --network-plugin azure \
  --enable-managed-identity \
  --generate-ssh-keys \
  --zones 1 2 3 \
  --tier standard \
  --no-wait

echo "=== CREATING CLUSTER 3: SOUTHAFRICANORTH (3 NODES) ==="
az aks create \
  --resource-group korenetprod \
  --name akskoreneet-southafricanorth \
  --location southafricanorth \
  --node-count 3 \
  --min-count 3 \
  --max-count 20 \
  --enable-cluster-autoscaler \
  --node-vm-size Standard_B2s \
  --network-plugin azure \
  --enable-managed-identity \
  --generate-ssh-keys \
  --zones 1 2 3 \
  --tier standard \
  --no-wait

echo "=== CREATING CLUSTER 4: EASTUS2 (3 NODES) ==="
az aks create \
  --resource-group korenetprod \
  --name akskoreneet-eastus2 \
  --location eastus2 \
  --node-count 3 \
  --min-count 3 \
  --max-count 20 \
  --enable-cluster-autoscaler \
  --node-vm-size Standard_B2s \
  --network-plugin azure \
  --enable-managed-identity \
  --generate-ssh-keys \
  --zones 1 2 3 \
  --tier standard \
  --no-wait

echo "=== WAITING FOR ALL CLUSTERS TO BE CREATED ==="
echo "This may take 10-15 minutes..."

az aks wait --resource-group korenetprod --name akskoreneet-eastus --created --timeout 1800
az aks wait --resource-group korenetprod --name akskoreneet-westeurope --created --timeout 1800
az aks wait --resource-group korenetprod --name akskoreneet-southafricanorth --created --timeout 1800
az aks wait --resource-group korenetprod --name akskoreneet-eastus2 --created --timeout 1800

echo "=== ALL CLUSTERS CREATED SUCCESSFULLY ==="
echo "Total nodes deployed: 17 (6+5+3+3)"

echo "=== GETTING CLUSTER CREDENTIALS ==="
az aks get-credentials --resource-group korenetprod --name akskoreneet-eastus --overwrite-existing
az aks get-credentials --resource-group korenetprod --name akskoreneet-westeurope --overwrite-existing
az aks get-credentials --resource-group korenetprod --name akskoreneet-southafricanorth --overwrite-existing
az aks get-credentials --resource-group korenetprod --name akskoreneet-eastus2 --overwrite-existing

echo "=== VERIFYING CLUSTER NODE COUNTS ==="
echo "Eastus cluster nodes:"
kubectl --context akskoreneet-eastus get nodes --no-headers | wc -l
echo "Westeurope cluster nodes:"
kubectl --context akskoreneet-westeurope get nodes --no-headers | wc -l
echo "Southafricanorth cluster nodes:"
kubectl --context akskoreneet-southafricanorth get nodes --no-headers | wc -l
echo "Eastus2 cluster nodes:"
kubectl --context akskoreneet-eastus2 get nodes --no-headers | wc -l

echo "=== MULTI-REGIONAL CLUSTER DEPLOYMENT COMPLETE ==="
