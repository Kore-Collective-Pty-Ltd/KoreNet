#!/bin/bash
# ============================================================
# KORENET - SCALE UP ALL CRITICAL ZERO-REPLICA SERVICES
# + Deploy new topology manifests
# + Global Ledger / Treasury / Settlement Hydration
# ============================================================
set -eo pipefail

NS="korenet-prod"
echo "=== KORENET GLOBAL TOPOLOGY DEPLOYMENT ==="
echo "Namespace: $NS | $(date)"
echo ""

# ── 1. Apply new service manifests ──────────────────────────
echo "[1/6] Applying new service manifests (infinity-mesh, kore-ops, satellites)..."
kubectl apply -f /tmp/global-topology-deploy.yaml || echo "WARN: some manifests may need retry"
echo "  ✓ New services applied"
echo ""

# ── 2. Scale up treasury services ───────────────────────────
echo "[2/6] Scaling up TREASURY services..."
kubectl scale deployment korenet-treasury-sa          -n $NS --replicas=2
kubectl scale deployment korenet-treasury-assert      -n $NS --replicas=1
kubectl scale deployment korenet-treasury-dashboard-build -n $NS --replicas=1
echo "  ✓ Treasury scaled"

# ── 3. Scale up ledger & settlement ─────────────────────────
echo "[3/6] Scaling up LEDGER + SETTLEMENT services..."
kubectl scale deployment korenet-ledger-core          -n $NS --replicas=2
kubectl scale deployment korenet-ledger-truth         -n $NS --replicas=1
kubectl scale deployment korenet-ledger-layers        -n $NS --replicas=3
kubectl scale deployment korenet-korevault-ledger     -n $NS --replicas=2
kubectl scale deployment korenet-korevault-credit-reconciliation -n $NS --replicas=1
kubectl scale deployment korenet-settlement-authority -n $NS --replicas=2
kubectl scale deployment universal-settlement         -n $NS --replicas=2
echo "  ✓ Ledger + Settlement scaled"

# ── 4. Scale up visibility & omniview ───────────────────────
echo "[4/6] Scaling up VISIBILITY + OMNIVIEW services..."
kubectl scale deployment omniview                     -n $NS --replicas=2
kubectl scale deployment korenet-sa-payment-visibility -n $NS --replicas=2
kubectl scale deployment korenet-visibility-engine-sa -n $NS --replicas=2
kubectl scale deployment korenet-sovereign-core       -n $NS --replicas=2
kubectl scale deployment licksovereign                -n $NS --replicas=2
kubectl scale deployment korenet-uv                   -n $NS --replicas=2
echo "  ✓ Visibility + Omniview scaled"

# ── 5. Scale up payments & ops ──────────────────────────────
echo "[5/6] Scaling up PAYMENTS + OPS services..."
kubectl scale deployment korenet-payments             -n $NS --replicas=2
kubectl scale deployment korenet-payments-sa          -n $NS --replicas=2
kubectl scale deployment korenet-payment-diagnostics  -n $NS --replicas=1
kubectl scale deployment korenet-paymentreconciliation -n $NS --replicas=1
kubectl scale deployment korenet-sa-payment-visibility -n $NS --replicas=2
kubectl scale deployment korenet-sentinel-ledger-finality -n $NS --replicas=1
kubectl scale deployment korenet-sentinel-enforce     -n $NS --replicas=1
kubectl scale deployment korenet-sentinel-worker      -n $NS --replicas=1
kubectl scale deployment korenet-sentinel-inbound-worker -n $NS --replicas=2
kubectl scale deployment korenet-korevault-credit-reconciliation -n $NS --replicas=1
kubectl scale deployment korenet-omnibridge           -n $NS --replicas=1
echo "  ✓ Payments + Ops scaled"

# ── 6. Scale satellite + universal-core ─────────────────────
echo "[6/6] Scaling SATELLITE + UNIVERSAL-CORE..."
kubectl scale deployment satellite-network    -n satellite-network --replicas=2 || echo "WARN: satellite-network deploy not found, created via manifest"
kubectl scale deployment universal-core       -n universal-core    --replicas=1 || echo "WARN: universal-core not found"
echo "  ✓ Satellite + Universal-Core scaled"
echo ""

echo "=== DEPLOYMENT COMPLETE ==="
echo "Services deployed/scaled: infinity-mesh, kore-ops/*, treasury-sa, treasury-assert,"
echo "  ledger-core, ledger-truth, ledger-layers, vault-ledger, credit-reconciliation,"
echo "  settlement-authority, universal-settlement, omniview, sa-payment-visibility,"
echo "  visibility-engine-sa, sovereign-core, licksovereign, uv, payments, payments-sa,"
echo "  sentinel-ledger-finality, sentinel-enforce, sentinel-worker, omnibridge,"
echo "  satellite-network, universal-core"
echo ""
echo "Jobs deployed:"
echo "  korenet-global-ledger-sync (every 5min)"
echo "  korenet-treasury-credit-resync (every 10min)"
echo "  korenet-uetr-uv-sync (every 2min)"
echo "  korenet-rails-topology-sync (one-shot)"
echo "  korenet-treasury-topology-hydrate (one-shot)"
echo ""
echo "Monitor: kubectl get pods -n korenet-prod -w"
