$ErrorActionPreference = 'Stop'
$scriptPath = Join-Path $PSScriptRoot 'ledger_device_sync.py'
python $scriptPath @args
exit $LASTEXITCODE