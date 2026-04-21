# Module Whitepaper · 20-Worker Partition

Each worker owns exactly 4 module slugs. Workers author bespoke content into
a worker-scoped Python file under
`docs/whitepapers/build/content/workers/<worker_id>.py` so the parent session
can merge 20 branches into one PR without dict-collisions.

Quality floor = PR #4486 batch 1 (koreledger … koreaudit). Authoring brief
at `docs/whitepapers/build/AUTHORING_BRIEF_MODULES.md` is mandatory reading.

## Tier A remaining (25 slugs, workers 01-07 + part of 08)

### W01 — Corridors · Accounts
- koredex                         → `KoreDex.Module` (sovereign DEX)
- nostromanagement                → `NostroManagement.Module`
- corridormanagement              → `CorridorManagement.Module`
- unifiedaccountview              → `UnifiedAccountView.Module`

### W02 — Regulation · Safety
- regulatorygateway               → `RegulatoryGateway.Module`
- watchdog                        → `Watchdog.Module`
- mlg-anomalyhunt                 → `MLG.AnomalyHunt.Module`
- korequantum                     → `KoreQuantum.Module`

### W03 — Atomic · On/Off-Ramp
- atomicsettlement                → `AtomicSettlement.Module`
- atomicswap                      → `AtomicSwap.Module`
- onofframp                       → `OnOffRamp.Module`
- sovereignescrow                 → `SovereignEscrow.Module`

### W04 — Settlement · Clearing
- rtgsconnector                   → `RTGSConnector.Module`
- settlementclearing              → `SettlementClearing.Module`
- paymentfinality                 → `PaymentFinality.Module`
- koreoracle                      → `KoreOracle.Module`

### W05 — Monetary · FX · Tokenisation
- moneysupply                     → `MoneySupply.Module`
- fx                              → `FX.Module`
- tokenization-pipeline           → `Tokenization.Module` + `TokenLaunch.Module`
- internationalreceptors          → `InternationalReceptors.Module`

### W06 — Card Stack · Genesis
- korecard-stack                  → `KoreCardOrchestrator.Module` + `KoreCardGateway.Module` + `CardTokenVault.Module` + `CardProcessor.Module`
- accountsorchestrator            → `KoreNet.AccountsOrchestrator.Module`
- sentinel-extensions             → `Sentinel.Escalation.Module` + `Sentinel.Inbound.Module` + `Sentinel.Persona.Module`
- genesis-pipeline                → `PreGenesisReadiness` + `GenesisFinalization` + `PostGenesisVerification` (under `src/modules/`)

### W07 — Sovereign Activation Services
- sovereign-activation-services   → SA suite (Approvals · Bankserv · Cases · Channel · Clearing · Compliance · GLControl · Payments · Sentinel · Treasury · VisibilityEngine, all `.SA` under `src/modules/`)
- korerouter                      → `KoreRouter.Module`
- koretunnel                      → `KoreTunnel.Module`
- koresafe                        → `KoreSafe.Module`

## Tier B (55 slugs, workers 08-20)

### W08
- korepassport, korepay, korepayx, korevalues

### W09
- koredoctor, koreorch, koreglobal, korenow

### W10
- korenext, koreops, koretradex, kores2siban

### W11
- koresshdelivery, korepaymentmirror, koreguard, korerecognition

### W12
- korevaultdao, korevirtualcardmanager, korechain-orchestration, apikoremesh

### W13
- payblockx, quantumhandshake, flashloan, flashmint

### W14
- bitcoinservice, cryptohostservice, smartcontracts, supersonic

### W15
- satellitemesh, globalmesh, togglemanagement, liquiditycard

### W16
- ual, ucc, ufg, ull

### W17
- uma, usa, kma, kesf

### W18
- kcsa, alie, ifich, gssc

### W19
- inspectorgadget, generalbenjii-allocation, generalbenjii-commandcenter, nft

### W20
- exchangeliquidity, enterprise-orchestration, paymentdiagnostics, paymentreconciliation
- messagingrail-adapters, genesisblock07, licksovereign     ← W20 has 7 to bring the total to 80

## Collision protocol

- Each worker writes to `docs/whitepapers/build/content/workers/w<NN>.py`
  exporting dicts `MODULES_W<NN>`, `DOCTRINE_W<NN>`, `ARCHITECTURE_W<NN>`,
  `SECURITY_W<NN>`, `OPERATIONS_W<NN>`, `INTERFACES_W<NN>`,
  `ADJACENCY_W<NN>`, `DEPLOYMENT_W<NN>`, `RISK_REGISTER_W<NN>`,
  `REFERENCES_W<NN>`, and a list `ORDER_W<NN>`.
- Parent merge-step auto-imports every `w*.py` and concatenates into the
  existing `*_EXTRA` dicts with collision-guard RuntimeError if any slug
  repeats across workers.
- Every slug in a worker's ORDER must be unique within its 4-item set.
