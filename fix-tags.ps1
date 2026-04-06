$chartsDir = "C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts"
$fixed = 0
$skipped = 0

Get-ChildItem $chartsDir -Recurse -Filter "values.yaml" | ForEach-Object {
    $path = $_.FullName
    $content = Get-Content $path -Raw -Encoding UTF8
    
    # Replace all 77.7.7 image tags but not 8.5.0 (external images)
    $new = $content -replace '\btag: "?77\.7\.7"?', 'tag: 77.7.11'
    $new = $new -replace '\bimageTag: "?77\.7\.7"?', 'imageTag: 77.7.11'
    
    if ($new -ne $content) {
        Set-Content -Path $path -Value $new -Encoding UTF8 -NoNewline
        $fixed++
        Write-Host "Fixed: $($_.Directory.Name)\$($_.Name)"
    } else {
        $skipped++
    }
}

Write-Host ""
Write-Host "Done: $fixed files updated, $skipped unchanged."
