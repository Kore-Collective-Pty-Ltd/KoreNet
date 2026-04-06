#!/usr/bin/env pwsh
# Fix ACR cross-contamination: import korenet-api:77.7.7 -> all 152 contaminated repos
# Source: korenetsacr.azurecr.io/korenet-api:77.7.7 (sha256:f2ff7e67... VERIFIED CLEAN)
# Contaminating digest: sha256:e840f777...

$registry = "korenetsacr"
$sourceImage = "korenet-api:77.7.7"
$tag = "77.7.7"

$repos = @(
    # Non-prefixed contaminated repos
    "accounts-orchestrator",
    "acquisition-bond",
    "admin-portal",
    "africa-dashboard",
    "api",
    "apikoremesh",
    "auth",
    "autoheal-monitoring",
    "azureaifoundry",
    "balkc-ledger",
    "bank-onboarding",
    "banking",
    "bitcoinservice",
    "blockchain-monitor",
    "blockchainmonitor",
    "blockchainswiftbridge",
    "bonds",
    "bridge-eth-btc",
    "bullion-backed-carbon",
    "cardportal",
    "cardprocessor",
    "cardtokenvault",
    "central-orchestration",
    "certifications",
    "command-dashboard",
    "community-projects-tax",
    "compliance-policy",
    "configmap-governance",
    "credential-lifecycle",
    "crypto",
    "cryptohostservice",
    "deploy-job",
    "devinai-integration",
    "diamond-certification",
    "digitalbridge",
    "elite-bank",
    "ethereum-node",
    "fiatbridge",
    "fux-token",
    "gbcc-transactionflow",
    "gfv-tokens",
    "globalmesh",
    "globalpassport",
    "governance-audit",
    "grafana-dashboard",
    "grandmaster",
    "green-bonds",
    "gssc",
    "help-token",
    "hummingbird",
    "integrations",
    "itt-dashboard",
    "itt",
    "jurist",
    "kcsa",
    "keymanagement",
    "kip",
    "kma",
    "kore-jpm-ledger-oracle",
    "kore-jpm-liquidity-turbine",
    "kore-jpm-regulator-hologram",
    "kore-jpm-simulator-multiverse",
    "kore-jpm-visibility-godmode",
    "kore-orch",
    "koreaudit",
    "korecardorchestrator",
    "korechain-api",
    "korechain-listener",
    "koredex",
    "koredoctor",
    "koreexchange",
    "korefleet",
    "koreiso20022-module",
    "korerouter",
    "kores2siban",
    "korevault-ledger",
    "ledger-core",
    "licksovereign",
    "liquiditycard",
    "microsoftfabric-integration",
    "migration-runner",
    "module-registry",
    "monitoring",
    "morrison",
    "network-token-service",
    "nomfc-community",
    "omegaomega-korenet-portal",
    "omnibridge",
    "omniview",
    "onboarding-portal",
    "one-korenet",
    "optimization-engine",
    "payment-reconciliation",
    "payments",
    "paystack",
    "physical-storage-network",
    "playbook-service",
    "rail-maturity-scoring",
    "reconciliation-cron",
    "reporting-platform",
    "sahara",
    "satellite-feed",
    "satellite-verification",
    "sentinel-chat",
    "sentinel-inbound-worker",
    "sentinel-ledger-finality",
    "sentinel-omniview",
    "smartcity",
    "smartcontracts",
    "sovereignbridge",
    "sustainable-gold",
    "tenant-provisioning",
    "threat-defense",
    "tokenization",
    "treasury-assert",
    "treasury-dashboard-build",
    "ual",
    "uma",
    "universal-settlement",
    "vale",
    "validation-gate",
    "vip-portal-frontend",
    "watchdog",
    "wise",
    # korenet/-prefixed contaminated repos
    "korenet/bank-dashboard",
    "korenet/controlcenter-frontend",
    "korenet/customer-portal",
    "korenet/dex-dashboard",
    "korenet/emirates-islamic-bank-module",
    "korenet/enterprise-orchestration",
    "korenet/exchange-dashboard",
    "korenet/gbcc",
    "korenet/genesis-reconcile",
    "korenet/governance-dashboard",
    "korenet/governance",
    "korenet/ledger-dashboard",
    "korenet/ledger-layers",
    "korenet/one-dashboard",
    "korenet/regulatory-gateway",
    "korenet/sentinel-dashboard",
    "korenet/settlements-dashboard",
    "korenet/topology",
    "korenet/transaction-gate"
)

$total = $repos.Count
$success = 0
$failed = 0
$errors = @()

Write-Output "=== ACR Mass Import Fix ==="
Write-Output "Source: $registry.azurecr.io/$sourceImage"
Write-Output "Target tag: :$tag"
Write-Output "Total repos: $total"
Write-Output "=========================="

$i = 0
foreach ($repo in $repos) {
    $i++
    $target = "${repo}:${tag}"
    Write-Output "[$i/$total] Importing -> $target"

    $result = az acr import `
        --name $registry `
        --source "$registry.azurecr.io/$sourceImage" `
        --image $target `
        --force 2>&1

    if ($LASTEXITCODE -eq 0) {
        $success++
        Write-Output "  ✓ OK"
    } else {
        $failed++
        $errors += $target
        Write-Output "  ✗ FAILED: $result"
    }
}

Write-Output ""
Write-Output "=== DONE ==="
Write-Output "Success: $success / $total"
Write-Output "Failed:  $failed"
if ($errors.Count -gt 0) {
    Write-Output "Failed repos:"
    $errors | ForEach-Object { Write-Output "  - $_" }
}
