<#
Simple smoke test: runs the interactive runner in DryRun+AutoConfirm mode against the template JSON and asserts expected dryrun lines.
Exits with 0 on success, non-zero on failure.
#>
$template = ".\secrets\azure_sp.template.json"
if (-not (Test-Path $template)) { Write-Error "Template not found: $template"; exit 2 }

$script = Join-Path $PSScriptRoot 'run_store_azure_sp_interactive.ps1'
if (-not (Test-Path $script)) { Write-Error "Runner not found: $script"; exit 3 }

Write-Host "Running runner in DryRun+AutoConfirm against template..."
$out = & $script -JsonPath $template -KeyVaultName 'koreconfigsa' -DryRun -AutoConfirm | Out-String
Write-Host "--- runner output ---"
Write-Host $out

$checks = @('azure-sp-clientid','azure-sp-clientsecret','azure-sp-subscriptionid')
$ok = $true
foreach ($c in $checks) {
    if ($out -notmatch [regex]::Escape("Would set secret: $c")) {
        Write-Error "Expected dryrun message for: $c"
        $ok = $false
    }
}

if ($ok) { Write-Host 'TEST PASSED' -ForegroundColor Green; exit 0 } else { Write-Error 'TEST FAILED'; exit 1 }
