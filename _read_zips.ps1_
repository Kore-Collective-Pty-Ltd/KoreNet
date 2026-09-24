Add-Type -AssemblyName System.IO.Compression.FileSystem
$zipDir = "MSTeamsNotification.Module/TeamsAgentManifests/production_zips"
$targets = @('bob-the-builder','bryan-fury','captain-benton','emperor-satoshi','general-benjii')

foreach ($folder in $targets) {
    $zipPath = Join-Path $zipDir "$folder-copilot-manifest-v90.0.0.zip"
    if (-not (Test-Path $zipPath)) { Write-Host "$folder : NO ZIP"; continue }
    $z = [System.IO.Compression.ZipFile]::OpenRead((Resolve-Path $zipPath))
    $e = $z.Entries | Where-Object { $_.Name -eq 'manifest.json' } | Select-Object -First 1
    if ($e) {
        $sr = New-Object System.IO.StreamReader($e.Open())
        $m = $sr.ReadToEnd() | ConvertFrom-Json
        $sr.Close()
        Write-Host "$folder : name='$($m.name)' version='$($m.version)' id='$($m.id)'"
    } else {
        Write-Host "$folder : no manifest.json"
    }
    $z.Dispose()
}
