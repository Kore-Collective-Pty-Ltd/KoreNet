$ErrorActionPreference = "Continue"
$chartDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $chartDir) { $chartDir = "C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella" }
$logFile = "C:\Code\KoreNetFinal\KoreNet\batch-deploy-results.txt"
"=== Batch Helm Deploy Started $(Get-Date) ===" | Tee-Object $logFile

$clusters = @(
    @{ctx="akskoreneet-australiacentral-admin";   vals="values-australiacentral.yaml"},
    @{ctx="akskoreneet-australiaeast-admin";      vals="values-australiaeast.yaml"},
    @{ctx="akskoreneet-australiasoutheast-admin"; vals="values-australiasoutheast.yaml"},
    @{ctx="akskoreneet-brazilsouth-admin";        vals="values-brazilsouth.yaml"},
    @{ctx="akskoreneet-canadacentral-admin";      vals="values-canadacentral.yaml"},
    @{ctx="akskoreneet-canadaeast-admin";         vals="values-canadaeast.yaml"},
    @{ctx="akskoreneet-centralindia-admin";       vals="values-centralindia.yaml"},
    @{ctx="akskoreneet-centralus-admin";          vals="values-centralus.yaml"},
    @{ctx="akskoreneet-eastasia-admin";           vals="values-eastasia.yaml"},
    @{ctx="akskoreneet-eastus2-admin";            vals="values-eastus2.yaml"},
    @{ctx="akskoreneet-francecentral-admin";      vals="values-francecentral.yaml"},
    @{ctx="akskoreneet-germanywestcentral-admin"; vals="values-germanywestcentral.yaml"},
    @{ctx="akskoreneet-indonesiacentral-admin";   vals="values-indonesiacentral.yaml"},
    @{ctx="akskoreneet-israelcentral-admin";      vals="values-israelcentral.yaml"},
    @{ctx="akskoreneet-italynorth-admin";         vals="values-italynorth.yaml"},
    @{ctx="akskoreneet-japaneast-admin";          vals="values-japaneast.yaml"},
    @{ctx="akskoreneet-japanwest-admin";          vals="values-japanwest.yaml"},
    @{ctx="akskoreneet-koreacentral-admin";       vals="values-koreacentral.yaml"},
    @{ctx="akskoreneet-malaysiawest-admin";       vals="values-malaysiawest.yaml"},
    @{ctx="akskoreneet-mexicocentral-admin";      vals="values-mexicocentral.yaml"},
    @{ctx="akskoreneet-newzealandnorth-admin";    vals="values-newzealandnorth.yaml"},
    @{ctx="akskoreneet-northcentralus-admin";     vals="values-northcentralus.yaml"},
    @{ctx="akskoreneet-northeurope-admin";        vals="values-northeurope.yaml"},
    @{ctx="akskoreneet-norwayeast-admin";         vals="values-norwayeast.yaml"},
    @{ctx="akskoreneet-polandcentral-admin";      vals="values-polandcentral.yaml"},
    @{ctx="akskorenet-sa-admin";                  vals="values-southafricanorth.yaml"},
    @{ctx="akskoreneet-southcentralus-admin";     vals="values-southcentralus.yaml"},
    @{ctx="akskoreneet-southeastasia-admin";      vals="values-southeastasia.yaml"},
    @{ctx="akskoreneet-southindia-admin";         vals="values-southindia.yaml"},
    @{ctx="akskoreneet-spaincentral-admin";       vals="values-spaincentral.yaml"},
    @{ctx="akskoreneet-swedencentral-admin";      vals="values-swedencentral.yaml"},
    @{ctx="akskoreneet-uaenorth-admin";           vals="values-uaenorth.yaml"},
    @{ctx="akskoreneet-uksouth-admin";            vals="values-uksouth.yaml"},
    @{ctx="akskoreneet-ukwest-admin";             vals="values-ukwest.yaml"},
    @{ctx="akskoreneet-westcentralus-admin";      vals="values-westcentralus.yaml"},
    @{ctx="akskoreneet-westeurope-admin";         vals="values-westeurope.yaml"},
    @{ctx="akskoreneet-westus-admin";             vals="values-westus.yaml"},
    @{ctx="akskoreneet-westus2-admin";            vals="values-westus2.yaml"},
    @{ctx="akskoreneet-westus3-admin";            vals="values-westus3.yaml"}
)

