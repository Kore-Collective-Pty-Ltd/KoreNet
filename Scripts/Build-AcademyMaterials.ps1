<#
.SYNOPSIS
    Windows operator wrapper for Scripts/build_academy_materials.py.

.DESCRIPTION
    Thin pass-through that invokes the academy material build orchestrator with
    the same Python interpreter resolution used elsewhere in the fleet. All
    arguments after -Python are forwarded verbatim to the Python script, e.g.:

        ./Scripts/Build-AcademyMaterials.ps1 --skip-pdf
        ./Scripts/Build-AcademyMaterials.ps1 --only-prospectus --require-pdf
        ./Scripts/Build-AcademyMaterials.ps1 -Python python3 -- --skip-pdf

    The orchestrator prints a structured JSON summary on stdout and exits 0
    unless --require-pdf is set and a PDF stage failed or was skipped.

.PARAMETER Python
    Python executable to use (default: "python").
#>
[CmdletBinding()]
Param(
    [string]$Python = "python",
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$ScriptArgs
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$pyScript = Join-Path $PSScriptRoot "build_academy_materials.py"

if (-not (Test-Path $pyScript)) {
    Write-Error "Cannot find build orchestrator at: $pyScript"
    exit 1
}

# Drop a leading literal "--" separator if the operator supplied one.
if ($ScriptArgs -and $ScriptArgs.Count -gt 0 -and $ScriptArgs[0] -eq "--") {
    $ScriptArgs = $ScriptArgs[1..($ScriptArgs.Count - 1)]
}

Push-Location $repoRoot
try {
    Write-Host "Running: $Python `"$pyScript`" $($ScriptArgs -join ' ')"
    & $Python $pyScript @ScriptArgs
    $rc = $LASTEXITCODE
}
finally {
    Pop-Location
}

exit $rc
