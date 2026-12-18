$ErrorActionPreference = 'Continue'
Set-Location 'C:\Code\korenetnew'

Write-Output '=== sweep ALL key vaults for a Wells Fargo secret (I only checked one before) ==='
$vaults = az keyvault list --query "[].name" -o tsv 2>$null
foreach ($v in $vaults) {
    $names = az keyvault secret list --vault-name $v --query "[].name" -o tsv 2>$null
    if (-not $names) { continue }
    $hits = @($names | Where-Object { $_ -match 'WELLS|WFBIUS|WF-ACH|WF_ACH' })
    if ($hits.Count) {
        Write-Output ("  [" + $v + "]")
        $hits | ForEach-Object { Write-Output ("      " + $_) }
    }
}
Write-Output '  (no output above = no Wells Fargo secret in any vault)'

Write-Output ''
Write-Output '=== which vault does the CSI driver mount into the executor pod? ==='
kubectl --context akskoreneet -n korenet-copilot get secretproviderclass -o json 2>$null |
    ConvertFrom-Json | ForEach-Object { $_.items } |
    ForEach-Object {
        Write-Output ("  " + $_.metadata.name + "  -> vault " + $_.spec.parameters.keyvaultName)
    }
