# Sync unified korenet-servicebus configuration to korenet-secrets (single secret, both namespaces).
# Idempotent — safe to re-run. Does not echo connection strings.
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$SecretName = "korenet-secrets"

Write-Host "=== KoreNet unified Service Bus sync (korenet-servicebus -> $SecretName) ==="

kubectl apply -f (Join-Path $RepoRoot "Infrastructure\k8s\mcp\mcp-bus-wireup.yaml") | Out-Null

$sb = kubectl get secret $SecretName -n korenet -o jsonpath="{.data.azure-servicebus-connection-string}" 2>$null
if (-not $sb) {
    $sb = kubectl get secret $SecretName -n korenet -o jsonpath="{.data.SERVICE_BUS_CONNECTION_STRING}" 2>$null
}
if (-not $sb) {
    $sb = kubectl get secret $SecretName -n korenet -o jsonpath="{.data.servicebus-connection-string}" 2>$null
}
if (-not $sb) {
    Write-Error "$SecretName in korenet has no Service Bus connection string key"
}

# One canonical value, aliased keys for legacy env var names (same secret, no duplicate secrets)
$data = @{
    "azure-servicebus-connection-string"      = $sb.Trim()
    "SERVICE_BUS_CONNECTION_STRING"           = $sb.Trim()
    "ConnectionStrings__ServiceBus"          = $sb.Trim()
    "AZURE_SERVICEBUS_CONNECTION_STRING"     = $sb.Trim()
    "azure-servicebus-bond-connection-string" = $sb.Trim()
    "BOND_SERVICEBUS_CONNECTION_STRING"       = $sb.Trim()
}
$patchFile = Join-Path $env:TEMP "korenet-sb-patch.json"
@{ data = $data } | ConvertTo-Json -Compress | Set-Content -Path $patchFile -Encoding UTF8

foreach ($ns in @("korenet", "korenet-copilot")) {
    kubectl patch secret $SecretName -n $ns --type merge --patch-file $patchFile 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "$SecretName not found in $ns — run Consolidate-KoreNetSecrets.ps1 first"
    }
    else {
        Write-Host "Patched $SecretName in $ns (all SB keys -> korenet-servicebus)" -ForegroundColor Green
    }
}

foreach ($dep in @("mcp-eventbus", "mcp-korenet", "mcp-control-plane")) {
    kubectl rollout restart "deploy/$dep" -n korenet-copilot 2>$null | Out-Null
}
kubectl rollout restart deploy/korenet-akskoreneet-korenet-api -n korenet 2>$null | Out-Null

Write-Host "Restarted MCP + korenet-api deployments"
Write-Host "Registry: config/messaging/korenet-bus-registry.yaml"
Write-Host "Done."