# Run up to 10 clusters concurrently; each parallel runspace gets its own scope
$results = $clusters | ForEach-Object -Parallel {
    $c        = $_
    $chartDir = $using:chartDir

    $lines  = [System.Collections.Generic.List[string]]::new()
    $status = "FAIL"

    $lines.Add("[$($c.ctx)]")

    # Ensure namespace exists (ignore AlreadyExists)
    $null = kubectl create namespace korenet-umbrella --context $c.ctx 2>&1

    # All paths must be absolute — parallel runspaces do not inherit Set-Location
    $valsPath    = Join-Path $chartDir $c.vals
    $basePaths   = @(
        (Join-Path $chartDir "values.yaml"),
        (Join-Path $chartDir "values-prod.yaml"),
        (Join-Path $chartDir "values-prod-endpoints.yaml"),
        (Join-Path $chartDir "values-prod-tls.yaml"),
        $valsPath
    )

    if (-not (Test-Path $valsPath)) {
        $lines.Add("SKIP: $($c.vals) not found")
        return [PSCustomObject]@{ ctx = $c.ctx; status = "SKIP"; lines = $lines }
    }

    $tmpFile = [System.IO.Path]::GetTempFileName() + ".yaml"
    try {
        # Stdout only → tmpFile; stderr suppressed (2>$null) so no INFO lines pollute the YAML
        helm template korenet-umbrella $chartDir --namespace korenet-umbrella `
            -f $basePaths[0] -f $basePaths[1] -f $basePaths[2] `
            -f $basePaths[3] -f $basePaths[4] 2>$null |
            Out-File -Encoding utf8NoBOM $tmpFile
        $helmRc = $LASTEXITCODE

        if ($helmRc -ne 0) {
            $lines.Add("HELM TEMPLATE FAILED rc=$helmRc for $($c.ctx)")
            Get-Content $tmpFile | Select-Object -Last 10 | ForEach-Object { $lines.Add("  $_") }
            return [PSCustomObject]@{ ctx = $c.ctx; status = "FAIL"; lines = $lines }
        }

        $applyOut = kubectl apply --server-side --force-conflicts `
            --context $c.ctx -n korenet-umbrella -f $tmpFile 2>&1
        $applyRc = $LASTEXITCODE

        if ($applyRc -eq 0) {
            $lines.Add("OK $($c.ctx)")
            $applyOut | Select-String "error|Error|failed|Failed|unchanged|created|configured" |
                Select-Object -Last 5 | ForEach-Object { $lines.Add($_.Line) }
            $status = "OK"
        } else {
            $lines.Add("APPLY FAILED rc=$applyRc for $($c.ctx)")
            $applyOut | Select-String "error|Error|failed|Failed" |
                Select-Object -Last 10 | ForEach-Object { $lines.Add($_.Line) }
        }
    } finally {
        if (Test-Path $tmpFile) { Remove-Item $tmpFile -Force -ErrorAction SilentlyContinue }
    }

    return [PSCustomObject]@{ ctx = $c.ctx; status = $status; lines = $lines }

} -ThrottleLimit 10

# Collect results sequentially — write to log and screen
$success = 0; $fail = 0; $skip = 0
foreach ($r in $results) {
    $color = switch ($r.status) {
        "OK"   { "Green"  }
        "FAIL" { "Red"    }
        default { "Yellow" }
    }
    foreach ($line in $r.lines) {
        Write-Host $line -ForegroundColor $color
        $line | Out-File $logFile -Append
    }
    switch ($r.status) {
        "OK"   { $success++ }
        "FAIL" { $fail++    }
        "SKIP" { $skip++    }
    }
}

$summary = "=== DONE: $success OK, $fail FAILED, $skip SKIPPED -- $(Get-Date) ==="
Write-Host $summary -ForegroundColor ($fail -eq 0 ? "Green" : "Yellow")
$summary | Out-File $logFile -Append
