# Fix all deployments with wrong DB password S!exy1!@#12345 -> S!exy!@#12345
# Also updates Database=korenet_fabric -> Database=postgres

$correctConn = 'Host=korenetprog.postgres.database.azure.com;Port=5432;Database=postgres;Username=bryanadmin;Password=S!exy!@#12345;SSL Mode=Require;Trust Server Certificate=true'
$out = "C:\Code\KoreNet\KoreNet\.tmp\fix-all-passwords-results.txt"
"Start: $(Get-Date)" | Out-File $out

Write-Host "Fetching all deployments JSON..."
kubectl get deployments -n korenet -o json 2>&1 | Out-File "C:\Code\KoreNet\KoreNet\.tmp\all-deps.json"

Write-Host "Parsing..."
$allDeps = Get-Content "C:\Code\KoreNet\KoreNet\.tmp\all-deps.json" -Raw | ConvertFrom-Json
$items = $allDeps.items

$fixCount = 0
$skipCount = 0
$errorCount = 0

foreach ($dep in $items) {
    $name = $dep.metadata.name
    $containers = $dep.spec.template.spec.containers
    if (-not $containers) { $skipCount++; continue }

    $container = $containers[0]
    $envs = $container.env
    if (-not $envs) { $skipCount++; continue }

    # Check if any env has wrong password
    $wrongEnvs = $envs | Where-Object { $_.value -and ($_.value -like "*S!exy1*" -or $_.value -like "*korenet_fabric*") }
    if (-not $wrongEnvs) { $skipCount++; continue }

    # Build list of env var names that need correction
    $setArgs = @()
    foreach ($e in $wrongEnvs) {
        if ($e.value -and ($e.value -like "*S!exy1*" -or $e.value -like "*korenet_fabric*")) {
            # Only fix DB connection strings (not service bus or other strings)
            if ($e.value -like "*postgres.database.azure.com*") {
                $setArgs += "$($e.name)=$correctConn"
            }
        }
    }

    if ($setArgs.Count -eq 0) { $skipCount++; continue }

    $fixCount++
    "=== Fixing $name ($($setArgs.Count) vars) ===" | Out-File $out -Append
    Write-Host "Fixing $name ($($setArgs.Count) vars)..."

    $result = kubectl set env deployment/$name -n korenet @setArgs 2>&1
    $result | Out-File $out -Append
    if ($LASTEXITCODE -ne 0) { $errorCount++ }
}

"" | Out-File $out -Append
"=== SUMMARY: Fixed=$fixCount, Skipped=$skipCount, Errors=$errorCount ===" | Out-File $out -Append
Write-Host "DONE: Fixed=$fixCount, Skipped=$skipCount, Errors=$errorCount"
Get-Content $out | Select-Object -Last 20
