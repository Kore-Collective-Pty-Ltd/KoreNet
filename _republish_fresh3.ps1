# Republish bob-the-builder, bryan-fury, captain-benton with fresh unique externalIds
# to bypass the Teams catalog phantom-state (409 on POST / 404 on GET).
Add-Type -AssemblyName System.IO.Compression.FileSystem

$manifests_root = "MSTeamsNotification.Module/TeamsAgentManifests"
$zips_dir       = "$manifests_root/production_zips"

$agents = @(
    'bob-the-builder',
    'bryan-fury',
    'captain-benton'
)

foreach ($folder in $agents) {
    $srcZip = Resolve-Path "$zips_dir/$folder-copilot-manifest-v90.0.0.zip"
    $newZip = "$zips_dir/$folder-copilot-manifest-v90.0.0-fresh.zip"
    $tmpDir = "$env:TEMP\$folder-fresh"

    Write-Host "--- $folder ---"

    if (Test-Path $tmpDir) { Remove-Item $tmpDir -Recurse -Force }
    [System.IO.Compression.ZipFile]::ExtractToDirectory([string]$srcZip, $tmpDir)

    $mPath  = "$tmpDir\manifest.json"
    $m      = Get-Content $mPath -Raw | ConvertFrom-Json
    $oldId  = $m.id
    $newId  = [guid]::NewGuid().ToString()
    $m.id   = $newId
    $m | ConvertTo-Json -Depth 20 | Set-Content $mPath -Encoding UTF8
    Write-Host "  oldId=$oldId  newId=$newId"

    if (Test-Path $newZip) { Remove-Item $newZip }
    [System.IO.Compression.ZipFile]::CreateFromDirectory($tmpDir, $newZip)

    try {
        $r = Invoke-MgGraphRequest -Method POST `
            -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' `
            -InputFilePath $newZip -ContentType 'application/zip' `
            -Headers @{ requiresReview = 'false' }
        Write-Host "  [ADDED] catalogId=$($r.id)"
        # Update the registry json with the new externalId
        $regPath = "MSTeamsNotification.Module/fleet-registry.json"
        $reg = Get-Content $regPath -Raw | ConvertFrom-Json
        $agent = $reg.agents | Where-Object { $_.folder -eq $folder } | Select-Object -First 1
        if ($agent) { $agent.botId = $newId }
        $reg | ConvertTo-Json -Depth 20 | Set-Content $regPath -Encoding UTF8
        Write-Host "  Registry updated: $folder botId -> $newId"
    } catch {
        $em = $_.ErrorDetails.Message
        Write-Host "  PUBLISH ERR: $($em.Substring(0,[Math]::Min(150,$em.Length)))"
    }
    Remove-Item $tmpDir -Recurse -Force -ErrorAction SilentlyContinue
    Start-Sleep 2
}
