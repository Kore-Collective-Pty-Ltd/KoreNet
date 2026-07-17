#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Creates 15 new akskoreneet AKS clusters globally, scales ALL akskoreneet
  clusters to their maximum node count, and distributes the full korenet
  workload stack to every cluster.

.DESCRIPTION
  Phase 1 — Create 15 new akskoreneet clusters (30 nodes max, autoscaler on)
  Phase 2 — Scale all existing akskoreneet clusters to maximum
  Phase 3 — Get credentials for all akskoreneet clusters
  Phase 4 — Distribute all korenet namespace workloads to new clusters

.PARAMETER SkipCreate
  Skip Phase 1 (cluster creation). Use when clusters already exist.

.PARAMETER SkipScale
  Skip Phase 2 (scaling to max).

.PARAMETER SkipDeploy
  Skip Phase 4 (workload distribution).

.PARAMETER SourceContext
  kubectl context to export workloads from. Defaults to akskoreneet-westeurope.

.EXAMPLE
  ./Scripts/expand-akskoreneet-global.ps1
  ./Scripts/expand-akskoreneet-global.ps1 -SkipCreate -SkipScale
#>
param(
    [switch]$SkipCreate,
    [switch]$SkipScale,
    [switch]$SkipDeploy,
    [string]$SourceContext = "akskoreneet-westeurope"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

$RG = "korenetprod"
$ACR = "korenetsacr"
$NAMESPACE = "korenet"
$NODE_VM_SIZE = "Standard_D2s_v3"
$MIN_NODES = 1
$MAX_NODES = 30
$INITIAL_NODES = 1  # Start with 1 node (2 vCPU); minimal footprint to fit within quota. Autoscaler expands to MAX_NODES as quota is increased.

# ─────────────────────────────────────────────────────────────
# 15 new regions for akskoreneet clusters
# ─────────────────────────────────────────────────────────────
$NewClusters = @(
    @{ Name = "akskoreneet-australiaeast";     Location = "australiaeast"      },
    @{ Name = "akskoreneet-brazilsouth";       Location = "brazilsouth"        },
    @{ Name = "akskoreneet-canadacentral";     Location = "canadacentral"      },
    @{ Name = "akskoreneet-centralindia";      Location = "centralindia"       },
    @{ Name = "akskoreneet-centralus";         Location = "centralus"          },
    @{ Name = "akskoreneet-eastasia";          Location = "eastasia"           },
    @{ Name = "akskoreneet-francecentral";     Location = "francecentral"      },
    @{ Name = "akskoreneet-japaneast";         Location = "japaneast"          },
    @{ Name = "akskoreneet-koreacentral";      Location = "koreacentral"       },
    @{ Name = "akskoreneet-southeastasia";     Location = "southeastasia"      },
    @{ Name = "akskoreneet-uksouth";           Location = "uksouth"            },
    @{ Name = "akskoreneet-uaenorth";          Location = "uaenorth"           },
    @{ Name = "akskoreneet-swedencentral";     Location = "swedencentral"      },
    @{ Name = "akskoreneet-germanywestcentral"; Location = "germanywestcentral" },
    @{ Name = "akskoreneet-westus3";           Location = "westus3"            }
)

# All existing akskoreneet clusters and their max node configs
$ExistingClusters = @(
    @{ Name = "akskoreneet";                   RG = "korenetprod";                   MaxNodes = 25 },
    @{ Name = "akskoreneet-eastus";            RG = "korenetprod";                   MaxNodes = 25 },
    @{ Name = "akskoreneet-eastus2";           RG = "korenetprod-eastus2";           MaxNodes = 25 },
    @{ Name = "akskoreneet-westeurope";        RG = "korenetprod-westeurope";        MaxNodes = 30 },
    @{ Name = "akskoreneet-westus";            RG = "korenetprod-westus";            MaxNodes = 20 },
    @{ Name = "akskoreneet-northeu";           RG = "korenetprod";                   MaxNodes = 20 },
    @{ Name = "akskoreneet-southafricanorth";  RG = "korenetprod-southafricanorth";  MaxNodes = 30 },
    @{ Name = "akskoreneet-southafrica";       RG = "korenetprod-southafrica";       MaxNodes = 20 }
)

function Write-Step([string]$msg) {
    Write-Host ""
    Write-Host "══════════════════════════════════════════════" -ForegroundColor Cyan
    Write-Host "  $msg" -ForegroundColor Cyan
    Write-Host "══════════════════════════════════════════════" -ForegroundColor Cyan
}

function Write-OK([string]$msg)   { Write-Host "  ✓ $msg" -ForegroundColor Green }
function Write-WARN([string]$msg) { Write-Host "  ⚠ $msg" -ForegroundColor Yellow }
function Write-ERR([string]$msg)  { Write-Host "  ✗ $msg" -ForegroundColor Red }

# ─────────────────────────────────────────────────────────────
# PHASE 1: Create 15 new clusters
# ─────────────────────────────────────────────────────────────
if (-not $SkipCreate) {
    Write-Step "PHASE 1 — Creating 15 new akskoreneet clusters (--no-wait)"

    # Ensure resource group exists
    az group create --name $RG --location eastus --output none 2>$null
    Write-OK "Resource group '$RG' confirmed."

    foreach ($c in $NewClusters) {
        $exists = az aks show --name $c.Name --resource-group $RG --query "name" -o tsv 2>$null
        if ($exists) {
            Write-WARN "$($c.Name) already exists — skipping creation."
            continue
        }

        Write-Host "  → Creating $($c.Name) in $($c.Location)..." -ForegroundColor White
        az aks create `
            --resource-group $RG `
            --name $c.Name `
            --location $c.Location `
            --node-count $INITIAL_NODES `
            --node-vm-size $NODE_VM_SIZE `
            --enable-cluster-autoscaler `
            --min-count $MIN_NODES `
            --max-count $MAX_NODES `
            --generate-ssh-keys `
            --enable-managed-identity `
            --network-plugin azure `
            --network-policy azure `
            --tier standard `
            --no-wait `
            --output none
        if ($LASTEXITCODE -eq 0) {
            Write-OK "Queued: $($c.Name)"
        } else {
            Write-WARN "Failed to queue $($c.Name) — likely quota limit; increase quota then re-run for this region."
        }
    }

    Write-Step "Waiting for all 15 clusters to reach Succeeded state..."
    $allDone = $false
    $maxWaitMin = 30
    $waitStart = Get-Date
    while (-not $allDone) {
        $states = foreach ($c in $NewClusters) {
            $s = az aks show --name $c.Name --resource-group $RG `
                    --query "provisioningState" -o tsv 2>$null
            [PSCustomObject]@{ Name=$c.Name; State=($s ?? "Unknown") }
        }

        $pending = $states | Where-Object { $_.State -notin @("Succeeded","Failed") }
        $failed  = $states | Where-Object { $_.State -eq "Failed" }

        $states | ForEach-Object {
            $colour = switch ($_.State) {
                "Succeeded" { "Green" } "Failed" { "Red" } default { "Yellow" }
            }
            Write-Host "    $($_.Name): $($_.State)" -ForegroundColor $colour
        }

        if ($failed) { $failed | ForEach-Object { Write-ERR "$($_.Name) FAILED" } }

        if (-not $pending) { $allDone = $true; break }

        $elapsed = (Get-Date) - $waitStart
        if ($elapsed.TotalMinutes -gt $maxWaitMin) {
            Write-WARN "Timeout after ${maxWaitMin}m — continuing anyway. Check pending clusters manually."
            break
        }

        Write-Host "  ... waiting 60s ($([int]$elapsed.TotalMinutes)m/$($maxWaitMin)m elapsed)" -ForegroundColor DarkGray
        Start-Sleep -Seconds 60
    }
    Write-OK "Phase 1 complete."

    # Attach ACR to all new clusters (required separately when --no-wait was used)
    Write-Host ""
    Write-Host "  Attaching ACR '$ACR' to all new clusters..." -ForegroundColor White
    foreach ($c in $NewClusters) {
        $state = az aks show --name $c.Name --resource-group $RG --query "provisioningState" -o tsv 2>$null
        if ($state -eq "Succeeded") {
            az aks update --name $c.Name --resource-group $RG --attach-acr $ACR --output none 2>$null
            Write-OK "$($c.Name) ACR attached"
        } else {
            Write-WARN "$($c.Name) not yet Succeeded (state: $state) — ACR attach skipped; run manually later"
        }
    }
}

