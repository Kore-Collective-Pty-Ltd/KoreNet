#!/bin/bash

set -e


RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

EXTERNAL_IP="130.213.253.16"
QHS_API_BASE="http://${EXTERNAL_IP}"
QHS_FREEDOM_BASE="http://${EXTERNAL_IP}"
QHS_MAIN_BASE="http://${EXTERNAL_IP}"
TIMEOUT=30
RETRY_COUNT=3

echo -e "${BLUE}🧪 QHS Production Smoke Tests${NC}"
echo "=================================="
echo "API Base: ${QHS_API_BASE}"
echo "Freedom Base: ${QHS_FREEDOM_BASE}"
echo "Main Base: ${QHS_MAIN_BASE}"
echo ""

http_request() {
    local url=$1
    local method=${2:-GET}
    local data=${3:-}
    local expected_status=${4:-200}
    local retry=0
    
    while [ $retry -lt $RETRY_COUNT ]; do
        if [ -n "$data" ]; then
            response=$(curl -s -w "\n%{http_code}" -X "$method" \
                -H "Content-Type: application/quantum-json" \
                -H "X-KoreID: QID-INST-QPM-ACCESS" \
                -H "User-Agent: QHS-SmokeTest/1.0" \
                -H "Host: api.qhs.korenet.cloud" \
                --connect-timeout $TIMEOUT \
                --max-time $TIMEOUT \
                -k -d "$data" "$url" 2>/dev/null || echo -e "\n000")
        else
            response=$(curl -s -w "\n%{http_code}" -X "$method" \
                -H "User-Agent: QHS-SmokeTest/1.0" \
                -H "Host: api.qhs.korenet.cloud" \
                --connect-timeout $TIMEOUT \
                --max-time $TIMEOUT \
                -k "$url" 2>/dev/null || echo -e "\n000")
        fi
        
        http_code=$(echo "$response" | tail -n1)
        body=$(echo "$response" | head -n -1)
        
        if [ "$http_code" = "$expected_status" ]; then
            echo "$body"
            return 0
        fi
        
        retry=$((retry + 1))
        if [ $retry -lt $RETRY_COUNT ]; then
            echo -e "${YELLOW}⚠️  Request failed (attempt $retry/$RETRY_COUNT), retrying in 5s...${NC}" >&2
            sleep 5
        fi
    done
    
    echo -e "${RED}❌ Request failed after $RETRY_COUNT attempts. HTTP: $http_code${NC}" >&2
    echo "$body" >&2
    return 1
}

echo -e "${YELLOW}🏥 Testing Health Endpoints${NC}"
echo "----------------------------"

echo -n "QHS API Health: "
if http_request "$QHS_API_BASE/health" >/dev/null 2>&1; then
    echo -e "${GREEN}✅ PASS${NC}"
else
    echo -e "${RED}❌ FAIL${NC}"
    exit 1
fi

echo -n "QHS API Ready: "
if http_request "$QHS_API_BASE/health/ready" >/dev/null 2>&1; then
    echo -e "${GREEN}✅ PASS${NC}"
else
    echo -e "${RED}❌ FAIL${NC}"
    exit 1
fi

echo -n "Freedom E2E Health: "
if http_request "$QHS_FREEDOM_BASE/health" >/dev/null 2>&1; then
    echo -e "${GREEN}✅ PASS${NC}"
else
    echo -e "${RED}❌ FAIL${NC}"
    exit 1
fi

echo -n "Main QHS Health: "
if http_request "$QHS_MAIN_BASE/health" >/dev/null 2>&1; then
    echo -e "${GREEN}✅ PASS${NC}"
else
    echo -e "${RED}❌ FAIL${NC}"
    exit 1
fi

echo -e "\n${YELLOW}💸 Testing QPM Transfer Functionality${NC}"
echo "--------------------------------------"

