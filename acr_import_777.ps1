# Import :77.7.7 as :7.7.7 for all repos that only have 77.7.7
$repos = @(
    "accounts-orchestrator",
    "apikoremesh",
    "azureeventgrid-integration",
    "bank-onboarding",
    "banking",
    "bitcoinservice",
    "blockchainmonitor",
    "central-orchestration",
    "compliance-policy",
    "configmap-governance",
    "controlcenter-frontend",
    "credential-lifecycle",
    "crypto",
    "cryptohost-service",
    "cryptohostservice",
    "cryptohostservice.module",
    "devinai-integration",
    "elite-bank",
    "extensions",
    "governance-audit",
    "hummingbird",
    "itt-dashboard",
    "korechain-api",
    "korechain.validators",
    "koreid",
    "korenet.data",
    "korenet/controlcenter-frontend",
    "korenet/customer-portal",
    "korenet/emirates-islamic-bank-module",
    "korenet/gbcc",
    "korenet/globalmesh-dashboard",
    "korenet/kore-ops/nostro-reconcile",
    "korenet/unify",
    "koreorchestrator",
    "korepulse",
    "kores2siban",
    "koresettlement",
    "koresshdelivery",
    "lickcli",
    "module-registry",
    "onboarding-portal",
    "optimization-engine",
    "paylockx-frontend",
    "playbook-service",
    "quantum-handshake",
    "rail-maturity-scoring",
    "rails-provisioning",
    "reliability-service",
    "reporting-platform",
    "sentinel-krpt-api",
    "sentinelcli",
    "sre-monitoring",
    "tenant-identity",
    "tenant-provisioning",
    "threat-defense",
    "ucc",
    "uma",
    "validation-gate",
    "verify",
    "vip-portal-frontend"
)

$ok = 0; $fail = 0
foreach ($repo in $repos) {
    $src = "korenetsacr.azurecr.io/${repo}:77.7.7"
    $dst = "${repo}:7.7.7"
    Write-Host "Importing $src -> $dst ..."
    $result = az acr import --name korenetsacr --source $src --image $dst --force 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  OK"
        $ok++
    } else {
        Write-Host "  FAIL: $result"
        $fail++
    }
}
Write-Host "Done. OK=$ok FAIL=$fail"
