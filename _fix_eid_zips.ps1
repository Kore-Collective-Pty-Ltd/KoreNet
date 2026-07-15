# Rebuild zips for emperor-satoshi and general-benjii with the correct externalId
# that matches what's already registered in the Teams catalog.
# emperor-satoshi: catalog externalId = a3f8e21c-4b7d-4e9a-b5c6-d7e8f9a0b1c2
# general-benjii:  catalog externalId = dbaca42b-7731-49d7-a7f9-9a7f594e5443

param()
Add-Type -AssemblyName System.IO.Compression.FileSystem

$manifests_root = "MSTeamsNotification.Module/TeamsAgentManifests"
$zips_dir = "$manifests_root/production_zips"

$fixes = @(
    [pscustomobject]@{
        folder     = 'emperor-satoshi'
        catalogId  = '834439a9-5f91-4a18-ba99-09bceafbbcc4'
        correctEid = 'a3f8e21c-4b7d-4e9a-b5c6-d7e8f9a0b1c2'
    },
    [pscustomobject]@{
        folder     = 'general-benjii'
        catalogId  = 'a812da44-c999-40a5-a219-cdb78ccd59fe'
        correctEid = 'dbaca42b-7731-49d7-a7f9-9a7f594e5443'
    }
)

foreach ($fix in $fixes) {
    $folder    = $fix.folder
    $catalogId = $fix.catalogId
    $eid       = $fix.correctEid
    $srcZip    = Resolve-Path "$zips_dir/$folder-copilot-manifest-v90.0.0.zip"
    $tmpZip    = "$zips_dir/$folder-copilot-manifest-v90.0.0-fix.zip"
    $tmpDir    = "$env:TEMP\$folder-fix"

    Write-Host "--- $folder ---"
    Write-Host "  Patching externalId to $eid"

    # Extract
    if (Test-Path $tmpDir) { Remove-Item $tmpDir -Recurse -Force }
    [System.IO.Compression.ZipFile]::ExtractToDirectory($srcZip, $tmpDir)

    # Patch manifest.json
    $mPath = "$tmpDir\manifest.json"
    $m = Get-Content $mPath -Raw | ConvertFrom-Json
    $m.id = $eid
    $m | ConvertTo-Json -Depth 20 | Set-Content $mPath -Encoding UTF8

    # Repack
    if (Test-Path $tmpZip) { Remove-Item $tmpZip }
    [System.IO.Compression.ZipFile]::CreateFromDirectory($tmpDir, $tmpZip)
    Write-Host "  Rebuilt zip: $tmpZip"

    # Update via Graph PUT
    try {
        Invoke-MgGraphRequest -Method PUT `
            -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$catalogId" `
            -InputFilePath $tmpZip -ContentType 'application/zip' `
            -Headers @{ requiresReview = 'false' } | Out-Null
        Write-Host "  [UPD] $folder -> v90.0.0"
        # Also replace original zip with the fixed one
        Copy-Item $tmpZip $srcZip -Force
    } catch {
        Write-Host "  ERR: $($_.ErrorDetails.Message.Substring(0,[Math]::Min(200,$_.ErrorDetails.Message.Length)))"
    }
    Remove-Item $tmpDir -Recurse -Force -ErrorAction SilentlyContinue
    Start-Sleep 2
}
