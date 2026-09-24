Set-Location (Split-Path $PSScriptRoot)

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

$lines = Get-Content .\scripts\batch-build-77738.ps1
$mods = @()
foreach ($ln in $lines) {
    if ($ln -match '@\{img="([^"]+)";\s*df="([^"]+)"\}') {
        $mods += [PSCustomObject]@{ img = $matches[1]; df = $matches[2] }
    }
}
$mods = $mods | Sort-Object img -Unique

$missing = @()
foreach ($m in $mods) {
    $ok = $false
    $hasTag = $false
    for ($i = 1; $i -le 3 -and -not $ok; $i++) {
        $tags = az acr repository show-tags --name korenetsacr --repository $m.img -o tsv 2>$null
        if ($LASTEXITCODE -eq 0) {
            $ok = $true
            if ($tags -match '^77\.7\.38$') {
                $hasTag = $true
            }
        } else {
            Start-Sleep -Seconds 1
        }
    }

    if (-not $hasTag) {
        $missing += $m
    }
}

Write-Host "Total modules: $($mods.Count)"
Write-Host "Missing tag: $($missing.Count)"

if ($missing.Count -eq 0) {
    Write-Host "Nothing to queue."
    exit 0
}

$workers = 30
if ($missing.Count -lt $workers) {
    $workers = $missing.Count
}
$chunkSize = [math]::Ceiling($missing.Count / $workers)

$chunks = @()
for ($i = 0; $i -lt $missing.Count; $i += $chunkSize) {
    $end = [math]::Min($i + $chunkSize - 1, $missing.Count - 1)
    $chunks += ,($missing[$i..$end])
}

$jobs = @()
foreach ($chunk in $chunks) {
    $json = $chunk | ConvertTo-Json -Compress -Depth 3
    $jobs += Start-Job -ScriptBlock {
        param($json, $workDir)
        Set-Location $workDir

        $items = $json | ConvertFrom-Json
        foreach ($it in $items) {
            $runId = $null
            $submitted = $false
            for ($attempt = 1; $attempt -le 4 -and -not $runId; $attempt++) {
                $out = az acr build --registry korenetsacr --image "${($it.img)}:77.7.38" --image "${($it.img)}:latest" --file $it.df --no-wait . 2>&1
                if ($LASTEXITCODE -eq 0) {
                    $submitted = $true
                }

                $match = ($out | Select-String 'Queued a build with ID: (\S+)|Run ID:\s*(\S+)|"runId"\s*:\s*"(\S+)"').Matches
                if ($match.Count -gt 0) {
                    foreach ($g in $match[0].Groups) {
                        if ($g.Value -and $g.Value -ne $match[0].Value) {
                            $runId = $g.Value
                            break
                        }
                    }
                    if (-not $runId -and $match[0].Groups.Count -gt 1) {
                        $runId = $match[0].Groups[1].Value
                    }
                    Write-Output "QUEUED`t$($it.img)`t$runId"
                } elseif ($submitted) {
                    $runId = 'UNKNOWN_RUN_ID'
                    Write-Output "QUEUED`t$($it.img)`t$runId"
                } else {
                    if ($attempt -lt 4) {
                        Start-Sleep -Seconds 10
                    }
                }
            }

            if (-not $runId) {
                Write-Output "FAILED_SUBMIT`t$($it.img)`t$($it.df)"
            }
        }
    } -ArgumentList $json, $repoRoot
}

$results = $jobs | Wait-Job | Receive-Job
$jobs | Remove-Job

$queuedRows = $results | Where-Object { $_ -like 'QUEUED*' }
$failedRows = $results | Where-Object { $_ -like 'FAILED_SUBMIT*' }

Write-Host "QUEUED_COUNT=$($queuedRows.Count)"
Write-Host "FAILED_COUNT=$($failedRows.Count)"

if ($failedRows.Count -gt 0) {
    $failedRows
}
