# KoreNet Companion (foundation capability #9)

Universal mobile + desktop companion for KoreNet — a .NET MAUI app (Windows,
Android, iOS, MacCatalyst) that surfaces the live operational posture and
Command Centre rollups from the KoreNet Prime Agent OS, **offline-first**.

## Projects

| Project | TFM | Role |
|---|---|---|
| `KoreNet.Companion.Core` | `net10.0` | Typed Agent OS client, models, posture map, offline last-known-good cache, offline-first `CompanionService`. Platform-agnostic + fully unit-tested. |
| `KoreNet.Companion.Core.Tests` | `net10.0` | xUnit suite (10 tests) — client parsing, posture mapping, offline fallback, cache age. |
| `KoreNet.Companion` | MAUI multi-target | The app: DI-wired `MainViewModel` + mission-control `MainPage` (posture banner, fleet/threat/compliance/risk, offline banner, refresh). |

## Offline-first
`CompanionService.RefreshAsync()` calls the live Agent OS, caches the result,
and on network failure returns the last-known-good snapshot flagged
`FromCache=true` with its age — so the app stays useful with no connectivity.
The UI shows an amber "Offline — showing cached data" banner when stale.

## Test the core (verified)

```powershell
cd clients/korenet-companion
dotnet test KoreNet.Companion.Core.Tests/KoreNet.Companion.Core.Tests.csproj
# -> Passed! Failed: 0, Passed: 10
```

## Build the app

```powershell
# Windows (requires the win-x64 runtime pack; see note below)
dotnet build clients/korenet-companion/KoreNet.Companion -f net10.0-windows10.0.19041.0 -r win-x64
# Android
dotnet build clients/korenet-companion/KoreNet.Companion -f net10.0-android
# iOS (requires a paired Mac)
dotnet build clients/korenet-companion/KoreNet.Companion -f net10.0-ios
```

> The Windows head pulls the `Microsoft.NETCore.App.Runtime.Mono.win-x64`
> runtime pack; on a fully-provisioned SDK host with network this restores
> normally. The Core library + tests build and pass standalone.

## Configuration
`MauiProgram` sets the Agent OS base URL (`https://api.korenet.cloud` by
default) — point it at the internet-facing gateway that fronts the internal
`korenet-prime` ClusterIP. Override via MAUI configuration / secure storage in
production. The app is read-only (observability); it never mutates state.
