# ============================================================
# KoreNet — Multi-Cluster Helm Deploy — 45 AKS Clusters
# 3 Confirmation Gates: Tier 1 Hub → Tier 2 Sub-Hub → Tier 3 (43 leaf clusters)
#
# Gate 1: Deploy akskoreneet (East US, Full)
# Gate 2: Deploy akskoreneet-SouithAfricaNorth (Africa, Core)
# Gate 3: Deploy all 43 Tier 3 leaf clusters (parallel, PS7+)
#
# Requirements: PowerShell 7+, helm, az CLI, kubectl
# Usage:
#   .\Infrastructure\helm\helm-deploy-multi-cluster.ps1
#   .\Infrastructure\helm\helm-deploy-multi-cluster.ps1 -DryRun
#   .\Infrastructure\helm\helm-deploy-multi-cluster.ps1 -Tier3Only -Verbose
# ============================================================

[CmdletBinding()]
param(
    [switch]$DryRun,
    [switch]$SkipPreflightChecks,
    [switch]$Tier3Only,
    [int]$Tier3Parallelism = 8,
    [string]$Subscription = "Microsoft Azure Sponsorship"
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

# ── Paths ──────────────────────────────────────────────────
$RepoRoot    = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$HelmBase    = Join-Path $RepoRoot "Infrastructure\helm"
$ChartPath   = Join-Path $HelmBase "KoreNet-umbrella"
$GlobalVals  = Join-Path $ChartPath "values.yaml"

# ── Constants ──────────────────────────────────────────────
$Release      = "korenet-umbrella"
$Namespace    = "korenet"
$HelmTimeout  = "20m"
$Version      = "7.7.7"

# ── ANSI Colours (PS7) ────────────────────────────────────
$C_RESET  = "`e[0m"
$C_BOLD   = "`e[1m"
$C_GREEN  = "`e[32m"
$C_YELLOW = "`e[33m"
$C_CYAN   = "`e[36m"
$C_RED    = "`e[31m"
$C_MAGENTA= "`e[35m"

function Write-Banner {
    param([string]$Text, [string]$Color = $C_CYAN)
    $line = "=" * 70
    Write-Host ""
    Write-Host "$Color$line$C_RESET"
    Write-Host "$C_BOLD$Color  $Text$C_RESET"
    Write-Host "$Color$line$C_RESET"
    Write-Host ""
}

function Write-Step {
    param([string]$Text, [string]$Color = $C_YELLOW)
    Write-Host "$Color[>] $Text$C_RESET"
}

function Write-Success {
    param([string]$Text)
    Write-Host "$C_GREEN[+] $Text$C_RESET"
}

function Write-Fail {
    param([string]$Text)
    Write-Host "$C_RED[x] $Text$C_RESET"
}

function Write-Info {
    param([string]$Text)
    Write-Host "$C_CYAN[i] $Text$C_RESET"
}

# ── Preflight ─────────────────────────────────────────────
function Invoke-PreflightChecks {
    Write-Banner "KORENET FLEET PREFLIGHT — v$Version"

    $required = @("helm", "az", "kubectl")
    foreach ($tool in $required) {
        if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
            throw "Required tool not found: $tool — install it and re-run."
        }
        Write-Success "$tool found: $((Get-Command $tool).Source)"
    }

    if (-not (Test-Path $ChartPath)) {
        throw "Helm chart not found at: $ChartPath"
    }
    Write-Success "Umbrella chart found: $ChartPath"

    if (-not (Test-Path $GlobalVals)) {
        throw "Global values.yaml not found at: $GlobalVals"
    }
    Write-Success "Global values.yaml found"
}

# ── Values file resolution ────────────────────────────────
function Resolve-ValuesFiles {
    param(
        [string[]]$RelativePaths  # relative to $HelmBase
    )
    $resolved = @()
    foreach ($rel in $RelativePaths) {
        $full = Join-Path $HelmBase $rel
        if (Test-Path $full) {
            $resolved += $full
        } else {
            Write-Host "$C_YELLOW[!] Values file not found (skipped): $full$C_RESET"
        }
    }
    return $resolved
}

