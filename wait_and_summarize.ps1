# Start jobs if none exist, then wait and summarize
$targets = Get-Content .\targets.txt
$existing = Get-Job
if ($existing.Count -eq 0) {
  Write-Output "No existing jobs found  starting jobs for $($targets.Count) targets"
  foreach ($t in $targets) { Start-Job -FilePath .\build_push_worker.ps1 -ArgumentList $t }
} else {
  Write-Output "Found $($existing.Count) existing jobs  will monitor them"
}

# Wait for jobs to complete, output each job's output to job_output_<id>.txt as they finish
while ((Get-Job -State Running) -ne $null) {
  $completed = Wait-Job -Any
  Write-Output "Job $($completed.Id) finished (State: $($completed.State))"
  Receive-Job -Job $completed -Keep | Tee-Object -FilePath ("job_output_" + $completed.Id + ".txt")
  Remove-Job -Job $completed -Force
}
# Collect any remaining completed jobs
Get-Job | ForEach-Object {
  Receive-Job -Job $_ -Keep | Out-File ("job_output_" + $_.Id + ".txt") -Append
  Remove-Job -Job $_ -Force
}

# Summarize push logs
$results = @()
Get-ChildItem -Path $PWD -Filter 'push_*.log' | ForEach-Object {
  $name = $_.BaseName.Substring(5)
  $content = Get-Content $_.FullName -Raw -ErrorAction SilentlyContinue
  $status = 'unknown'
  $note = ''
  if ($null -ne $content) {
    if ($content -match 'digest:\s*sha256:') { $status = 'pushed'; $note = ($Matches[0]) }
    elseif ($content -match 'Digest:') { $status = 'pushed'; $note = ($Matches[0]) }
    elseif ($content -match 'error:|denied:|unauthorized|denied') { $status = 'push-failed'; $note = ($content | Select-String -Pattern 'error:|denied:|unauthorized' -AllMatches).Matches[0].Value }
    elseif ($content -match 'error') { $status = 'push-failed'; $note = 'error in push log' }
    else { $status = 'push-unknown'; $note = '' }
  } else { $status = 'no-push-log'; $note = '' }
  $results += [PSCustomObject]@{name=$name; status=$status; note=$note}
}
$results | Sort-Object status | Format-Table -AutoSize | Out-String | Out-File push_summary.txt
$results | ConvertTo-Csv -NoTypeInformation | Out-File push_summary.csv
Write-Output "Summary written to push_summary.txt and push_summary.csv"
$failures = $results | Where-Object { $_.status -ne 'pushed' }
if ($failures.Count -gt 0) {
  Write-Output "Failures or non-pushed images:"; $failures | Format-Table -AutoSize
} else {
  Write-Output "All images pushed successfully (per push logs)."
}
