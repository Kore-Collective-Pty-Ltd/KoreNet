# FleetTools WIP Assessment — KoreNet.API build-break claim

**Date:** investigation run against working tree at HEAD (latest commit touching
`FleetToolsClient/` = `ce1d276310` "Working-tree sync").
**Verdict:** The WIP described in the task no longer reproduces. The file was
found, it is **tracked and live**, and `FleetToolsOptions.ApiKey` **exists**.
`dotnet build FleetToolsClient/FleetToolsClient.csproj` → **0 errors**.

## What was searched

- `rg "FleetToolsClient|FleetToolsOptions"` across the whole repo.
- Filesystem glob `**/*FleetTool*` (covers ignored/untracked files too).
- `git status --porcelain` (all untracked entries), `git ls-files FleetToolsClient/`,
  `git log -S "ApiKey"`, `git log --all -- "KoreNet.API/**/FleetTools*"`,
  stash inspection (`stash@{3}` "wip-fleet-unrelated").
- `KoreNet.API/KoreNet.API.csproj` read for compile globs.

## The file — found, but not where expected, and not dead

| Path | Status |
|---|---|
| `FleetToolsClient/Security/FleetToolsAuthHandler.cs` | **TRACKED**, committed in `ce1d276310`. The only file repo-wide matching "Security path + references `FleetToolsOptions.ApiKey`". |
| `FleetToolsClient/FleetToolsHttpClient.cs` | Defines `public sealed class FleetToolsOptions` at **line 136**; `public string? ApiKey { get; set; }` at **line 145** (with fallback doc comment to `KORENET_API_KEY`). |
| `FleetToolsClient/DependencyInjection.cs` | Wires the handler at **line 23** (`AddTransient(_ => new Security.FleetToolsAuthHandler(opts))`) and **line 31** (`.AddHttpMessageHandler<Security.FleetToolsAuthHandler>()`). The handler is live DI plumbing, not dead code. |
| `KoreNet.API/Security/` | Contains **no** FleetTools file — only bank-portal attributes (`AbnAmro…`, `Fnb…`, `StandardBank…`, `Ecb…`, `BankingPortalScope.cs`, `KrptHsmFailureClassifier.cs`, `TeamsEmbedStaticPathPolicy.cs`). |
| Elsewhere | No other `.cs` file references `FleetToolsOptions`. `FleetToolsClient.csproj` is referenced by ~20 `*.Module` csprojs and transitively by `KoreNet.API` (see `KoreNet.API/packages.lock.json` "FleetToolsClient": "[1.0.0, )"). |

There are **no untracked `.cs` files anywhere** in the repo. Untracked entries are
only: `docs/whitepapers/courses/kore-academy/capstone/`, `estate/sql/estate_audit.db`,
`estate/wave-001-params/`, `estate/wave-001-worker-chunks.json`, and a stray
root-level `nul` file (see `artifact-policy.md`).

## What breaks — current state: nothing

- `dotnet build FleetToolsClient/FleetToolsClient.csproj` → succeeded, 0 warnings,
  0 errors (verified this run).
- `FleetToolsOptions.ApiKey` exists at `FleetToolsClient/FleetToolsHttpClient.cs:145`,
  so `FleetToolsAuthHandler.cs:19` (`options.ApiKey ?? …KORENET_API_KEY`) compiles.
- `git log -S ApiKey` shows **both** the handler file **and** the `ApiKey`
  property were committed together in `ce1d276310`. The described failure —
  `CS0117: 'FleetToolsOptions' does not contain a definition for 'ApiKey'` —
  was true **only while the handler was uncommitted WIP before that sync
  commit** (or on a branch where the handler existed without the property).

## How the reported break mechanism works (for the record)

`KoreNet.API/KoreNet.API.csproj` is an SDK-style project with the implicit
`**/*.cs` compile glob and only `Compile Remove` exclusions (lines 15–45; no
cross-directory `Compile Include`). Therefore **any `.cs` file dropped anywhere
under `KoreNet.API/` — e.g. a pasted `KoreNet.API/Security/FleetToolsAuthHandler.cs`
copy — is silently pulled into the KoreNet.API compilation** without touching the
csproj. If such a copy referenced a member that didn't exist yet in that
snapshot, the API build would fail with no csproj diff to explain it. That is
almost certainly the incident the task describes; the stray copy is gone now and
the property exists regardless.

## Recommended disposition

**Keep — the file is already completed, not dead WIP.**

- Do **NOT** delete `FleetToolsClient/Security/FleetToolsAuthHandler.cs`:
  `DependencyInjection.cs:23` and `:31` reference it; deleting it breaks the
  `FleetToolsClient` build (`CS0234`) and removes fail-closed bearer
  authentication on every outbound fleet API call.
- If a **duplicate copy** is later found under `KoreNet.API/` (or any other
  project dir), delete the *copy* — the implicit-glob hazard means duplicates
  compile into the wrong assembly. None exists today.
- Optional tidy (not required): `FleetToolsOptions` lives at the bottom of
  `FleetToolsHttpClient.cs`; moving it to `FleetToolsOptions.cs` is cosmetic.
- Optional hardening: a duplicate-type guard is unnecessary, but reviewers should
  treat any new `KoreNet.API/**/*.cs` that isn't deliberate as suspect — the
  implicit glob gives no manifest-level signal.

## Evidence

```
$ dotnet build FleetToolsClient/FleetToolsClient.csproj
Build succeeded.  0 Warning(s)  0 Error(s)

$ git log -S "ApiKey" --oneline -- FleetToolsClient/FleetToolsHttpClient.cs
ce1d276310 Working-tree sync: accumulated module, service, script and doc changes

$ git ls-files FleetToolsClient/Security/FleetToolsAuthHandler.cs
FleetToolsClient/Security/FleetToolsAuthHandler.cs

$ git status --porcelain -- KoreNet.API/
(no output — nothing untracked or modified)
```
