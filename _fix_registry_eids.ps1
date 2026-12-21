$regPath = "MSTeamsNotification.Module/fleet-registry.json"
$reg = Get-Content $regPath -Raw | ConvertFrom-Json

$fixes = @{
    'emperor-satoshi' = 'a3f8e21c-4b7d-4e9a-b5c6-d7e8f9a0b1c2'
    'general-benjii'  = 'dbaca42b-7731-49d7-a7f9-9a7f594e5443'
}

foreach ($folder in $fixes.Keys) {
    $agent = $reg.agents | Where-Object { $_.folder -eq $folder } | Select-Object -First 1
    if ($agent) {
        $oldId = $agent.botId
        $agent.botId = $fixes[$folder]
        Write-Host "${folder}: ${oldId} -> $($agent.botId)"
    }
}

$reg | ConvertTo-Json -Depth 20 | Set-Content $regPath -Encoding UTF8
Write-Host "Registry saved"
