$data = Get-Content $env:TEMP\vmquota.json -Raw | ConvertFrom-Json
$results = $data | ForEach-Object {
    [PSCustomObject]@{
        value     = $_.name.value
        family    = $_.name.localizedValue
        used      = $_.currentValue
        limit     = $_.limit
        available = $_.limit - $_.currentValue
    }
}
Write-Host "=== TOP 20 by available quota ==="
$results | Sort-Object available -Descending | Select-Object -First 20 | Format-Table -AutoSize

Write-Host "`n=== AKS-compatible families (Standard_D/B/E/F/L/M families) ==="
$results | Where-Object { $_.value -match "^standard[A-Z].*Family" -and $_.available -gt 0 } | Sort-Object available -Descending | Select-Object -First 20 | Format-Table -AutoSize
