$SA_CTX   = "akskorenet-sa-admin"
$EAST_CTX = "akskoreneet-australiaeast-admin"
$NS       = "korenet-umbrella"
$SECRET   = "korenet-secrets"
$TMP      = "$env:TEMP\k8s-patch-$([System.Guid]::NewGuid().ToString('N')).json"

Write-Host "Fetching secrets..."
$saRaw   = kubectl get secret $SECRET -n $NS --context $SA_CTX   -o json | ConvertFrom-Json
$eastRaw = kubectl get secret $SECRET -n $NS --context $EAST_CTX -o json | ConvertFrom-Json

$eastNames = @($eastRaw.data.PSObject.Properties.Name)
$saKeys    = @($saRaw.data.PSObject.Properties)
$missing   = $saKeys | Where-Object { $eastNames -notcontains $_.Name }

Write-Host "Missing: $($missing.Count)"
foreach ($kv in $missing) { Write-Host "  Adding: $($kv.Name)" }

if ($missing.Count -eq 0) { Write-Host "Already in sync."; exit 0 }

$dataHash = [ordered]@{}
foreach ($kv in $missing) { $dataHash[$kv.Name] = $kv.Value }
$patchObj = [ordered]@{ data = $dataHash }
$patchJson = $patchObj | ConvertTo-Json -Depth 5 -Compress

Write-Host "Writing patch to $TMP"
[System.IO.File]::WriteAllText($TMP, $patchJson, [System.Text.Encoding]::UTF8)

Write-Host "Applying patch..."
kubectl patch secret $SECRET -n $NS --context $EAST_CTX --type merge --patch-file $TMP
Remove-Item $TMP -ErrorAction SilentlyContinue

$afterRaw    = kubectl get secret $SECRET -n $NS --context $EAST_CTX -o json | ConvertFrom-Json
$afterCount  = ($afterRaw.data.PSObject.Properties | Measure-Object).Count
$saCount     = $saKeys.Count
Write-Host "AusEast now has $afterCount keys (SA has $saCount)"
