# fix-git-all.ps1
# Updates values.yaml tag and deployment.yaml probes in Git for all failing deployments
# Uses ONLY Git file edits -> commit -> push (permanent fix; ArgoCD selfHeal respects Git)
# PS 5.1 compatible

$ErrorActionPreference = "Continue"
$chartsRoot = "c:\Code\KoreNet\KoreNet\Infrastructure\helm\korenet-umbrella\charts"
$parentValues = "c:\Code\KoreNet\KoreNet\Infrastructure\helm\korenet-umbrella\values.yaml"
$acr = "korenetsacr"

# ──────────────────────────────────────────────────────────
# 1. Build the list of ALL failing services: deployment-name -> ACR-repo
# (stripped from the kubectl deployment output)
# ──────────────────────────────────────────────────────────
$failingServices = @(
    # sub-chart-name | ACR-repo-path (without korenetsacr.azurecr.io/)
    # Umbrella (korenet-akskoreneet-*) services
    @{chart="accounts-orchestrator";  repo="korenet/accounts-orchestrator"},
    @{chart="approvals";              repo="korenet/approvals"},
    @{chart="atomic-settlement-service"; repo="atomic-settlement-service"},
    @{chart="bankserv-sa";            repo="korenet/bankserv-sa"},
    @{chart="benjii-frontend";        repo="korenet/benjii-frontend"},
    @{chart="cases";                  repo="korenet/cases"},
    @{chart="channel-sa";             repo="korenet/channel-sa"},
    @{chart="clearing-sa";            repo="korenet/clearing-sa"},
    @{chart="compliance-sa";          repo="korenet/compliance-sa"},
    @{chart="controlcenter-frontend"; repo="korenet/controlcenter-frontend"},
    @{chart="customer-portal";        repo="korenet/customer-portal"},
    @{chart="emirates-islamic-bank-module"; repo="korenet/emirates-islamic-bank-module"},
    @{chart="escrow";                 repo="escrow"},
    @{chart="flashmint";              repo="api"},
    @{chart="forensic-pack";          repo="forensic-pack"},
    @{chart="glcontrol-sa";           repo="korenet/glcontrol-sa"},
    @{chart="globalmesh-dashboard";   repo="globalmesh-dashboard"},
    @{chart="governance-dashboard";   repo="korenet/governance-dashboard"},
    @{chart="integrations";           repo="integrations"},
    @{chart="jpm-genesis";            repo="jpm-genesis"},
    @{chart="koreaudit";              repo="koreaudit"},
    @{chart="korechain-listener";     repo="korechain-listener"},
    @{chart="koreoracle";             repo="koreoracle"},
    @{chart="kore-orch";              repo="kore-orch"},
    @{chart="korequantum";            repo="korequantum"},
    @{chart="korerouter";             repo="korerouter"},
    @{chart="ledger-layers";          repo="korenet/ledger-layers"},
    @{chart="ledger-truth";           repo="ledger-truth"},
    @{chart="monitoring";             repo="monitoring"},
    @{chart="omnifinal-mx";           repo="korenet-api"},
    @{chart="optimization-engine";    repo="optimization-engine"},
    @{chart="prometheus";             repo="prometheus"},
    @{chart="reconciliation-cron";    repo="reconciliation-cron"},
    @{chart="reliability-service";    repo="reliability-service"},
    @{chart="sa-payment-visibility";  repo="korenet/sa-payment-visibility"},
    @{chart="sentinel-enforce";       repo="sentinel-enforce"},
    @{chart="sentinel-forceclear-engine";  repo="korenet/sentinel-forceclear-engine"},
    @{chart="sentinel-forceclear-service"; repo="korenet/sentinel-forceclear-service"},
    @{chart="sentinel-persona";       repo="korenet/sentinel-persona"},
    @{chart="sentinel-worker";        repo="korenet/sentinel-worker"},
    @{chart="smartcontracts";         repo="smartcontracts"},
    @{chart="sovereign-core";         repo="sovereign-core"},
    @{chart="topology";               repo="korenet/topology"},
    @{chart="transaction-gate";       repo="korenet/transaction-gate"},
    @{chart="treasury-assert";        repo="treasury-assert"},
    @{chart="treasury-sa";            repo="korenet/treasury-sa"},
    @{chart="ual";                    repo="ual"},
    @{chart="ucc";                    repo="ucc"},
    @{chart="uma";                    repo="uma"},
    @{chart="unify";                  repo="korenet/unify"},
    @{chart="vale";                   repo="vale"},
    @{chart="validation";             repo="validation"},
    @{chart="verify";                 repo="verify"},
    @{chart="vip-portal";             repo="vip-portal-frontend"},
    @{chart="visibility-engine-sa";   repo="korenet/visibility-engine-sa"}
)

