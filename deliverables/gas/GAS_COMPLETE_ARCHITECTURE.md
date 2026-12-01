# GAS_ARCHITECTURE_REGISTER

Generated: 2026-10-14T08:13:41.326704+00:00 — commit `0f132cc648de7fdaba7655a608b2eb9ebe2cbd27` (`fix/fastapi-redis`)

## Component map

```
services/golden-age-system/
  goldenage/
    config.py        env parsing + provisioned-surface report
    lick.py          HMAC-SHA256 LICK sign/verify
    evidence.py      vendored shared evidence primitives
    blueprint.py     vendored canonical verifier (byte-parity guarded)
    store.py         SqlServerStore (gas.* schema) + VolatileStore
    events.py        transactional outbox → Service Bus dispatcher
    receipts.py      shape validation, hash+signature verify, ingest
    genesis.py       13-state lifecycle, evidence-gated transitions
    gates.py         gates 01–10 + certification manifest
    capabilities.py  capability register
    desired_state.py desired/observed manifests + drift report
    korechain.py     Block 07 RPC probe
    app.py           FastAPI surface
  migrations/001_golden_age_system.sql   gas.* schema (reviewed pipeline)
  tests/                                 12 tests, all passing
  Dockerfile · requirements.txt · pytest.ini · README.md
deploy/golden-age-system/                k8s.yaml + ingress.yaml (mTLS)
```

## Data flow

```
receipt → shape-validate → canonical SHA-256 recompute → LICK verify
        → persist (idempotent) → audit → outbox intent
        → dispatcher → Service Bus (korenet-gas-events)

evaluate → load persisted chain → blueprint verifier → report
         → persist evaluation → audit → events (completed / error / notify)

genesis → entry criteria per state → verified evidence only
        → transition + audit; BLOCKED retains unmet criteria
```

## Security model

Fleet JWT (RS256, issuer `auth.korenet.cloud`, audience `korenet-fleet`)
on mutating routes when `GAS_AUTH_ENFORCE=true`. Receipt LICK signatures
enforced regardless. Secrets via Key Vault CSI — never committed.
