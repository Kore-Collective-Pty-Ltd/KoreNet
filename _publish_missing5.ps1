$zipDir = "MSTeamsNotification.Module/TeamsAgentManifests/production_zips"
$reg = (Get-Content MSTeamsNotification.Module/fleet-registry.json | ConvertFrom-Json).agents
$targets = @('bob-the-builder','bryan-fury','captain-benton','emperor-satoshi','general-benjii')

Add-Type -AssemblyName System.IO.Compression.FileSystem

foreach ($folder in $targets) {
    $a = $reg | Where-Object { $_.folder -eq $folder } | Select-Object -First 1
    $zipPath = Join-Path $zipDir "$folder-copilot-manifest-v90.0.0.zip"
    if (-not (Test-Path $zipPath)) { Write-Host "$folder : NO ZIP"; continue }

    # Get the externalId from zip manifest
    $z = [System.IO.Compression.ZipFile]::OpenRead((Resolve-Path $zipPath))
    $e = $z.Entries | Where-Object { $_.Name -eq 'manifest.json' } | Select-Object -First 1
    $manifestId = $null
    $manifestName = $null
    if ($e) {
        $sr = New-Object System.IO.StreamReader($e.Open())
        $m = $sr.ReadToEnd() | ConvertFrom-Json
        $sr.Close()
        $manifestId = $m.id
        $manifestName = if ($m.name -is [string]) { $m.name } else { $m.name.short }
    }
    $z.Dispose()

    Write-Host "--- $folder (externalId=$manifestId name=$manifestName) ---"
    if (-not $manifestId) { Write-Host "  SKIP: could not read manifest id"; continue }

    # Search by externalId
    $enc = [uri]::EscapeDataString("externalId eq '$manifestId'")
    $resp = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$enc&`$expand=appDefinitions"
    $app = $resp.value | Select-Object -First 1

    if (-not $app) {
        # Try displayName with short name
        $enc2 = [uri]::EscapeDataString("displayName eq '$manifestName' and distributionMethod eq 'organization'")
        $resp2 = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$enc2&`$expand=appDefinitions"
        $app = $resp2.value | Select-Object -First 1
    }

    if (-not $app) {
        # Also try registry botId
        $enc3 = [uri]::EscapeDataString("externalId eq '$($a.botId)'")
        $resp3 = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$enc3&`$expand=appDefinitions"
        $app = $resp3.value | Select-Object -First 1
    }

    if ($app) {
        $cid = $app.id
        $ver = ($app.appDefinitions | Where-Object { $_.publishingState -eq 'published' } | Select-Object -First 1).version
        Write-Host "  Found catalogId=$cid curVer=$ver — updating..."
        try {
            Invoke-MgGraphRequest -Method POST `
                -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$cid/appDefinitions" `
                -InputFilePath $zipPath -ContentType 'application/zip' `
                -Headers @{ 'requiresReview' = 'false' } | Out-Null
            Write-Host "  [UPDATED] -> v90.0.0"
        } catch {
            $em = $_.Exception.Message
            Write-Host "  UPDATE ERR: $($em.Substring(0,[Math]::Min(120,$em.Length)))"
        }
    } else {
        Write-Host "  NOT in catalog - publishing fresh..."
        try {
            $r = Invoke-MgGraphRequest -Method POST `
                -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' `
                -InputFilePath $zipPath -ContentType 'application/zip' `
                -Headers @{ 'requiresReview' = 'false' }
            Write-Host "  [ADDED] catalogId=$($r.id)"
        } catch {
            $em = $_.Exception.Message
            Write-Host "  PUBLISH ERR: $($em.Substring(0,[Math]::Min(120,$em.Length)))"
        }
    }
    Start-Sleep 2
}
