# Ingress host+path ownership audit (G-P1-006)
Generated: 2026-12-05T08:47:08.704841+00:00
Hosts: 803 | Ingresses: 701 | Path collisions: 10 (contested backends: 8)

| Host+Path | Winner | Winner ready | Claimants | Backends | Flags |
|---|---|---|---|---|---|
| `accounts.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-unified-account-view -> korenet-akskoreneet-unified-account-view (2026-09-30) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `assets.korenet.cloud/` (Prefix) | korenet/controlcenter -> controlcenter-frontend (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `command.korenet.cloud/` (Prefix) | korenet/controlcenter -> controlcenter-frontend (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `control.korenet.cloud/` (Prefix) | korenet/controlcenter -> controlcenter-frontend (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `dex.korenet.cloud/` (Prefix) | default/dex-dashboard -> dex-dashboard (2026-05-08) | 1 | 2 | 1 | SAME_BACKEND |
| `entities.korenet.cloud/` (Prefix) | korenet/controlcenter -> controlcenter-frontend (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `entitires.korenet.cloud/` (Prefix) | korenet/controlcenter -> controlcenter-frontend (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `fnb.korenet.cloud/api` (Prefix) | korenet/korenet-tenants-api -> korenet-akskoreneet-korenet-api (2026-06-13) | 2 | 2 | 1 | SAME_BACKEND |
| `ops.korenet.cloud/` (Prefix) | korenet/ops-dashboard -> command-dashboard (2026-09-30) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `partners.korenet.cloud/` (Prefix) | korenet/controlcenter -> controlcenter-frontend (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
