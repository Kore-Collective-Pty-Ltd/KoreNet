Add-Type -AssemblyName System.IO.Compression.FileSystem
$ts = Get-Date -Format yyyyMMdd_HHmmss
$destDir = "artifacts"
New-Item -ItemType Directory -Force -Path $destDir | Out-Null
$zip = "$destDir\mergebak_backups_$ts.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
[System.IO.Compression.ZipFile]::Open($zip, [System.IO.Compression.ZipArchiveMode]::Create).Dispose()
$files = Get-ChildItem -Recurse -File -Filter "*.mergebak*" -ErrorAction SilentlyContinue
Write-Output "Found $($files.Count) files"
$zipToAdd = [System.IO.Compression.ZipFile]::Open($zip, [System.IO.Compression.ZipArchiveMode]::Update)
foreach ($f in $files) {
  $entryName = $f.FullName.Substring((Get-Location).Path.Length+1)
  Write-Output "Adding $entryName"
  try {
    $zipToAdd.CreateEntryFromFile($f.FullName, $entryName) | Out-Null
  } catch {
    Write-Output ("Failed {0}: {1}" -f $entryName, $_)
  }
}
$zipToAdd.Dispose()
Write-Output "Archive created: $zip"
# Verify archive size
Get-ChildItem -Path $zip | Format-List Name,Length
# Remove originals
foreach ($f in $files) { Remove-Item $f.FullName -Force }
Write-Output "Removed originals"
Get-ChildItem -Path artifacts -File | ForEach-Object { $_.Name }