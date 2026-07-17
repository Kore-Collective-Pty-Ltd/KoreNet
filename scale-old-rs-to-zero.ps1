param(
    [string]$ctx = "akskoreneet-admin",
    [string]$ns = "korenet-umbrella"
)

Write-Output "Fetching all ReplicaSets..."
$rsJson = kubectl get rs -n $ns --context $ctx -o json 2>&1 | ConvertFrom-Json
$allRS = $rsJson.items

Write-Output "Total RSes found: $($allRS.Count)"

# Group RSes by their owning Deployment
$groups = $allRS | Group-Object { ($_.metadata.ownerReferences | Where-Object { $_.kind -eq "Deployment" } | Select-Object -First 1).name }

$scaledCount = 0
$skippedCount = 0

foreach ($group in $groups) {
    $deployName = $group.Name
    if ([string]::IsNullOrEmpty($deployName)) { continue }

    # Sort RSes by creation timestamp descending — newest first
    $sorted = $group.Group | Sort-Object { [datetime]$_.metadata.creationTimestamp } -Descending

    # The newest RS is the one we want to keep
    $toScale = $sorted | Select-Object -Skip 1 | Where-Object { $_.spec.replicas -gt 0 }

    foreach ($rs in $toScale) {
        $rsName = $rs.metadata.name
        $desired = $rs.spec.replicas
        Write-Output "Scaling $rsName (deploy=$deployName, desired=$desired) -> 0"
        kubectl scale rs/$rsName -n $ns --context $ctx --replicas=0 2>&1 | Out-Null
        $scaledCount++
    }
    if (-not $toScale) { $skippedCount++ }
}

Write-Output "=DONE= Scaled $scaledCount old RSes to 0. $skippedCount deployments had only 1 RS (skipped). =END="
