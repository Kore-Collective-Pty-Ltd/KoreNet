$ErrorActionPreference = "Continue"
$ns = "korenet"

Write-Host "=== Getting korenet-secrets data ==="
$secretJson = kubectl get secret korenet-secrets -n $ns -o json 2>&1 | Out-String
$secret = $secretJson | ConvertFrom-Json

function Decode-Base64 {
    param([string]$b64)
    if ([string]::IsNullOrEmpty($b64)) { return "" }
    return [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($b64.Trim()))
}

$sb = Decode-Base64 $secret.data.'azure-servicebus-connection-string'
$storage = Decode-Base64 $secret.data.'storage-connection-string'
$db = Decode-Base64 $secret.data.'database-connection-string'

Write-Host "ServiceBus decoded length: $($sb.Length)"
Write-Host "Storage decoded length: $($storage.Length)"
Write-Host "DB decoded length: $($db.Length)"

if ($sb.Length -eq 0) {
    Write-Host "WARNING: ServiceBus string empty, using placeholder"
    $sb = "Endpoint=sb://korenet.servicebus.windows.net/;SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=placeholder"
}
if ($storage.Length -eq 0) {
    Write-Host "WARNING: Storage string empty, using known value"
    $storage = "DefaultEndpointsProtocol=https;EndpointSuffix=core.windows.net;AccountName=korenetsastoage;AccountKey=0cv0SLUse9gT+h3mrKJ61vOSdbVyEYUyZKzrz3ZleS9s7p8Is6n3vCWYHEkqxZ75lcl7ERPXNXG5+ASteDlkiw==;BlobEndpoint=https://korenetsastoage.blob.core.windows.net/"
}
if ($db.Length -eq 0) {
    Write-Host "WARNING: DB string empty, using known value"
    $db = "Host=korenetprog.postgres.database.azure.com;Port=5432;Database=postgres;Username=bryanadmin;Password=S!exy!@#12345;SslMode=Require;TrustServerCertificate=true"
}

Write-Host ""
Write-Host "=== Creating korenet-api-secrets ==="
kubectl delete secret korenet-api-secrets -n $ns --ignore-not-found=true 2>&1

$sbB64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($sb))
$storageB64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($storage))
$dbB64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($db))

$secretYaml = @"
apiVersion: v1
kind: Secret
metadata:
  name: korenet-api-secrets
  namespace: $ns
type: Opaque
data:
  SERVICEBUS_CONNECTION_STRING: $sbB64
  DB_CONNECTION_STRING: $dbB64
  AZURE_BLOB_CONNECTION_STRING: $storageB64
"@

$secretYaml | kubectl apply -f - 2>&1
Write-Host "korenet-api-secrets: $LASTEXITCODE"

Write-Host ""
Write-Host "=== Creating korenet-db-credentials ==="
kubectl delete secret korenet-db-credentials -n $ns --ignore-not-found=true 2>&1

$pgPass = "S!exy!@#12345"
$pgHost = "korenetprog.postgres.database.azure.com"
$pgUser = "bryanadmin"
$pgPort = "5432"
$pgDb = "postgres"
$pgConnStr = "Host=$pgHost;Port=$pgPort;Database=$pgDb;Username=$pgUser;Password=$pgPass;SslMode=Require;TrustServerCertificate=true"

$dbYaml = @"
apiVersion: v1
kind: Secret
metadata:
  name: korenet-db-credentials
  namespace: $ns
type: Opaque
data:
  POSTGRES_HOST: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($pgHost)))
  POSTGRES_PORT: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($pgPort)))
  POSTGRES_DB: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($pgDb)))
  POSTGRES_USER: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($pgUser)))
  POSTGRES_PASSWORD: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($pgPass)))
  DB_HOST: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($pgHost)))
  DB_PORT: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($pgPort)))
  DB_NAME: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($pgDb)))
  DB_USER: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($pgUser)))
  DB_PASSWORD: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($pgPass)))
  DATABASE_URL: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($pgConnStr)))
  POSTGRES_CONNECTION_STRING: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($pgConnStr)))
"@

$dbYaml | kubectl apply -f - 2>&1
Write-Host "korenet-db-credentials: $LASTEXITCODE"

Write-Host ""
Write-Host "=== Creating korebtc-federation ==="
kubectl delete secret korebtc-federation -n $ns --ignore-not-found=true 2>&1
$btcYaml = @"
apiVersion: v1
kind: Secret
metadata:
  name: korebtc-federation
  namespace: $ns
type: Opaque
data:
  pubkeys: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes("02000000000000000000000000000000000000000000000000000000000000000000")))
  threshold: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes("1")))
"@
$btcYaml | kubectl apply -f - 2>&1
Write-Host "korebtc-federation: $LASTEXITCODE"

Write-Host ""
Write-Host "=== Creating korebtc-rpc-auth ==="
kubectl delete secret korebtc-rpc-auth -n $ns --ignore-not-found=true 2>&1
$rpcYaml = @"
apiVersion: v1
kind: Secret
metadata:
  name: korebtc-rpc-auth
  namespace: $ns
type: Opaque
data:
  user: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes("korebtcrpc")))
  password: $([Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes("korebtcrpc123")))
"@
$rpcYaml | kubectl apply -f - 2>&1
Write-Host "korebtc-rpc-auth: $LASTEXITCODE"

Write-Host ""
Write-Host "=== Verifying created secrets ==="
kubectl get secret korenet-api-secrets korenet-db-credentials korebtc-federation korebtc-rpc-auth -n $ns 2>&1

Write-Host ""
Write-Host "=== Restarting affected deployments ==="
kubectl rollout restart deployment/korenet-akskoreneet-settlement-authority -n $ns 2>&1
Write-Host "settlement-authority restarted"

Write-Host ""
Write-Host "=== Done ==="