# ── Core deploy function ──────────────────────────────────
function Invoke-HelmDeploy {
    param(
        [string]$ClusterName,
        [string]$KubeContext,
        [string]$AzureRegion,
        [string]$ResourceGroup,
        [string[]]$ValuesFiles,
        [switch]$IsDryRun
    )

    $tag = "[$ClusterName / $AzureRegion]"

    # Set kubecontext via az aks get-credentials
    Write-Step "$tag Fetching AKS credentials..."
    $credArgs = @(
        "aks", "get-credentials",
        "--resource-group", $ResourceGroup,
        "--name", $ClusterName,
        "--overwrite-existing",
        "--subscription", $Subscription
    )
    if (-not $IsDryRun) {
        az @credArgs 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Fail "$tag az aks get-credentials failed (exit $LASTEXITCODE)"
            return [PSCustomObject]@{ Cluster = $ClusterName; Status = "FAILED"; Reason = "credential-fetch-failed" }
        }
    } else {
        Write-Info "$tag [DRY-RUN] az $($credArgs -join ' ')"
    }

    # Build helm upgrade command
    $helmArgs = @(
        "upgrade", "--install", $Release, $ChartPath,
        "--namespace", $Namespace,
        "--create-namespace",
        "--timeout", $HelmTimeout,
        "--atomic",
        "--kube-context", $KubeContext,
        "--set", "global.fleetVersion=$Version",
        "--set", "global.clusterName=$ClusterName",
        "--set", "global.azureRegion=$AzureRegion"
    )

    # Always include global values.yaml first
    $helmArgs += @("-f", $GlobalVals)

    # Append per-cluster values files in order
    foreach ($vf in $ValuesFiles) {
        $helmArgs += @("-f", $vf)
    }

    if ($IsDryRun) {
        $helmArgs += "--dry-run"
    }

    Write-Step "$tag Running helm upgrade --install..."
    if ($Verbose) {
        Write-Info "$tag helm $($helmArgs -join ' ')"
    }

    $startTime = Get-Date
    helm @helmArgs 2>&1 | ForEach-Object { Write-Host "  $_" }
    $exitCode  = $LASTEXITCODE
    $elapsed   = [math]::Round(((Get-Date) - $startTime).TotalSeconds, 1)

    if ($exitCode -eq 0) {
        Write-Success "$tag Deploy complete in ${elapsed}s"
        return [PSCustomObject]@{ Cluster = $ClusterName; Status = "SUCCESS"; Elapsed = $elapsed }
    } else {
        Write-Fail "$tag Deploy FAILED (exit $exitCode, ${elapsed}s)"
        return [PSCustomObject]@{ Cluster = $ClusterName; Status = "FAILED"; Elapsed = $elapsed; Reason = "helm-exit-$exitCode" }
    }
}

# ── Confirmation gate ─────────────────────────────────────
function Invoke-ConfirmationGate {
    param(
        [int]$Gate,
        [string]$Description
    )
    Write-Banner "GATE $Gate — $Description" $C_MAGENTA
    do {
        $answer = Read-Host "  Proceed? [Y = yes / N = abort / S = skip this gate]"
    } while ($answer -notin @("Y","y","N","n","S","s"))

    switch ($answer.ToUpper()) {
        "Y" { return "proceed" }
        "N" {
            Write-Fail "Aborted at Gate $Gate."
            exit 1
        }
        "S" {
            Write-Info "Gate $Gate skipped."
            return "skip"
        }
    }
}

# ══════════════════════════════════════════════════════════
# CLUSTER DEFINITIONS
# ══════════════════════════════════════════════════════════

# ── TIER 1 ── Full Hub (East US) ──────────────────────────
$Tier1 = @(
    [PSCustomObject]@{
        ClusterName   = "akskoreneet"
        KubeContext   = "akskoreneet"
        AzureRegion   = "eastus"
        ResourceGroup = "korenetprod"
        ValuesFiles   = @(
            "KoreNet-umbrella\values-eastus.yaml",
            "prod-values-akskoreneet.yaml"
        )
    }
)

# ── TIER 2 ── Africa Sub-Hub ──────────────────────────────
# NOTE: intentional typo "SouithAfricaNorth" — DO NOT CORRECT
$Tier2 = @(
    [PSCustomObject]@{
        ClusterName   = "akskoreneet-SouithAfricaNorth"
        KubeContext   = "akskoreneet-SouithAfricaNorth"
        AzureRegion   = "southafricanorth"
        ResourceGroup = "korenetprod"
        ValuesFiles   = @(
            "KoreNet-umbrella\values-southafricanorth.yaml",
            "prod-values-southafricanorth.yaml"
        )
    }
)

