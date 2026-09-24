$outFile = ".\values-asia-minimal.yaml"
$dirs = Get-ChildItem ".\charts" -Directory | Where-Object { $_.Name -ne "charts" }
$sb = [System.Text.StringBuilder]::new()
foreach ($d in $dirs) {
    $null = $sb.AppendLine("$($d.Name):")
    $null = $sb.AppendLine("  replicaCount: 1")
    $null = $sb.AppendLine("  autoscaling:")
    $null = $sb.AppendLine("    enabled: false")
    $null = $sb.AppendLine("")
}
[System.IO.File]::WriteAllText((Resolve-Path ".").Path + "\values-asia-minimal.yaml", $sb.ToString(), [System.Text.Encoding]::UTF8)
Write-Host "Generated $outFile with $($dirs.Count) sub-chart overrides"
Get-Content $outFile | Select-Object -First 15
