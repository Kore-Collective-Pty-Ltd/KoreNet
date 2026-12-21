#!/usr/bin/env bash
kubectl get deploy -n default --no-headers | grep -E 'omega20-(access|api-contract|dr|resilience|secrets)|mcp-(access|api-contract|dr|resilience|secrets)' | awk '{print $1"  "$2}'
echo "---PODS---"
kubectl get pods -n default --no-headers | grep -E 'mcp-(access|api-contract|dr|resilience|secrets)' | awk '{print $1"  "$2"  "$3"  "$5}'
echo "---DESCRIBE mcp-access---"
kubectl describe pod -n default -l app=mcp-access-intelligence | grep -A6 -iE 'Events:|Warning|Failed|Back-off|Error' | head -30
