$chartsPath = "C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts"
$files = Get-ChildItem -Path $chartsPath -Recurse -Filter "deployment.yaml"
$fixed = 0
$skipped = 0

$broken = "          envFrom:`r`n        - configMapRef:`r`n            name: korenet-topology-hydration`r`n        - configMapRef:`r`n            name: korenet-uv-hydration`r`n        resources:"
$correct = "          envFrom:`r`n            - configMapRef:`r`n                name: korenet-topology-hydration`r`n            - configMapRef:`r`n                name: korenet-uv-hydration`r`n          resources:"

foreach ($f in $files) {
    $content = [System.IO.File]::ReadAllText($f.FullName)
    if ($content.Contains("          envFrom:`r`n        - configMapRef:")) {
        $new = $content.Replace($broken, $correct)
        [System.IO.File]::WriteAllText($f.FullName, $new)
        $fixed++
    } else {
        $skipped++
    }
}

Write-Host "Fixed: $fixed"
Write-Host "Skipped: $skipped"
