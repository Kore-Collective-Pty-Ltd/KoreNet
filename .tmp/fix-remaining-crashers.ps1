$conn = 'Host=korenetprog.postgres.database.azure.com;Port=5432;Database=postgres;Username=bryanadmin;Password=S!exy!@#12345;SslMode=Require;TrustServerCertificate=true'

# 1. Remove probes from korerouter (probes hit :80 but app listens on :8080)
Write-Host "=== Removing probes from korerouter ==="
kubectl patch deployment korenet-akskoreneet-korerouter -n korenet --type=json --patch-file=".tmp\probe-patch.json" 2>&1 | Write-Host

# 2. Fix emirates: wrong password in all direct env vars + old image
Write-Host "=== Fixing emirates env vars (wrong password) ==="
$emiratesVars = @(
    "DATABASE_CONNECTION_STRING",
    "ConnectionStrings__FabricDb",
    "ConnectionStrings__PostgresConnection",
    "ConnectionStrings__ReconcileDb",
    "ConnectionStrings__GenesisDb",
    "ConnectionStrings__DefaultConnection",
    "ConnectionStrings__SentinelDb"
)
foreach ($var in $emiratesVars) {
    Write-Host "  Patching $var ..."
    $patch = '{"spec":{"template":{"spec":{"containers":[{"name":"emirates-islamic-bank-module","env":[{"name":"' + $var + '","value":"' + $conn + '"}]}]}}}}'
    Set-Content ".tmp\emirates-env-patch.json" -Value $patch -Encoding UTF8
    kubectl patch deployment korenet-akskoreneet-emirates-islamic-bank-module -n korenet --type=strategic --patch-file=".tmp\emirates-env-patch.json" 2>&1 | Write-Host
}

# 3. Add missing POSTGRES_CONNECTION_STRING + ConnectionStrings__PostgresConnection to korenet-flashmint
Write-Host "=== Adding connection strings to korenet-flashmint ==="
$fmPatch = '{"spec":{"template":{"spec":{"containers":[{"name":"flashmint","env":[{"name":"POSTGRES_CONNECTION_STRING","value":"' + $conn + '"},{"name":"ConnectionStrings__PostgresConnection","value":"' + $conn + '"}]}]}}}}'
Set-Content ".tmp\flashmint-env-patch.json" -Value $fmPatch -Encoding UTF8
kubectl patch deployment korenet-flashmint -n korenet --type=strategic --patch-file=".tmp\flashmint-env-patch.json" 2>&1 | Write-Host

# 4. Fix itt-dashboard: remove probes (hit :80, app on :8080)
Write-Host "=== Removing probes from itt-dashboard ==="
kubectl patch deployment itt-dashboard -n korenet --type=json --patch-file=".tmp\probe-patch.json" 2>&1 | Write-Host

# Fix itt-dashboard sentinel volume mount path (/config/sentinel -> /app/config/sentinel)
Write-Host "=== Fixing itt-dashboard sentinel volume mount path ==="
$mountPatch = '{"spec":{"template":{"spec":{"containers":[{"name":"itt-dashboard","volumeMounts":[{"name":"sentinel-config","mountPath":"/app/config/sentinel","readOnly":true}]}]}}}}'
Set-Content ".tmp\itt-mount-patch.json" -Value $mountPatch -Encoding UTF8
kubectl patch deployment itt-dashboard -n korenet --type=strategic --patch-file=".tmp\itt-mount-patch.json" 2>&1 | Write-Host

# Fix itt-dashboard direct SentinelDb env var (wrong password)
Write-Host "=== Fixing itt-dashboard SentinelDb password ==="
$sentinelPatch = '{"spec":{"template":{"spec":{"containers":[{"name":"itt-dashboard","env":[{"name":"ConnectionStrings__SentinelDb","value":"' + $conn + '"}]}]}}}}'
Set-Content ".tmp\itt-env-patch.json" -Value $sentinelPatch -Encoding UTF8
kubectl patch deployment itt-dashboard -n korenet --type=strategic --patch-file=".tmp\itt-env-patch.json" 2>&1 | Write-Host

Write-Host "=== All done ==="
