#Requires -Version 7.0
<#
.SYNOPSIS
    Remove duplicate ingresses in non-default namespaces that point at missing services
    when default already has a healthy ingress for the same host.

.NOTES
    Owner directive (SCRIPTS remediation): deleting an ingress removes traffic
    routing — a reclaim-class operation with no implicit script authority.
    Requires -InstructionId referencing
    config/scale-control/instructions/<id>.json (action: reclaim) with targets
    kind "ingress" covering each namespace below.
#>
param(
    [string]$InstructionId = ''
)
$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
. (Join-Path $RepoRoot 'Scripts\lib\ScaleInstructionGate.ps1')
$TargetNamespaces = @('korenet', 'korenetprod', 'korenet-umbrella', 'korenet-database')

if ([string]::IsNullOrWhiteSpace($InstructionId)) {
    throw 'Stale-ingress removal requires -InstructionId referencing ' +
          'config/scale-control/instructions/<id>.json (action: reclaim, kind: ingress).'
}
$instruction = Get-ScaleInstruction -InstructionId $InstructionId -RepoRoot $RepoRoot
if ([string]$instruction.action -cne 'reclaim') {
    throw "Instruction $InstructionId action '$($instruction.action)' does not authorise 'reclaim'."
}
foreach ($ns in $TargetNamespaces) {
    Assert-ScaleInstructionTarget -Instruction $instruction `
        -Kind 'ingress' -Namespace $ns -Name '*'
}

$ingJson = kubectl get ingress -A -o json | ConvertFrom-Json
$svcJson = kubectl get svc -A -o json | ConvertFrom-Json
$svcSet = @{}
foreach ($s in $svcJson.items) {
    $svcSet["$($s.metadata.namespace)/$($s.metadata.name)"] = $true
}

function Test-ServiceExists([string]$Ns, [string]$Name) {
    if ($svcSet["$Ns/$Name"]) { return $true }
    if ($svcSet["default/$Name"]) { return $true }
    return $false
}

# Build default host -> ingress map (only hosts with existing backend service)
$defaultHosts = @{}
foreach ($ing in $ingJson.items) {
    if ($ing.metadata.namespace -ne 'default') { continue }
    foreach ($rule in ($ing.spec.rules | Where-Object { $_ })) {
        $hostName = $rule.host
        if (-not $hostName) { continue }
        foreach ($path in ($rule.http.paths | Where-Object { $_ })) {
            $sname = $path.backend.service.name
            if ($sname -and (Test-ServiceExists 'default' $sname)) {
                $defaultHosts[$hostName] = $ing.metadata.name
            }
        }
    }
}

$toDelete = @()
foreach ($ing in $ingJson.items) {
    $ns = $ing.metadata.namespace
    if ($TargetNamespaces -notcontains $ns) { continue }
    $iname = $ing.metadata.name
    $stale = $false
    $hosts = @()
    foreach ($rule in ($ing.spec.rules | Where-Object { $_ })) {
        $hostName = $rule.host
        if (-not $hostName) { continue }
        foreach ($path in ($rule.http.paths | Where-Object { $_ })) {
            $sname = $path.backend.service.name
            if (-not $sname) { continue }
            if (-not (Test-ServiceExists $ns $sname)) {
                $stale = $true
                $hosts += $hostName
            }
        }
    }
    if (-not $stale) { continue }
    $covered = $hosts | Where-Object { $defaultHosts.ContainsKey($_) }
    if ($covered.Count -eq $hosts.Count -and $hosts.Count -gt 0) {
        $toDelete += [pscustomobject]@{ Namespace = $ns; Name = $iname; Hosts = ($hosts -join ',') }
    }
}

Write-Host "Stale ingresses safe to delete: $($toDelete.Count)" -ForegroundColor Cyan
foreach ($item in $toDelete) {
    Assert-ScaleInstructionTarget -Instruction $instruction `
        -Kind 'ingress' -Namespace $item.Namespace -Name $item.Name
    Write-Host "  DELETE $($item.Namespace)/$($item.Name) hosts=$($item.Hosts)"
    kubectl delete ingress $item.Name -n $item.Namespace --ignore-not-found
}
Write-Host "Done. Removed $($toDelete.Count) stale ingresses." -ForegroundColor Green
