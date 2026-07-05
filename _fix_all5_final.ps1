Add-Type -AssemblyName System.IO.Compression.FileSystem
$regPath  = "C:\Code\korenetnew\MSTeamsNotification.Module\fleet-registry.json"
$zipDir   = "C:\Code\korenetnew\MSTeamsNotification.Module\TeamsAgentManifests\production_zips"
$reg      = Get-Content $regPath -Raw | ConvertFrom-Json

# ── 1. Fix emperor-satoshi + general-benjii registry botIds to match catalog ──
$eidFixes = @{
    'emperor-satoshi' = 'a3f8e21c-4b7d-4e9a-b5c6-d7e8f9a0b1c2'
    'general-benjii'  = 'dbaca42b-7731-49d7-a7f9-9a7f594e5443'
}
foreach ($folder in $eidFixes.Keys) {
    $agent = $reg.agents | Where-Object { $_.folder -eq $folder } | Select-Object -First 1
    if ($agent) {
        $old = $agent.botId
        $agent.botId = $eidFixes[$folder]
        Write-Host "${folder}: botId ${old} -> $($agent.botId)"
    }
}
$reg | ConvertTo-Json -Depth 20 | Set-Content $regPath -Encoding UTF8
Write-Host "Registry saved (emperor+general fixed)"

# ── 2. Republish bob/bryan/captain with fresh UUIDs ───────────────────────────
$freshPublish = @('bob-the-builder', 'bryan-fury', 'captain-benton')
foreach ($folder in $freshPublish) {
    $agent   = $reg.agents | Where-Object { $_.folder -eq $folder } | Select-Object -First 1
    $zipPath = Join-Path $zipDir "$folder-copilot-manifest-v90.0.0.zip"
    if (-not (Test-Path $zipPath)) { Write-Host "$folder NO ZIP"; continue }

    # Extract + patch manifest.json with new id
    $tmpDir = Join-Path $env:TEMP "$folder-repub"
    if (Test-Path $tmpDir) { Remove-Item $tmpDir -Recurse -Force }
    [System.IO.Compression.ZipFile]::ExtractToDirectory($zipPath, $tmpDir)

    $mPath  = Join-Path $tmpDir 'manifest.json'
    $m      = Get-Content $mPath -Raw | ConvertFrom-Json
    $newId  = [guid]::NewGuid().ToString()
    $m.id   = $newId
    $m | ConvertTo-Json -Depth 20 | Set-Content $mPath -Encoding UTF8

    $newZip = Join-Path $zipDir "$folder-copilot-manifest-v90.0.0-v2.zip"
    if (Test-Path $newZip) { Remove-Item $newZip }
    [System.IO.Compression.ZipFile]::CreateFromDirectory($tmpDir, $newZip)
    Remove-Item $tmpDir -Recurse -Force -ErrorAction SilentlyContinue

    Write-Host "$folder publishing with new id=$newId"
    try {
        $r = Invoke-MgGraphRequest -Method POST `
            -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' `
            -InputFilePath $newZip -ContentType 'application/zip' `
            -Headers @{ requiresReview = 'false' }
        Write-Host "  [ADDED] catalogId=$($r.id)"
        # Update registry
        $agent.botId = $newId
        Write-Host "  Registry: $folder botId -> $newId"
    } catch {
        $em = $_.ErrorDetails.Message
        Write-Host "  ERR: $($em.Substring(0,[Math]::Min(120,$em.Length)))"
    }
    Start-Sleep 2
}

# Save registry with fresh IDs
$reg | ConvertTo-Json -Depth 20 | Set-Content $regPath -Encoding UTF8
Write-Host "Registry saved (all 5 patched)"

# ── 3. Final catalog check ────────────────────────────────────────────────────
Start-Sleep 5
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
Write-Host "FLEET FINAL: $at90 / $($regNow.Count) at v90.0.0"
$regNow | Where-Object { $catalog[$_.botId] -ne '90.0.0' } | ForEach-Object {
    "  $($_.shortName): $(if($catalog[$_.botId]){$catalog[$_.botId]}else{'pending-replication'})"
}
