# Bob The Builder - Full cleanup on 7 failing clusters
# Uninstall both releases + create korenet namespace + nuke pending secrets
$clusters = @(
    @{ctx="akskorenetcentral";            region="centralus"},
    @{ctx="akskorenet-uksouth";           region="uksouth"},
    @{ctx="akskoreneet-southafricanorth"; region="southafricanorth"},
    @{ctx="akskoreneet-brazilsouth";      region="brazilsouth"},
    @{ctx="akskoreneet-japaneast";        region="japaneast"},
    @{ctx="akskoreneet-canadacentral";    region="canadacentral"},
    @{ctx="akskorenet-uaenorth";          region="uaenorth"}
)
$jobs = $clusters | ForEach-Object {
    $c = $_
    Start-Job -ScriptBlock {
        param($ctx,$region)
        $log = @()
        # 1. Uninstall korenet-umbrella (failed/pending install)
        $r1 = helm uninstall korenet-umbrella -n korenet-umbrella --kube-context $ctx 2>&1
        $log += "uninstall korenet-umbrella: $(($r1 | Select-Object -Last 1))"
        # 2. Uninstall umbrella-controlplane
        $r2 = helm uninstall umbrella-controlplane -n korenet-umbrella --kube-context $ctx 2>&1
        $log += "uninstall umbrella-controlplane: $(($r2 | Select-Object -Last 1))"
        # 3. Force-delete any lingering helm secrets in korenet-umbrella namespace
        $r3 = kubectl delete secret -n korenet-umbrella -l "owner=helm,name=korenet-umbrella" --context $ctx 2>&1
        $log += "delete ku secrets: $(($r3 | Select-Object -Last 1))"
        $r4 = kubectl delete secret -n korenet-umbrella -l "owner=helm,name=umbrella-controlplane" --context $ctx 2>&1
        $log += "delete ucp secrets: $(($r4 | Select-Object -Last 1))"
        # 4. Create korenet namespace (idempotent)
        $r5 = kubectl create namespace korenet --context $ctx 2>&1
        $log += "create korenet ns: $(($r5 | Select-Object -Last 1))"
        [PSCustomObject]@{ Region=$region; Log=($log -join " | ") }
    } -ArgumentList $c.ctx, $c.region
}
Write-Host "Bob cleaning 7 clusters in parallel..."
$jobs | Wait-Job -Timeout 120 | Out-Null
Write-Host "=== BOB CLEANUP RESULTS ==="
$jobs | Receive-Job | Sort-Object Region | Format-Table Region, Log -AutoSize -Wrap
Remove-Job -Job $jobs -Force
