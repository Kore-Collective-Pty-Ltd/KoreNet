$helmRoot = "C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella"
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)

$files = Get-ChildItem -Path $helmRoot -Filter "deployment.yaml" -Recurse
Write-Host "Total deployment.yaml files: $($files.Count)"

$patched  = 0
$skipped  = 0
$warnings = 0

foreach ($f in $files) {
    $content = [System.IO.File]::ReadAllText($f.FullName)

    # Skip if already patched
    if ($content -match 'name: krpt-config') {
        $skipped++
        continue
    }

    # Skip if no sentinel-config at all
    if ($content -notmatch 'name: sentinel-config') {
        continue
    }

    $original = $content

    # ---- volumeMount patch (flexible indentation) ----
    $content = [regex]::Replace($content,
        '(?m)([ ]+- name: sentinel-config\r?\n[ ]+mountPath: /config/sentinel\r?\n[ ]+readOnly: true)',
        {
            param($m)
            $block = $m.Value
            $krpt  = $block -replace 'sentinel-config','krpt-config' -replace '/config/sentinel','/config/krpt'
            $krpt + "`n" + $block
        })

    # ---- volume patch (flexible indentation) ----
    $content = [regex]::Replace($content,
        '(?m)([ ]+- name: sentinel-config\r?\n[ ]+configMap:\r?\n[ ]+name: korenet-sentinel-yaml)',
        {
            param($m)
            $block = $m.Value
            $krpt  = $block -replace 'sentinel-config','krpt-config' -replace 'korenet-sentinel-yaml','korenet-krpt-yaml'
            $krpt + "`n" + $block
        })

    if ($content -ne $original) {
        [System.IO.File]::WriteAllText($f.FullName, $content, $utf8NoBom)
        $patched++
        Write-Host "PATCHED: $($f.FullName)"
    } else {
        $warnings++
        Write-Host "WARNING - no change: $($f.FullName)"
    }
}

Write-Host ""
Write-Host "Done. Patched: $patched  |  Skipped (already have krpt): $skipped  |  Warnings: $warnings"
