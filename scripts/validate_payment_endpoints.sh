#!/bin/bash


set -euo pipefail

echo "=========================================="
echo "KoreNet Payment Endpoint Validation"
echo "=========================================="
echo ""

API_BASE_URL="${KORENET_API_URL:-http://localhost:8080}"
EXPECTED_ENDPOINTS=(
    "/api/v1/payment/execute"
    "/api/v1/payment/refund"
    "/api/v1/payment/status"
    "/api/v1/payment/settlement"
    "/api/v1/payment/reconciliation"
    "/api/v1/payment/health"
)

echo "Testing API at: $API_BASE_URL"
echo ""

check_endpoint() {
    local endpoint=$1
    local url="${API_BASE_URL}${endpoint}"
    
    echo -n "Checking ${endpoint}... "
    
    response=$(curl -s -o /dev/null -w "%{http_code}" "$url" 2>/dev/null || echo "000")
    
    case $response in
        200|401|405)
            echo "✓ Available (HTTP $response)"
            return 0
            ;;
        000)
            echo "✗ Connection Failed"
            return 1
            ;;
        *)
            echo "✗ Unexpected Response (HTTP $response)"
            return 1
            ;;
    esac
}

echo "=== Health Check ==="
if curl -s "${API_BASE_URL}/api/v1/payment/health" | grep -q "PaymentExecution"; then
    echo "✓ Payment Execution Service is responding"
    echo ""
else
    echo "✗ Payment Execution Service health check failed"
    echo "  This might indicate the service is not running or endpoints are not registered"
    echo ""
fi

echo "=== Endpoint Availability ==="
available_count=0
failed_count=0

for endpoint in "${EXPECTED_ENDPOINTS[@]}"; do
    if check_endpoint "$endpoint"; then
        ((available_count++))
    else
        ((failed_count++))
    fi
done

echo ""
echo "=========================================="
echo "Summary:"
echo "  Total endpoints: ${#EXPECTED_ENDPOINTS[@]}"
echo "  Available: $available_count"
echo "  Failed: $failed_count"
echo "=========================================="
echo ""

echo "=== Build Verification ==="
API_DLL="/home/ubuntu/repos/KoreNet/KoreNet.API/bin/Release/net9.0/KoreNet.API.dll"
if [ -f "$API_DLL" ]; then
    echo "✓ KoreNet.API build found at $API_DLL"
    echo "  Last modified: $(stat -c '%y' "$API_DLL")"
else
    echo "✗ KoreNet.API build not found"
    echo "  Expected at: $API_DLL"
fi
echo ""

echo "=== Controller Verification ==="
CONTROLLER_FILE="/home/ubuntu/repos/KoreNet/KoreNet.API/Controllers/PaymentExecutionController.cs"
if [ -f "$CONTROLLER_FILE" ]; then
    echo "✓ PaymentExecutionController.cs exists"
    echo "  Endpoints defined:"
    grep -o 'HttpPost\|HttpGet\|HttpPut\|HttpDelete' "$CONTROLLER_FILE" | sort | uniq -c
    echo ""
    echo "  Routes defined:"
    grep -E '\[Http(Post|Get|Put|Delete)\(".*"\)\]' "$CONTROLLER_FILE" | sed 's/.*\[Http.*("\(.*\)").*/  - \1/'
else
    echo "✗ PaymentExecutionController.cs not found"
fi
echo ""

echo "=== Configuration Verification ==="
CONFIG_FILE="/home/ubuntu/repos/KoreNet/KoreNet.API/appsettings.json"
if [ -f "$CONFIG_FILE" ]; then
    echo "✓ appsettings.json exists"
    
    if grep -q "payment.execution.enabled" "$CONFIG_FILE"; then
        echo "  Payment execution enabled flag found"
    else
        echo "  ⚠ Payment execution enabled flag not found - may need to be added"
    fi
else
    echo "✗ appsettings.json not found"
fi
echo ""

if [ $failed_count -eq 0 ]; then
    echo "✓ All payment endpoints are available and working!"
    exit 0
else
    echo "⚠ Some endpoints are not available. This may be expected if the service is not running."
    exit 1
fi
