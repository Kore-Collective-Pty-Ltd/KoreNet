#!/usr/bin/env pwsh
# Parallel portal image build + push. Logs to artifacts/portal-build-<tag>/
$ErrorActionPreference = "Stop"
$Repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
if (-not (Test-Path "$Repo/services/ncd-portal/Dockerfile")) {
    $Repo = Split-Path $PSScriptRoot -Parent
}
Set-Location $Repo
$Tag = if ($env:IMAGE_TAG) { $env:IMAGE_TAG } else { (git rev-parse --short HEAD) }
$LogRoot = Join-Path $Repo "artifacts/portal-build-$Tag"
New-Item -ItemType Directory -Force -Path $LogRoot | Out-Null

$builds = @(
    @{ Name = "ncd-portal"; Context = $Repo; File = "services/ncd-portal/Dockerfile" },
    @{ Name = "crm-portal"; Context = (Join-Path $Repo "services"); File = "crm-portal/Dockerfile.acr" },
    @{ Name = "admin-portal"; Context = (Join-Path $Repo "services"); File = "admin-portal/Dockerfile.release" },
    @{ Name = "superadmin-dashboard"; Context = (Join-Path $Repo "services"); File = "superadmin-dashboard/Dockerfile" },
    @{ Name = "koreacademy"; Context = (Join-Path $Repo "services"); File = "koreacademy/Dockerfile" },
    @{ Name = "business-suite-portal"; Context = (Join-Path $Repo "services"); File = "business-suite-portal/Dockerfile" },
    @{ Name = "one-dashboard"; Context = (Join-Path $Repo "services/one-dashboard"); File = "Dockerfile" }
)

Write-Host "IMAGE_TAG=$Tag LOG_ROOT=$LogRoot"

$jobs = foreach ($b in $builds) {
    $image = "korenetsacr.azurecr.io/$($b.Name):$Tag"
    $latest = "korenetsacr.azurecr.io/$($b.Name):latest"
    $log = Join-Path $LogRoot "$($b.Name).log"
    Start-Job -Name $b.Name -ScriptBlock {
        param($ctx, $file, $image, $latest, $log)
        Set-Location $ctx
        docker build -f $file -t $image -t $latest . *> $log 2>&1
        if ($LASTEXITCODE -ne 0) { exit 1 }
        docker push $image *> $log 2>&1
        if ($LASTEXITCODE -ne 0) { exit 1 }
        docker push $latest >> $log 2>&1
        exit $LASTEXITCODE
    } -ArgumentList $b.Context, $b.File, $image, $latest, $log
}

$failed = @()
foreach ($j in $jobs) {
    Wait-Job $j | Out-Null
    $state = (Get-Job -Id $j.Id).State
    if ($state -ne "Completed" -or (Receive-Job $j) -ne 0) {
        $failed += $j.Name
        Write-Host "FAIL $($j.Name) - see $LogRoot/$($j.Name).log"
    } else {
        Write-Host "OK $($j.Name)"
    }
}
Remove-Job $jobs -Force

if ($failed.Count -gt 0) {
    Write-Host "Failed builds: $($failed -join ', ')"
    exit 1
}
Write-Host "All portal images built and pushed."
exit 0
