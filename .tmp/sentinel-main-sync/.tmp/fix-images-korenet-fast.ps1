param([int]$BatchSize = 30)
Write-Host "=== Fast parallel image fix for korenet namespace ==="
$livefix2 = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"
$ns = "korenet"

$deps = kubectl get deployments -n $ns -o json 2>&1 | ConvertFrom-Json
$bad = @($deps.items | Where-Object {
    $_.spec.template.spec.containers[0].image -like "*77.7.7*" -or
    $_.spec.template.spec.containers[0].image -like "*:7.7.7*"
} | ForEach-Object {
    [PSCustomObject]@{ name = $_.metadata.name; cname = $_.spec.template.spec.containers[0].name }
})
Write-Host "Found $($bad.Count) deployments to fix"

$fixed = 0; $failed = 0; $i = 0
while ($i -lt $bad.Count) {
    $end = [Math]::Min($i + $BatchSize - 1, $bad.Count - 1)
    $batchItems = $bad[$i..$end]
    $i += $BatchSize
    $jobs = @()
    foreach ($item in $batchItems) {
        $n = $item.name; $cn = $item.cname; $img = $livefix2; $nsLocal = $ns
        $jobs += Start-Job -ScriptBlock {
            param($dn, $nn, $c, $iv)
            $r = kubectl set image "deployment/$dn" -n $nn ($c + "=" + $iv) 2>&1
            return @{ name = $dn; result = ([string]$r); exit = $LASTEXITCODE }
        } -ArgumentList $n, $nsLocal, $cn, $img
    }
    $results = $jobs | Wait-Job | Receive-Job; $jobs | Remove-Job
    foreach ($res in $results) {
        if ($res.exit -eq 0) { Write-Host "FIXED: $($res.name)"; $fixed++ }
        else { Write-Host "FAILED: $($res.name) => $($res.result)"; $failed++ }
    }
    Write-Host "[Batch done] Fixed=$fixed Failed=$failed ($([Math]::Min($i, $bad.Count))/$($bad.Count))"
}
Write-Host "=== Done === Fixed: $fixed | Failed: $failed"
