<#
Runs environment setup, tests, and report generation.
Usage: Run this from a normal PowerShell prompt (not a Python REPL):
  .\scripts\run_all.ps1
#>

param(
    [string]$OutputDir = '.\kip_reports',
    [string]$Formats = 'pdf,xlsx,csv,json'
)

Write-Host "Working directory: $(Get-Location)"

Write-Host 'Upgrading pip and installing requirements (may take a while)...'
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

Write-Host 'Running pytest...'
python -m pytest -q
$pytestExit = $LASTEXITCODE
Write-Host "pytest exit code: $pytestExit"

Write-Host "Generating reports to $OutputDir formats=$Formats..."
python .\scripts\generate_kip_reports.py -o $OutputDir -f $Formats --overwrite
$genExit = $LASTEXITCODE
Write-Host "generate_kip_reports exit code: $genExit"

if (Test-Path $OutputDir) {
<<<<<<< HEAD
    Write-Host "Listing files in ${OutputDir}:"
=======
    Write-Host "Listing files in $OutputDir:"
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
    Get-ChildItem -LiteralPath $OutputDir -Recurse | Select-Object FullName, Length | Format-Table -AutoSize
} else {
    Write-Host "No $OutputDir directory found."
}

if ($pytestExit -ne 0 -or $genExit -ne 0) {
    Write-Host 'One or more commands failed. See above for details.' -ForegroundColor Red
    exit 1
}

Write-Host 'All done.' -ForegroundColor Green
exit 0