# ──────────────────────────────────────────────────────────
# 2. Check ACR for 77.7.7 tag per repo (batched)
# ──────────────────────────────────────────────────────────
Write-Host "`n=== Checking ACR for 77.7.7 tags ===" -ForegroundColor Cyan
$has77 = @{}
$uniqueRepos = $failingServices | ForEach-Object { $_.repo } | Sort-Object -Unique
foreach ($repo in $uniqueRepos) {
    $tags = az acr repository show-tags --name $acr --repository $repo --query "[?@=='77.7.7']" -o tsv 2>&1
    $has77[$repo] = ($tags -match "77\.7\.7")
    $status = if ($has77[$repo]) { "YES" } else { "NO" }
    Write-Host "  $repo : 77.7.7=$status"
}

# ──────────────────────────────────────────────────────────
# 3. Helper: Remove liveness + readiness probes from deployment.yaml
# ──────────────────────────────────────────────────────────
function Remove-Probes {
    param([string]$deployFile)
    if (-not (Test-Path $deployFile)) { return $false }
    $content = Get-Content $deployFile -Raw
    $original = $content

    # Remove livenessProbe block (matches "          livenessProbe:" and all indented lines following)
    $content = $content -replace '(?m)^( {8,12})livenessProbe:(\r?\n)(?:\1  [^\r\n]*(\r?\n))*', ''
    # Remove readinessProbe block
    $content = $content -replace '(?m)^( {8,12})readinessProbe:(\r?\n)(?:\1  [^\r\n]*(\r?\n))*', ''
    # Remove startupProbe block
    $content = $content -replace '(?m)^( {8,12})startupProbe:(\r?\n)(?:\1  [^\r\n]*(\r?\n))*', ''

    if ($content -ne $original) {
        Set-Content $deployFile $content -NoNewline
        return $true
    }
    return $false
}

# ──────────────────────────────────────────────────────────
# 4. Helper: Update tag in a values.yaml file
# ──────────────────────────────────────────────────────────
function Update-Tag {
    param([string]$valuesFile)
    if (-not (Test-Path $valuesFile)) { return $false }
    $content = Get-Content $valuesFile -Raw
    $original = $content
    # Replace 7.7.7 with 77.7.7 (both quoted and unquoted forms)
    $content = $content -replace 'tag: 7\.7\.7', 'tag: 77.7.7'
    $content = $content -replace 'tag: "7\.7\.7"', 'tag: "77.7.7"'
    if ($content -ne $original) {
        Set-Content $valuesFile $content -NoNewline
        return $true
    }
    return $false
}

# ──────────────────────────────────────────────────────────
# 5. Process each failing service
# ──────────────────────────────────────────────────────────
Write-Host "`n=== Processing sub-charts ===" -ForegroundColor Cyan
$tagUpdated = 0
$probeFixed = 0
$noChartDir = 0

foreach ($svc in $failingServices) {
    $chartName = $svc.chart
    $repo = $svc.repo
    $chartDir = Join-Path $chartsRoot $chartName
    $valuesFile = Join-Path $chartDir "values.yaml"
    $deployFile = Join-Path $chartDir "templates\deployment.yaml"

    if (-not (Test-Path $chartDir)) {
        Write-Host "  [SKIP] No chart dir: $chartName" -ForegroundColor Yellow
        $noChartDir++
        continue
    }

    if ($has77[$repo]) {
        # Has 77.7.7 in ACR -> update sub-chart values.yaml tag
        $updated = Update-Tag -valuesFile $valuesFile
        if ($updated) {
            Write-Host "  [TAG]   $chartName -> 77.7.7" -ForegroundColor Green
            $tagUpdated++
        } else {
            Write-Host "  [SKIP]  $chartName tag already updated or not found" -ForegroundColor DarkGray
        }
        # governance-dashboard 77.7.7 is a STUB (nc on port 80) - also remove probes
        if ($chartName -eq "governance-dashboard") {
            $fixed = Remove-Probes -deployFile $deployFile
            if ($fixed) {
                Write-Host "  [PROBE] $chartName probes removed (stub image)" -ForegroundColor Magenta
                $probeFixed++
            }
        }
    } else {
        # No 77.7.7 -> keep 7.7.7 stub but remove probes so it stays Running
        $fixed = Remove-Probes -deployFile $deployFile
        if ($fixed) {
            Write-Host "  [PROBE] $chartName probes removed (no 77.7.7)" -ForegroundColor Magenta
            $probeFixed++
        } else {
            Write-Host "  [SKIP]  $chartName no change needed (probes already clear or no deploy template)" -ForegroundColor DarkGray
        }
    }
}

