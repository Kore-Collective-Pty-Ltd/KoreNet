param(
    [string]$OutputDirectory = (Join-Path ([IO.Path]::GetTempPath()) ('korekyc-libvips-' + [guid]::NewGuid().ToString('N'))),
    [switch]$UpgradeLibheif
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (Test-Path -LiteralPath $OutputDirectory) { throw 'Use a new output directory; existing work is never overwritten.' }
New-Item -ItemType Directory -Path $OutputDirectory | Out-Null
$provenance = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'native/sharp-zlib-ng-provenance.json') | ConvertFrom-Json

function Download-Verified([string]$Uri, [string]$Name, [string]$ExpectedHash) {
    $destination = Join-Path $OutputDirectory $Name
    Invoke-WebRequest -Uri $Uri -OutFile $destination
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $destination).Hash.ToLowerInvariant() -ne $ExpectedHash) {
        throw "Download hash mismatch: $Name"
    }
}

function Replace-Once([string]$Text, [string]$Before, [string]$After) {
    if ([regex]::Matches($Text, [regex]::Escape($Before)).Count -ne 1) {
        throw 'Vendor recipe does not match the reviewed source.'
    }
    return $Text.Replace($Before, $After)
}

Download-Verified "https://github.com/lovell/sharp-libvips/archive/$($provenance.vendorCommit).tar.gz" 'vendor.tar.gz' $provenance.vendorSourceSha256
Download-Verified 'https://github.com/zlib-ng/zlib-ng/archive/refs/tags/2.3.3.tar.gz' 'zlib-ng.tar.gz' $provenance.zlibNgSourceSha256
Download-Verified "https://github.com/zlib-ng/zlib-ng/commit/$($provenance.patchCommit).patch" 'crc-fix.patch' $provenance.patchSha256
& tar -xzf (Join-Path $OutputDirectory 'vendor.tar.gz') -C $OutputDirectory
if ($LASTEXITCODE -ne 0) { throw 'Vendor source extraction failed.' }
$vendor = Join-Path $OutputDirectory "sharp-libvips-$($provenance.vendorCommit)"
Copy-Item -LiteralPath (Join-Path $OutputDirectory 'zlib-ng.tar.gz'), (Join-Path $OutputDirectory 'crc-fix.patch'), (Join-Path $PSScriptRoot 'zlib-ng-regression.c') -Destination $vendor
$recipePath = Join-Path $vendor 'build/posix.sh'
$recipe = [IO.File]::ReadAllText($recipePath).Replace("`r`n", "`n")
$recipe = Replace-Once $recipe 'export MAKEFLAGS="-j$(nproc)"' 'export MAKEFLAGS="-j8"'
$download = '$CURL https://github.com/zlib-ng/zlib-ng/archive/${VERSION_ZLIB_NG}.tar.gz | tar xzC ${DEPS}/zlib-ng --strip-components=1'
$replacement = "printf '$($provenance.zlibNgSourceSha256)  %s/zlib-ng.tar.gz\n' " + '"${PACKAGE}" | sha256sum -c -' + "`n" +
    'tar xzf ${PACKAGE}/zlib-ng.tar.gz -C ${DEPS}/zlib-ng --strip-components=1'
$recipe = Replace-Once $recipe $download $replacement
$patchCommands = "printf '$($provenance.patchSha256)  %s/crc-fix.patch\n' " + '"${PACKAGE}" | sha256sum -c -' + "`n" +
    'patch --batch --fuzz=0 -p1 < ${PACKAGE}/crc-fix.patch'
$recipe = Replace-Once $recipe ('cd ${DEPS}/zlib-ng' + "`n") ('cd ${DEPS}/zlib-ng' + "`n" + $patchCommands + "`n")
$regression = @'
gcc ${CFLAGS} -I${TARGET}/include ${PACKAGE}/zlib-ng-regression.c ${TARGET}/lib/libz.a -o ${DEPS}/zlib-ng-check
for scenario in combine-negative generate-negative combine-minimum generate-minimum; do
  ${DEPS}/zlib-ng-check "$scenario"
done
'@
$regression = $regression.Replace("`r`n", "`n").TrimEnd("`r", "`n")
$recipe = Replace-Once $recipe ('make install/strip' + "`n`n" + 'mkdir ${DEPS}/ffi') ('make install/strip' + "`n" + $regression + "`n`n" + 'mkdir ${DEPS}/ffi')
$recipe = Replace-Once $recipe '$CURL -O https://raw.githubusercontent.com/lovell/sharp-libvips/main/THIRD-PARTY-NOTICES.md' 'cp ${PACKAGE}/THIRD-PARTY-NOTICES.md .'
if ($UpgradeLibheif) {
    $heifHash = 'd0c02b4b0e978f34a1974b6f3eea7975a537bf7a9195ffeea38e7242ff316fdd'
    Download-Verified 'https://github.com/strukturag/libheif/releases/download/v1.23.4/libheif-1.23.4.tar.gz' 'libheif-1.23.4.tar.gz' $heifHash
    Copy-Item -LiteralPath (Join-Path $OutputDirectory 'libheif-1.23.4.tar.gz') -Destination $vendor
    $versionsPath = Join-Path $vendor 'versions.properties'
    $versions = Replace-Once ([IO.File]::ReadAllText($versionsPath)) 'VERSION_HEIF=1.23.2' 'VERSION_HEIF=1.23.4'
    [IO.File]::WriteAllText($versionsPath, $versions, [Text.UTF8Encoding]::new($false))
    $heifDownload = '$CURL https://github.com/strukturag/libheif/releases/download/v${VERSION_HEIF}/libheif-${VERSION_HEIF}.tar.gz | tar xzC ${DEPS}/heif --strip-components=1'
    $heifReplacement = "printf '$heifHash  %s/libheif-1.23.4.tar.gz\n' " + '"${PACKAGE}" | sha256sum -c -' + "`n" +
        'tar xzf ${PACKAGE}/libheif-1.23.4.tar.gz -C ${DEPS}/heif --strip-components=1'
    $recipe = Replace-Once $recipe $heifDownload $heifReplacement
}
[IO.File]::WriteAllText($recipePath, $recipe, [Text.UTF8Encoding]::new($false))
[pscustomobject]@{
    status = 'PREPARED_NOT_BUILT'
    vendorDirectory = $vendor
    recipeSha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $recipePath).Hash.ToLowerInvariant()
    libheifVersion = $(if ($UpgradeLibheif) { '1.23.4' } else { '1.23.2' })
    productionExecuted = $false
} | ConvertTo-Json