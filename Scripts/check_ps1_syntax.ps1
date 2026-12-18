# Estate remediation helper: batch PowerShell syntax verification.
# Reads a file list (one path per line), emits JSON { path: errorOrEmpty }.
param([Parameter(Mandatory=$true)][string]$ListFile)
$errs = @{}
Get-Content $ListFile | Where-Object { $_.Trim() } | ForEach-Object {
    $tokens = $null; $parseErrs = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile(
        $_, [ref]$tokens, [ref]$parseErrs)
    if ($parseErrs -and $parseErrs.Count -gt 0) {
        $errs[$_] = ($parseErrs[0].Message)
    }
}
$errs | ConvertTo-Json -Compress
