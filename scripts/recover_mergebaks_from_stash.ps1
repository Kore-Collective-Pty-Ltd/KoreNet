param(
    [string]$stashRef = 'stash@{0}'
)
$ts = Get-Date -Format yyyyMMdd_HHmmss
# avoid interpolation conflicts with braces in stashRef
$branch = 'recover-mergebaks-' + $ts
Write-Host ('Creating branch from ' + $stashRef + ': ' + $branch)
# Create a branch and apply the stash there
git stash branch $branch $stashRef
if ($LASTEXITCODE -ne 0) {
    Write-Error "git stash branch failed"
    exit 1
}
$dest = Join-Path 'artifacts' "mergebak_restore_$ts"
New-Item -ItemType Directory -Path $dest -Force | Out-Null
Write-Host ('Copying .mergebak* files to ' + $dest)
# Use robocopy to preserve directory structure; suppress standard listing
robocopy . $dest "*.mergebak*" /S /NJH /NJS /NDL /NFL > $null
$count = (Get-ChildItem -Path $dest -Recurse -File -Filter '*.mergebak*' -ErrorAction SilentlyContinue).Count
Write-Host ('Recovered files count: ' + $count)
if ($count -eq 0) {
    Write-Error 'No .mergebak* files found after applying stash'
    exit 1
}
$zip = Join-Path 'artifacts' ("mergebak_backups_$ts.zip")
Write-Host ('Creating zip: ' + $zip)
Compress-Archive -Path (Join-Path $dest '*') -DestinationPath $zip -Force
if (-not (Test-Path $zip)) {
    Write-Error 'Zip creation failed'
    exit 1
}
Write-Host 'Zip created:'
Get-ChildItem -Path $zip | Select-Object FullName,Length | Format-Table -AutoSize
Write-Host "Listing sample entries from zip (first 20):"
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zf = [System.IO.Compression.ZipFile]::OpenRead($zip)
$zf.Entries | Select-Object FullName, Length | Select-Object -First 20 | Format-Table -AutoSize
$zf.Dispose()
Write-Host "Done"
