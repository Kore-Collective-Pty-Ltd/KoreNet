$ErrorActionPreference = 'Continue'
$log = Join-Path $env:TEMP 'co2_repair_result.txt'
$wt  = Join-Path $env:TEMP 'kn-omega-co2'
Set-Location $wt
$head = git rev-parse --abbrev-ref HEAD 2>&1
$reset = git reset --hard HEAD 2>&1 | Out-String
"HEAD=$head"                                                         | Set-Content $log
"RESET=$reset"                                                       | Add-Content $log
"SLO_APP=" + (Test-Path "services\omega20\slo-intelligence\slo\app.py") | Add-Content $log
"CO2_DIR_EXISTS=" + (Test-Path "services\omega20\carbon-observatory")   | Add-Content $log
