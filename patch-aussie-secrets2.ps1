$SA_CTX   = "akskorenet-sa-admin"
$EAST_CTX = "akskoreneet-australiaeast-admin"
$NS       = "korenet-umbrella"
$SECRET   = "korenet-secrets"

Write-Host "Fetching SA secret..."
$saRaw   = kubectl get secret $SECRET -n $NS --context $SA_CTX -o json | ConvertFrom-Json
$eastRaw = kubectl get secret $SECRET -n $NS --context $EAST_CTX -o json | ConvertFrom-Json

$saKeys   = $saRaw.data.PSObject.Properties
$eastNames = $eastRaw.data.PSObject.Properties.Name

$missing = $saKeys | Where-Object { $_.Name -notin $eastNames }
Write-Host "Missing keys: $($missing.Count)"
$missing | ForEach-Object { Write-Host "  $($_.Name)" }

if ($missing.Count -eq 0) {
    Write-Host "Already in sync."
    exit 0
}

$patchObj = [ordered]@{ data = [ordered]@{} }
foreach ($kv in $missing) {
    $patchObj.data[$kv.Name] = $kv.Value
}
$patchJson = $patchObj | ConvertTo-Json -Depth 5 -Compress

Write-Host "Patching..."
$out = echo $patchJson | kubectl patch secret $SECRET -n $NS --context $EAST_CTX --type merge -p $patchJson
Write-Host "Result: $out"

$afterRaw   = kubectl get secret $SECRET -n $NS --context $EAST_CTX -o json | ConvertFrom-Json
$afterCount = ($afterRaw.data.PSObject.Properties | Measure-Object).Count
Write-Host "AusEast now has $afterCount keys (SA has $($saKeys | Measure-Object).Count)"
