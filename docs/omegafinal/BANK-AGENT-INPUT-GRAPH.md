# Bank-Agent Input Graph

Every inbound interface of the `*-agent-node` / `edge-*` tier, verified from
deployment env (kubectl), code (`services/bank-agent-node`, `services/edge-gateway`,
`services/fnb-agent-node`), and Service Bus metadata. Snapshot 2026-10-04.

## Per-agent input surface (standardbank-agent-node — representative)

```
                    ┌─────────────────────────────────────────────┐
                    │   standardbank-agent-node (korenet ns, AKS) │
                    │   NOW 0/0 — fleet scaled to zero            │
                    └─────────────────────────────────────────────┘
   INBOUND                                        OUTBOUND
   ─────────────────────────────────────          ─────────────────────────────
   1. POST /api/v1/bank/event                      POST {ICI_WEBHOOK_URL}
      (pairing-guard checked)                         /api/v1/inward/bank-api/statement
      ← "universal-settlement or corridor               signed X-Kore-Signature
         upstream" — KoreNet-internal pushers            (HMAC / ICI_WEBHOOK_SECRET)

   2. POST /api/v1/{bank_slug}/agent/ledger-event
      (pairing-guard + slug match)
      ← docstring: "bank-ledger-ingestion"          GET {KORENET_EDGE_UPSTREAM}/health
        — NO such deployment exists; actual            (edge-* only: api-*.korenet.cloud)
        observed writer = "KoreNet universal
        settlement sync" (narrative in rows)

   3. PULL rail-events/<bank>-ledger-sync
      via EDGE_INSTRUCTION_BUS_URL conn string
      ← publisher: NOT IDENTIFIED (subs at 0/0,
        no bank-authenticated publisher evidenced)
```

## Inbound interfaces per component

| Component | Inputs | Auth on input | Observed producer |
|---|---|---|---|
| `*-agent-node` | `POST /api/v1/bank/event`; `POST /api/v1/{slug}/agent/ledger-event`; SB pull `rail-events/<bank>-ledger-sync` | PairingGuard headers (`X-KoreNet-Pairing-Id`, `X-KoreNet-Message-Class`); slug match; SB conn string | internal pushes only (correlationId `escrow-0x…`, narratives "KoreNet universal settlement sync") |
| `edge-<bank>-<region>` | same code base + file collect (`collect.py`) for bank file drop | same | only KoreNet API health pings observed in logs |
| `inward-confirmation-ingestor` | `POST /api/v1/inward/*` ONLY | `X-Kore-Signature` HMAC (ICI_WEBHOOK_SECRET) | agent pod IPs (statements); 127.0.0.1 loopback (the 2 MT910s) |

## Env wiring (standardbank-agent-node, kubectl — values, not just names)

```
KORENET_EDGE_NODE_ID   = agent-standardbank
KORENET_BANK_SLUG/BIC  = standardbank / SBZAZAJJ
ICI_WEBHOOK_URL        = http://inward-confirmation-ingestor.default.svc.cluster.local   (OUTBOUND only)
UNIVERSAL_SETTLEMENT_URL = http://universal-settlement.korenet.svc.cluster.local
BANK_SERVICE_BUS_TOPIC = rail-events
BANK_SERVICE_BUS_SUBSCRIPTION = standardbank-ledger-sync
ICI_WEBHOOK_SECRET     = edge-gateway-secrets/iciWebhookSecret
EDGE_INSTRUCTION_BUS_URL = edge-gateway-secrets/serviceBusConnection
NO bank API endpoint · NO bank credentials · NO mTLS material
```

## External bank-side components upstream? — exhaustive check

| Candidate | Finding |
|---|---|
| Bank-hosted workload / cluster | None found. `aks-korenet-banks-southafricanorth` `bank-<bic>` namespaces = 0 pods |
| H2H / SFTP receiver | edge-gateway `collect` exists in code; ČSOB MultiCash collector CronJob suspended; no live receiver observed |
| SWIFT gateway | none deployed |
| Private endpoint / VPN-ER to a bank | none found in network discovery |
| rail-events publisher | unidentified; `mcp-eventbus` subscription exists (internal bridge) |
| Public ingress `inward-confirmations.korenet.cloud` | exists (nginx) — designed bank boundary; no inbound bank traffic observed in log window |

## Verdict

Every arrow feeding the bank-agent tier terminates **inside KoreNet**. The agent
tier is a canonicalisation/relay stage: `nodeId` marks which relay forwarded a
record, not who authored it. No bank-controlled writer exists anywhere upstream
in the observed estate.
