$ErrorActionPreference = 'Stop'

$dep = 'korenet-akskoreneet-teams-teams-integration'
$targets = @(
    @{ Idx = 37; Slug = 'emperor-satoshi'; Secret = 'emperor-satoshi-secret'; Display = 'Emperor Satoshi' },
    @{ Idx = 38; Slug = 'invisible-force'; Secret = 'invisible-force-secret'; Display = 'Invisible Force' },
    @{ Idx = 39; Slug = 'invisible-hand'; Secret = 'invisible-hand-secret'; Display = 'Invisible Hand' },
    @{ Idx = 40; Slug = 'koredoctor'; Secret = 'koredoctor-secret'; Display = 'KoreDoctor' },
    @{ Idx = 41; Slug = 'morrison'; Secret = 'morrison-secret'; Display = 'Morrison' }
)

$envVars = (kubectl -n korenet get deploy $dep -o json | ConvertFrom-Json).spec.template.spec.containers[0].env
$appPatch = @{}
$secretPatch = @{}

foreach ($t in $targets) {
    $envName = "BotAgents__{0}__AppId" -f $t.Idx
    $currentAppId = ($envVars | Where-Object { $_.name -eq $envName } | Select-Object -First 1).value
    $resolvedAppId = $currentAppId

    Write-Host "\n[$($t.Slug)] currentAppId=$currentAppId" -ForegroundColor Cyan

    az ad app show --id $resolvedAppId -o none 2>$null
    if ($LASTEXITCODE -ne 0) {
        $displayName = "$($t.Display) - KoreNet Sovereign Fleet"
        $filter = [uri]::EscapeDataString("displayName eq '$displayName'")
        $found = az rest --method GET --uri "https://graph.microsoft.com/v1.0/applications?`$filter=$filter&`$select=appId,displayName" -o json | ConvertFrom-Json

        if ($found.value -and $found.value.Count -gt 0) {
            $resolvedAppId = [string]$found.value[0].appId
            Write-Host "  found existing app by display name: $resolvedAppId" -ForegroundColor Yellow
        }
        else {
            Write-Host "  creating app: $displayName" -ForegroundColor Yellow
            $created = az ad app create --display-name $displayName --sign-in-audience AzureADMyOrg -o json | ConvertFrom-Json
            $resolvedAppId = [string]$created.appId
            az ad sp create --id $resolvedAppId | Out-Null
            az ad app update --id $resolvedAppId --identifier-uris "api://teams-bot.korenet.cloud/$resolvedAppId" | Out-Null
            Write-Host "  created appId: $resolvedAppId" -ForegroundColor Green
        }
    }

    $newSecret = az ad app credential reset --id $resolvedAppId --display-name 'KoreNet Bot Framework' --years 2 --append --query password -o tsv
    if ([string]::IsNullOrWhiteSpace($newSecret)) {
        throw "Failed to reset credential for $($t.Slug) appId=$resolvedAppId"
    }

    $kvName = "teams-bot-$($t.Slug)-secret"
    az keyvault secret set --vault-name koreconfigsa --name $kvName --value $newSecret -o none | Out-Null
    $secretPatch[$t.Secret] = $newSecret

    if ($resolvedAppId -ne $currentAppId) {
        $appPatch[$envName] = $resolvedAppId
    }
}

$payload = @{ stringData = $secretPatch } | ConvertTo-Json -Depth 6 -Compress
kubectl -n korenet patch secret teams-bot-agents --type merge -p $payload | Out-Null
Write-Host "Patched secret keys: $($secretPatch.Keys.Count)" -ForegroundColor Green

if ($appPatch.Keys.Count -gt 0) {
    $setEnvPairs = @()
    foreach ($key in $appPatch.Keys) {
        $setEnvPairs += "$key=$($appPatch[$key])"
    }
    kubectl -n korenet set env deployment/$dep $setEnvPairs | Out-Null
    Write-Host "Patched AppId env vars: $($appPatch.Keys.Count)" -ForegroundColor Green
}

kubectl -n korenet rollout restart deployment/$dep | Out-Null
kubectl -n korenet rollout status deployment/$dep --timeout=360s
