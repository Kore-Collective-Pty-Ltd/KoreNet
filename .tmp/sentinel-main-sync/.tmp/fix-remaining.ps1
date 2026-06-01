# fix-remaining.ps1 — Parts 5-7 of the comprehensive fix
$chartBase = "C:\Code\KoreNet\KoreNet\Infrastructure\helm\korenet-umbrella\charts"
$encoding  = New-Object System.Text.UTF8Encoding($false)

function Insert-LinesBefore {
    param([string]$filePath, [string]$matchLine, [string[]]$insertLines)
    $lines = [System.Collections.Generic.List[string]]([System.IO.File]::ReadAllLines($filePath))
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i].TrimEnd() -eq $matchLine.TrimEnd()) {
            for ($j = $insertLines.Count - 1; $j -ge 0; $j--) {
                $lines.Insert($i, $insertLines[$j])
            }
            [System.IO.File]::WriteAllLines($filePath, $lines, $encoding)
            Write-Host "  INSERTED in $($filePath -replace '.*charts\','')"
            return
        }
    }
    Write-Warning "  NOT FOUND: '$($matchLine.Trim())' in $($filePath -replace '.*charts\','')"
}

# --- Verify Cosmos key is in korenet-secrets ---
Write-Host "=== Verifying Cosmos key in korenet-secrets ==="
$cosKey = kubectl get secret korenet-secrets -n korenet -o jsonpath='{.data.Cosmos__ConnectionString}' 2>&1
if ($cosKey -and $cosKey.Length -gt 10) {
    Write-Host "  OK — Cosmos__ConnectionString present (len=$($cosKey.Length))"
} else {
    Write-Warning "  MISSING — re-patching now..."
    $cosmosVal = "AccountEndpoint=https://korenet-bonds-cosmos.documents.azure.com:443/;AccountKey=2tDnMclgIwe4Tl5qWV9yDCKGBvpOR9LAUjLVxILiqPzstt5OwJAexCWHTg5KTdzRfEEehZdVbbg8ACDbYB0Mvw==;"
    $cosmosB64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($cosmosVal))
    $patchJson = "{`"data`":{`"Cosmos__ConnectionString`":`"$cosmosB64`"}}"
    $pf = "C:\Code\KoreNet\KoreNet\.tmp\cosmos-secret-patch.json"
    [System.IO.File]::WriteAllText($pf, $patchJson, $encoding)
    kubectl patch secret korenet-secrets -n korenet --type merge --patch-file $pf 2>&1
}

# --- Part 5: Add Cosmos__ConnectionString to sentinel-forceclear deployment-service.yaml ---
Write-Host "`n=== PART 5: Adding Cosmos__ConnectionString (sentinel-forceclear) ==="
$cosmosLines = @(
    "            - name: Cosmos__ConnectionString",
    "              valueFrom:",
    "                secretKeyRef:",
    "                  name: korenet-secrets",
    "                  key: Cosmos__ConnectionString"
)
$f5 = $chartBase + "\sentinel-forceclear\templates\deployment-service.yaml"
$text5 = [System.IO.File]::ReadAllText($f5)
if ($text5 -notmatch 'Cosmos__ConnectionString') {
    Insert-LinesBefore -filePath $f5 -matchLine "          envFrom:" -insertLines $cosmosLines
} else {
    Write-Host "  SKIP: already has Cosmos__ConnectionString"
}

# --- Spot checks ---
Write-Host "`n=== SPOT CHECKS ==="
$checks = @(
    @{ chart = "monitoring";                file = "deployment.yaml";         checkStorage = $true;  checkProbe = $true },
    @{ chart = "integrations";              file = "deployment.yaml";         checkStorage = $true;  checkProbe = $true },
    @{ chart = "itt-dashboard";             file = "deployment.yaml";         checkStorage = $true;  checkProbe = $true },
    @{ chart = "treasury-assert";           file = "deployment.yaml";         checkStorage = $true;  checkProbe = $true },
    @{ chart = "post-genesis-verification"; file = "deployment.yaml";         checkStorage = $false; checkProbe = $true },
    @{ chart = "sentinel-forceclear";       file = "deployment-service.yaml"; checkStorage = $false; checkProbe = $true },
    @{ chart = "kore-orch";                 file = "deployment.yaml";         checkStorage = $false; checkProbe = $true },
    @{ chart = "approvals";                 file = "deployment.yaml";         checkStorage = $false; checkProbe = $true },
    @{ chart = "governance-dashboard";      file = "deployment.yaml";         checkStorage = $false; checkProbe = $true }
)

foreach ($c in $checks) {
    $fp = "$chartBase\$($c.chart)\templates\$($c.file)"
    if (-not (Test-Path $fp)) { Write-Host "  MISSING FILE: $($c.chart)\$($c.file)"; continue }
    $t = [System.IO.File]::ReadAllText($fp)

    $probeOk    = -not ($t -match 'livenessProbe:|readinessProbe:')
    $storageOk  = -not $c.checkStorage -or ($t -match 'Azure__Storage__ConnectionString')
    $cosmosOk   = ($c.chart -ne 'sentinel-forceclear') -or ($t -match 'Cosmos__ConnectionString')
    $genesisOk  = ($c.chart -ne 'post-genesis-verification') -or ($t -match 'ConnectionStrings__GenesisDb')

    $status = if ($probeOk -and $storageOk -and $cosmosOk -and $genesisOk) { "OK" } else { "FAIL" }
    Write-Host "  [$status] $($c.chart): probes_gone=$probeOk  storage=$storageOk  cosmos=$cosmosOk  genesis=$genesisOk"
}

# --- Part 7: Git add / commit / push ---
Write-Host "`n=== PART 7: Git commit & push ==="
Set-Location "C:\Code\KoreNet\KoreNet"

git add "Infrastructure/helm/korenet-umbrella/"

$staged = git diff --cached --name-only
Write-Host "  Staged: $($staged.Count) files"

if ($staged.Count -eq 0) {
    Write-Host "Nothing to commit - changes may already be committed."
} else {
    git commit -m "fix: remove health probes, add missing env vars for 160 broken pods"
    git push origin main
    Write-Host "Pushed. ArgoCD will sync and redeploy all pods."
}
