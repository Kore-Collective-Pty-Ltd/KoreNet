<<<<<<< HEAD
param(
    [string]$PythonExe = "C:\\Users\\bryan\\AppData\\Local\\Programs\\Python\\Python313\\python.exe"
)

# Find repo root by looking for .git directory
$pwd = Get-Location
$root = $pwd
while (-not (Test-Path (Join-Path $root ".git"))) {
    $parent = Split-Path $root -Parent
    if ($parent -eq $root) { break }
    $root = $parent
}
Set-Location $root

Write-Host "Repo root: $root"

if (-not (Test-Path $PythonExe)) {
    Write-Host "Specified Python not found: $PythonExe" -ForegroundColor Yellow
    Write-Host "Falling back to 'python' from PATH"
    $PythonExe = "python"
}

Write-Host "Using Python: $PythonExe"

Write-Host "Installing test dependencies (grpcio, PyJWT, PyPDF2)"
& $PythonExe -m pip install --upgrade pip | Out-Null
& $PythonExe -m pip install grpcio PyJWT PyPDF2 | Tee-Object -FilePath .\scripts\pip_install.log

Write-Host "Running conflict scanner..."
& $PythonExe .\scripts\list_conflicts.py | Tee-Object -FilePath .\scripts\conflicts_found.txt

Write-Host "Running pytest (unit tests under 'tests/' only)"
& $PythonExe -m pytest tests/ -q 2>&1 | Tee-Object -FilePath .\pytest_unit_log.txt

Write-Host "If you want full discovery, run from repo root: `python -m pytest -q | Tee-Object -FilePath .\pytest_log.txt`"

Write-Host "Running tests with $PythonExe against tests"
& $PythonExe -m pip install -r ..\requirements.txt; if ($LASTEXITCODE -ne 0) { Write-Error "Failed to install requirements"; exit 1 }
& $PythonExe -m pytest tests -q
=======
Param(
    [string]$Python = "python",
    [string]$TestPath = "tests"
)

Write-Host "Running tests with $Python against $TestPath"
& $Python -m pip install -r ..\requirements.txt; if ($LASTEXITCODE -ne 0) { Write-Error "Failed to install requirements"; exit 1 }
& $Python -m pytest $TestPath -q
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
