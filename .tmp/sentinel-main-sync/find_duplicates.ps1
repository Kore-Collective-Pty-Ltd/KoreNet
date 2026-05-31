$ErrorActionPreference = "Continue"
Set-Location "C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella"

$withValuesEnv = (Select-String -Path "charts\*\templates\deployment.yaml" -Pattern "toYaml .Values.env" -SimpleMatch).Path |
    ForEach-Object { ($_ -split '\\')[-3] } | Sort-Object -Unique

$withHardcoded = (Select-String -Path "charts\*\templates\deployment.yaml" -Pattern "name: DATABASE_CONNECTION_STRING" -SimpleMatch).Path |
    ForEach-Object { ($_ -split '\\')[-3] } | Sort-Object -Unique

$both = @($withValuesEnv | Where-Object { $withHardcoded -contains $_ })
"Charts with both .Values.env and hardcoded DATABASE_CONNECTION_STRING: $($both.Count)"

foreach ($chart in $both) {
    $valuesFile = "charts\$chart\values.yaml"
    $valuesHasDb = $false
    if (Test-Path $valuesFile) {
        $v = Get-Content $valuesFile -Raw
        $valuesHasDb = $v -match 'DATABASE_CONNECTION_STRING'
    }
    "$chart (valuesHasDb=$valuesHasDb)"
}
