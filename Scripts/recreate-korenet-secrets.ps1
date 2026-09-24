param([string]$Context = "akskoreneet-eastus", [string]$Namespace = "korenet")

$vault = "koreconfigsa"

Write-Host "Fetching secrets from Key Vault..."

$db    = az keyvault secret show --vault-name $vault --name "FabricDb-ConnectionString" --query value -o tsv 2>&1 | Select-Object -Last 1
$jwt   = az keyvault secret show --vault-name $vault --name "JWT--SecretKey" --query value -o tsv 2>&1 | Select-Object -Last 1
$enc   = az keyvault secret show --vault-name $vault --name "Encryption-Key" --query value -o tsv 2>&1 | Select-Object -Last 1
$lick  = az keyvault secret show --vault-name $vault --name "KORE-LICK-HMAC-KEY" --query value -o tsv 2>&1 | Select-Object -Last 1
$plx   = az keyvault secret show --vault-name $vault --name "api-key-fidelity-korenet-vip" --query value -o tsv 2>&1 | Select-Object -Last 1
$rmq   = az keyvault secret show --vault-name $vault --name "rabbitmq-password" --query value -o tsv 2>&1 | Select-Object -Last 1
$redis = az keyvault secret show --vault-name $vault --name "Redis-ConnectionString" --query value -o tsv 2>&1 | Select-Object -Last 1
$blob  = az keyvault secret show --vault-name $vault --name "Azure-Blob-ConnectionString" --query value -o tsv 2>&1 | Select-Object -Last 1
$sbus  = az keyvault secret show --vault-name $vault --name "ServiceBus-ConnectionString" --query value -o tsv 2>&1 | Select-Object -Last 1
$ains  = az keyvault secret show --vault-name $vault --name "ApplicationInsights-ConnectionString" --query value -o tsv 2>&1 | Select-Object -Last 1

Write-Host "db=$($db.Length) jwt=$($jwt.Length) enc=$($enc.Length) lick=$($lick.Length) plx=$($plx.Length) rmq=$($rmq.Length) redis=$($redis.Length) blob=$($blob.Length) sbus=$($sbus.Length) ains=$($ains.Length)"

# Delete existing secrets if they exist
kubectl delete secret korenet-secrets korenet-api-secrets -n $Namespace --context $Context --ignore-not-found 2>&1 | Out-Null

# Create korenet-secrets
kubectl create secret generic korenet-secrets `
  --from-literal=database-connection-string="$db" `
  --from-literal=jwt-secret-key="$jwt" `
  --from-literal=encryption-key="$enc" `
  --from-literal=korevault-hmac-key="$lick" `
  --from-literal=paylockx-api-key="$plx" `
  --from-literal=rabbitmq-password="$rmq" `
  --from-literal=ledger-finality-db-connection="$db" `
  -n $Namespace --context $Context 2>&1
Write-Host "korenet-secrets: $LASTEXITCODE"

# Create korenet-api-secrets
kubectl create secret generic korenet-api-secrets `
  --from-literal=REDIS_CONNECTION_STRING="$redis" `
  --from-literal=AZURE_BLOB_CONNECTION_STRING="$blob" `
  --from-literal=SERVICEBUS_CONNECTION_STRING="$sbus" `
  --from-literal=APPLICATIONINSIGHTS_CONNECTION_STRING="$ains" `
  -n $Namespace --context $Context 2>&1
Write-Host "korenet-api-secrets: $LASTEXITCODE"

Write-Host "Done. Restarting failed pods..."
kubectl delete pod -n $Namespace --context $Context -l app=korenet-api --field-selector=status.phase!=Running 2>&1
