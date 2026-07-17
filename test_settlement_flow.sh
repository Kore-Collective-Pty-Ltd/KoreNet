#!/bin/bash

# Test the complete settlement flow

echo "Testing Complete Settlement Flow..."

# 1. Test payment initiation
curl -X POST https://api.kore.com/v1/settlement/payments/initiate \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer sk_test_123" \
  -d '{
    "payment_id": "pay_test_001",
    "amount": {"currency": "USD", "units": 100, "nanos": 50000000},
    "payment_method": "WISE_TRANSFER",
    "use_popup_flow": true
  }'

echo ""
echo "Payment initiation test completed"

# 2. Test batch settlement
curl -X POST https://api.kore.com/v1/settlement/batch \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer sk_test_123" \
  -d '{
    "batch_id": "batch_test_001",
    "settlement_reference": "STL20240115001",
    "payments": [
      {
        "payment_id": "pay_test_001",
        "amount": {"currency": "USD", "units": 100, "nanos": 0},
        "payment_method": "WISE_TRANSFER"
      }
    ]
  }'

echo ""
echo "Batch settlement test completed"
