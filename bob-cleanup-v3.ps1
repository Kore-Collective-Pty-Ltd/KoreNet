$clusters = @(
    @{ctx="akskorenetcentral";            region="centralus"},
    @{ctx="akskoreneet-southafricanorth"; region="southafricanorth"},
    @{ctx="akskoreneet-canadacentral";    region="canadacentral"},
    @{ctx="akskorenet-uaenorth";          region="uaenorth"}
)

Write-Host "Bob Round 3: Deep ingress purge on 4 failing clusters..."

$jobs = $clusters | ForEach-Object {
    $c = $_
    Start-Job -Name "bob3-$($c.region)" -ScriptBlock {
        param($ctx, $region)
        $log = @()

        # 1. Force uninstall korenet-umbrella
        $r = helm uninstall korenet-umbrella -n korenet-umbrella --kube-context $ctx 2>&1
        $log += "uninstall ku: $([string]$r)"

        # 2. Delete ALL helm secrets for korenet-umbrella (handles pending-install)
        $r = kubectl delete secrets -n korenet-umbrella -l "owner=helm,name=korenet-umbrella" --context $ctx 2>&1
        $log += "del helm secrets: $([string]$r)"

        # 3. Delete ALL ingresses in korenet-umbrella namespace
        $r = kubectl delete ingress --all -n korenet-umbrella --context $ctx 2>&1
        $log += "del ingress ku-ns: $([string]$r)"

        # 4. Delete ALL ingresses in korenet namespace
        $r = kubectl delete ingress --all -n korenet --context $ctx 2>&1
        $log += "del ingress k-ns: $([string]$r)"

        # 5. Ensure korenet namespace exists
        $r = kubectl create namespace korenet --context $ctx 2>&1
        $log += "korenet ns: $([string]$r)"

        [PSCustomObject]@{
            Region = $region
            Log    = ($log -join " | ")
        }
    } -ArgumentList $c.ctx, $c.region
}

$jobs | Wait-Job -Timeout 120 | Out-Null
$results = $jobs | Receive-Job
Remove-Job -Job $jobs -Force

Write-Host ""
Write-Host "=== BOB ROUND 3 CLEANUP RESULTS ==="
$results | Format-Table Region, Log -AutoSize -Wrap
