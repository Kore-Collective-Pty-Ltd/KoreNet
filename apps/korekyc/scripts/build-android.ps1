param(
    [string]$JavaHome = 'C:\Program Files\Java\jdk-21',
    [string]$AndroidHome = "$env:LOCALAPPDATA\Android\Sdk"
)

$ErrorActionPreference = 'Stop'
$moduleRoot = Split-Path $PSScriptRoot -Parent
$originalPath = $env:PATH
$originalJava = $env:JAVA_HOME
$originalAndroid = $env:ANDROID_HOME
$originalSdk = $env:ANDROID_SDK_ROOT
if (-not (Test-Path "$JavaHome\bin\java.exe")) { throw 'JDK 21 is required; supply -JavaHome.' }
if (-not (Test-Path $AndroidHome)) { throw 'Android SDK is required; supply -AndroidHome.' }
try {
    $env:JAVA_HOME = $JavaHome
    $env:ANDROID_HOME = $AndroidHome
    $env:ANDROID_SDK_ROOT = $AndroidHome
    $env:PATH = "$JavaHome\bin;$AndroidHome\platform-tools;$originalPath"
    Push-Location $moduleRoot
    node scripts/assets.mjs
    if ($LASTEXITCODE -ne 0) { throw 'Asset generation failed.' }
    npm run android:sync
    if ($LASTEXITCODE -ne 0) { throw 'Android synchronization failed.' }
    & ./android/gradlew.bat -p android :app:testDebugUnitTest --no-daemon --console=plain
    if ($LASTEXITCODE -ne 0) { throw 'Android unit tests failed; APK publication refused.' }
    & ./android/gradlew.bat -p android :app:assembleDebug :app:assembleRelease --no-daemon --console=plain
    if ($LASTEXITCODE -ne 0) { throw 'Android compilation failed.' }
    $version = (Get-Content package.json -Raw | ConvertFrom-Json).version
    $output = Join-Path $moduleRoot 'release'
    New-Item -ItemType Directory -Force -Path $output | Out-Null
    $preview = Join-Path $output "KoreKYC-$version-preview.apk"
    Copy-Item android/app/build/outputs/apk/debug/app-debug.apk $preview -Force
    Copy-Item android/app/build/outputs/apk/release/app-release-unsigned.apk (Join-Path $output "KoreKYC-$version-release-unsigned.apk") -Force
    $signer = Get-ChildItem "$AndroidHome/build-tools/*/apksigner.bat" | Sort-Object FullName -Descending | Select-Object -First 1
    if (-not $signer) { throw 'apksigner is required for APK signature verification.' }
    & $signer.FullName verify --print-certs $preview
    if ($LASTEXITCODE -ne 0) { throw 'Preview APK signature verification failed.' }
    Write-Output "Built debug-signed preview: $preview"
    Write-Output 'Release artifact is unsigned. Neither artifact is production-certified.'
} finally {
    Pop-Location
    $env:PATH = $originalPath
    $env:JAVA_HOME = $originalJava
    $env:ANDROID_HOME = $originalAndroid
    $env:ANDROID_SDK_ROOT = $originalSdk
}