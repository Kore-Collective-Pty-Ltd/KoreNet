$helmPath = "C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella"
$clusters = @(
    @{ctx="akskorenetcentral";            region="centralus"},
    @{ctx="akskorenet-uksouth";           region="uksouth"},
    @{ctx="akskoreneet-southafricanorth"; region="southafricanorth"},
    @{ctx="akskoreneet-brazilsouth";      region="brazilsouth"},
    @{ctx="akskoreneet-japaneast";        region="japaneast"},
    @{ctx="akskoreneet-canadacentral";    region="canadacentral"},
    @{ctx="akskorenet-uaenorth";          region="uaenorth"}
)

Write-Host "Bryan Fury: Deploying to 7 clusters in parallel..."

$jobs = $clusters | ForEach-Object {
    $c = $_
    Start-Job -Name "deploy-$($c.region)" -ScriptBlock {
        param($ctx, $region, $path)
        Set-Location $path
        $out = helm upgrade --install korenet-umbrella . `
            -n korenet-umbrella --create-namespace `
            -f values-prod.yaml -f "values-$region.yaml" `
            --set "korevault-module.migration.enabled=false" `
            --kube-context $ctx `
            --wait=hookOnly --timeout 10m 2>&1
        [PSCustomObject]@{
            Region   = $region
            ExitCode = $LASTEXITCODE
            Output   = ($out | Select-Object -Last 5) -join " | "
        }
    } -ArgumentList $c.ctx, $c.region, $helmPath
}

$jobs | Wait-Job -Timeout 660 | Out-Null
$results = $jobs | Receive-Job
Remove-Job -Job $jobs -Force

Write-Host ""
Write-Host "=== BRYAN FURY ROUND 2 RESULTS ==="
$results | Format-Table Region, ExitCode, Output -AutoSize -Wrap
