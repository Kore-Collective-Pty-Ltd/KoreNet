Param(
    [string]$Python = "python",
    [string]$TestPath = "tests"
)

Write-Host "Running tests with $Python against $TestPath"
& $Python -m pip install -r ..\requirements.txt; if ($LASTEXITCODE -ne 0) { Write-Error "Failed to install requirements"; exit 1 }
& $Python -m pytest $TestPath -q
