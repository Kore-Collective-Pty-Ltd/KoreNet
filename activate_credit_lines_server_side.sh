#!/bin/bash

POD_NAME=$(kubectl get pod -n korenet-prod -l app=korenet-api -o jsonpath='{.items[0].metadata.name}')

echo "Executing credit line activation in pod: $POD_NAME"

kubectl exec -n korenet-prod $POD_NAME -- /bin/bash -c "
cat > /tmp/activate_credit_lines.json <<'EOF'
{
  \"banks\": [\"HSBC\", \"BARCLAYS\", \"JPMORGAN\", \"INVESTEC\"],
  \"forceActivation\": true
}
EOF

curl -X POST http://localhost:8080/api/CreditLineActivation/activate-all-internal \
  -H 'Content-Type: application/json' \
  -d @/tmp/activate_credit_lines.json
"

echo ""
echo "Credit line activation complete!"
