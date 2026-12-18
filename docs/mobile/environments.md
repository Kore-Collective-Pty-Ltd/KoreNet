# KoreNet Mobile — Environments

| Environment | Base URL | LICK required | Remote config |
|---|---|---|---|
| Local | `https://localhost:7001/api` | no | — |
| Development | `https://api.dev.korenet.cloud/api` | yes | enabled |
| Integration | `https://api.int.korenet.cloud/api` | yes | enabled |
| UAT | `https://api.uat.korenet.cloud/api` | yes | enabled |
| Staging | `https://api.staging.korenet.cloud/api` | yes | enabled |
| Production | `https://api.korenet.cloud/api` | yes | enabled |

- Selected at compile time via `-p:AppEnvironment=...` (see `setup.md`).
- **Do not** read `Environment.GetEnvironmentVariable` for config: env vars
  don't exist on Android/iOS and silently resolve to defaults — this bug class
  previously produced unsigned "signed" requests and is banned.
- Signing credentials/keystores are never in source control. Android signing
  config is injected by CI; see `release.md`.
- Switching environment is a rebuild, not a runtime toggle — a settings-page
  env switcher is only appropriate for authorised technical builds and is not
  currently exposed.
