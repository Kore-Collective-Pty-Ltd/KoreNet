$chartsDir = "C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts"
$fixed = 0

Get-ChildItem $chartsDir -Recurse -Filter "values.yaml" | ForEach-Object {
    $path = $_.FullName
    $content = Get-Content $path -Raw -Encoding UTF8
    $new = $content
    $new = $new -replace '(?m)(value:\s*)"?77\.7\.7"?', '${1}77.7.11'
    $new = $new -replace '(?m)(version:\s*)"?77\.7\.7"?', '${1}77.7.11'
    $new = $new -replace '(?m)(serviceVersion:\s*)"?77\.7\.7"?', '${1}77.7.11'
    $new = $new -replace '(?m)(primeval-version:\s*)"?77\.7\.7"?', '${1}77.7.11'
    $new = $new -replace '77\.7\.7', '77.7.11'
    if ($new -ne $content) {
        Set-Content -Path $path -Value $new -Encoding UTF8 -NoNewline
        $fixed++
        Write-Host "Fixed: $($_.Directory.Name)\$($_.Name)"
    }
}
Write-Host ""
Write-Host "Done: $fixed files updated."
