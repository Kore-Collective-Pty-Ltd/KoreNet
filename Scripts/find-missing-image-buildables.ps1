param(
    [string]$RepoRoot = "C:\Code\KoreNetFinal\KoreNet",
    [string]$AcrName = "korenetsacr"
)

$ErrorActionPreference = "Stop"

$scanFiles = Get-ChildItem -Path (Join-Path $RepoRoot "*") -Recurse -File -Include *.yml,*.yaml,*.json,*.md,*.txt,*.ps1,*.sh,*.csproj,Dockerfile
$rx = [regex]'korenetsacr\.azurecr\.io/([a-zA-Z0-9._\-/]+)'

$declared = foreach ($f in $scanFiles) {
    $content = Get-Content $f.FullName -Raw -ErrorAction SilentlyContinue
    if (-not $content) { continue }
    foreach ($m in $rx.Matches($content)) {
        $m.Groups[1].Value.ToLower()
    }
}
$declared = $declared | Sort-Object -Unique

$acrRepos = az acr repository list --name $AcrName -o json | ConvertFrom-Json
$acrRepos = $acrRepos | ForEach-Object { $_.ToLower() } | Sort-Object -Unique

$missing = $declared | Where-Object { $acrRepos -notcontains $_ } | Sort-Object

$dockerfiles = Get-ChildItem -Path (Join-Path $RepoRoot "*") -Recurse -File -Filter Dockerfile | Select-Object -ExpandProperty FullName

$buildable = @()
$ambiguous = @()
$unmapped = @()

foreach ($repo in $missing) {
    if ($repo -match '^bitnami/' -or $repo -match '/$' -or $repo -eq 'charts') { continue }

    $leaf = ($repo -split '/')[-1].ToLower()
    $cands = @($dockerfiles | Where-Object { $_.ToLower().Contains($leaf) })

    if ($cands.Count -eq 1) {
        $buildable += [pscustomobject]@{ repo = $repo; dockerfile = $cands[0] }
    }
    elseif ($cands.Count -gt 1) {
        $ambiguous += [pscustomobject]@{ repo = $repo; count = $cands.Count }
    }
    else {
        $unmapped += $repo
    }
}

Write-Host "MISSING_TOTAL=$($missing.Count)"
Write-Host "BUILDABLE_UNIQUE=$($buildable.Count)"
Write-Host "AMBIGUOUS=$($ambiguous.Count)"
Write-Host "UNMAPPED=$($unmapped.Count)"
Write-Host "---BUILDABLE---"
$buildable | ForEach-Object { "{0}|{1}" -f $_.repo, $_.dockerfile }
