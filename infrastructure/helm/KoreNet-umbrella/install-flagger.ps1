$ErrorActionPreference = "Continue"
$logFile = "C:\Code\KoreNetFinal\KoreNet\flagger-install-results.txt"
"=== Flagger Install Started $(Get-Date) ===" | Tee-Object $logFile

$failedContexts = @(
    "akskoreneet-eastus2-admin",
    "akskoreneet-canadaeast-admin",
    "akskoreneet-brazilsouth-admin",
    "akskoreneet-israelcentral-admin",
    "akskoreneet-centralindia-admin",
    "akskoreneet-italynorth-admin",
    "akskoreneet-australiaeast-admin",
    "akskoreneet-australiacentral-admin",
    "akskoreneet-mexicocentral-admin",
    "akskoreneet-indonesiacentral-admin",
    "akskoreneet-japaneast-admin",
    "akskoreneet-northeurope-admin",
    "akskoreneet-norwayeast-admin",
    "akskoreneet-polandcentral-admin",
    "akskoreneet-newzealandnorth-admin",
    "akskoreneet-koreacentral-admin",
    "akskoreneet-spaincentral-admin",
    "akskoreneet-malaysiawest-admin",
    "akskoreneet-westcentralus-admin",
    "akskoreneet-uksouth-admin",
    "akskoreneet-westeurope-admin",
    "akskoreneet-southeastasia-admin",
    "akskorenet-sa-admin",
    "akskoreneet-westus3-admin",
    "akskoreneet-westus-admin",
    "akskoreneet-westus2-admin",
    "akskoreneet-uaenorth-admin"
)

$results = $failedContexts | ForEach-Object -Parallel {
    $ctx   = $_
    $lines = [System.Collections.Generic.List[string]]::new()
    $lines.Add("[$ctx]")

    # Install Flagger CRDs first (fast, idempotent)
    $crdOut = kubectl apply -f https://raw.githubusercontent.com/fluxcd/flagger/main/artifacts/flagger/crd.yaml --context $ctx 2>&1
    $crdRc  = $LASTEXITCODE
    if ($crdRc -ne 0) {
        $lines.Add("CRD FAILED rc=$crdRc")
        $crdOut | Select-Object -Last 5 | ForEach-Object { $lines.Add("  $_") }
        return [PSCustomObject]@{ ctx = $ctx; status = "FAIL"; lines = $lines }
    }
    $lines.Add("CRD OK")

    # Install Flagger operator via Helm (CRDs already applied above, skip to avoid conflict)
    $helmOut = helm upgrade -i flagger flagger/flagger `
        --kube-context $ctx `
        --namespace flagger-system `
        --create-namespace `
        --set meshProvider=nginx `
        --set metricsServer=http://prometheus.monitoring:9090 `
        --skip-crds `
        --wait --timeout=3m 2>&1
    $helmRc = $LASTEXITCODE
    if ($helmRc -ne 0) {
        $lines.Add("HELM FAILED rc=$helmRc")
        $helmOut | Select-Object -Last 10 | ForEach-Object { $lines.Add("  $_") }
        return [PSCustomObject]@{ ctx = $ctx; status = "FAIL"; lines = $lines }
    }
    $lines.Add("FLAGGER OK")
    return [PSCustomObject]@{ ctx = $ctx; status = "OK"; lines = $lines }
} -ThrottleLimit 10

$success = 0; $fail = 0
foreach ($r in $results) {
    $color = if ($r.status -eq "OK") { "Green" } else { "Red" }
    foreach ($line in $r.lines) {
        Write-Host $line -ForegroundColor $color
        $line | Out-File $logFile -Append
    }
    if ($r.status -eq "OK") { $success++ } else { $fail++ }
}
$summary = "=== DONE: $success OK, $fail FAILED -- $(Get-Date) ==="
Write-Host $summary -ForegroundColor ($fail -eq 0 ? "Green" : "Yellow")
$summary | Out-File $logFile -Append
