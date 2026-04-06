$chartsDir = "C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts"
$fixed = 0

Get-ChildItem $chartsDir -Recurse -Filter "values.yaml" | ForEach-Object {
    $path = $_.FullName
    $content = Get-Content $path -Raw -Encoding UTF8
    $new = $content -replace '77\.7\.11', '77.7.7'
    $new = $new -replace '77\.7\.8', '77.7.7'
    $new = $new -replace '77\.7\.9', '77.7.7'
    $new = $new -replace '77\.7\.10', '77.7.7'
    if ($new -ne $content) {
        Set-Content -Path $path -Value $new -Encoding UTF8 -NoNewline
        $fixed++
    }
}
Write-Host "Done: $fixed files reverted to 77.7.7."
