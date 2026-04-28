# Fix: remove {{- if .Values.livenessProbe }} wrapper from volumeMounts sections
# This wrapper was accidentally disabling sentinel config file mounts in 38 charts
# after livenessProbe was set to {} (falsy) in c09c2c1232

$chartsBase = "Infrastructure\helm\korenet-umbrella\charts"
$chartNames = @(
    "auth", "banking", "blockchainswiftbridge", "bonds", "certifications",
    "crypto", "digitalbridge", "fiatbridge", "frontliners", "globalmesh-dashboard",
    "globalpassport", "governance", "governance-dashboard", "itt", "jurist",
    "keymanagement", "kip", "koredex", "koreexchange", "korefleet",
    "korepayx", "omnibridge", "payblockx", "payments", "paystack",
    "rememberme", "revolut", "rrr", "sahara", "sentinel-krpt-api",
    "sentinel-live-monitor", "sentinel-omniview", "smartcity", "sovereignbridge",
    "topology", "transaction-gate", "uv", "wise"
)

$fixedCount = 0
$missingCount = 0

foreach ($chartName in $chartNames) {
    $filePath = "$chartsBase\$chartName\templates\deployment.yaml"
    if (-not (Test-Path $filePath)) {
        Write-Host "MISSING: $filePath"
        $missingCount++
        continue
    }

    $lines = Get-Content $filePath
    $result = [System.Collections.Generic.List[string]]::new()
    $i = 0
    $changed = $false

    while ($i -lt $lines.Count) {
        $line = $lines[$i]

        if ($line -match '\{\{-?\s*if\s+\.Values\.livenessProbe\s*\}\}') {
            # Skip this {{- if .Values.livenessProbe }} line
            # Copy the block content, but skip the closing {{- end }}
            $changed = $true
            $i++
            $depth = 0
            while ($i -lt $lines.Count) {
                $innerLine = $lines[$i]
                if ($innerLine -match '\{\{-?\s*if\b') {
                    $depth++
                }
                if ($innerLine -match '\{\{-?\s*end\s*\}\}') {
                    if ($depth -eq 0) {
                        $i++  # skip the matching {{- end }}
                        break
                    }
                    $depth--
                }
                $result.Add($innerLine)
                $i++
            }
        } else {
            $result.Add($line)
            $i++
        }
    }

    if ($changed) {
        $result | Set-Content $filePath
        Write-Host "Fixed: $chartName"
        $fixedCount++
    } else {
        Write-Host "No match (already fixed?): $chartName"
    }
}

Write-Host ""
Write-Host "Summary: Fixed=$fixedCount  Missing=$missingCount"
