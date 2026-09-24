param(
  [string]$summaryCsv = 'push_summary.csv',
  [int]$concurrency = 8
)

if (-not (Test-Path $summaryCsv)) {
  Write-Error "Summary file '$summaryCsv' not found. Run run_parallel.ps1 first."
  exit 2
}

$rows = Import-Csv -Path $summaryCsv
$failed = $rows | Where-Object { $_.status -ne 'pushed' } | Select-Object -ExpandProperty name

if ($failed.Count -eq 0) {
  Write-Output "No failed or unknown targets to rerun."
  exit 0
}

$targetsFile = 'targets_failed.txt'
$failed | ForEach-Object { $_.Trim() } | Set-Content -Path $targetsFile -Encoding UTF8

Write-Output "Rerunning $($failed.Count) failed/unknown targets using $targetsFile with concurrency $concurrency"

powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'run_parallel.ps1') -targetsFile (Join-Path (Get-Location) $targetsFile) -concurrency $concurrency