# ── TIER 3A ── Strategic Near-Hub (7 clusters, maxNodes=7, profile=core) ──
$Tier3A = @(
    [PSCustomObject]@{ ClusterName = "akskoreneet-southafricawest";    AzureRegion = "southafricawest";    ResourceGroup = "korenetprod";   ValuesFiles = @("KoreNet-umbrella\values-southafricanorth.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-southafricanorth.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-kenyacentral";       AzureRegion = "kenyacentral";       ResourceGroup = "korenetprod";   ValuesFiles = @("KoreNet-umbrella\values-southafricanorth.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-southafricanorth.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-uaenorth";           AzureRegion = "uaenorth";           ResourceGroup = "korenetprod";     ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-israelcentral";      AzureRegion = "israelcentral";      ResourceGroup = "korenetprod";     ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-qatarcentral";       AzureRegion = "qatarcentral";       ResourceGroup = "korenetprod";     ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-northeurope";        AzureRegion = "northeurope";        ResourceGroup = "korenetprod";   ValuesFiles = @("KoreNet-umbrella\values-westeurope.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-westeurope.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-uksouth";            AzureRegion = "uksouth";            ResourceGroup = "korenetprod";   ValuesFiles = @("KoreNet-umbrella\values-westeurope.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-westeurope.yaml") }
)

# ── TIER 3B ── Major Global Regions (17 clusters, maxNodes=5, profile=minimal) ──
$Tier3B = @(
    [PSCustomObject]@{ ClusterName = "akskoreneet-francecentral";       AzureRegion = "francecentral";       ResourceGroup = "korenetprod";    ValuesFiles = @("KoreNet-umbrella\values-westeurope.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-westeurope.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-germanywestcentral";  AzureRegion = "germanywestcentral";  ResourceGroup = "korenetprod";    ValuesFiles = @("KoreNet-umbrella\values-westeurope.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-westeurope.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-switzerlandnorth";    AzureRegion = "switzerlandnorth";    ResourceGroup = "korenetprod";    ValuesFiles = @("KoreNet-umbrella\values-westeurope.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-westeurope.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-norwayeast";          AzureRegion = "norwayeast";          ResourceGroup = "korenetprod";    ValuesFiles = @("KoreNet-umbrella\values-westeurope.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-westeurope.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-swedencentral";       AzureRegion = "swedencentral";       ResourceGroup = "korenetprod";    ValuesFiles = @("KoreNet-umbrella\values-westeurope.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-westeurope.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-italynorth";          AzureRegion = "italynorth";          ResourceGroup = "korenetprod";    ValuesFiles = @("KoreNet-umbrella\values-westeurope.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-westeurope.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-eastus2";             AzureRegion = "eastus2";             ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-eastus2.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-eastus2.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-westus";              AzureRegion = "westus";              ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-westus.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-eastus.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-westus2";             AzureRegion = "westus2";             ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-westus.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-eastus.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-brazilsouth";         AzureRegion = "brazilsouth";         ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-canadacentral";       AzureRegion = "canadacentral";       ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-eastasia";            AzureRegion = "eastasia";            ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-southeastasia";       AzureRegion = "southeastasia";       ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-japaneast";           AzureRegion = "japaneast";           ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-australiaeast";       AzureRegion = "australiaeast";       ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-centralindia";        AzureRegion = "centralindia";        ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-koreacentral";        AzureRegion = "koreacentral";        ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
)

# ── TIER 3C ── Satellite / Outlier (19 clusters, maxNodes=3, profile=observer) ──
$Tier3C = @(
    [PSCustomObject]@{ ClusterName = "akskoreneet-polandcentral";       AzureRegion = "polandcentral";       ResourceGroup = "korenetprod";    ValuesFiles = @("KoreNet-umbrella\values-westeurope.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-westeurope.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-austriaeast";         AzureRegion = "austriaeast";         ResourceGroup = "korenetprod";    ValuesFiles = @("KoreNet-umbrella\values-westeurope.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-westeurope.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-spaincentral";        AzureRegion = "spaincentral";        ResourceGroup = "korenetprod";    ValuesFiles = @("KoreNet-umbrella\values-westeurope.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-westeurope.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-westus3";             AzureRegion = "westus3";             ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-westus.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-eastus.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-westcentralus";       AzureRegion = "westcentralus";       ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-westus.yaml","KoreNet-umbrella\values-satellite.yaml","prod-values-eastus.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-centralus";           AzureRegion = "centralus";           ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-eastus.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-southcentralus";      AzureRegion = "southcentralus";      ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-eastus.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-northcentralus";      AzureRegion = "northcentralus";      ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-eastus.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-mexicocentral";       AzureRegion = "mexicocentral";       ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-brazilsoutheast";     AzureRegion = "brazilsoutheast";     ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-canadaeast";          AzureRegion = "canadaeast";          ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-chilecentral";        AzureRegion = "chilecentral";        ResourceGroup = "korenetprod";  ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-japanwest";           AzureRegion = "japanwest";           ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-koreasouth";          AzureRegion = "koreasouth";          ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-australiasoutheast";  AzureRegion = "australiasoutheast";  ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-southindia";          AzureRegion = "southindia";          ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-westindia";           AzureRegion = "westindia";           ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-newzealandnorth";     AzureRegion = "newzealandnorth";     ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
    [PSCustomObject]@{ ClusterName = "akskoreneet-indonesiacentral";    AzureRegion = "indonesiacentral";    ResourceGroup = "korenetprod";      ValuesFiles = @("KoreNet-umbrella\values-satellite.yaml","prod-values-akskoreneet.yaml") }
)

# Propagate KubeContext = ClusterName for all Tier3 (convention)
foreach ($tier in @($Tier3A, $Tier3B, $Tier3C)) {
    foreach ($c in $tier) {
        if (-not $c.PSObject.Properties["KubeContext"]) {
            $c | Add-Member -NotePropertyName KubeContext -NotePropertyValue $c.ClusterName
        } else {
            $c.KubeContext = $c.ClusterName
        }
    }
}

$AllTier3 = @($Tier3A) + @($Tier3B) + @($Tier3C)

# Validate totals
$t1Count = $Tier1.Count
$t2Count = $Tier2.Count
$t3Count = $AllTier3.Count
$total   = $t1Count + $t2Count + $t3Count

# ══════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════

Write-Banner "KORENET FLEET DEPLOYMENT — $total CLUSTERS — v$Version"
Write-Info "Tier 1 : $t1Count cluster  (full profile)"
Write-Info "Tier 2 : $t2Count cluster  (core profile)"
Write-Info "Tier 3 : $t3Count clusters (3A/3B/3C — core/minimal/observer)"
Write-Info "Parallelism (Tier 3): $Tier3Parallelism"
if ($DryRun)    { Write-Host "$C_YELLOW  MODE: DRY-RUN — helm --dry-run will be passed$C_RESET" }
if ($Tier3Only) { Write-Host "$C_YELLOW  MODE: TIER-3-ONLY — skipping Tier 1 + Tier 2$C_RESET" }
Write-Host ""

if (-not $SkipPreflightChecks -and -not $Tier3Only) {
    Invoke-PreflightChecks
}

# Results accumulator
$Results = [System.Collections.Concurrent.ConcurrentBag[object]]::new()

# ── Helper: deploy a single cluster ──────────────────────
function Deploy-Cluster {
    param([PSCustomObject]$ClusterDef, [switch]$IsDryRun)

    $resolved = Resolve-ValuesFiles -RelativePaths $ClusterDef.ValuesFiles
    $result = Invoke-HelmDeploy `
        -ClusterName   $ClusterDef.ClusterName `
        -KubeContext   $ClusterDef.KubeContext `
        -AzureRegion   $ClusterDef.AzureRegion `
        -ResourceGroup $ClusterDef.ResourceGroup `
        -ValuesFiles   $resolved `
        -IsDryRun:$IsDryRun
    return $result
}

# ══════════════════════════════════════════════════════════
# GATE 1 — TIER 1: akskoreneet (East US, Full profile)
# ══════════════════════════════════════════════════════════
if (-not $Tier3Only) {
    $gate1 = Invoke-ConfirmationGate -Gate 1 `
        -Description "TIER 1 — akskoreneet (eastus) — Full profile — maxNodes=20"

    if ($gate1 -eq "proceed") {
        foreach ($c in $Tier1) {
            Write-Banner "DEPLOYING TIER 1: $($c.ClusterName) [$($c.AzureRegion)]" $C_GREEN
            $res = Deploy-Cluster -ClusterDef $c -IsDryRun:$DryRun
            $Results.Add($res)

            if ($res.Status -eq "FAILED") {
                Write-Fail "Tier 1 deploy failed. Aborting — fleet requires Tier 1 hub."
                $Results | Format-Table -AutoSize
                exit 2
            }
            Write-Success "Tier 1 COMPLETE: $($c.ClusterName)"
        }
    }
}

# ══════════════════════════════════════════════════════════
# GATE 2 — TIER 2: akskoreneet-SouithAfricaNorth (Core profile)
# ══════════════════════════════════════════════════════════
if (-not $Tier3Only) {
    $gate2 = Invoke-ConfirmationGate -Gate 2 `
        -Description "TIER 2 — akskoreneet-SouithAfricaNorth (southafricanorth) — Core profile — maxNodes=10"

    if ($gate2 -eq "proceed") {
        foreach ($c in $Tier2) {
            Write-Banner "DEPLOYING TIER 2: $($c.ClusterName) [$($c.AzureRegion)]" $C_GREEN
            $res = Deploy-Cluster -ClusterDef $c -IsDryRun:$DryRun
            $Results.Add($res)

            if ($res.Status -eq "FAILED") {
                Write-Fail "Tier 2 deploy failed: $($c.ClusterName)"
                Write-Host "$C_YELLOW[!] Continuing to Gate 3 is still possible — Tier 2 failure is non-fatal.$C_RESET"
                $continueAnyway = Read-Host "Continue to Gate 3 despite Tier 2 failure? [Y/N]"
                if ($continueAnyway -ne "Y" -and $continueAnyway -ne "y") {
                    Write-Fail "Aborting at user request."
                    $Results | Format-Table -AutoSize
                    exit 3
                }
            } else {
                Write-Success "Tier 2 COMPLETE: $($c.ClusterName)"
            }
        }
    }
}

# ══════════════════════════════════════════════════════════
# GATE 3 — TIER 3: All 43 leaf clusters (parallel, PS7+)
#   3A: 7  clusters — core    profile — maxNodes=7
#   3B: 17 clusters — minimal profile — maxNodes=5
#   3C: 19 clusters — observer profile— maxNodes=3
# ══════════════════════════════════════════════════════════
$gate3 = Invoke-ConfirmationGate -Gate 3 `
    -Description "TIER 3 — ALL 43 LEAF CLUSTERS (parallel, throttle=$Tier3Parallelism) — 3A(core/7) + 3B(minimal/5) + 3C(observer/3)"

if ($gate3 -eq "proceed") {
    Write-Banner "DEPLOYING TIER 3 — 43 CLUSTERS IN PARALLEL" $C_GREEN
    Write-Info "  3A: $($Tier3A.Count) clusters  |  3B: $($Tier3B.Count) clusters  |  3C: $($Tier3C.Count) clusters"
    Write-Info "  Parallelism = $Tier3Parallelism  |  Timeout per cluster = $HelmTimeout"
    Write-Host ""

    $tier3StartTime = Get-Date

    # Capture variables needed inside parallel block
    $parallelResults = $AllTier3 | ForEach-Object -Parallel {
        # Re-import functions and variables into parallel scope
        $ErrorActionPreference = "Stop"
        $RepoRoot    = $using:RepoRoot
        $HelmBase    = $using:HelmBase
        $ChartPath   = $using:ChartPath
        $GlobalVals  = $using:GlobalVals
        $Release     = $using:Release
        $Namespace   = $using:Namespace
        $HelmTimeout = $using:HelmTimeout
        $Version     = $using:Version
        $Subscription = $using:Subscription
        $DryRun      = $using:DryRun

        $c = $_

        function Write-ParallelLog {
            param([string]$Msg)
            Write-Host "[$(Get-Date -Format 'HH:mm:ss')] [$($c.ClusterName)] $Msg"
        }

        try {
            # Resolve values files
            $resolved = @()
            foreach ($rel in $c.ValuesFiles) {
                $full = Join-Path $HelmBase $rel
                if (Test-Path $full) { $resolved += $full }
                else { Write-ParallelLog "WARNING: values file not found: $full" }
            }

            # az aks get-credentials
            Write-ParallelLog "Fetching AKS credentials..."
            $credArgs = @(
                "aks", "get-credentials",
                "--resource-group", $c.ResourceGroup,
                "--name", $c.ClusterName,
                "--overwrite-existing",
                "--subscription", $Subscription
            )
            if (-not $DryRun) {
                az @credArgs 2>&1 | Out-Null
                if ($LASTEXITCODE -ne 0) {
                    return [PSCustomObject]@{ Cluster = $c.ClusterName; Status = "FAILED"; Reason = "cred-fetch" }
                }
            }

            # helm upgrade --install
            $helmArgs = @(
                "upgrade", "--install", $Release, $ChartPath,
                "--namespace", $Namespace,
                "--create-namespace",
                "--timeout", $HelmTimeout,
                "--atomic",
                "--kube-context", $c.ClusterName,
                "--set", "global.fleetVersion=$Version",
                "--set", "global.clusterName=$($c.ClusterName)",
                "--set", "global.azureRegion=$($c.AzureRegion)",
                "-f", $GlobalVals
            )
            foreach ($vf in $resolved) { $helmArgs += @("-f", $vf) }
            if ($DryRun) { $helmArgs += "--dry-run" }

            $t0 = Get-Date
            Write-ParallelLog "helm upgrade --install starting..."
            helm @helmArgs 2>&1 | ForEach-Object { Write-ParallelLog "  $_" }
            $elapsed = [math]::Round(((Get-Date) - $t0).TotalSeconds, 1)

            if ($LASTEXITCODE -eq 0) {
                Write-ParallelLog "SUCCESS in ${elapsed}s"
                return [PSCustomObject]@{ Cluster = $c.ClusterName; Region = $c.AzureRegion; Status = "SUCCESS"; Elapsed = $elapsed }
            } else {
                Write-ParallelLog "FAILED (exit $LASTEXITCODE, ${elapsed}s)"
                return [PSCustomObject]@{ Cluster = $c.ClusterName; Region = $c.AzureRegion; Status = "FAILED"; Elapsed = $elapsed; Reason = "helm-exit-$LASTEXITCODE" }
            }
        } catch {
            Write-ParallelLog "EXCEPTION: $($_.Exception.Message)"
            return [PSCustomObject]@{ Cluster = $c.ClusterName; Region = $c.AzureRegion; Status = "FAILED"; Reason = $_.Exception.Message }
        }
    } -ThrottleLimit $Tier3Parallelism

    foreach ($r in $parallelResults) { $Results.Add($r) }

    $tier3Elapsed = [math]::Round(((Get-Date) - $tier3StartTime).TotalMinutes, 2)
    Write-Info "Tier 3 batch complete in ${tier3Elapsed} minutes."
}

# ══════════════════════════════════════════════════════════
# FINAL REPORT
# ══════════════════════════════════════════════════════════
Write-Banner "DEPLOYMENT SUMMARY" $C_CYAN

$allResults  = @($Results)
$succeeded   = @($allResults | Where-Object { $_.Status -eq "SUCCESS" })
$failed      = @($allResults | Where-Object { $_.Status -eq "FAILED" })
$totalActual = $allResults.Count

Write-Host ""
Write-Host "$C_BOLD  Total processed : $totalActual / $total$C_RESET"
Write-Success "  Succeeded       : $($succeeded.Count)"
if ($failed.Count -gt 0) {
    Write-Fail   "  Failed          : $($failed.Count)"
} else {
    Write-Success "  Failed          : 0"
}
Write-Host ""

if ($allResults.Count -gt 0) {
    Write-Host "$C_BOLD  Full Results:$C_RESET"
    $allResults | Sort-Object Status, Cluster | Format-Table Cluster, Region, Status, Elapsed, Reason -AutoSize
}

if ($failed.Count -gt 0) {
    Write-Host "$C_RED$C_BOLD  Failed clusters:$C_RESET"
    $failed | ForEach-Object { Write-Fail "    $($_.Cluster) [$($_.Region)] — $($_.Reason)" }
    exit 1
}

Write-Success "All clusters deployed successfully!"
exit 0
