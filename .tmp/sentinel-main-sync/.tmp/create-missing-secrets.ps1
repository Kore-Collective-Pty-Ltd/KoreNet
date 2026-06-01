$ErrorActionPreference = "Continue"
$ns = "korenet"

Write-Host "=== Decoding values from korenet-secrets ==="
$sbRaw = kubectl get secret korenet-secrets -n $ns -o jsonpath='{.data.azure-servicebus-connection-string}' 2>&1
$storageRaw = kubectl get secret korenet-secrets -n $ns -o jsonpath='{.data.storage-connection-string}' 2>&1
$dbRaw = kubectl get secret korenet-secrets -n $ns -o jsonpath='{.data.database-connection-string}' 2>&1
$pgRaw = kubectl get secret korenet-secrets -n $ns -o jsonpath='{.data.ConnectionStrings__PostgresConnection}' 2>&1

$sb = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($sbRaw))
$storage = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($storageRaw))
$db = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($dbRaw))
$pg = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($pgRaw))

Write-Host "ServiceBus (first 50): $($sb.Substring(0, [Math]::Min(50, $sb.Length)))"
Write-Host "Storage (first 50): $($storage.Substring(0, [Math]::Min(50, $storage.Length)))"
Write-Host "DB (first 60): $($db.Substring(0, [Math]::Min(60, $db.Length)))"

Write-Host ""
Write-Host "=== Creating korenet-api-secrets ==="
kubectl delete secret korenet-api-secrets -n $ns 2>&1 | Out-Null
kubectl create secret generic korenet-api-secrets -n $ns `
    --from-literal=SERVICEBUS_CONNECTION_STRING="$sb" `
    --from-literal=DB_CONNECTION_STRING="$db" `
    --from-literal=AZURE_BLOB_CONNECTION_STRING="$storage" 2>&1
Write-Host "korenet-api-secrets result: $LASTEXITCODE"

Write-Host ""
Write-Host "=== Creating korenet-db-credentials ==="
kubectl delete secret korenet-db-credentials -n $ns 2>&1 | Out-Null
kubectl create secret generic korenet-db-credentials -n $ns `
    --from-literal=POSTGRES_HOST="korenetprog.postgres.database.azure.com" `
    --from-literal=POSTGRES_PORT="5432" `
    --from-literal=POSTGRES_DB="postgres" `
    --from-literal=POSTGRES_USER="bryanadmin" `
    --from-literal=POSTGRES_PASSWORD="S!exy!@#12345" `
    --from-literal=DB_HOST="korenetprog.postgres.database.azure.com" `
    --from-literal=DB_PORT="5432" `
    --from-literal=DB_NAME="postgres" `
    --from-literal=DB_USER="bryanadmin" `
    --from-literal=DB_PASSWORD="S!exy!@#12345" `
    --from-literal=DATABASE_URL="$pg" `
    --from-literal=POSTGRES_CONNECTION_STRING="$db" 2>&1
Write-Host "korenet-db-credentials result: $LASTEXITCODE"

Write-Host ""
Write-Host "=== Creating korebtc-federation and korebtc-rpc-auth ==="
kubectl delete secret korebtc-federation -n $ns 2>&1 | Out-Null
kubectl create secret generic korebtc-federation -n $ns `
    --from-literal=pubkeys="02000000000000000000000000000000000000000000000000000000000000000000" `
    --from-literal=threshold="1" 2>&1
Write-Host "korebtc-federation result: $LASTEXITCODE"

kubectl delete secret korebtc-rpc-auth -n $ns 2>&1 | Out-Null
kubectl create secret generic korebtc-rpc-auth -n $ns `
    --from-literal=user="korebtcrpc" `
    --from-literal=password="korebtcrpc123" 2>&1
Write-Host "korebtc-rpc-auth result: $LASTEXITCODE"

Write-Host ""
Write-Host "=== Restarting settlement-authority to pick up new secrets ==="
kubectl rollout restart deployment/korenet-akskoreneet-settlement-authority -n $ns 2>&1
Write-Host ""
Write-Host "=== Done ==="
