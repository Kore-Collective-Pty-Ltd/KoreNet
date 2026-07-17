#!/bin/bash
# Update umbrella chart values.yaml to enable all UFG modules

VALUES_FILE="Infrastructure/helm/korenet-umbrella/values.yaml"

echo "Updating umbrella chart values to enable all UFG modules..."

# Backup original values
cp ${VALUES_FILE} ${VALUES_FILE}.backup

# Append UFG module configurations
cat >> ${VALUES_FILE} << 'EOF'

# UFG Gateway Patch v3 - All 11 Modules
ufg:
  enabled: true
  image:
    tag: "7.7.7"
  replicaCount: 3

ull:
  enabled: true
  image:
    tag: "7.7.7"
  replicaCount: 3

liquiditycard:
  enabled: true
  image:
    tag: "7.7.7"
  replicaCount: 3

cardprocessor:
  enabled: true
  image:
    tag: "7.7.7"
  replicaCount: 3

cardtokenvault:
  enabled: true
  image:
    tag: "7.7.7"
  replicaCount: 3

escrow:
  enabled: true
  image:
    tag: "7.7.7"
  replicaCount: 3

ucc:
  enabled: true
  image:
    tag: "7.7.7"
  replicaCount: 3

tokenization:
  enabled: true
  image:
    tag: "7.7.7"
  replicaCount: 3

fx:
  enabled: true
  image:
    tag: "7.7.7"
  replicaCount: 3

onofframp:
  enabled: true
  image:
    tag: "7.7.7"
  replicaCount: 3

kcsa:
  enabled: true
  image:
    tag: "7.7.7"
  replicaCount: 3
EOF

echo "✓ Updated umbrella chart values.yaml"