transfer_payload='{
    "transaction": {
        "from": "KoreVault_Master_USA_001",
        "to": "Common_Pool_EUR_SKR",
        "amount": "5000000 SKR",
        "compliance": {
            "auto_file_ucc": true,
            "sovereign_approval": "ECB_QSEAL_VERIFIED"
        }
    }
}'

echo -n "QPM Transfer Test: "
response=$(http_request "$QHS_API_BASE/qpm/v3/transfer" "POST" "$transfer_payload" 2>/dev/null)
if [ $? -eq 0 ]; then
    if echo "$response" | grep -q "Sovereign_Approved\|settlement_id\|quantum_lock"; then
        echo -e "${GREEN}✅ PASS${NC}"
        echo "  Response: $(echo "$response" | jq -r '.status // .message // .' 2>/dev/null || echo "$response" | head -c 100)"
    else
        echo -e "${YELLOW}⚠️  PARTIAL - Response received but format unexpected${NC}"
        echo "  Response: $(echo "$response" | head -c 200)"
    fi
else
    echo -e "${RED}❌ FAIL${NC}"
fi

echo -e "\n${YELLOW}🔗 Testing E2E Infrastructure${NC}"
echo "-------------------------------"

e2e_payload='{
    "entry": {
        "user": "QID-USER-SMOKETEST",
        "assets": {
            "gold": "500 SKR"
        }
    },
    "destination": {
        "type": "Sovereign_Nostro",
        "jurisdiction": "EU_MiCA_Zone"
    }
}'

echo -n "E2E Begin Test: "
response=$(http_request "$QHS_FREEDOM_BASE/e2e/v1/begin" "POST" "$e2e_payload" 2>/dev/null)
if [ $? -eq 0 ]; then
    if echo "$response" | grep -q "quantum_handshake\|entry_confirmed\|settlement_initiated"; then
        echo -e "${GREEN}✅ PASS${NC}"
        echo "  Response: $(echo "$response" | jq -r '.status // .message // .' 2>/dev/null || echo "$response" | head -c 100)"
    else
        echo -e "${YELLOW}⚠️  PARTIAL - Response received but format unexpected${NC}"
        echo "  Response: $(echo "$response" | head -c 200)"
    fi
else
    echo -e "${RED}❌ FAIL${NC}"
fi

echo -e "\n${YELLOW}⚡ Testing Quantum Lock Performance${NC}"
echo "-----------------------------------"

echo -n "Quantum Lock Latency: "
start_time=$(date +%s%N)
response=$(http_request "$QHS_API_BASE/qpm/v3/quantum-lock/test" "POST" '{"test": true}' 2>/dev/null)
end_time=$(date +%s%N)

if [ $? -eq 0 ]; then
    latency_ns=$((end_time - start_time))
    latency_ms=$((latency_ns / 1000000))
    latency_us=$((latency_ns / 1000))
    
    if [ $latency_us -lt 100000 ]; then  # Less than 100ms
        echo -e "${GREEN}✅ PASS${NC} (${latency_ms}ms / ${latency_us}μs)"
    else
        echo -e "${YELLOW}⚠️  SLOW${NC} (${latency_ms}ms / ${latency_us}μs)"
    fi
else
    echo -e "${RED}❌ FAIL${NC}"
fi

echo -e "\n${YELLOW}⚖️  Testing Compliance Engine${NC}"
echo "-------------------------------"

compliance_payload='{
    "transaction": {
        "amount": "1000000 EUR",
        "from_jurisdiction": "US",
        "to_jurisdiction": "EU",
        "compliance_checks": [
            "OFAC_SCREENING",
            "FATF_VALIDATION",
            "UCC_AUTO_FILE"
        ]
    }
}'

echo -n "Compliance Check: "
response=$(http_request "$QHS_API_BASE/compliance/v1/validate" "POST" "$compliance_payload" 2>/dev/null)
if [ $? -eq 0 ]; then
    if echo "$response" | grep -q "compliant\|approved\|validated"; then
        echo -e "${GREEN}✅ PASS${NC}"
        echo "  Response: $(echo "$response" | jq -r '.status // .message // .' 2>/dev/null || echo "$response" | head -c 100)"
    else
        echo -e "${YELLOW}⚠️  PARTIAL - Response received but format unexpected${NC}"
        echo "  Response: $(echo "$response" | head -c 200)"
    fi
