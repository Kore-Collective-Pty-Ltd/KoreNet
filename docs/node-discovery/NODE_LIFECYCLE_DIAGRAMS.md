# Node Lifecycle Diagrams — Actual Behaviour

Compact diagrams of the **actual** lifecycle per node type, with the first
failing / overstating transition marked. Statuses: `[OK]` observed working,
`[~]` observed-but-overstating, `[X]` confirmed failure, `[?]` unverified,
`[n/a]` not applicable.

---

## 1. FNB node pair (the most complete implementation)

```
DISCOVERY ─ BOOTSTRAP ─ IDENTITY ─ REGISTRATION ─ TRUST ─ AUTHORISATION ─ SESSION ─ SUBSCRIBE ─ SYNC ─ OPERATIONAL
   manifest    env+k8s    env ids    Agent OS reg*   int.     vault binding      n/a-ext   rail-events   shadow    int. OK
                                    (fail-open)     cap-     READ_LEDGER etc.            fnb-ledger    ledger    ext. ?
                                                    neg.                                 -sync        watermark
                                                     │                                                     ▲
                                                     └─ internal peer negotiation only                     └─ first-failing: external bank session never established (creds optional)

fnb-agent-node readiness ladder (evidence-derived, fail-closed):
CREDENTIAL_PENDING → ENDPOINT_PENDING → NETWORK_BLOCKED → AUTH_PENDING →
BANK_AGENT_REACHABLE → VAULT_READY → LEDGER_READY → SERVICEBUS_READY → SYNC_READY → PRODUCTION_READY
                          ▲
                          └─ first gate that withholds readiness when creds absent
   * Agent OS registration only attempted if KORENET_PRIME_URL set; failure does not block startup
```

## 2. Generic bank-agent-node — first failing transition at SUBSCRIPTIONS→acceptance

```
BOOTSTRAP ─ IDENTITY ─ REGISTRATION ─ TRUST ─ SESSION ─ SUBSCRIBE ─ FORWARD ─ OPERATIONAL
 env only    env ids     n/a (no      n/a     n/a      rail-events  ICI POST   conduit
 bank creds             reg. call)             <slug>-   ▲            │
 by design                                      ledger-  │            ▼
                                                sync    └─ CONFIRMED: non-2xx ingestor still → complete_message + events_forwarded++
                                                                 (GAP-001: silent loss, metric inflation)
```

## 3. Edge tier — desired vs deployed

```
DESIRED (edge-gateway):
BOOTSTRAP ─ IDENTITY ─ PAIRING GUARD ─ PROXY ─ (opt) SFTP COLLECT
 env+KV      edge id    require active    403 deny      pinned host key
                        trusted pairing   503 no-upstream
                                          502 upstream-fail
DEPLOYED (reality):
BOOTSTRAP ─ nginx config ─ PROXY to api-<region>.korenet.cloud
              ▲
              └─ first-failing: intended edge-gateway image never deployed (GAP-010)
                 readiness probe = nginx /health (always 200)
```

## 4. KSSCP institutional bootstrap — internal trust, fail-closed at first failed stage

```
BankOnboardingRequest
  → [1-8] WhitelistAutomationService   (institution→mandate→sovereignty→AP→cert→consent→policy→allowlists)  [OK]
  → [9]  node-registered   registries.Node.Put(BN-<inst>)          [OK]
  → [10] capability-discovery   declared ∩ delegated               [OK]
  → [11] trusted-pairing   NodePairingIdentity PAIR-<bn>-<edge>    [OK] (fails if no effective delegation)
  → [12] operational-connectivity   KoreQuantumHandshake           [~]  ← validates CLAIMS vs registries, not a live bank endpoint
        → trust-activated → KrptEvents.TrustNodePaired             [OK]
```
The stage-12 name ("operational connectivity") overstates the guarantee — it is
institutional trust validation, not a connected bank session (GAP-017).

## 5. Control-plane registration (NodeManagement)

```
RegisterNodeAsync:
  generate NODE-... KoreID
  → POST fabric-data /entities (mesh_node, status="Active")   [EnsureSuccessStatusCode]
  → POST korechain /nodes/register                            [~] fire-and-forget, response unchecked
  → log Node.Registered
  → return NodeResult(true, "Active")                          [~] Active regardless of korechain outcome
  ▲
  └─ GAP-002: Active assumed; GetHealthAsync()=true always; GetNodeHealthAsync maps missing→0→"Healthy"
```

## 6. KIP "vault handshake" — synthetic

```
POST /api/v1/kip/...  [AllowAnonymous]
  → EvaluateHandshakeAsync
       vaultId non-empty → "Standard Bank edge handshake via KIP vault-pairing-verify"  [~] no external call
       vaultId empty     → PENDING_BANK_PROVISION (fails) unless KIP_SKIP_LIVE_HANDSHAKE / override
  → writes KipSovereign.vault-pairing-verify audit record
  → Success computed excluding *OpenBanking* steps                            [~] GAP-008
  → SyncStatus="Synced" only if openBankingSuccess else "Pending" (still returns success)
  ▲
  └─ GAP-006: anonymous endpoint + defaults → synthetic success + audit minting without a bank
```

## 7. Fleet heartbeat / Agent OS

```
agent → POST /api/v1/fleet/agents/heartbeats  OR  bus agent.heartbeat → FleetHeartbeatBusConsumerService
                                                                       → Redis (if present) else ConcurrentDictionary
korenet-prime startup:
  FLEET_SEED_ON_STARTUP=true (default) → seed roster + record_heartbeat("healthy") for each   [~] synthetic
benjii-prime → POST korenet-prime /api/v1/agents/register (only if KORENET_PRIME_URL) → fail-open  [~]
  ▲
  └─ GAP-004/005/011/015: synthetic seeds; fail-open reg; heartbeat written by notification path not liveness
```

## 8. Recovery behaviour (verified)

```
fnb-ledger-sync-worker:   peek-lock; complete/abandon/dead-letter; MAX_DELIVERY_ATTEMPTS=5;
                          SequenceTracker resolves highest seq from shadow_ledger store (SQL) → survives restart [OK]
bank-agent-node SB loop:  reconnect on drop with exponential backoff (_SB_BACKOFF_MAX_S); no durable business state [OK-ish]
benjii-prime VectorMesh:  VECTORMESH_PATH snapshot persist+restore; failure events [OK]
korenet-prime registry:   in-memory → all registrations lost on restart [X]
agent-heartbeat store:    in-memory fallback loses all heartbeat state on restart [X when Redis absent]
quantumhandshake-module:  in-memory sessions → all sessions lost on restart [X]
```
