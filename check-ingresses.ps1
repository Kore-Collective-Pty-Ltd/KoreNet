# Check lingering ingresses on formerly-conflicted clusters
$checks = @(
    @{ctx="akskorenetcentral";            region="centralus";        ns="korenet"},
    @{ctx="akskorenet-uksouth";           region="uksouth";          ns="korenet-umbrella"},
    @{ctx="akskoreneet-southafricanorth"; region="southafricanorth"; ns="korenet-umbrella"}
)
$jobs = $checks | ForEach-Object {
    $c = $_
    Start-Job -ScriptBlock {
        param($ctx,$region,$ns)
        $ing = kubectl get ingress -n $ns --context $ctx 2>&1
        [PSCustomObject]@{ Region=$region; Namespace=$ns; Ingresses=[string]($ing -join " | ") }
    } -ArgumentList $c.ctx, $c.region, $c.ns
}
$jobs | Wait-Job -Timeout 30 | Out-Null
$jobs | Receive-Job | Format-Table Region, Namespace, Ingresses -AutoSize -Wrap
Remove-Job -Job $jobs -Force
