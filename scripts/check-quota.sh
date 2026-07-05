#!/bin/bash

echo "Cluster resource usage:"
kubectl top nodes
kubectl top pods --all-namespaces
