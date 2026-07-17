$vault = "koreconfigsa"
$ctx   = "akskoreneet-eastus"
$ns    = "korenet"

$db      = az keyvault secret show --vault-name $vault --name "FabricDb-ConnectionString" --query value -o tsv 2>&1 | Select-Object -Last 1
$tenant  = az keyvault secret show --vault-name $vault --name "MicrosoftGraph-TenantId" --query value -o tsv 2>&1 | Select-Object -Last 1
$client  = az keyvault secret show --vault-name $vault --name "MicrosoftGraph-ClientId" --query value -o tsv 2>&1 | Select-Object -Last 1
$gsecret = az keyvault secret show --vault-name $vault --name "MicrosoftGraph-ClientSecret" --query value -o tsv 2>&1 | Select-Object -Last 1

Write-Host "db=$($db.Length) tenant=$($tenant.Length) client=$($client.Length) gsecret=$($gsecret.Length)"

kubectl delete secret korenet-api-secrets -n $ns --context $ctx --ignore-not-found 2>&1 | Out-Null

$redis = az keyvault secret show --vault-name $vault --name "Redis-ConnectionString" --query value -o tsv 2>&1 | Select-Object -Last 1
$blob  = az keyvault secret show --vault-name $vault --name "Azure-Blob-ConnectionString" --query value -o tsv 2>&1 | Select-Object -Last 1
$sbus  = az keyvault secret show --vault-name $vault --name "ServiceBus-ConnectionString" --query value -o tsv 2>&1 | Select-Object -Last 1
$ains  = az keyvault secret show --vault-name $vault --name "ApplicationInsights-ConnectionString" --query value -o tsv 2>&1 | Select-Object -Last 1

kubectl create secret generic korenet-api-secrets `
  --from-literal=DB_CONNECTION_STRING="$db" `
  --from-literal=GRAPH_TENANT_ID="$tenant" `
  --from-literal=GRAPH_CLIENT_ID="$client" `
  --from-literal=GRAPH_CLIENT_SECRET="$gsecret" `
  --from-literal=REDIS_CONNECTION_STRING="$redis" `
  --from-literal=AZURE_BLOB_CONNECTION_STRING="$blob" `
  --from-literal=SERVICEBUS_CONNECTION_STRING="$sbus" `
  --from-literal=APPLICATIONINSIGHTS_CONNECTION_STRING="$ains" `
  -n $ns --context $ctx 2>&1

Write-Host "Exit=$LASTEXITCODE"

# Restart the stuck pods
kubectl delete pod -n $ns --context $ctx korenet-api-cd56d8f84-szkmr korenet-api-cd56d8f84-vtv6t 2>&1
