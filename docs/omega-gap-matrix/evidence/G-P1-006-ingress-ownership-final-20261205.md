# Ingress host+path ownership audit (G-P1-006)
Generated: 2026-12-05T09:21:37.840415+00:00
Hosts: 803 | Ingresses: 701 | Path collisions: 2 (contested backends: 0)

| Host+Path | Winner | Winner ready | Claimants | Backends | Flags |
|---|---|---|---|---|---|
| `dex.korenet.cloud/` (Prefix) | default/dex-dashboard -> dex-dashboard (2026-05-08) | 1 | 2 | 1 | SAME_BACKEND |
| `fnb.korenet.cloud/api` (Prefix) | korenet/korenet-tenants-api -> korenet-akskoreneet-korenet-api (2026-06-13) | 2 | 2 | 1 | SAME_BACKEND |
