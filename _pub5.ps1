Add-Type -AssemblyName System.IO.Compression.FileSystem
$zipDir = "MSTeamsNotification.Module/TeamsAgentManifests/production_zips"

$items = @(
    [pscustomobject]@{folder='bob-the-builder';   eid='8c8a3bd1-bb93-45a6-a495-380783e62b49'},
    [pscustomobject]@{folder='bryan-fury';         eid='4d21fe5a-6067-4915-b4f3-e51970bb85a5'},
    [pscustomobject]@{folder='captain-benton';     eid='7fe6e5bd-446a-489b-ad75-c446ddbdba99'},
    [pscustomobject]@{folder='emperor-satoshi';    eid='5b8ec159-1e06-438a-92e2-66209e22f83e'},
    [pscustomobject]@{folder='general-benjii';     eid='4e87a6ca-db47-4fbe-ad55-f8633d2c1823'}
)

foreach ($item in $items) {
    $folder  = $item.folder
    $eid     = $item.eid
    $zipPath = Join-Path $zipDir "$folder-copilot-manifest-v90.0.0.zip"

    if (-not (Test-Path $zipPath)) { Write-Host "$folder - NO ZIP"; continue }

    $enc  = [uri]::EscapeDataString("externalId eq '$eid'")
    $resp = Invoke-MgGraphRequest -Method GET `
        -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$enc&`$expand=appDefinitions"
    $app  = $resp.value | Select-Object -First 1

    if ($app) {
        $cid = $app.id
        $ver = ($app.appDefinitions | Where-Object { $_.publishingState -eq 'published' } |
                Select-Object -First 1).version
        Write-Host "$folder found id=$cid ver=$ver"
        try {
            Invoke-MgGraphRequest -Method POST `
                -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$cid/appDefinitions" `
                -InputFilePath $zipPath -ContentType 'application/zip' `
                -Headers @{ requiresReview = 'false' } | Out-Null
            Write-Host "  [UPD] $folder -> v90.0.0"
        } catch {
            Write-Host "  UPD ERR: $($_.Exception.Message.Substring(0,120))"
        }
    } else {
        Write-Host "$folder not found by externalId $eid - fresh publish"
        try {
            $r = Invoke-MgGraphRequest -Method POST `
                -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' `
                -InputFilePath $zipPath -ContentType 'application/zip' `
                -Headers @{ requiresReview = 'false' }
            Write-Host "  [ADD] $folder catalogId=$($r.id)"
        } catch {
            Write-Host "  ADD ERR: $($_.Exception.Message.Substring(0,120))"
        }
    }
    Start-Sleep -Seconds 2
}