# ─────────────────────────────────────────────────────────────
# PHASE 2: Scale existing akskoreneet clusters to maximum
# ─────────────────────────────────────────────────────────────
if (-not $SkipScale) {
    Write-Step "PHASE 2 — Scaling all akskoreneet clusters to maximum node count"

    # Also add the 15 new clusters to the scale list
    $allScaleTargets = $ExistingClusters + ($NewClusters | ForEach-Object {
        @{ Name=$_.Name; RG=$RG; MaxNodes=$MAX_NODES }
    })
    foreach ($c in $allScaleTargets) {
        Write-Host "  → Scaling $($c.Name) to $($c.MaxNodes) nodes..." -ForegroundColor White
        try {
            # Get the nodepool name (usually agentpool or nodepool1)
            $pool = az aks nodepool list `
                        --resource-group $c.RG `
                        --cluster-name $c.Name `
                        --query "[0].name" -o tsv 2>$null
            if (-not $pool) { Write-WARN "$($c.Name): could not get nodepool — skipping."; continue }

            # Enable autoscaler if not already on; update max; then scale to max
            az aks nodepool update `
                --resource-group $c.RG `
                --cluster-name $c.Name `
                --name $pool `
                --enable-cluster-autoscaler `
                --min-count $MIN_NODES `
                --max-count $c.MaxNodes `
                --no-wait `
                --output none 2>$null

            az aks nodepool scale `
                --resource-group $c.RG `
                --cluster-name $c.Name `
                --name $pool `
                --node-count $c.MaxNodes `
                --no-wait `
                --output none 2>$null

            Write-OK "$($c.Name) — scale to $($c.MaxNodes) queued (pool: $pool)"
        } catch {
            Write-WARN "$($c.Name): scale failed — $($_.Exception.Message)"
        }
    }
    Write-OK "Phase 2 complete (scale operations queued asynchronously)."
}

# ─────────────────────────────────────────────────────────────
# PHASE 3: Get credentials for all clusters
# ─────────────────────────────────────────────────────────────
Write-Step "PHASE 3 — Fetching credentials for all akskoreneet clusters"

$allClusters = $ExistingClusters + ($NewClusters | ForEach-Object {
    @{ Name=$_.Name; RG=$RG; MaxNodes=$MAX_NODES }
})

foreach ($c in $allClusters) {
    Write-Host "  → Getting credentials: $($c.Name)..." -ForegroundColor White
    az aks get-credentials `
        --resource-group $c.RG `
        --name $c.Name `
        --overwrite-existing `
        --output none 2>$null
    if ($LASTEXITCODE -eq 0) { Write-OK $c.Name }
    else { Write-WARN "$($c.Name) - get-credentials failed (cluster may still be provisioning)" }
}

# ─────────────────────────────────────────────────────────────
# PHASE 4: Distribute korenet workloads to new clusters
# ─────────────────────────────────────────────────────────────
if (-not $SkipDeploy) {
    Write-Step "PHASE 4 — Distributing korenet workloads from $SourceContext to new clusters"

    # Export all workloads from the source cluster
    $tempDir = "$env:TEMP\korenet-manifests-$(Get-Date -Format 'yyyyMMddHHmmss')"
    New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
    Write-Host "  → Export directory: $tempDir" -ForegroundColor DarkGray

    # Export ConfigMaps (exclude system ones)
    Write-Host "  → Exporting ConfigMaps..." -ForegroundColor White
    kubectl get configmap -n $NAMESPACE --context $SourceContext -o json 2>$null |
        ConvertFrom-Json |
        ForEach-Object {
            $_.items | Where-Object {
                $_.metadata.name -notin @("kube-root-ca.crt") -and
                $_.metadata.name -notmatch "^sh\.helm\|^meta\."
            }
        } |
        ForEach-Object {
            $name = $_.metadata.name
            $_ | ConvertTo-Json -Depth 20 |
                Out-File "$tempDir\cm-$name.json" -Encoding utf8
        }

    # Export all Deployments
    Write-Host "  → Exporting Deployments..." -ForegroundColor White
    $deployments = kubectl get deployments -n $NAMESPACE --context $SourceContext -o json 2>&1 |
        ConvertFrom-Json
    $deployments.items | ForEach-Object {
        $name = $_.metadata.name
        $_ | ConvertTo-Json -Depth 20 | Out-File "$tempDir\deploy-$name.json" -Encoding utf8
    }

    # Export Services
    Write-Host "  → Exporting Services..." -ForegroundColor White
    kubectl get services -n $NAMESPACE --context $SourceContext -o json 2>$null |
        ConvertFrom-Json |
        ForEach-Object {
            $_.items | Where-Object { $_.metadata.name -ne "kubernetes" }
        } |
        ForEach-Object {
            $name = $_.metadata.name
            $_ | ConvertTo-Json -Depth 20 | Out-File "$tempDir\svc-$name.json" -Encoding utf8
        }

    # Export HorizontalPodAutoscalers
    Write-Host "  → Exporting HPAs..." -ForegroundColor White
    kubectl get hpa -n $NAMESPACE --context $SourceContext -o json 2>$null |
        ConvertFrom-Json |
        ForEach-Object { $_.items } |
        ForEach-Object {
            $name = $_.metadata.name
            $_ | ConvertTo-Json -Depth 20 | Out-File "$tempDir\hpa-$name.json" -Encoding utf8
        }

    $exportedCount = (Get-ChildItem $tempDir).Count
    Write-OK "Exported $exportedCount resources to $tempDir"

    # Strip cluster-specific metadata before applying to new clusters
    $cleanManifests = Get-ChildItem $tempDir -Filter "*.json"
    foreach ($f in $cleanManifests) {
        $obj = Get-Content $f.FullName | ConvertFrom-Json
        # Remove runtime-managed fields
        $obj.metadata.PSObject.Properties.Remove("resourceVersion")
        $obj.metadata.PSObject.Properties.Remove("uid")
        $obj.metadata.PSObject.Properties.Remove("creationTimestamp")
        $obj.metadata.PSObject.Properties.Remove("generation")
        $obj.metadata.PSObject.Properties.Remove("managedFields")
        if ($obj.metadata.annotations) {
            $obj.metadata.annotations.PSObject.Properties.Remove("kubectl.kubernetes.io/last-applied-configuration")
        }
        if ($obj.status) { $obj.PSObject.Properties.Remove("status") }
        $obj | ConvertTo-Json -Depth 20 | Out-File $f.FullName -Encoding utf8
    }

    # Apply to each new cluster
    $deployResults = @()
    foreach ($c in $NewClusters) {
        $contextName = $c.Name
        Write-Host ""
        Write-Host "  ─── Deploying to $contextName ───" -ForegroundColor Magenta

        # Check cluster is reachable
        $nodes = kubectl get nodes --context $contextName --no-headers 2>$null
        if (-not $nodes) {
            Write-WARN "${contextName}: not reachable — skipping (may still be provisioning)"
            $deployResults += [PSCustomObject]@{ Cluster=$contextName; Status="Skipped" }
            continue
        }

        # Create namespace
        kubectl create namespace $NAMESPACE --context $contextName 2>$null
        kubectl label namespace $NAMESPACE `
            environment=production `
            managed-by=korenet `
            --overwrite `
            --context $contextName 2>$null

        # Attach ACR pull secret (managed identity should handle this, but ensure imagePullSecret)
        az aks update --name $c.Name --resource-group $RG --attach-acr $ACR --output none 2>$null

        # Apply ConfigMaps first
        $applied = 0; $failed = 0
        Get-ChildItem $tempDir -Filter "cm-*.json" | ForEach-Object {
            $r = kubectl apply -f $_.FullName -n $NAMESPACE --context $contextName 2>&1
            if ($LASTEXITCODE -eq 0) { $applied++ } else { $failed++ }
        }

        # Apply Services
        Get-ChildItem $tempDir -Filter "svc-*.json" | ForEach-Object {
            $r = kubectl apply -f $_.FullName -n $NAMESPACE --context $contextName 2>&1
            if ($LASTEXITCODE -eq 0) { $applied++ } else { $failed++ }
        }

        # Apply Deployments
        Get-ChildItem $tempDir -Filter "deploy-*.json" | ForEach-Object {
            $r = kubectl apply -f $_.FullName -n $NAMESPACE --context $contextName 2>&1
            if ($LASTEXITCODE -eq 0) { $applied++ } else { $failed++ }
        }

        # Apply HPAs
        Get-ChildItem $tempDir -Filter "hpa-*.json" | ForEach-Object {
            $r = kubectl apply -f $_.FullName -n $NAMESPACE --context $contextName 2>&1
            if ($LASTEXITCODE -eq 0) { $applied++ } else { $failed++ }
        }

        $status = if ($failed -eq 0) { "OK" } elseif ($applied -gt 0) { "Partial" } else { "Failed" }
        $deployResults += [PSCustomObject]@{
            Cluster = $contextName
            Status  = $status
            Applied = $applied
            Failed  = $failed
        }
        Write-OK "$contextName — $applied applied, $failed failed"
    }

    # ── Summary ──
    Write-Step "DEPLOYMENT SUMMARY"
    $deployResults | Format-Table -AutoSize
}

# ─────────────────────────────────────────────────────────────
# PHASE 5: Scale akskoreneet (primary) cluster
# ─────────────────────────────────────────────────────────────
Write-Step "PHASE 5 — Scaling primary akskoreneet cluster to maximum (25 nodes)"
$pool = az aks nodepool list --resource-group korenetprod --cluster-name akskoreneet `
            --query "[0].name" -o tsv 2>$null
if ($pool) {
    az aks nodepool scale `
        --resource-group korenetprod `
        --cluster-name akskoreneet `
        --name $pool `
        --node-count 25 `
        --no-wait `
        --output none
    Write-OK "akskoreneet scaled to 25 nodes (pool: $pool) — queued"
}

Write-Host ""
Write-Host "════════════════════════════════════════════" -ForegroundColor Green
Write-Host "  ALL PHASES COMPLETE" -ForegroundColor Green
Write-Host "  New clusters: $($NewClusters.Count)" -ForegroundColor Green
Write-Host "  Total akskoreneet clusters: $($allClusters.Count)" -ForegroundColor Green
Write-Host "════════════════════════════════════════════" -ForegroundColor Green
Write-Host ""
Write-Host "Monitor cluster creation:" -ForegroundColor DarkGray
Write-Host '  az aks list -o json | ConvertFrom-Json | Where-Object { $_.name -match "akskoreneet" } | Select-Object name, provisioningState | Format-Table' -ForegroundColor DarkGray
Write-Host ""
Write-Host "Monitor node scaling:" -ForegroundColor DarkGray
Write-Host "  kubectl get nodes --context akskoreneet-australiaeast" -ForegroundColor DarkGray
