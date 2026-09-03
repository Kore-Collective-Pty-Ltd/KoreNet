$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    npm ci
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    npm test
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    npm audit --audit-level=low
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}