<#
.SYNOPSIS
  Rebuild and roll out real images for the remaining de-spoofed KoreNet services.

.DESCRIPTION
  Drives _rebuild_service.ps1 then _deploy_service.ps1 for each entry, recording a
  per-service outcome so a failure in one service does not stop the batch. Every
  rollout is verified to be running the real application, not a placeholder
  responder.

  Writes a machine-readable result set to _batch_result.json.
#>
[CmdletBinding()]
param(
    [string]$Repo = 'C:\Code\korenetnew',
    [string[]]$Only = @()
)

$ErrorActionPreference = 'Continue'
Set-Location $Repo

# Namespaces reconciled by Argo CD with selfHeal=true. An imperative `kubectl set image`
# there is reverted to the pinned revision within minutes, so a rollout would report
# success and then silently regress. Those targets must be changed in the umbrella chart
# values and released through GitOps instead.
$gitOpsOwned = @('korenet')

# module csproj -> image name -> target deployments
$targets = @(
    @{ Csproj = 'OnOffRamp.Module\OnOffRamp.Module.csproj'; Image = 'onofframp';
       Deploy = @(@{ ns = 'default'; d = 'korenet-onofframp' },
                  @{ ns = 'korenet'; d = 'korenet-akskoreneet-onofframp' }) }
    @{ Csproj = 'UCC.Module\UCC.Module.csproj'; Image = 'ucc';
       Deploy = @(@{ ns = 'default'; d = 'korenet-ucc' }) }
    @{ Csproj = 'KCSA.Module\KCSA.Module.csproj'; Image = 'kcsa';
       Deploy = @(@{ ns = 'default'; d = 'korenet-kcsa' }) }
    @{ Csproj = 'KoreVaultDAO.Module\KoreVaultDAO.Module.csproj'; Image = 'korevaultdao';
       Deploy = @(@{ ns = 'default'; d = 'korenet-korevaultdao' }) }
    @{ Csproj = 'KoreTunnel.Module\KoreTunnel.Module.csproj'; Image = 'koretunnel';
       Deploy = @(@{ ns = 'default'; d = 'korenet-koretunnel' }) }
    @{ Csproj = 'GlobalMesh.Module\GlobalMesh.Module.csproj'; Image = 'globalmesh';
       Deploy = @(@{ ns = 'default'; d = 'korenet-globalmesh' }) }
    @{ Csproj = 'BitcoinService.Module\BitcoinService.Module.csproj'; Image = 'bitcoinservice';
       Deploy = @(@{ ns = 'default'; d = 'korenet-bitcoinservice' }) }
    @{ Csproj = 'CryptoHostService.Module\CryptoHostService.Module.csproj'; Image = 'cryptohost';
       Deploy = @(@{ ns = 'default'; d = 'crypto' }) }
    @{ Csproj = 'KoreS2SIBAN.Module\KoreS2SIBAN.Module.csproj'; Image = 'kores2siban';
       Deploy = @(@{ ns = 'default'; d = 'kores2siban' }) }
    @{ Csproj = 'RegulatoryGateway.Module\RegulatoryGateway.Module.csproj'; Image = 'regulatory-gateway';
       Deploy = @(@{ ns = 'default'; d = 'regulatory-gateway' }) }
    @{ Csproj = 'Validation.Module\Validation.Module.csproj'; Image = 'validation';
       Deploy = @(@{ ns = 'korenet'; d = 'korenet-akskoreneet-validation' }) }
    @{ Csproj = 'KoreGlobal.Module\KoreGlobal.Module.csproj'; Image = 'koreglobal';
       Deploy = @(@{ ns = 'korenet'; d = 'korenet-akskoreneet-koreglobal' }) }
    @{ Csproj = 'KoreQuantum.Module\KoreQuantum.Module.csproj'; Image = 'korequantum';
       Deploy = @(@{ ns = 'korenet'; d = 'korenet-akskoreneet-korequantum' }) }
    @{ Csproj = 'Enterprise.Orchestration.Module\Enterprise.Orchestration.Module.csproj'; Image = 'orchestration';
       Deploy = @(@{ ns = 'default'; d = 'orchestration' }) }
)

if ($Only.Count) {
    $targets = $targets | Where-Object { $Only -contains $_.Image }
}

$results = @()
foreach ($t in $targets) {
    $name = $t.Image
    Write-Host ''
    Write-Host "######## $name ########"

    if (-not (Test-Path (Join-Path $Repo $t.Csproj))) {
        Write-Host '  SKIP: csproj not found'
        $results += [pscustomobject]@{ image = $name; stage = 'csproj'; status = 'MISSING' }
        continue
    }

    # Align package versions first - NU1605 fails a clean ACR restore.
    & python _pkg_downgrades.py $t.Csproj --fix 2>&1 |
        Where-Object { $_ -match 'fixed|SKIP' } | ForEach-Object { "  $_" }

    & ".\_rebuild_service.ps1" -Csproj $t.Csproj -ImageName $name 2>&1 |
        Select-Object -Last 10 | ForEach-Object { "  $_" }
    if ($LASTEXITCODE -ne 0) {
        $results += [pscustomobject]@{ image = $name; stage = 'build'; status = "FAILED($LASTEXITCODE)" }
        continue
    }

    foreach ($tgt in $t.Deploy) {
        if ($gitOpsOwned -contains $tgt.ns) {
            Write-Host "  SKIP $($tgt.ns)/$($tgt.d): Argo CD selfHeal reverts imperative rollouts"
            $results += [pscustomobject]@{
                image  = $name
                stage  = 'deploy'
                target = "$($tgt.ns)/$($tgt.d)"
                status = 'BLOCKED-GITOPS'
            }
            continue
        }
        & ".\_deploy_service.ps1" -Namespace $tgt.ns -Deployment $tgt.d -ImageName $name 2>&1 |
            ForEach-Object { "  $_" }
        $results += [pscustomobject]@{
            image  = $name
            stage  = 'deploy'
            target = "$($tgt.ns)/$($tgt.d)"
            status = if ($LASTEXITCODE -eq 0) { 'VERIFIED' } else { "FAILED($LASTEXITCODE)" }
        }
    }
}

$results | ConvertTo-Json -Depth 4 | Out-File (Join-Path $Repo '_batch_result.json') -Encoding utf8
Write-Host ''
Write-Host '======== SUMMARY ========'
$results | ForEach-Object { "  {0,-20} {1,-8} {2,-42} {3}" -f $_.image, $_.stage, $_.target, $_.status }
