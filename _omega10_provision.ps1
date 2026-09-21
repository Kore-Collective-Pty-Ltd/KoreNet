# Omega10 identity + KV provisioning for the 5 pending MCP intelligence servers.
# Reuses the SIE managed identity (id-omega10-sie / client-id 55159e01...) which
# already has Key Vault get access on koreconfigsa. Idempotent: skips existing.
$ErrorActionPreference = 'Continue'
$RG   = 'korenetprod'
$UAMI = 'id-omega10-sie'
$KV   = 'koreconfigsa'
$ISSUER = 'https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/'
# abbrev -> serviceaccount name (namespace default)
$svcs = [ordered]@{ cci='omega10-cci'; acm='omega10-acm'; ekg='omega10-ekg'; shi='omega10-shi'; tos='omega10-tos' }

foreach ($abbr in $svcs.Keys) {
  $sa  = $svcs[$abbr]
  $key = "$abbr-lick-key"
  $fic = "fic-omega10-$abbr"

  # 1) KV lick-key secret (random 32 bytes -> base64), create only if missing
  $exists = az keyvault secret show --vault-name $KV --name $key --query name -o tsv 2>$null
  if ([string]::IsNullOrWhiteSpace($exists)) {
    $bytes = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $val = [Convert]::ToBase64String($bytes)
    az keyvault secret set --vault-name $KV --name $key --value $val --output none 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) { Write-Host "SECRET  created $key" } else { Write-Host "SECRET  FAILED  $key" }
  } else { Write-Host "SECRET  exists  $key" }

  # 2) Federated credential on the SIE uami for this SA subject, create only if missing
  $ficExists = az identity federated-credential show --name $fic --identity-name $UAMI -g $RG --query name -o tsv 2>$null
  if ([string]::IsNullOrWhiteSpace($ficExists)) {
    az identity federated-credential create --name $fic --identity-name $UAMI -g $RG `
      --issuer $ISSUER --subject "system:serviceaccount:default:$sa" `
      --audiences 'api://AzureADTokenExchange' --output none 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) { Write-Host "FEDCRED created $fic -> default:$sa" } else { Write-Host "FEDCRED FAILED  $fic" }
  } else { Write-Host "FEDCRED exists  $fic" }
}
Write-Host "=== omega10 provisioning complete ==="
