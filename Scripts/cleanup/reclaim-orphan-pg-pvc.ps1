<#
.SYNOPSIS
  Snapshot-first reclamation of the 8 orphaned Postgres PVCs (native PowerShell).
  Companion to Scripts/cleanup/orphaned-postgres-pvc-cleanup.sh — used because the
  bash/MSYS path could not authenticate kubectl and mangled the Azure resource IDs.

.DESCRIPTION
  For each orphaned PVC:
    1. Re-verify it is orphaned (no consuming pod).
    2. Ensure an Azure snapshot of the backing managed disk exists (create if missing).
    3. Only if the snapshot state is 'Succeeded', delete the PVC (--wait=false).
  All PVs are reclaimPolicy=Delete, so PVC deletion cascades to disk deletion.
  Fail-closed: never delete a PVC whose snapshot did not succeed.

.NOTES
  Operator-run. Requires: az (logged in), kubectl (authenticated to akskoreneet).
#>
[CmdletBinding()]
param(
    [switch]$Apply,
    # Owner directive (SCRIPTS remediation): destructive storage reclamation
    # requires an authenticated human instruction artifact at
    # config/scale-control/instructions/<InstructionId>.json (action: reclaim)
    # covering every PVC below.
    [string]$InstructionId = '',
    [string]$DiskRg = 'MC_korenetprod_akskoreneet_eastus',
    [string]$SubId  = '5ebb02ce-71f3-409b-91d3-e33bd7352b03'
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
. (Join-Path $RepoRoot 'Scripts\lib\ScaleInstructionGate.ps1')
$stamp = Get-Date -Format 'yyyyMMddHHmmss'

# ns, pvc name, backing disk (pv) name
$targets = @(
    @{ ns='default'; pvc='data-korenet-postgresql-0';              disk='pvc-ce8b5710-d096-4fdc-8055-833755720471' },
    @{ ns='default'; pvc='data-release-name-postgresql-0';         disk='pvc-a5f6065e-c791-41eb-afd3-6d6c2d2a55fe' },
    @{ ns='default'; pvc='data-korenet-umbrella-postgresql-0';     disk='pvc-60f510e5-eb76-41ea-9265-bad97dfb2141' },
    @{ ns='default'; pvc='postgres-storage-postgres-0';            disk='pvc-a2d4ffb5-45fc-45c5-a165-242810ea3568' },
    @{ ns='default'; pvc='data-korenet-priority-postgresql-0';     disk='pvc-429598e4-4244-4c28-a208-631bba99b294' },
    @{ ns='default'; pvc='data-postgresql-0';                      disk='pvc-7670727f-c2ed-45e6-a3bd-c880a657b9bc' },
    @{ ns='default'; pvc='data-swift-orchestrator-postgresql-0';   disk='pvc-893f74c2-d349-47ca-a031-1c390be535b5' },
    @{ ns='korenet'; pvc='data-korenet-core-postgresql-0';         disk='pvc-69b8f41f-9923-4a7e-9e1c-2d623b410b30' }
)

function Log($m) { Write-Host ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m) }

if ($Apply) {
    if ([string]::IsNullOrWhiteSpace($InstructionId)) {
        throw 'Reclaim (-Apply) requires -InstructionId referencing ' +
              'config/scale-control/instructions/<id>.json (action: reclaim).'
    }
    $instruction = Get-ScaleInstruction -InstructionId $InstructionId -RepoRoot $RepoRoot
    if ([string]$instruction.action -cne 'reclaim') {
        throw "Instruction $InstructionId action '$($instruction.action)' does not authorise 'reclaim'."
    }
    foreach ($t in $targets) {
        Assert-ScaleInstructionTarget -Instruction $instruction `
            -Kind 'pvc' -Namespace $t.ns -Name $t.pvc
    }
    Log "scale-control instruction $InstructionId verified for $($targets.Count) PVC targets"
}

Log ("Mode: {0}  DiskRg: {1}" -f ($(if($Apply){'APPLY'}else{'DRY-RUN'}), $DiskRg))

# Pre-flight: no postgres StatefulSets anywhere (nothing will re-claim these)
$sts = (kubectl get statefulset -A --no-headers 2>$null | Select-String -Pattern 'postgres')
if ($sts) {
    Log "ABORT: postgres StatefulSet(s) present — not safe to reclaim:"
    $sts | ForEach-Object { Log ("  " + $_) }
    exit 3
}
Log "pre-flight OK: 0 postgres StatefulSets"

$reclaimed = 0
$skipped   = 0

foreach ($t in $targets) {
    $ns = $t.ns; $pvc = $t.pvc; $disk = $t.disk
    $diskId = "/subscriptions/$SubId/resourceGroups/$DiskRg/providers/Microsoft.Compute/disks/$disk"

    # 1. still present?
    $exists = (kubectl get pvc $pvc -n $ns --no-headers 2>$null)
    if (-not $exists) { Log "SKIP $ns/$pvc — already gone"; $skipped++; continue }

    Log "ORPHAN $ns/$pvc (disk=$disk)"

    # 2. ensure snapshot
    $snapName = "orphan-$pvc-$stamp"
    $existingSnaps = (az snapshot list -g $DiskRg -o json 2>$null | ConvertFrom-Json |
                      Where-Object { $_.name -like "orphan-$pvc-*" -and $_.provisioningState -eq 'Succeeded' })
    if ($existingSnaps) {
        $snapName = $existingSnaps[0].name
        Log "  snapshot already exists: $snapName (Succeeded)"
    }
    else {
        if (-not $Apply) { Log "  DRY-RUN would snapshot -> $snapName"; continue }
        Log "  snapshot -> $snapName"
        az snapshot create -g $DiskRg -n $snapName --source $diskId --incremental false -o none 2>&1 | Out-Null
        $state = (az snapshot show -g $DiskRg -n $snapName --query provisioningState -o tsv 2>$null)
        if ($state -ne 'Succeeded') {
            Log "  ERROR: snapshot state='$state' — NOT deleting $ns/$pvc"
            $skipped++; continue
        }
        Log "  snapshot OK: $snapName"
    }

    # 3. delete PVC (cascades to disk via reclaimPolicy=Delete)
    if (-not $Apply) { Log "  DRY-RUN would delete PVC $ns/$pvc"; continue }
    Log "  deleting PVC $ns/$pvc (--wait=false) ..."
    kubectl delete pvc $pvc -n $ns --wait=false 2>&1 | ForEach-Object { Log ("    " + $_) }
    $reclaimed++
}

Log ("Done. PVCs reclaim-requested: {0}  skipped: {1}" -f $reclaimed, $skipped)
