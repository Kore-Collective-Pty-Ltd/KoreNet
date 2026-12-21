$data = Get-Content $env:TEMP\vmquota.json -Raw | ConvertFrom-Json
$results = $data | Where-Object { $_.name.value -like "*vCPUs*" } | ForEach-Object {
    [PSCustomObject]@{
        family    = $_.name.localizedValue
        used      = $_.currentValue
        limit     = $_.limit
        available = ($_.limit - $_.currentValue)
    }
}
$results | Sort-Object available -Descending | Select-Object -First 25 | Format-Table -AutoSize