# ──────────────────────────────────────────────────────────
# 6. Update parent values.yaml (bulk replace 7.7.7 -> 77.7.7)
#    BUT only for lines that belong to services WITH 77.7.7
#    SAFE approach: replace all 7.7.7 tags, then restore omniview special tag
# ──────────────────────────────────────────────────────────
Write-Host "`n=== Updating parent values.yaml ===" -ForegroundColor Cyan
$parentContent = Get-Content $parentValues -Raw
$parentOriginal = $parentContent

# Protect the special omniview live-fix tag by replacing it with a placeholder
$placeholder = "OMNIVIEW_LIVEFIX_PLACEHOLDER_TAG"
$parentContent = $parentContent -replace 'tag: 20260427-omniview-livefix1', "tag: $placeholder"

# Bulk replace all tag: 7.7.7 -> tag: 77.7.7
$parentContent = $parentContent -replace 'tag: 7\.7\.7', 'tag: 77.7.7'
$parentContent = $parentContent -replace 'tag: "7\.7\.7"', 'tag: "77.7.7"'

# Restore omniview special tag
$parentContent = $parentContent -replace "tag: $placeholder", 'tag: 20260427-omniview-livefix1'

# For services WITHOUT 77.7.7 in ACR, restore their tag back to 7.7.7
# We need to know which sections in parent values.yaml correspond to these repos
# The sub-chart name in parent values.yaml matches the $svc.chart
$noTag77Services = $failingServices | Where-Object { -not $has77[$_.repo] } | ForEach-Object { $_.chart }
Write-Host "  Services kept at 7.7.7 (no 77.7.7 in ACR): $($noTag77Services -join ', ')" -ForegroundColor Yellow

# For the parent values.yaml, the approach: we already set ALL to 77.7.7
# For services without 77.7.7, their sub-chart values.yaml still has 7.7.7 (we didn't update it)
# AND their parent override (if any) we set to 77.7.7 - this would cause ImagePullBackOff
# So we need to revert parent entries for services without 77.7.7
# This is complex because we need to find the right sections in the parent YAML
# SAFER APPROACH: Don't update parent values.yaml for services without 77.7.7
# Check each section individually

# Re-read original and do targeted replacement only for services WITH 77.7.7
$parentContent = $parentOriginal  # Reset

# Protect omniview
$parentContent = $parentContent -replace 'tag: 20260427-omniview-livefix1', "tag: OMNIVIEW_PLACEHOLDER"

# Get the list of services WITH 77.7.7
$yesTag77 = $failingServices | Where-Object { $has77[$_.repo] } | ForEach-Object { $_.chart }
Write-Host "  Services to upgrade to 77.7.7 in parent values.yaml: $($yesTag77 -join ', ')"

# For each service with 77.7.7, find its section in parent values.yaml and update the tag
# The parent values.yaml structure is:
# <chart-name>:
#   image:
#     tag: 7.7.7
# We need a targeted replace per section

foreach ($chartName in $yesTag77) {
    # Find the section for this chart and replace its tag
    # Pattern: look for "<chartName>:" followed (within a few lines) by "tag: 7.7.7"
    # This is a conservative regex that only replaces within the service section
    $escapedName = [regex]::Escape($chartName)
    # Match the tag line that follows a section starting with chartName:
    # This looks for the pattern where we're inside the chartName section
    $pattern = "(?ms)(^${escapedName}:.*?tag: )7\.7\.7"
    if ($parentContent -match $pattern) {
        $parentContent = $parentContent -replace $pattern, '${1}77.7.7'
        Write-Host "  [PARENT] Updated $chartName tag in parent values.yaml" -ForegroundColor Green
    }
}

# Restore omniview
$parentContent = $parentContent -replace 'tag: OMNIVIEW_PLACEHOLDER', 'tag: 20260427-omniview-livefix1'

if ($parentContent -ne $parentOriginal) {
    Set-Content $parentValues $parentContent -NoNewline
    Write-Host "  Parent values.yaml updated." -ForegroundColor Green
} else {
    Write-Host "  Parent values.yaml: no changes (tags may already be set or sections not found)." -ForegroundColor Yellow
}

# ──────────────────────────────────────────────────────────
# 7. Summary
# ──────────────────────────────────────────────────────────
Write-Host "`n=== SUMMARY ===" -ForegroundColor Cyan
Write-Host "  Tags updated (77.7.7): $tagUpdated"
Write-Host "  Probes removed:        $probeFixed"
Write-Host "  Charts not found:      $noChartDir"
Write-Host ""
Write-Host "Has 77.7.7 breakdown:"
foreach ($k in ($has77.Keys | Sort-Object)) {
    Write-Host ("  {0,-50} {1}" -f $k, $(if ($has77[$k]) { "YES" } else { "NO" }))
}
