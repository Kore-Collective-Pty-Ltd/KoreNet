Param(
    [string]$Python = "python",
    [string]$OutputDir = "kip_reports",
    [switch]$Overwrite
)

$args = "--output-dir", $OutputDir, "--formats", "pdf,xlsx,csv,json"
if ($Overwrite) { $args += "--overwrite" }

Write-Host "Running generator: $Python scripts\generate_kip_reports.py $($args -join ' ')"
& $Python scripts\generate_kip_reports.py @args
