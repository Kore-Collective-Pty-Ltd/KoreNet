# Render + apply the 5 pending omega10 MCP intelligence manifests.
# Substitutes the shared workload-identity client-id (id-omega10-sie), KV name, tenant.
$ErrorActionPreference = 'Continue'
$CID = '55159e01-37be-47bb-b766-5f6470e44a92'
$KV  = 'koreconfigsa'
$TEN = 'c44685be-fd01-4433-a3b6-c46d3e11b82c'
$dirs = 'collective-intelligence','compliance-mesh','enterprise-knowledge-graph','self-healing','treasury-os'
foreach ($d in $dirs) {
  $src = "deploy/omega10/$d/k8s.yaml"
  $raw = Get-Content $src -Raw
  # substitute every *_WORKLOAD_IDENTITY_CLIENT_ID variant + KV + tenant
  $raw = [regex]::Replace($raw, '\$\{[A-Z0-9_]*WORKLOAD_IDENTITY_CLIENT_ID\}', $CID)
  $raw = $raw.Replace('${KEYVAULT_NAME}', $KV).Replace('${AZURE_TENANT_ID}', $TEN)
  $out = "$env:TEMP\omega10-$d.yaml"; Set-Content -Path $out -Value $raw -Encoding utf8
  $residual = (Select-String -Path $out -Pattern '\$\{' -AllMatches | Measure-Object).Count
  Write-Host "=== $d : residual placeholders=$residual ==="
  if ($residual -gt 0) { Select-String -Path $out -Pattern '\$\{' | ForEach-Object { '   LEFT: '+$_.Line.Trim() }; continue }
  $dr = kubectl apply -f $out --dry-run=server 2>&1
  if ($LASTEXITCODE -ne 0) { Write-Host "   DRY-RUN FAIL:"; $dr | Select-Object -Last 6 | ForEach-Object { '     '+$_ }; continue }
  kubectl apply -f $out 2>&1 | ForEach-Object { '   '+$_ }
}
Write-Host "=== omega10 apply complete ==="
