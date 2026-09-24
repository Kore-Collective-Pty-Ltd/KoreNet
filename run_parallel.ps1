param(
  [string]$targetsFile = "targets.txt",
  [int]$concurrency = 8
)

if (-not (Test-Path $targetsFile)) {
  Write-Error "Targets file '$targetsFile' not found."
  exit 2
}

$targets = Get-Content $targetsFile | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }
if ($targets.Count -eq 0) {
  Write-Output "No targets found in $targetsFile"
  exit 0
}

Write-Output "Starting parallel build+push for $($targets.Count) targets with concurrency $concurrency"

# Use Start-Job -FilePath which avoids complex quoting issues. We'll keep track of job objects.
# Use a strongly-typed list to collect jobs to avoid PSRemotingJob + += issues
$jobs = New-Object 'System.Collections.Generic.List[object]'

foreach ($t in $targets) {
  while ($jobs.Count -ge $concurrency) {
    Start-Sleep -Seconds 1
    # purge completed jobs
    for ($i = $jobs.Count - 1; $i -ge 0; $i--) {
      $j = $jobs[$i]
      if ($j.State -eq 'Completed' -or $j.State -eq 'Failed' -or $j.State -eq 'Stopped') {
        $jobs.RemoveAt($i) | Out-Null
      }
    }
  }

  $absPath = (Resolve-Path $t).ProviderPath
  $job = Start-Job -FilePath (Join-Path $PSScriptRoot 'build_push_worker.ps1') -ArgumentList $absPath
  $jobs.Add($job) | Out-Null
  Write-Output "Started job $($job.Id) for $t"
}

# Wait for remaining jobs to finish
if ($jobs.Count -gt 0) {
  Write-Output "Waiting for $($jobs.Count) jobs to finish..."
  while ($jobs.Count -gt 0) {
    Start-Sleep -Seconds 2
    for ($i = $jobs.Count - 1; $i -ge 0; $i--) {
      $j = $jobs[$i]
      if ($j.State -eq 'Completed' -or $j.State -eq 'Failed' -or $j.State -eq 'Stopped') {
        Receive-Job -Job $j -Keep | Out-Null
        Remove-Job -Job $j -Force -ErrorAction SilentlyContinue
        $jobs.RemoveAt($i) | Out-Null
      }
    }
  }
}

Write-Output "All workers finished. Collecting push logs..."

$summary = @()
Get-ChildItem -Path . -Filter 'push_*.log' -File -Recurse | ForEach-Object {
  $content = Get-Content -Path $_.FullName -Raw
  $name = $_.BaseName -replace '^push_','' -replace '\.log$',''
  $status = if ($content -match 'digest:') { 'pushed' } elseif ($content -match 'error' -or $content -match 'FAIL') { 'failed' } else { 'unknown' }
  $summary += [PSCustomObject]@{ name = $name; file = $_.FullName; status = $status }
}

$csvOut = 'push_summary.csv'
$summary | Sort-Object name | Export-Csv -Path $csvOut -NoTypeInformation -Encoding UTF8
Write-Output "Summary written to $csvOut"