else
    echo -e "${RED}❌ FAIL${NC}"
fi

echo -e "\n${YELLOW}📊 Testing Metrics Collection${NC}"
echo "------------------------------"

echo -n "Prometheus Metrics: "
if http_request "$QHS_API_BASE/metrics" >/dev/null 2>&1; then
    echo -e "${GREEN}✅ PASS${NC}"
else
    echo -e "${YELLOW}⚠️  METRICS UNAVAILABLE${NC}"
fi

echo -e "\n${YELLOW}🔒 Testing TLS Certificates${NC}"
echo "----------------------------"

check_tls() {
    local domain=$1
    echo -n "TLS for $domain: "
    
    cert_info=$(echo | openssl s_client -servername "$domain" -connect "$domain:443" 2>/dev/null | openssl x509 -noout -dates 2>/dev/null)
    if [ $? -eq 0 ]; then
        expiry=$(echo "$cert_info" | grep "notAfter" | cut -d= -f2)
        expiry_epoch=$(date -d "$expiry" +%s 2>/dev/null || date -j -f "%b %d %H:%M:%S %Y %Z" "$expiry" +%s 2>/dev/null)
        current_epoch=$(date +%s)
        days_until_expiry=$(( (expiry_epoch - current_epoch) / 86400 ))
        
        if [ $days_until_expiry -gt 30 ]; then
            echo -e "${GREEN}✅ PASS${NC} (expires in $days_until_expiry days)"
        elif [ $days_until_expiry -gt 7 ]; then
            echo -e "${YELLOW}⚠️  EXPIRING SOON${NC} (expires in $days_until_expiry days)"
        else
            echo -e "${RED}❌ CRITICAL - EXPIRES SOON${NC} (expires in $days_until_expiry days)"
        fi
    else
        echo -e "${RED}❌ FAIL${NC}"
    fi
}

check_tls "api.qhs.korenet.cloud"
check_tls "freedom.qhs.korenet.cloud"
check_tls "qhs.korenet.cloud"

echo -e "\n${YELLOW}⚖️  Testing Load Balancer${NC}"
echo "----------------------------"

echo -n "Load Balancer Response Consistency: "
responses=()
for i in {1..5}; do
    response=$(http_request "$QHS_API_BASE/health" 2>/dev/null | head -c 50)
    responses+=("$response")
    sleep 1
done

first_response="${responses[0]}"
consistent=true
for response in "${responses[@]}"; do
    if [ "$response" != "$first_response" ]; then
        consistent=false
        break
    fi
done

if $consistent; then
    echo -e "${GREEN}✅ PASS${NC}"
else
    echo -e "${YELLOW}⚠️  INCONSISTENT RESPONSES${NC}"
fi

echo -e "\n${BLUE}📋 Smoke Test Summary${NC}"
echo "====================="
echo "✅ Tests completed successfully indicate the QHS system is operational"
echo "⚠️  Warnings should be investigated but don't prevent operation"
echo "❌ Failures require immediate attention before go-live"
echo ""
echo -e "${GREEN}🎯 Next Steps:${NC}"
echo "1. Review any warnings or failures above"
echo "2. Run full integration tests if smoke tests pass"
echo "3. Execute load testing for performance validation"
echo "4. Verify monitoring and alerting systems"
echo "5. Conduct security penetration testing"
echo ""
echo -e "${BLUE}📞 Support Contacts:${NC}"
echo "Platform Team: platform@korenet.tech"
echo "Security Team: security@korenet.tech"
echo "Compliance Team: compliance@korenet.tech"
echo ""
echo -e "${GREEN}✅ QHS Smoke Tests Completed$(date)${NC}"
