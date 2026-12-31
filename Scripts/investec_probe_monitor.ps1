$ErrorActionPreference = 'Continue'
Set-Location 'C:\Code\KoreNetFinal\KoreNet'
$out = python scripts\investec_entitlement_probe.py 2>&1 | Out-String
$line = "$(Get-Date -Format o) $($out.Trim())"
Add-Content -Path 'logs\investec-entitlement-monitor.log' -Value $line
if ($out -match 'TOKEN_OK') {
    Add-Content -Path 'logs\investec-entitlement-UNBLOCKED.txt' -Value "$line - run rb-investec-struwig-zar896568968-001.yaml"
}
