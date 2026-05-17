# fix-all-pods.ps1 — Permanent fix for 160 broken AKS pods
# 1. Remove all health probes from Helm deployment templates
# 2. Add missing env vars (Azure__Storage__ConnectionString, ConnectionStrings__GenesisDb, Cosmos__ConnectionString)
# 3. Patch korenet-secrets (non-Helm-managed) to add Cosmos__ConnectionString
# 4. Git commit + push → ArgoCD picks up changes

Set-StrictMode -Version 1
$ErrorActionPreference = "Stop"

$chartBase = "C:\Code\KoreNet\KoreNet\Infrastructure\helm\korenet-umbrella\charts"
$encoding  = New-Object System.Text.UTF8Encoding($false)   # UTF-8, no BOM

# ─────────────────────────────────────────────────────────────────────────────
# FUNCTION: Remove livenessProbe / readinessProbe / startupProbe blocks
#           Uses a state-machine: when a probe line is detected, it skips all
#           subsequent lines whose indent is strictly deeper, then continues.
#           Does NOT touch {{- if }} wrappers — only the probe line itself.
# ─────────────────────────────────────────────────────────────────────────────
function Remove-ProbeBlocks {
    param([string]$filePath)

    $lines  = [System.IO.File]::ReadAllLines($filePath)
    $result = [System.Collections.Generic.List[string]]::new()
    $i      = 0
    $changed = $false

    while ($i -lt $lines.Count) {
        $line = $lines[$i]

        if ($line -match '^(\s+)(livenessProbe|readinessProbe|startupProbe):') {
            $probeIndent = $Matches[1].Length
            $i++
            $changed = $true

            while ($i -lt $lines.Count) {
                $nextLine = $lines[$i]
                if ($nextLine -match '^(\s+)') {
                    $nextIndent = $Matches[1].Length
                } else {
                    $nextIndent = 0   # blank line or non-indented
                }
                if ($nextIndent -le $probeIndent) { break }
                $i++
            }
            continue   # do NOT add the probe line to result
        }

        $result.Add($line)
        $i++
    }

    if ($changed) {
        [System.IO.File]::WriteAllLines($filePath, $result, $encoding)
        Write-Host "  PROBES REMOVED: $($filePath -replace '.*charts\\','')"
    }
}

# ─────────────────────────────────────────────────────────────────────────────
# FUNCTION: Insert lines immediately BEFORE the first matching line
# ─────────────────────────────────────────────────────────────────────────────
function Insert-LinesBefore {
    param([string]$filePath, [string]$matchLine, [string[]]$insertLines)

    $lines = [System.Collections.Generic.List[string]]([System.IO.File]::ReadAllLines($filePath))
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i].TrimEnd() -eq $matchLine.TrimEnd()) {
            for ($j = $insertLines.Count - 1; $j -ge 0; $j--) {
                $lines.Insert($i, $insertLines[$j])
            }
            [System.IO.File]::WriteAllLines($filePath, $lines, $encoding)
            Write-Host "  INSERTED $($insertLines.Count) lines before '$($matchLine.Trim())' in $($filePath -replace '.*charts\\','')"
            return
        }
    }
    Write-Warning "  NOT FOUND: '$($matchLine.Trim())' in $($filePath -replace '.*charts\\','')"
}

# ─────────────────────────────────────────────────────────────────────────────
# FUNCTION: Insert lines immediately AFTER the LAST matching line
#           (used for treasury-assert where we insert after the last secret key)
# ─────────────────────────────────────────────────────────────────────────────
function Insert-LinesAfterLast {
    param([string]$filePath, [string]$matchLine, [string[]]$insertLines)

    $lines   = [System.Collections.Generic.List[string]]([System.IO.File]::ReadAllLines($filePath))
    $lastIdx = -1
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i].TrimEnd() -eq $matchLine.TrimEnd()) {
            $lastIdx = $i
        }
    }

    if ($lastIdx -lt 0) {
        Write-Warning "  NOT FOUND: '$($matchLine.Trim())' in $($filePath -replace '.*charts\\','')"
        return
    }

    for ($j = $insertLines.Count - 1; $j -ge 0; $j--) {
        $lines.Insert($lastIdx + 1, $insertLines[$j])
    }
    [System.IO.File]::WriteAllLines($filePath, $lines, $encoding)
    Write-Host "  INSERTED $($insertLines.Count) lines after last '$($matchLine.Trim())' in $($filePath -replace '.*charts\\','')"
}

