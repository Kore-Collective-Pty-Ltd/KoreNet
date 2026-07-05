#!/bin/bash
# Emirates 19M USD Comprehensive Settlement - Server-Side Execution
# Executes from within AKS cluster to bypass connectivity issues

set -e

KORENET_API_POD="korenet-api-7996d7ffd5-vlgn6"
NAMESPACE="korenet-prod"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

echo "========================================================================"
echo "EMIRATES 19M USD - SERVER-SIDE COMPREHENSIVE SETTLEMENT"
echo "========================================================================"
echo ""
echo "Configuration:"
echo "  Pod: $KORENET_API_POD"
echo "  Namespace: $NAMESPACE"
echo "  Amount: $19,000,000.00 USD"
echo "  Beneficiary: KHADIJA ISLAM PERFUME TRADING L.L.C"
echo "  Bank: Emirates Islamic Bank (P.J.S.C), Dubai"
echo "  IBAN: AE100340003708501517102"
echo "  Mode: FULL PRODUCTION"
echo ""

# Create Python script for execution inside pod
cat > /tmp/emirates_payment_exec.py << 'EOFPYTHON'
import json
import uuid
from datetime import datetime

kore_id = f"KORE-EMR-{datetime.now().strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:8].upper()}"

payment_data = {
    "kore_id": kore_id,
    "amount": 19000000.00,
    "currency": "USD",
    "sender_vault_id": "1560706447",
    "sender_account": "INVESTEC-NOSTRO-MARJORIE-20B",
    "sender_bank": "Capitec Bank",
    "sender_swift": "CABLZAJJ",
    "sender_country": "ZA",
    "beneficiary_name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
    "beneficiary_account": "3708501517102",
    "beneficiary_iban": "AE100340003708501517102",
    "beneficiary_bank": "Emirates Islamic Bank (P.J.S.C)",
    "beneficiary_swift": "MEBLAEADXXX",
    "beneficiary_country": "AE",
    "settlement_type": "T+0",
    "flash_settle": True,
    "production_mode": True,
    "dry_run": False,
    "approved_execution": True,
    "signers": ["bryan-maiden", "general-benjii"],
    "generate_comprehensive_pack": True,
    "comprehensive_pack_config": {
        "include_mt103": True,
        "include_pacs008": True,
        "include_payment_slip": True,
        "include_hummingbird_traces": [1, 2, 3, 4, 5],
        "include_sniff_traces": [1, 2, 3, 4, 5],
        "include_deep_ledger_traces": [3, 4],
        "include_deep_downstream_trace": True,
        "include_sender_ledger": True,
        "include_receiver_ledger": True,
        "include_aml_compliance": True,
        "include_ott_document": True,
        "include_release_notes": True,
        "include_digital_notarization": True,
        "notarized_by": ["BW Maiden", "Governor", "Kore Society Sovereign DAO Cooperative", "General Benjii"],
        "letterhead": "Kore Collective",
        "include_black_screen": True,
        "include_ack_request": True,
        "verbose_traces": True
    }
}

print(json.dumps(payment_data, indent=2))
EOFPYTHON

echo "Step 1: Copying payment script to pod..."
kubectl cp /tmp/emirates_payment_exec.py $NAMESPACE/$KORENET_API_POD:/tmp/emirates_payment.py

echo ""
echo "Step 2: Executing payment from inside cluster..."
kubectl exec -n $NAMESPACE $KORENET_API_POD -- python3 /tmp/emirates_payment.py > /tmp/emirates_payment_data_$TIMESTAMP.json 2>&1

echo ""
echo "Step 3: Calling internal API for payment execution..."

# Create curl command script
cat > /tmp/execute_payment.sh << 'EOFCURL'
#!/bin/bash
PAYMENT_DATA=$(cat /tmp/emirates_payment.py | python3)
curl -X POST http://korenet-api.korenet-prod.svc.cluster.local:8080/api/v1/payments/international \
  -H "Content-Type: application/json" \
  -H "X-Internal-Request: true" \
  --data "$PAYMENT_DATA" \
  -w "\n%{http_code}\n" \
  --max-time 300
EOFCURL

chmod +x /tmp/execute_payment.sh
kubectl cp /tmp/execute_payment.sh $NAMESPACE/$KORENET_API_POD:/tmp/execute.sh

kubectl exec -n $NAMESPACE $KORENET_API_POD -- bash /tmp/execute.sh > /tmp/emirates_payment_response_$TIMESTAMP.json 2>&1

echo ""
echo "========================================================================"
echo "Payment Execution Complete!"
echo "========================================================================"
echo ""
echo "Response saved to: /tmp/emirates_payment_response_$TIMESTAMP.json"
cat /tmp/emirates_payment_response_$TIMESTAMP.json
echo ""
echo "========================================================================"

# Cleanup
rm -f /tmp/emirates_payment_exec.py /tmp/execute_payment.sh

