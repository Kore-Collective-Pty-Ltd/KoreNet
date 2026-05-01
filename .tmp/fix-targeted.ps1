# Targeted fix for all known crashing deployments
# Correct DB password: S!exy!@#12345 (without extra 1)
# No spaces in connection string to avoid arg parsing issues

$conn = 'Host=korenetprog.postgres.database.azure.com;Port=5432;Database=postgres;Username=bryanadmin;Password=S!exy!@#12345;SslMode=Require;TrustServerCertificate=true'
$out = "C:\Code\KoreNet\KoreNet\.tmp\fix-targeted-results.txt"
"Start: $(Get-Date)" | Out-File $out

function Fix-Dep {
    param($name, [string[]]$vars)
    "=== $name ===" | Out-File $out -Append
    $setArgs = $vars | ForEach-Object { "$_=$conn" }
    $result = kubectl set env "deployment/$name" -n korenet @setArgs 2>&1
    $result | Out-File $out -Append
}

# ======= GROUP B: Wrong password (have direct envs with S!exy1) =======
# These need ALL connection string vars updated with correct password
$groupB_vars = @(
    "DATABASE_CONNECTION_STRING",
    "ConnectionStrings__FabricDb",
    "ConnectionStrings__PostgresConnection",
    "POSTGRES_CONNECTION_STRING",
    "ConnectionStrings__ReconcileDb",
    "ConnectionStrings__GenesisDb",
    "ConnectionStrings__DefaultConnection",
    "ConnectionStrings__SentinelDb",
    "ConnectionStrings__LedgerFinalityDb",
    "ConnectionStrings__LedgerDb",
    "ConnectionStrings__SovereignDb",
    "ConnectionStrings__KoreNetDb"
)

Write-Host "Fixing Group B (wrong password)..."

$groupB_deps = @(
    "korenet-akskoreneet-monitoring",
    "korenet-akskoreneet-omnifinal-mx",
    "korenet-akskoreneet-reconciliation-cron",
    "korenet-akskoreneet-integrations",
    "korenet-akskoreneet-quest",
    "korenet-akskoreneet-sentinel",
    "korenet-akskoreneet-sentinel-enforce",
    "korenet-akskoreneet-frontend-server",
    "korenet-akskoreneet-kore-orch",
    "korenet-akskoreneet-korechain-listener",
    "korenet-akskoreneet-escrow",
    "korenet-akskoreneet-ledger-layers",
    "korenet-akskoreneet-topology",
    "korenet-akskoreneet-transaction-gate",
    "korenet-akskoreneet-korevault-credit-reconciliation",
    "korenet-akskoreneet-globalmesh-dashboard",
    "korenet-akskoreneet-koreoracle",
    "acquisition-bond",
    "bank-onboarding"
)

foreach ($dep in $groupB_deps) {
    Fix-Dep -name $dep -vars $groupB_vars
}

# ======= GROUP A: Missing PostgresConnection entirely =======
# These need connection strings ADDED
$groupA_vars = @(
    "ConnectionStrings__PostgresConnection",
    "POSTGRES_CONNECTION_STRING",
    "ConnectionStrings__FabricDb",
    "ConnectionStrings__SentinelDb",
    "ConnectionStrings__DefaultConnection",
    "DATABASE_CONNECTION_STRING"
)

Write-Host "Fixing Group A (missing connection strings)..."

$groupA_deps = @(
    "korenet-akskoreneet-admin-portal",
    "korenet-akskoreneet-flashmint",
    "korenet-akskoreneet-koreorchestrator",
    "korenet-akskoreneet-security",
    "korenet-akskoreneet-smartcontract",
    "korenet-akskoreneet-watchdog",
    "korenet-akskoreneet-sentinel-inbound-worker"
)

foreach ($dep in $groupA_deps) {
    Fix-Dep -name $dep -vars $groupA_vars
}

# ======= GROUP JPM: kore-jpm services with wiped env vars =======
$jpmVars = @(
    "ConnectionStrings__PostgresConnection",
    "POSTGRES_CONNECTION_STRING",
    "ConnectionStrings__FabricDb"
)

Write-Host "Fixing kore-jpm services..."

$jpmDeps = @(
    "kore-jpm-ledger-oracle",
    "kore-jpm-liquidity-turbine",
    "kore-jpm-regulator-hologram",
    "kore-jpm-visibility-godmode"
)

foreach ($dep in $jpmDeps) {
    Fix-Dep -name $dep -vars $jpmVars
}

"" | Out-File $out -Append
"Done: $(Get-Date)" | Out-File $out -Append
Write-Host "All done! Check .tmp\fix-targeted-results.txt"
Get-Content $out | Select-Object -Last 5
