# KoreNet Mobile — Setup

## Prerequisites

- .NET SDK 10 (`dotnet --version` ≥ 10.0.300)
- .NET MAUI workloads: `android`, `ios` (iOS requires macOS for builds)
- Android SDK with platform `android-36` and build-tools
  - On this machine: `%LOCALAPPDATA%\Android\Sdk` (has 34/35/36). The default
    `C:\Program Files (x86)\Android\android-sdk` lacks API 36 — pass
    `-p:AndroidSdkDirectory` if the SDK lives elsewhere.

## Build

```powershell
cd KoreNetMobileApp
dotnet restore
dotnet build -f net10.0-android -c Debug -p:AndroidSdkDirectory="$env:LOCALAPPDATA\Android\Sdk"
```

## Environment selection

```powershell
dotnet build -c Release -p:AppEnvironment=Staging
```

Values: `Local`, `Development`, `Integration`, `Uat`, `Staging`, `Production`.
Debug defaults to Development; Release defaults to Production.

## App variants

`-p:AppVariant=SuperAdmin` / `InspectorGadget` produce side-by-side installs
with distinct application IDs (`cloud.korenet.mobile.superadmin` etc.).

## Tests

```powershell
cd KoreNetMobileApp.Tests
dotnet test
```

The test project compiles the app's platform-free source files directly (the
MAUI head can't be referenced from a plain test assembly). Keep new domain/API
logic MAUI-free so it stays testable.
