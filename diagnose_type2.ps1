$charts = 'C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts'
$file = Get-ChildItem $charts -Recurse -Filter 'deployment.yaml' | 
  Where-Object { [IO.File]::ReadAllText($_.FullName) -match 'nindent 8' } | 
  Select-Object -First 1
Write-Host "File: $($file.FullName)"
Write-Host "--- envFrom/nindent context ---"
$content = [IO.File]::ReadAllText($file.FullName)
# Find all lines near nindent 8
$lines = $content -split '\n'
for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -match 'envFrom|nindent 8') {
        $start = [Math]::Max(0, $i-2)
        $end = [Math]::Min($lines.Count-1, $i+3)
        Write-Host "Lines $($start+1)-$($end+1):"
        for ($j = $start; $j -le $end; $j++) {
            Write-Host "  [$($j+1)] |$($lines[$j])|"
        }
        Write-Host ""
    }
}
