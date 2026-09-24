$projects = @(
    "GSSC.Module",
    "KoreCardOrchestrator.Module",
    "KoreNet.AccountsOrchestrator.Module",
    "KoreNet.SAPaymentVisibility.Module",
    "MLG.AnomalyHunt.Module",
    "Sentinel.Inbound.Module",
    "src\KoreNet.Data",
    "Sentinel\KoreNet.Sentinel.Worker"
)

$base = "c:\Code\KoreNetFinal\KoreNet"

foreach ($p in $projects) {
    $d = Join-Path $base "$p\Migrations"
    if (-not (Test-Path $d)) { Write-Host "$p - NO Migrations dir"; continue }
    $names = Get-ChildItem $d "*.cs" | Where-Object { $_.Name -notmatch "Designer|Snapshot" } | ForEach-Object { $_.BaseName -replace "^\d+_","" }
    $dupes = $names | Group-Object | Where-Object { $_.Count -gt 1 }
    if ($dupes) {
        Write-Host "$p DUPES: $(($dupes | ForEach-Object { $_.Name }) -join ', ')"
        foreach ($dup in $dupes) {
            Get-ChildItem $d "*.cs" | Where-Object { $_.Name -notmatch "Designer|Snapshot" -and $_.BaseName -match "_$($dup.Name)$" } | Select-Object Name | ForEach-Object { Write-Host "    $($_.Name)" }
        }
    } else {
        Write-Host "$p OK ($($names.Count) migrations)"
    }
}
