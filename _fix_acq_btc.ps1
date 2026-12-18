$k = 'C:\Users\BryanMaiden\.kube\kubectl.exe'

function b64s([string]$s) { [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($s)) }

# --- Fix 1: Add azure-servicebus-connection-string to korenet-secrets ---
$sbConn = $env:AZURE_SERVICEBUS_CONNECTION_STRING
if ([string]::IsNullOrWhiteSpace($sbConn)) { throw 'AZURE_SERVICEBUS_CONNECTION_STRING is not set (source it from Key Vault; never hardcode)' }
$sb64 = b64s $sbConn

$patch = '{"data":{"azure-servicebus-connection-string":"' + $sb64 + '"}}'
[System.IO.File]::WriteAllText('C:\Code\KoreNet\KoreNet\_sb_patch.json', $patch)
$r = & $k patch secret korenet-secrets -n default --type merge --patch-file 'C:\Code\KoreNet\KoreNet\_sb_patch.json' 2>&1
Write-Host "[SECRET] $r"

# --- Fix 2: Patch bitcoin-node deployment to add Azure credential env vars ---
$envPatch = @'
{"spec":{"template":{"spec":{"containers":[{"name":"bitcoin-node","env":[
  {"name":"AZURE_TENANT_ID","valueFrom":{"secretKeyRef":{"name":"korenet-secrets","key":"azure-tenant-id"}}},
  {"name":"AZURE_CLIENT_ID","valueFrom":{"secretKeyRef":{"name":"korenet-secrets","key":"azure-client-id"}}},
  {"name":"AZURE_CLIENT_SECRET","valueFrom":{"secretKeyRef":{"name":"korenet-secrets","key":"azure-client-secret"}}},
  {"name":"MicrosoftGraph__TenantId","valueFrom":{"secretKeyRef":{"name":"korenet-secrets","key":"azure-tenant-id"}}},
  {"name":"MicrosoftGraph__ClientId","valueFrom":{"secretKeyRef":{"name":"korenet-secrets","key":"azure-client-id"}}},
  {"name":"MicrosoftGraph__ClientSecret","valueFrom":{"secretKeyRef":{"name":"korenet-secrets","key":"azure-client-secret"}}}
]}]}}}}
'@
[System.IO.File]::WriteAllText('C:\Code\KoreNet\KoreNet\_btc_node_env_patch.json', $envPatch)
$r2 = & $k patch deployment bitcoin-node -n default --type strategic --patch-file 'C:\Code\KoreNet\KoreNet\_btc_node_env_patch.json' 2>&1
Write-Host "[DEPLOY] $r2"

Write-Host "[DONE] Waiting 10s..."
Start-Sleep 10

# Check status of both pods
Write-Host "[STATUS]"
& $k get pods -n default 2>&1 | Select-String "acquisition-bond|bitcoin-node"
