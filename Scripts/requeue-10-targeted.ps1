$mods = @(
    @{ img = 'deadmanswitch'; df = 'DeadManSwitch.Module/Dockerfile' },
    @{ img = 'validation'; df = 'Validation.Module/Dockerfile' },
    @{ img = 'regulatory-gateway'; df = 'RegulatoryGateway.Module/Dockerfile' },
    @{ img = 'watchdog'; df = 'Watchdog.Module/Dockerfile' },
    @{ img = 'koreexchange'; df = 'KoreExchange.Module/Dockerfile' },
    @{ img = 'korecard'; df = 'KoreCard.Module/Dockerfile' },
    @{ img = 'sentinel-web-app'; df = 'SentinelWebApp/Dockerfile' },
    @{ img = 'korevault'; df = 'KoreVault.Module/Dockerfile' },
    @{ img = 'korenet-sa-payment-visibility'; df = 'KoreNet.SAPaymentVisibility.Module/Dockerfile' },
    @{ img = 'verify'; df = 'Verify.Service/Dockerfile' }
)

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

$jobs = @()
foreach ($m in $mods) {
    $jobs += Start-Job -ScriptBlock {
        param($img, $df, $workDir)
        Set-Location $workDir

        $runId = $null
        $submitted = $false
        for ($attempt = 1; $attempt -le 5 -and -not $runId; $attempt++) {
            $out = az acr build --registry korenetsacr --image "$img:77.7.38" --image "$img:latest" --file $df --no-wait . 2>&1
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
            } elseif ($submitted) {
                $runId = 'UNKNOWN_RUN_ID'
            } else {
                Start-Sleep -Seconds 8
            }
        }

        if ($runId) {
            Write-Output "QUEUED`t$img`t$runId"
        } else {
            Write-Output "FAILED_SUBMIT`t$img"
        }
    } -ArgumentList $m.img, $m.df, $repoRoot
}

$results = $jobs | Wait-Job | Receive-Job
$jobs | Remove-Job
$results
