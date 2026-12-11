#!/usr/bin/env pwsh
# Delete dead old ReplicaSets (korenetsaacr typo image) across edge clusters to
# free capacity for the new corrected-registry pods blocked in Pending.
#
# Owner directive (SCRIPTS remediation): deleting ReplicaSets is a reclaim-class
# operation with no implicit script authority. Requires -InstructionId
# referencing config/scale-control/instructions/<id>.json (action: reclaim)
# with target kind "replicaset", namespace "korenet" (name "*" allowed).
param(
    [string]$InstructionId = ''
)
$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
. (Join-Path $RepoRoot 'Scripts\lib\ScaleInstructionGate.ps1')

if ([string]::IsNullOrWhiteSpace($InstructionId)) {
    throw 'Dead-ReplicaSet reclaim requires -InstructionId referencing ' +
          'config/scale-control/instructions/<id>.json (action: reclaim, kind: replicaset).'
}
$instruction = Get-ScaleInstruction -InstructionId $InstructionId -RepoRoot $RepoRoot
if ([string]$instruction.action -cne 'reclaim') {
    throw "Instruction $InstructionId action '$($instruction.action)' does not authorise 'reclaim'."
}
Assert-ScaleInstructionTarget -Instruction $instruction `
    -Kind 'replicaset' -Namespace 'korenet' -Name '*'

$edges = (kubectl config get-contexts -o name 2>$null) |
    Where-Object { ($_ -match '^akskoreneet-' -or $_ -match '^aks-korenet-banks-') -and $_ -notmatch '-admin$' -and $_ -ne 'akskoreneet-san-2' -and $_ -ne 'akskoreneet-eastus' }

$rows = @()
foreach ($ctx in $edges) {
    $reach = kubectl --context $ctx get ns korenet -o name 2>&1
    if ($reach -notmatch 'namespace/korenet') {
        $rows += [pscustomobject]@{ Cluster=$ctx; DeletedRS=0; Note='no-ns' }; continue
    }
    # ReplicaSets whose pod template references the dead typo registry.
    $rs = kubectl --context $ctx get rs -n korenet -o jsonpath='{range .items[*]}{.metadata.name}{"|"}{.spec.template.spec.containers[0].image}{"\n"}{end}' 2>&1
    $dead = @($rs | Where-Object { $_ -match 'korenetsaacr' } | ForEach-Object { ($_ -split '\|')[0] })
    $del = 0
    foreach ($r in $dead) {
        if ($r) { kubectl --context $ctx delete rs $r -n korenet --wait=$false 2>&1 | Out-Null; $del++ }
    }
    Write-Host "$ctx : deleted $del dead ReplicaSets"
    $rows += [pscustomobject]@{ Cluster=$ctx; DeletedRS=$del }
}
Write-Host "`n=== total dead ReplicaSets deleted: $(($rows | Measure-Object -Property DeletedRS -Sum).Sum) across $($rows.Count) clusters ==="
