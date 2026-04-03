$diagClusters = @(
    @{ctx="akskorenetcentral";            region="centralus"},
    @{ctx="akskorenet-uksouth";           region="uksouth"},
    @{ctx="akskoreneet-brazilsouth";      region="brazilsouth"},
    @{ctx="akskoreneet-japaneast";        region="japaneast"},
    @{ctx="akskoreneet-canadacentral";    region="canadacentral"},
    @{ctx="akskorenet-uaenorth";          region="uaenorth"},
    @{ctx="akskoreneet-australiaeast";    region="australiaeast"},
    @{ctx="akskorenetasia";               region="southeastasia"},
    @{ctx="akskoreneet-southafricanorth"; region="southafricanorth"},
    @{ctx="akskoreneet-northeu";          region="northeurope"}
)
$dJobs = $diagClusters | ForEach-Object {
    $c = $_
    Start-Job -ScriptBlock {
        param($ctx,$region)
        $hist = helm history korenet-umbrella -n korenet-umbrella --kube-context $ctx --max 1 2>&1
        $desc = $hist | Select-Object -Last 1
        [PSCustomObject]@{ Region=$region; History=[string]$desc }
    } -ArgumentList $c.ctx, $c.region
}
Write-Host "Waiting for parallel helm history (90s max)..."
$dJobs | Wait-Job -Timeout 90 | Out-Null
Write-Host "=== HACHIKO DEPLOYMENT REPORT ==="
$dJobs | Receive-Job | Sort-Object Region | Format-Table Region, History -AutoSize -Wrap
Remove-Job -Job $dJobs -Force
