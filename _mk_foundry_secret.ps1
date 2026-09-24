# Builds k8s secret mcp-foundry-cfg in korenet-copilot from koreconfigsa vault secrets.
# Secret VALUES are never printed; only key names + sanitized endpoint host + mode.
$ErrorActionPreference = 'Stop'
$VAULT = 'koreconfigsa'
$NS = 'korenet-copilot'
$SECRET = 'mcp-foundry-cfg'

# map: k8s env var name -> vault secret name
$map = [ordered]@{
    'AZURE_AI_FOUNDRY_ENDPOINT'    = 'AZURE-AI-FOUNDRY-ENDPOINT'
    'AZURE_AI_FOUNDRY_API_KEY'     = 'AZURE-AI-FOUNDRY-API-KEY'
    'FOUNDRY_ENDPOINT_MODE'        = 'FOUNDRY-ENDPOINT-MODE'
    'AZURE_AI_PROJECT_API_VERSION' = 'AZURE-AI-PROJECT-API-VERSION'
    'AZURE_OPENAI_API_VERSION'     = 'AZURE-OPENAI-API-VERSION'
}

$data = [ordered]@{}
foreach ($k in $map.Keys) {
    $v = az keyvault secret show --vault-name $VAULT --name $map[$k] --query value -o tsv 2>$null
    if ([string]::IsNullOrWhiteSpace($v)) { Write-Host "WARN: vault secret '$($map[$k])' empty/missing -> skipping $k"; continue }
    $data[$k] = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($v))
    if ($k -eq 'AZURE_AI_FOUNDRY_ENDPOINT') {
        $host2 = ($v -replace '^https?://', '') -replace '/.*$', ''
        Write-Host "  $k = set (host=$host2)"
    }
    elseif ($k -match 'API_KEY') { Write-Host "  $k = set (masked, len=$($v.Length))" }
    else { Write-Host "  $k = $v" }
}

# Build manifest
$dataLines = ($data.GetEnumerator() | ForEach-Object { "  $($_.Key): $($_.Value)" }) -join "`n"
$manifest = @"
apiVersion: v1
kind: Secret
metadata:
  name: $SECRET
  namespace: $NS
  labels:
    app.kubernetes.io/part-of: korenet-mcp
type: Opaque
data:
$dataLines
"@
$manifest | kubectl apply -f -
Write-Host "DONE keys=$($data.Keys -join ',')"
