# Hachiko Deep Diagnostic - check all releases + korenet namespace existence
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
        # All helm releases in korenet-umbrella namespace
        $releases = helm list -n korenet-umbrella --kube-context $ctx 2>&1 |
            Where-Object { $_ -notmatch "^NAME" } |
            Where-Object { $_.Trim() -ne "" } |
            ForEach-Object {
                $cols = ($_ -split '\s{2,}')
                "$($cols[0])/$($cols[4])"  # name/status
            }
        # Check korenet namespace
        $korenetNs = kubectl get namespace korenet --context $ctx 2>&1
        $hasKorenet = if ($korenetNs -match "Active") { "YES" } else { "NO" }
        [PSCustomObject]@{
            Region     = $region
            Releases   = ($releases -join ", ")
            KorenetNS  = $hasKorenet
        }
    } -ArgumentList $c.ctx, $c.region
}
Write-Host "Running deep diagnostic (90s max)..."
$jobs | Wait-Job -Timeout 90 | Out-Null
Write-Host "=== DEEP DIAGNOSTIC RESULTS ==="
$jobs | Receive-Job | Sort-Object Region | Format-Table Region, Releases, KorenetNS -AutoSize -Wrap
Remove-Job -Job $jobs -Force
