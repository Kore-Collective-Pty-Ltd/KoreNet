Add-Type -AssemblyName System.IO.Compression.FileSystem
$zipDir = "C:\Code\korenetnew\MSTeamsNotification.Module\TeamsAgentManifests\production_zips"
$regPath = "C:\Code\korenetnew\MSTeamsNotification.Module\fleet-registry.json"
$reg = Get-Content $regPath -Raw | ConvertFrom-Json

foreach ($folder in @('bob-the-builder','bryan-fury','captain-benton')) {
    $zipPath = Join-Path $zipDir "$folder-copilot-manifest-v90.0.0-v2.zip"
    if (-not (Test-Path $zipPath)) { Write-Host "$folder NO v2 ZIP"; continue }

    $z = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
    $e = $z.Entries | Where-Object { $_.Name -eq 'manifest.json' } | Select-Object -First 1
    $sr = New-Object System.IO.StreamReader($e.Open())
    $m = $sr.ReadToEnd() | ConvertFrom-Json
    $sr.Close()
    $z.Dispose()

    $newId = $m.id
    $agent = $reg.agents | Where-Object { $_.folder -eq $folder } | Select-Object -First 1
    $oldId = $agent.botId
    $agent.botId = $newId
    Write-Host "${folder}: ${oldId} -> ${newId}"
}
$reg | ConvertTo-Json -Depth 20 | Set-Content $regPath -Encoding UTF8
Write-Host "Registry saved"

# Final catalog check
$catalog = @{}
$next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
while ($next) {
    $p = Invoke-MgGraphRequest -Method GET -Uri $next
    foreach ($a in @($p.value)) {
        if ($a.externalId) {
            $ver = ($a.appDefinitions | Where-Object { $_.publishingState -eq 'published' } | Select-Object -First 1).version
            $catalog[$a.externalId] = $ver
        }
    }
    $next = if ($p.PSObject.Properties.Name -contains '@odata.nextLink') { $p.'@odata.nextLink' } else { $null }
}
$regNow = (Get-Content $regPath | ConvertFrom-Json).agents
$at90   = ($regNow | Where-Object { $catalog[$_.botId] -eq '90.0.0' }).Count
Write-Host "FLEET: $at90 / $($regNow.Count) at v90.0.0"
$regNow | Where-Object { $catalog[$_.botId] -ne '90.0.0' } | ForEach-Object {
    "  $($_.shortName): $(if($catalog[$_.botId]){$catalog[$_.botId]}else{'pending-replication'})"
}
