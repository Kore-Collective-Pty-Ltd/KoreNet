#!/usr/bin/env bash
# Desk health + link status for agent-standardbank
curl -s http://standardbank-agent-node.korenet.svc.cluster.local:8080/health
curl -s -X POST http://nodedesk.korenet.svc.cluster.local:8080/tools/nodedesk.sovereign_status -d '{}'
