$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$root = Split-Path $PSScriptRoot
$assets = [ordered]@{
    crest = 'korenation_crest.png'
    seal = 'korenation_seal.png'
    logo = 'korelation_logo.png'
    omega_full = 'korenation_branding_full_transparent.png'
}
$icons = @()
foreach ($entry in $assets.GetEnumerator()) {
    $source = Join-Path $root "assets/branding/$($entry.Value)"
    $image = [System.Drawing.Image]::FromFile($source)
    $bitmap = [System.Drawing.Bitmap]::new(128, 128)
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $stream = [System.IO.MemoryStream]::new()
    try {
        $graphics.Clear([System.Drawing.Color]::Transparent)
        $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $scale = [Math]::Min(128.0 / $image.Width, 128.0 / $image.Height)
        $width = [int][Math]::Round($image.Width * $scale)
        $height = [int][Math]::Round($image.Height * $scale)
        $graphics.DrawImage($image, [int]((128 - $width) / 2), [int]((128 - $height) / 2), $width, $height)
        $bitmap.Save($stream, [System.Drawing.Imaging.ImageFormat]::Png)
        $icons += [ordered]@{ name = $entry.Key; source = "assets/branding/$($entry.Value)"; sourceSha256 = (Get-FileHash $source -Algorithm SHA256).Hash.ToLowerInvariant(); src = 'data:image/png;base64,' + [Convert]::ToBase64String($stream.ToArray()); mimeType = 'image/png'; sizes = @('128x128') }
    } finally {
        $stream.Dispose()
        $graphics.Dispose()
        $bitmap.Dispose()
        $image.Dispose()
    }
}
$manifest = [ordered]@{ brand = 'KoreNation'; profile = 'omega_full'; usage = 'Display branding only; not transaction attestation or certification'; icons = $icons }
$json = $manifest | ConvertTo-Json -Depth 6
foreach ($service in @('koreops', 'korebridge', 'onekore')) {
    $destination = Join-Path $root "Tools/mcp-$service-server/src/branding.json"
    [System.IO.File]::WriteAllText($destination, $json + "`n", [System.Text.UTF8Encoding]::new($false))
}
Write-Output 'Generated embedded KoreNation icons for KoreOps, KoreBridge and OneKore.'