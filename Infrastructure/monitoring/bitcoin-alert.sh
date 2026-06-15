#!/bin/bash

set -euo pipefail

TEAMS_WEBHOOK="${TEAMS_WEBHOOK_URL:-}"
ALERT_EMAIL="${ALERT_EMAIL:-bryan@korechain.cloud}"
MONITORING_REPORT="/home/ubuntu/repos/KoreNet/Infrastructure/monitoring/reports/bitcoin_monitoring_latest.json"

MIN_HEALTHY_NODES=1
MIN_HEALTHY_VALIDATORS=10
MAX_SYNC_BEHIND_BLOCKS=100
MIN_PEER_CONNECTIONS=8

RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
NC='\033[0m'

echo "Bitcoin Infrastructure Alert System"
echo "===================================="
echo "Timestamp: $(date -u +"%Y-%m-%d %H:%M:%S UTC")"
echo ""

if [ ! -f "$MONITORING_REPORT" ]; then
    echo -e "${RED}ERROR:${NC} Monitoring report not found: $MONITORING_REPORT"
    echo "Please run bitcoin-monitor.py first to generate the report."
    exit 1
fi

REPORT_DATA=$(cat "$MONITORING_REPORT")

NODES_TOTAL=$(echo "$REPORT_DATA" | jq -r '.summary.nodes_total // 0')
NODES_HEALTHY=$(echo "$REPORT_DATA" | jq -r '.summary.nodes_healthy // 0')
NODES_WARNING=$(echo "$REPORT_DATA" | jq -r '.summary.nodes_warning // 0')
NODES_CRITICAL=$(echo "$REPORT_DATA" | jq -r '.summary.nodes_critical // 0')

VALIDATORS_TOTAL=$(echo "$REPORT_DATA" | jq -r '.summary.validators_total // 0')
VALIDATORS_HEALTHY=$(echo "$REPORT_DATA" | jq -r '.summary.validators_healthy // 0')
VALIDATORS_WARNING=$(echo "$REPORT_DATA" | jq -r '.summary.validators_warning // 0')
VALIDATORS_CRITICAL=$(echo "$REPORT_DATA" | jq -r '.summary.validators_critical // 0')

TIMESTAMP=$(echo "$REPORT_DATA" | jq -r '.timestamp // "unknown"')

declare -a ALERTS=()
ALERT_LEVEL="INFO"

if [ "$NODES_HEALTHY" -lt "$MIN_HEALTHY_NODES" ]; then
    ALERTS+=("🚨 CRITICAL: Only ${NODES_HEALTHY}/${NODES_TOTAL} Bitcoin nodes are healthy (minimum: ${MIN_HEALTHY_NODES})")
    ALERT_LEVEL="CRITICAL"
elif [ "$NODES_WARNING" -gt 0 ]; then
    ALERTS+=("⚠️  WARNING: ${NODES_WARNING} Bitcoin nodes have warnings")
    if [ "$ALERT_LEVEL" != "CRITICAL" ]; then
        ALERT_LEVEL="WARNING"
    fi
fi

if [ "$VALIDATORS_HEALTHY" -lt "$MIN_HEALTHY_VALIDATORS" ]; then
    ALERTS+=("🚨 CRITICAL: Only ${VALIDATORS_HEALTHY}/${VALIDATORS_TOTAL} validators are healthy (minimum: ${MIN_HEALTHY_VALIDATORS})")
    ALERT_LEVEL="CRITICAL"
elif [ "$VALIDATORS_WARNING" -gt 0 ]; then
    ALERTS+=("⚠️  WARNING: ${VALIDATORS_WARNING} validators have warnings")
    if [ "$ALERT_LEVEL" != "CRITICAL" ]; then
        ALERT_LEVEL="WARNING"
    fi
fi

