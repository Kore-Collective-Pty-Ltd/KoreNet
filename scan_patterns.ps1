$cp = 'C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts'
$literalBad = 0
$nindentBad = 0
$nindentFiles = @()
$literalFiles = @()

foreach ($f in Get-ChildItem -Path $cp -Recurse -Filter 'deployment.yaml') {
    $c = [IO.File]::ReadAllText($f.FullName)
    $hasLiteral = $c -match '(?m)^        - configMapRef:'
    $hasNindent = $c -match '(?s)envFrom:.*?nindent 8'
    if ($hasLiteral) { $literalBad++; $literalFiles += $f.FullName }
    if ($hasNindent) { $nindentBad++; $nindentFiles += $f.FullName }
}

Write-Host "Literal bad (8sp dash - configMapRef): $literalBad"
Write-Host "nindent 8 inside envFrom block: $nindentBad"
Write-Host ""
Write-Host "nindent files:"
$nindentFiles | ForEach-Object { Write-Host "  $_" }
