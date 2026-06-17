#!/bin/bash

set -e

echo "Fetching AKS namespaces..."
namespaces=$(kubectl get ns --no-headers | awk '{print $1}' | grep -v 'kube-system\|default\|kube-public')

for ns in $namespaces; do
    echo "Deleting namespace: $ns"
    kubectl delete ns $ns --wait
done

echo "Deleting leftover cluster resources..."
kubectl delete all --all --all-namespaces

echo "Cluster cleanup complete. You are ready to deploy."
