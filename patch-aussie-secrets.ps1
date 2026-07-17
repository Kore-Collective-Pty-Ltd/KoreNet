$ErrorActionPreference = "Stop"

$SA_CTX   = "akskorenet-sa-admin"
$EAST_CTX = "akskoreneet-australiaeast-admin"
$NS       = "korenet-umbrella"
$SECRET   = "korenet-secrets"

Write-Host "Fetching SA secret keys..."
$saRaw   = kubectl get secret $SECRET -n $NS --context $SA_CTX -o json 2>&1
$eastRaw = kubectl get secret $SECRET -n $NS --context $EAST_CTX -o json 2>&1

$saJson   = $saRaw   | ConvertFrom-Json
$eastJson = $eastRaw | ConvertFrom-Json

$saKeys   = $saJson.data.PSObject.Properties
$eastKeys = $eastJson.data.PSObject.Properties.Name

$missing = $saKeys | Where-Object { $eastKeys -notcontains $_.Name }

if ($missing.Count -eq 0) {
    Write-Host "No missing keys - secret is in sync."
    exit 0
}

Write-Host "Missing keys on AusEast ($($missing.Count)):"
$missing | ForEach-Object { Write-Host "  - $($_.Name)" }

# Build JSON patch with only missing keys
$patchData = [ordered]@{}
foreach ($entry in $missing) {
    $patchData[$entry.Name] = $entry.Value
}

$patchObj = [pscustomobject]@{ data = $patchData }
$patchJson = $patchObj | ConvertTo-Json -Compress -Depth 5

# Write to temp file and use --patch-file
$tmpFile = [System.IO.Path]::GetTempFileName()
Set-Content -Path $tmpFile -Value $patchJson -Encoding utf8

Write-Host ""
Write-Host "Applying patch to AusEast korenet-secrets..."
$result = kubectl patch secret $SECRET -n $NS --context $EAST_CTX --type merge `
    --patch-file $tmpFile 2>&1
Write-Host $result

Remove-Item $tmpFile -Force

Write-Host ""
Write-Host "Verifying key count after patch..."
$afterRaw   = kubectl get secret $SECRET -n $NS --context $EAST_CTX -o json 2>&1
$afterJson  = $afterRaw | ConvertFrom-Json
$afterCount = ($afterJson.data.PSObject.Properties | Measure-Object).Count
$saCount    = ($saKeys | Measure-Object).Count
Write-Host "AusEast now has $afterCount keys (SA has $saCount)"
