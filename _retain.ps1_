$ErrorActionPreference = 'Continue'
Set-Location 'C:\Code\korenetnew'

# PVCs whose volumes hold sovereign chain state.
$pattern = 'besu|korechain|korebtc|bitcoin'

$pvcs = kubectl --context akskoreneet get pvc -A -o json 2>$null | ConvertFrom-Json
$targets = $pvcs.items | Where-Object { $_.metadata.name -match $pattern -and $_.spec.volumeName }

"=== chain volumes: reclaim policy before -> after ==="
foreach ($p in $targets) {
    $ns = $p.metadata.namespace
    $name = $p.metadata.name
    $vol = $p.spec.volumeName

    $before = kubectl --context akskoreneet get pv $vol -o jsonpath='{.spec.persistentVolumeReclaimPolicy}' 2>$null
    if ($before -eq 'Retain') {
        "  {0,-14} {1,-46} already Retain" -f $ns, $name
        continue
    }

    kubectl --context akskoreneet patch pv $vol -p '{\"spec\":{\"persistentVolumeReclaimPolicy\":\"Retain\"}}' *> $null
    $after = kubectl --context akskoreneet get pv $vol -o jsonpath='{.spec.persistentVolumeReclaimPolicy}' 2>$null
    $mark = if ($after -eq 'Retain') { 'OK' } else { 'FAILED' }
    "  {0,-14} {1,-46} {2} -> {3}  {4}" -f $ns, $name, $before, $after, $mark
}

""
"=== verification: any chain volume still deletable? ==="
$bad = 0
foreach ($p in $targets) {
    $pol = kubectl --context akskoreneet get pv $p.spec.volumeName -o jsonpath='{.spec.persistentVolumeReclaimPolicy}' 2>$null
    if ($pol -ne 'Retain') { $bad++; "  STILL DELETE: $($p.metadata.namespace)/$($p.metadata.name)" }
}
"  chain volumes not protected: $bad / $(($targets | Measure-Object).Count)"
