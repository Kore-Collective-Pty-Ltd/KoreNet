$chartsPath = "C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts"
$out = @()
Get-ChildItem -Path $chartsPath -Recurse -Filter "deployment.yaml" | ForEach-Object {
    $c = [System.IO.File]::ReadAllText($_.FullName)
    if ($c -match '(?ms)readinessProbe.*?        - configMapRef:') {
        $out += $_.FullName
    }
}
$out | Out-File "C:\Code\KoreNetFinal\KoreNet\b2_files.txt"
Write-Host "Done: $($out.Count) files written to b2_files.txt"
