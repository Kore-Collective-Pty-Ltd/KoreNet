$k = 'C:\Users\BryanMaiden\.kube\kubectl.exe'

function b64s([string]$s) { [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($s)) }

# Get existing values from secret
$blobB64 = (& $k get secret korenet-secrets -n default -o "jsonpath={.data.Azure__Storage__ConnectionString}")
$pgB64   = (& $k get secret korenet-secrets -n default -o "jsonpath={.data.ConnectionStrings__PostgresConnection}")

# Check current errors in all failing cron pods
"[CHECKING CRON POD ERRORS]" | Tee-Object -FilePath 'C:\Code\KoreNet\KoreNet\_patch_log.txt'
& $k describe pod korenet-credit-settlement-29639115-l2tdd -n default 2>&1 | Select-String "Error: couldn" | ForEach-Object { "[cs-l2tdd] $_" } | Tee-Object -FilePath 'C:\Code\KoreNet\KoreNet\_patch_log.txt' -Append
& $k describe pod korenet-ledger-monitor-29639115-g7gx4 -n default 2>&1 | Select-String "Error: couldn" | ForEach-Object { "[lm-g7gx4] $_" } | Tee-Object -FilePath 'C:\Code\KoreNet\KoreNet\_patch_log.txt' -Append

# Build patch with all currently-known missing keys:
# korenet-api: azure-tenant-id, azure-client-id, azure-client-secret, AZURE_POSTGRESQL_CONNECTION_STRING, REDIS_CONNECTION_STRING, AZURE_BLOB_CONNECTION_STRING
# pay-recon: database-connection-string, storage-connection-string
$t64  = b64s 'c44685be-fd01-4433-a3b6-c46d3e11b82c'
$c64  = b64s '806affba-91cf-427b-b5bd-2442e24b4961'
$cs64 = b64s 'UJD8Q~uqz1bH-FMb.sK-OY8jahhPmmEdei1OnamO'
$r64  = b64s 'korenet-redis.redis.cache.windows.net:6380,password=Z2qJ9gMgJq0n8jxSLqoRj7B89dVCWbvVRAzCaDduM2c=,ssl=True,abortConnect=False'

$patchJson  = '{"data":{'
$patchJson += '"azure-tenant-id":"' + $t64 + '",'
$patchJson += '"azure-client-id":"' + $c64 + '",'
$patchJson += '"azure-client-secret":"' + $cs64 + '",'
$patchJson += '"AZURE_POSTGRESQL_CONNECTION_STRING":"' + $pgB64 + '",'
$patchJson += '"REDIS_CONNECTION_STRING":"' + $r64 + '",'
$patchJson += '"AZURE_BLOB_CONNECTION_STRING":"' + $blobB64 + '",'
$patchJson += '"database-connection-string":"' + $pgB64 + '",'
$patchJson += '"storage-connection-string":"' + $blobB64 + '"'
$patchJson += '}}'

$patchFile = 'C:\Code\KoreNet\KoreNet\_secret_patch.json'
[System.IO.File]::WriteAllText($patchFile, $patchJson, [System.Text.Encoding]::UTF8)
"[INFO] Patch file written. Keys: 8. Size: $((Get-Item $patchFile).Length)" | Tee-Object -FilePath 'C:\Code\KoreNet\KoreNet\_patch_log.txt' -Append

$result = & $k patch secret korenet-secrets -n default --type merge --patch-file $patchFile 2>&1
"[RESULT] $result" | Tee-Object -FilePath 'C:\Code\KoreNet\KoreNet\_patch_log.txt' -Append

$verifyTenant = & $k get secret korenet-secrets -n default -o "jsonpath={.data.azure-tenant-id}"
if ($verifyTenant) {
    $decoded = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($verifyTenant))
    "[OK] azure-tenant-id: $decoded" | Tee-Object -FilePath 'C:\Code\KoreNet\KoreNet\_patch_log.txt' -Append
} else {
    "[FAIL] azure-tenant-id missing" | Tee-Object -FilePath 'C:\Code\KoreNet\KoreNet\_patch_log.txt' -Append
}
$totalKeys = (& $k get secret korenet-secrets -n default -o jsonpath="{.data}" | ConvertFrom-Json | Get-Member -MemberType NoteProperty).Count
"[INFO] Total keys in secret now: $totalKeys" | Tee-Object -FilePath 'C:\Code\KoreNet\KoreNet\_patch_log.txt' -Append

# Check current pod status
"[POD STATUS]" | Tee-Object -FilePath 'C:\Code\KoreNet\KoreNet\_patch_log.txt' -Append
& $k get pod korenet-api-59db855d4c-l8b2v -n default 2>&1 | Tee-Object -FilePath 'C:\Code\KoreNet\KoreNet\_patch_log.txt' -Append