NODE_NAMES=$(echo "$REPORT_DATA" | jq -r '.nodes | keys[]')
for NODE_NAME in $NODE_NAMES; do
    NODE_STATUS=$(echo "$REPORT_DATA" | jq -r ".nodes[\"${NODE_NAME}\"].status")
    NODE_ISSUES=$(echo "$REPORT_DATA" | jq -r ".nodes[\"${NODE_NAME}\"].issues[]?" 2>/dev/null || echo "")
    
    if [ "$NODE_STATUS" = "critical" ]; then
        ALERTS+=("🚨 Node ${NODE_NAME} is CRITICAL")
        ALERT_LEVEL="CRITICAL"
    fi
    
    BLOCKS=$(echo "$REPORT_DATA" | jq -r ".nodes[\"${NODE_NAME}\"].blockchain.blocks // 0")
    HEADERS=$(echo "$REPORT_DATA" | jq -r ".nodes[\"${NODE_NAME}\"].blockchain.headers // 0")
    BEHIND=$((HEADERS - BLOCKS))
    
    if [ "$BEHIND" -gt "$MAX_SYNC_BEHIND_BLOCKS" ]; then
        ALERTS+=("⚠️  Node ${NODE_NAME} is ${BEHIND} blocks behind")
        if [ "$ALERT_LEVEL" != "CRITICAL" ]; then
            ALERT_LEVEL="WARNING"
        fi
    fi
    
    CONNECTIONS=$(echo "$REPORT_DATA" | jq -r ".nodes[\"${NODE_NAME}\"].network.connections // 0")
    if [ "$CONNECTIONS" -lt "$MIN_PEER_CONNECTIONS" ]; then
        ALERTS+=("⚠️  Node ${NODE_NAME} has low peer count: ${CONNECTIONS}")
        if [ "$ALERT_LEVEL" != "CRITICAL" ]; then
            ALERT_LEVEL="WARNING"
        fi
    fi
done

if [ ${#ALERTS[@]} -eq 0 ]; then
    echo -e "${GREEN}✓ All systems operational${NC}"
    echo ""
    echo "Summary:"
    echo "  Nodes: ${NODES_HEALTHY}/${NODES_TOTAL} healthy"
    echo "  Validators: ${VALIDATORS_HEALTHY}/${VALIDATORS_TOTAL} healthy"
    exit 0
fi

echo -e "${RED}ALERTS DETECTED (Level: ${ALERT_LEVEL})${NC}"
echo ""
for ALERT in "${ALERTS[@]}"; do
    echo "  $ALERT"
done
echo ""

ALERT_MESSAGE="Bitcoin Infrastructure Alert - ${ALERT_LEVEL}\n\n"
ALERT_MESSAGE+="Timestamp: ${TIMESTAMP}\n\n"
ALERT_MESSAGE+="Summary:\n"
ALERT_MESSAGE+="  Nodes: ${NODES_HEALTHY}/${NODES_TOTAL} healthy, ${NODES_WARNING} warning, ${NODES_CRITICAL} critical\n"
ALERT_MESSAGE+="  Validators: ${VALIDATORS_HEALTHY}/${VALIDATORS_TOTAL} healthy, ${VALIDATORS_WARNING} warning, ${VALIDATORS_CRITICAL} critical\n\n"
ALERT_MESSAGE+="Issues:\n"
for ALERT in "${ALERTS[@]}"; do
    ALERT_MESSAGE+="  ${ALERT}\n"
done
ALERT_MESSAGE+="\nView dashboard: https://bitcoin-dashboard.korenet.cloud\n"

if [ -n "$TEAMS_WEBHOOK" ]; then
    echo "Sending Teams notification..."
    
    COLOR="#36a64f"  # green
    if [ "$ALERT_LEVEL" = "WARNING" ]; then
        COLOR="#ff9900"  # orange
    elif [ "$ALERT_LEVEL" = "CRITICAL" ]; then
        COLOR="#ff0000"  # red
    fi
    
    TEAMS_PAYLOAD=$(cat <<EOF
{
    "type": "message",
    "attachments": [
        {
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "type": "AdaptiveCard",
                "version": "1.4",
                "body": [
                    {
                        "type": "TextBlock",
                        "text": "Bitcoin Infrastructure Alert - ${ALERT_LEVEL}",
                        "weight": "bolder",
                        "size": "medium",
                        "color": "attention"
                    },
                    {
                        "type": "TextBlock",
                        "text": "$(echo -e "$ALERT_MESSAGE" | sed 's/"/\\"/g')",
                        "wrap": true
                    }
                ]
            }
        }
    ]
}
EOF
)
    
    curl -X POST -H 'Content-type: application/json' \
        --data "$TEAMS_PAYLOAD" \
        "$TEAMS_WEBHOOK" 2>/dev/null || echo "Failed to send Teams notification"
fi

ALERT_LOG="/home/ubuntu/repos/KoreNet/Infrastructure/monitoring/alerts.log"
echo "[$(date -u +"%Y-%m-%d %H:%M:%S UTC")] ${ALERT_LEVEL}: ${#ALERTS[@]} alerts" >> "$ALERT_LOG"

if [ "$ALERT_LEVEL" = "CRITICAL" ]; then
    exit 2
elif [ "$ALERT_LEVEL" = "WARNING" ]; then
    exit 1
else
    exit 0
fi
