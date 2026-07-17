#!/bin/bash
# Add all 11 UFG modules to umbrella chart

CHART_FILE="Chart.yaml"

echo "Adding 11 UFG modules to umbrella chart dependencies..."

# Backup original Chart.yaml
cp ${CHART_FILE} ${CHART_FILE}.backup

# Add new dependencies to Chart.yaml
cat >> ${CHART_FILE} << 'EOF'
  - name: ufg
    version: "7.7.7"
    repository: "file://./charts/ufg"
    condition: ufg.enabled
  - name: ull
    version: "7.7.7"
    repository: "file://./charts/ull"
    condition: ull.enabled
  - name: liquiditycard
    version: "7.7.7"
    repository: "file://./charts/liquiditycard"
    condition: liquiditycard.enabled
  - name: cardprocessor
    version: "7.7.7"
    repository: "file://./charts/cardprocessor"
    condition: cardprocessor.enabled
  - name: cardtokenvault
    version: "7.7.7"
    repository: "file://./charts/cardtokenvault"
    condition: cardtokenvault.enabled
  - name: escrow
    version: "7.7.7"
    repository: "file://./charts/escrow"
    condition: escrow.enabled
  - name: ucc
    version: "7.7.7"
    repository: "file://./charts/ucc"
    condition: ucc.enabled
  - name: tokenization
    version: "7.7.7"
    repository: "file://./charts/tokenization"
    condition: tokenization.enabled
  - name: fx
    version: "7.7.7"
    repository: "file://./charts/fx"
    condition: fx.enabled
  - name: onofframp
    version: "7.7.7"
    repository: "file://./charts/onofframp"
    condition: onofframp.enabled
  - name: kcsa
    version: "7.7.7"
    repository: "file://./charts/kcsa"
    condition: kcsa.enabled
EOF

echo "✓ Added 11 UFG modules to Chart.yaml"
