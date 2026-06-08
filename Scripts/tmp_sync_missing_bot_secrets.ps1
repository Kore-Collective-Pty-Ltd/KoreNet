$ErrorActionPreference = 'Stop'

$dep = 'korenet-akskoreneet-teams-teams-integration'
$envVars = (kubectl -n korenet get deploy $dep -o json | ConvertFrom-Json).spec.template.spec.containers[0].env
$pairs = @()

foreach ($e in $envVars) {
    if ($e.name -match '^BotAgents__\d+__AppId$') {
        $idx = ($e.name -split '__')[1]
        $pw = $envVars | Where-Object { $_.name -eq "BotAgents__${idx}__AppPassword" } | Select-Object -First 1
        if ($pw -and $pw.valueFrom -and $pw.valueFrom.secretKeyRef) {
            $pairs += [pscustomobject]@{
                Idx       = [int]$idx
                AppId     = $e.value
                SecretRef = $pw.valueFrom.secretKeyRef.key
            }
        }
    }
}

$keys = ((kubectl -n korenet get secret teams-bot-agents -o json | ConvertFrom-Json).data.PSObject.Properties.Name)
$missing = $pairs | Where-Object { $keys -notcontains $_.SecretRef } | Sort-Object Idx
Write-Host "MISSING_BEFORE=$($missing.Count)"

$patch = @{}
foreach ($m in $missing) {
    $slug = ($m.SecretRef -replace '-secret$','')
    $kvName = "teams-bot-$slug-secret"

    Write-Host "Processing $($m.SecretRef) (appId=$($m.AppId))" -ForegroundColor Cyan

    $newSecret = az ad app credential reset --id $m.AppId --display-name 'KoreNet Bot Framework' --years 2 --append --query password -o tsv 2>$null
    if ([string]::IsNullOrWhiteSpace($newSecret)) {
        Write-Host "WARN: empty password for $($m.SecretRef)" -ForegroundColor Yellow
        continue
    }

    az keyvault secret set --vault-name koreconfigsa --name $kvName --value $newSecret -o none | Out-Null
    $patch[$m.SecretRef] = $newSecret
}

if ($patch.Keys.Count -gt 0) {
    $payload = @{ stringData = $patch } | ConvertTo-Json -Depth 6 -Compress
    kubectl -n korenet patch secret teams-bot-agents --type merge -p $payload | Out-Null
    Write-Host "PATCHED_KEYS=$($patch.Keys.Count)"
}

$keysAfter = ((kubectl -n korenet get secret teams-bot-agents -o json | ConvertFrom-Json).data.PSObject.Properties.Name)
$missingAfter = $pairs | Where-Object { $keysAfter -notcontains $_.SecretRef }
Write-Host "MISSING_AFTER=$($missingAfter.Count)"
if ($missingAfter.Count -gt 0) {
    $missingAfter | Sort-Object Idx | Format-Table Idx,AppId,SecretRef -AutoSize
}