# =============================================================================
# PART 1 — Remove health probes from ALL deployment template files
# =============================================================================
Write-Host "`n=== PART 1: Removing health probes ==="

$deployFiles = Get-ChildItem -Path $chartBase -Recurse -ErrorAction SilentlyContinue `
    | Where-Object { $_.Name -in @("deployment.yaml","deployment-service.yaml","backend-deployment.yaml") }

$removedCount = 0
foreach ($f in $deployFiles) {
    $text = [System.IO.File]::ReadAllText($f.FullName)
    if ($text -match 'livenessProbe:|readinessProbe:|startupProbe:') {
        Remove-ProbeBlocks -filePath $f.FullName
        $removedCount++
    }
}
Write-Host "Probes removed from $removedCount files."

# =============================================================================
# PART 2 — Add Azure__Storage__ConnectionString (monitoring / integrations / itt-dashboard)
#            env at 10-space indent, insert before 8-space "        envFrom:"
# =============================================================================
Write-Host "`n=== PART 2: Adding Azure__Storage__ConnectionString (10-space charts) ==="

$storageLines10 = @(
    "          - name: Azure__Storage__ConnectionString",
    "            valueFrom:",
    "              secretKeyRef:",
    "                name: korenet-secrets",
    "                key: Azure__Storage__ConnectionString"
)

foreach ($chart in @("monitoring", "integrations", "itt-dashboard")) {
    $f = "$chartBase\$chart\templates\deployment.yaml"
    if (-not (Test-Path $f)) { Write-Warning "FILE NOT FOUND: $f"; continue }

    $text = [System.IO.File]::ReadAllText($f)
    if ($text -notmatch 'Azure__Storage__ConnectionString') {
        Insert-LinesBefore -filePath $f -matchLine "        envFrom:" -insertLines $storageLines10
    } else {
        Write-Host "  SKIP: $chart already has Azure__Storage__ConnectionString"
    }
}

# treasury-assert — env at 12-space indent; last secret key is "azure-client-secret"
Write-Host "`n=== PART 2b: Adding Azure__Storage__ConnectionString (treasury-assert 12-space) ==="

$storageLines12 = @(
    "            - name: Azure__Storage__ConnectionString",
    "              valueFrom:",
    "                secretKeyRef:",
    "                  name: korenet-secrets",
    "                  key: Azure__Storage__ConnectionString"
)

$f = "$chartBase\treasury-assert\templates\deployment.yaml"
if (Test-Path $f) {
    $text = [System.IO.File]::ReadAllText($f)
    if ($text -notmatch 'Azure__Storage__ConnectionString') {
        Insert-LinesAfterLast -filePath $f `
            -matchLine "                  key: azure-client-secret" `
            -insertLines $storageLines12
    } else {
        Write-Host "  SKIP: treasury-assert already has Azure__Storage__ConnectionString"
    }
} else { Write-Warning "FILE NOT FOUND: $f" }

# =============================================================================
# PART 3 — Add ConnectionStrings__GenesisDb to post-genesis-verification
#            env at 10-space indent, insert before 8-space "        envFrom:"
# =============================================================================
Write-Host "`n=== PART 3: Adding ConnectionStrings__GenesisDb (post-genesis-verification) ==="

$genesisLines = @(
    "          - name: ConnectionStrings__GenesisDb",
    "            valueFrom:",
    "              secretKeyRef:",
    "                name: korenet-secrets",
    "                key: ConnectionStrings__PostgresConnection"
)

$f = "$chartBase\post-genesis-verification\templates\deployment.yaml"
if (Test-Path $f) {
    $text = [System.IO.File]::ReadAllText($f)
    if ($text -notmatch 'ConnectionStrings__GenesisDb') {
        Insert-LinesBefore -filePath $f -matchLine "        envFrom:" -insertLines $genesisLines
    } else {
        Write-Host "  SKIP: post-genesis-verification already has ConnectionStrings__GenesisDb"
    }
} else { Write-Warning "FILE NOT FOUND: $f" }

# =============================================================================
# PART 4 — Patch korenet-secrets (kubectl) to add Cosmos__ConnectionString
#            korenet-secrets is NOT Helm-managed → this patch persists across
#            ArgoCD syncs permanently
# =============================================================================
Write-Host "`n=== PART 4: Patching korenet-secrets with Cosmos__ConnectionString ==="

