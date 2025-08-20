#!/bin/bash


set -e

echo "=== KORENET MULTI-REGIONAL CLUSTER DEPLOYMENT ==="
echo "Target: 80 nodes across 4 regions (eastus:26, westeurope:5, southafricanorth:18, eastus2:31)"

echo "=== AUTHENTICATING WITH AZURE ==="
az login --service-principal \
  --username "${Azure_Service_Principal}" \
  --password "${AZURE_CLIENT_SECRET}" \
  --tenant "${AZURE_TENANT_ID}" || {
  echo "Service principal auth failed, trying interactive..."
  az login
}

az account set --subscription "5ebb02ce-71f3-409b-91d3-e33bd7352b03"

echo "=== CREATING CLUSTER 1: EASTUS (26 NODES) ==="
az aks create \
  --resource-group korenetprod \
  --name akskoreneet-eastus \
  --location eastus \
  --node-count 26 \
  --min-count 26 \
  --max-count 50 \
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

echo "=== CREATING CLUSTER 3: SOUTHAFRICANORTH (18 NODES) ==="
az aks create \
  --resource-group korenetprod \
  --name akskoreneet-southafricanorth \
  --location southafricanorth \
  --node-count 18 \
  --min-count 18 \
  --max-count 36 \
  --enable-cluster-autoscaler \
  --node-vm-size Standard_B2s \
  --network-plugin azure \
  --enable-managed-identity \
  --generate-ssh-keys \
  --zones 1 2 3 \
  --tier standard \
  --no-wait

echo "=== CREATING CLUSTER 4: EASTUS2 (31 NODES) ==="
az aks create \
  --resource-group korenetprod \
  --name akskoreneet-eastus2 \
  --location eastus2 \
  --node-count 31 \
  --min-count 31 \
  --max-count 60 \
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
echo "Total nodes deployed: 80 (26+5+18+31)"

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
