$ErrorActionPreference = 'Continue'

Write-Host "Fetching deployments..."
$deployJson = kubectl get deploy -n korenet-umbrella --context akskoreneet-admin -o json 2>&1
$deployData = $deployJson | ConvertFrom-Json

Write-Host "Fetching replicasets..."
$rsJson = kubectl get rs -n korenet-umbrella --context akskoreneet-admin -o json 2>&1
$rsData = $rsJson | ConvertFrom-Json

# Build map: deployment name -> current revision
$deployRevisions = @{}
foreach ($d in $deployData.items) {
    $rev = $d.metadata.annotations.'deployment.kubernetes.io/revision'
    $deployRevisions[$d.metadata.name] = $rev
}

Write-Host "Identified $($deployRevisions.Count) deployments"

# Find old RSes: owned by a deployment, has desired > 0, revision != deployment's current revision
$toScale = @()
foreach ($rs in $rsData.items) {
    $owner = $rs.metadata.ownerReferences | Where-Object { $_.kind -eq 'Deployment' }
    if (-not $owner) { continue }
    $deployName = $owner.name
    $rsRev = $rs.metadata.annotations.'deployment.kubernetes.io/revision'
    $deployRev = $deployRevisions[$deployName]
    $desired = [int]$rs.spec.replicas
    if ($desired -gt 0 -and $rsRev -ne $deployRev) {
        $toScale += $rs.metadata.name
    }
}

Write-Host "Found $($toScale.Count) old RSes with desired > 0 that need scaling down"

$count = 0
foreach ($name in $toScale) {
    $result = kubectl scale rs $name --replicas=0 -n korenet-umbrella --context akskoreneet-admin 2>&1
    $count++
    if ($count % 20 -eq 0) { Write-Host "Scaled $count / $($toScale.Count)..." }
}

Write-Host "Done. Scaled down $count old ReplicaSets."