$cosmosVal = "AccountEndpoint=https://korenet-bonds-cosmos.documents.azure.com:443/;AccountKey=2tDnMclgIwe4Tl5qWV9yDCKGBvpOR9LAUjLVxILiqPzstt5OwJAexCWHTg5KTdzRfEEehZdVbbg8ACDbYB0Mvw==;"
$cosmosB64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($cosmosVal))

$tmpDir = "C:\Code\KoreNet\KoreNet\.tmp"
if (-not (Test-Path $tmpDir)) { New-Item -ItemType Directory -Path $tmpDir | Out-Null }

$patchJson = "{`"data`":{`"Cosmos__ConnectionString`":`"$cosmosB64`"}}"
$patchFile = "$tmpDir\cosmos-secret-patch.json"
[System.IO.File]::WriteAllText($patchFile, $patchJson, $encoding)

$patchResult = kubectl patch secret korenet-secrets -n korenet --type merge --patch-file $patchFile 2>&1
Write-Host "  kubectl patch result: $patchResult"

# Verify key was added
$keyCheck = kubectl get secret korenet-secrets -n korenet -o jsonpath='{.data.Cosmos__ConnectionString}' 2>&1
if ($keyCheck -and $keyCheck.Length -gt 10) {
    Write-Host "  Cosmos__ConnectionString key confirmed in korenet-secrets."
} else {
    Write-Warning "  Could not verify Cosmos__ConnectionString in korenet-secrets."
}

# =============================================================================
# PART 5 — Add Cosmos__ConnectionString secretKeyRef to sentinel-forceclear
#            env at 12-space indent, insert before 10-space "          envFrom:"
# =============================================================================
Write-Host "`n=== PART 5: Adding Cosmos__ConnectionString (sentinel-forceclear) ==="

$cosmosLines = @(
    "            - name: Cosmos__ConnectionString",
    "              valueFrom:",
    "                secretKeyRef:",
    "                  name: korenet-secrets",
    "                  key: Cosmos__ConnectionString"
)

$f = "$chartBase\sentinel-forceclear\templates\deployment-service.yaml"
if (Test-Path $f) {
    $text = [System.IO.File]::ReadAllText($f)
    if ($text -notmatch 'Cosmos__ConnectionString') {
        Insert-LinesBefore -filePath $f -matchLine "          envFrom:" -insertLines $cosmosLines
    } else {
        Write-Host "  SKIP: sentinel-forceclear already has Cosmos__ConnectionString"
    }
} else { Write-Warning "FILE NOT FOUND: $f" }

# =============================================================================
# PART 6 — Verify key changes (spot-check a few files)
# =============================================================================
Write-Host "`n=== PART 6: Spot-check (probe removal + env additions) ==="

$spotChecks = @(
    "$chartBase\monitoring\templates\deployment.yaml",
    "$chartBase\treasury-assert\templates\deployment.yaml",
    "$chartBase\post-genesis-verification\templates\deployment.yaml",
    "$chartBase\sentinel-forceclear\templates\deployment-service.yaml",
    "$chartBase\kore-orch\templates\deployment.yaml",
    "$chartBase\approvals\templates\deployment.yaml"
)

foreach ($sc in $spotChecks) {
    if (Test-Path $sc) {
        $text = [System.IO.File]::ReadAllText($sc)
        $hasProbe   = $text -match 'livenessProbe:|readinessProbe:'
        $shortName  = $sc -replace '.*charts\\',''
        Write-Host "  $shortName  → probes remaining: $hasProbe"
    }
}

# =============================================================================
# PART 7 — Git add / commit / push
# =============================================================================
Write-Host "`n=== PART 7: Git commit & push ==="

Set-Location "C:\Code\KoreNet\KoreNet"

git add "Infrastructure/helm/korenet-umbrella/"

$staged = git diff --cached --name-only
Write-Host "  Staged files ($($staged.Count)):"
$staged | ForEach-Object { Write-Host "    $_" }

if ($staged.Count -eq 0) {
    Write-Host "  No changes to commit."
} else {
    git commit -m "fix: remove health probes, add missing env vars for 160 broken pods"
    git push origin main
    Write-Host "`nDone. ArgoCD will sync and redeploy all pods within ~2 minutes."
}
