#!/bin/bash
# Fix chart.fullname references in ingress.yaml files

charts_with_issues=(
  "bitcoin-service"
  "cardcorrespondence"
  "compliance"
  "smartcontract"
  "korecardgateway"
  "korehq"
  "korevirtualcardmanager"
  "isdo"
  "security"
  "quest"
  "atomicswap"
  "flashmint"
  "bitcoin-node"
  "admin"
  "keymanager"
  "korenow"
  "flashloan"
  "koreledger"
  "governance"
)

for chart in "${charts_with_issues[@]}"; do
  ingress_file="${chart}/templates/ingress.yaml"
  if [ -f "$ingress_file" ]; then
    echo "Fixing $ingress_file"
    sed -i 's/{{ include "chart\.fullname" \. }}/{{ include "'${chart}'.fullname" . }}/g' "$ingress_file"
  fi
done

echo "Fixed all ingress templates"
