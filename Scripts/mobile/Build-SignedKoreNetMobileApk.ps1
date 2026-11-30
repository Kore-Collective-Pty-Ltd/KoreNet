<#
.SYNOPSIS
  Builds and release-signs the KoreNet Mobile Android APK with the shared KoreNet release key.

.DESCRIPTION
  Owner/CI-run. Retrieves the documented signing identity (CN=KoreNet Chat, alias korenet-chat,
  PKCS12) from Key Vault under the CALLER's own Azure identity, signs via MSBuild env: indirection
  so no password appears on a command line or in logs, verifies with apksigner, and deletes the
  temporary keystore. See docs/mobile/release.md.

.EXAMPLE
  pwsh -File Scripts/mobile/Build-SignedKoreNetMobileApk.ps1
  pwsh -File Scripts/mobile/Build-SignedKoreNetMobileApk.ps1 -AppVariant SuperAdmin
#>
[CmdletBinding()]
param(
    [ValidateSet('Production', 'Staging', 'Uat', 'Integration', 'Development')]
    [string] $AppEnvironment = 'Production',
    [ValidateSet('', 'SuperAdmin', 'InspectorGadget')]
    [string] $AppVariant = '',
    [string] $KeyVaultName = 'koreconfigsa',
    [string] $AndroidSdkDirectory = (Join-Path $env:LOCALAPPDATA 'Android\Sdk'),
    [string] $OutputDirectory = (Join-Path $PSScriptRoot '..\..\artifacts\mobile')
)

$ErrorActionPreference = 'Stop'
$repoRoot = Resolve-Path (Join-Path $PSScriptRoot '..\..')
$project = Join-Path $repoRoot 'KoreNetMobileApp\KoreNetMobileApp.csproj'
$work = Join-Path ([IO.Path]::GetTempPath()) ("korenet-sign-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $work | Out-Null

function Get-VaultSecret([string] $name) {
    $value = az keyvault secret show --vault-name $KeyVaultName --name $name --query value -o tsv 2>$null
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($value)) {
        throw "Key Vault secret '$name' unavailable in '$KeyVaultName' (fail-closed; check 'az login' and Key Vault Secrets User)."
    }
    return $value
}

try {
    $keystorePath = Join-Path $work 'korenet-release.p12'
    [IO.File]::WriteAllBytes($keystorePath, [Convert]::FromBase64String((Get-VaultSecret 'KORENET-CHAT-ANDROID-KEYSTORE-B64')))

    $props = @{}
    foreach ($line in ((Get-VaultSecret 'KORENET-CHAT-ANDROID-KEYSTORE-PROPERTIES') -split "`r?`n")) {
        if ($line -match '^\s*([^#=]+?)\s*=\s*(.*)$') { $props[$Matches[1]] = $Matches[2].Trim() }
    }
    foreach ($required in 'storePassword', 'keyAlias', 'keyPassword') {
        if (-not $props[$required]) { throw "Signing properties missing '$required' (fail-closed)." }
    }

    $env:KORENET_ANDROID_STORE_PASS = $props['storePassword']
    $env:KORENET_ANDROID_KEY_PASS = $props['keyPassword']

    $publishArgs = @(
        'publish', $project, '-c', 'Release', '-f', 'net10.0-android',
        "-p:AppEnvironment=$AppEnvironment",
        "-p:AndroidSdkDirectory=$AndroidSdkDirectory",
        '-p:AndroidPackageFormat=apk',
        '-p:AndroidKeyStore=true',
        "-p:AndroidSigningKeyStore=$keystorePath",
        "-p:AndroidSigningKeyAlias=$($props['keyAlias'])",
        '-p:AndroidSigningStorePass=env:KORENET_ANDROID_STORE_PASS',
        '-p:AndroidSigningKeyPass=env:KORENET_ANDROID_KEY_PASS',
        '-o', $OutputDirectory, '-nologo'
    )
    if ($AppVariant) { $publishArgs += "-p:AppVariant=$AppVariant" }

    & dotnet @publishArgs
    if ($LASTEXITCODE -ne 0) { throw "dotnet publish failed ($LASTEXITCODE)." }

    $apk = Get-ChildItem $OutputDirectory -Filter '*-Signed.apk' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $apk) { throw 'Signed APK not produced.' }

    $apksigner = Get-ChildItem (Join-Path $AndroidSdkDirectory 'build-tools') -Recurse -Filter 'apksigner.bat' |
        Sort-Object FullName -Descending | Select-Object -First 1
    if (-not $apksigner) { throw 'apksigner not found in Android SDK build-tools.' }

    & $apksigner.FullName verify --verbose --print-certs $apk.FullName
    if ($LASTEXITCODE -ne 0) { throw 'APK signature verification failed.' }

    $hash = (Get-FileHash $apk.FullName -Algorithm SHA256).Hash
    [pscustomobject]@{ Apk = $apk.FullName; Sha256 = $hash; Environment = $AppEnvironment; Variant = ($AppVariant ? $AppVariant : 'Standard') }
}
finally {
    Remove-Item Env:KORENET_ANDROID_STORE_PASS, Env:KORENET_ANDROID_KEY_PASS -ErrorAction SilentlyContinue
    Remove-Item $work -Recurse -Force -ErrorAction SilentlyContinue
}
