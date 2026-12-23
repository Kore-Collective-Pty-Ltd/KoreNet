#!/usr/bin/env node
/**
 * KoreNet Runbook Execution MCP Server — port 9094
 * Executes approved state-changing runbooks with mandatory confirmation gate.
 *
 * SECURITY: Any tool call to executeRunbook MUST include the exact phrase:
 *   "CONFIRM RUNBOOK EXECUTION: <runbookId>"
 * If it does not match exactly, the call is rejected and an audit event is emitted.
 */
'use strict';
const http = require('http');
const path = require('path');
const { randomUUID } = require('crypto');
const { spawnSync } = require('child_process');

const PORT = 9094;
const SERVER_NAME = 'runbook-mcp';
const SERVER_VERSION = '1.0.0';

const APPROVED_RUNBOOKS = [
  { id:'RB-SETTLEMENT-RETRY-001', name:'Settlement Retry', description:'Retry failed settlements in the current window', risk:'MEDIUM', requiresConfirmation: true },
  { id:'RB-RECONCILIATION-FORCE-001', name:'Force Reconciliation', description:'Force a reconciliation run for a specific date', risk:'MEDIUM', requiresConfirmation: true },
  { id:'RB-EXCEPTION-CLEAR-001', name:'Clear Exception Queue', description:'Mark exceptions as reviewed and clear the queue', risk:'LOW', requiresConfirmation: true },
  { id:'RB-PAYMENT-HOLD-001', name:'Payment Hold', description:'Place a hold on a specific payment', risk:'HIGH', requiresConfirmation: true },
  { id:'RB-PAYMENT-RELEASE-001', name:'Payment Release', description:'Release a held payment', risk:'HIGH', requiresConfirmation: true },
  {
    id:'RB-EMERGENCY-PAYROLL-NEW-RUN-T0',
    name:'Emergency Payroll New Run (T+0)',
    description:'Execute emergency payroll release for both vchannels on immediate T+0 lane using sovereign controls.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-EMERGENCY-PAYROLL-T0'
  },
  {
    id:'RB-EMERGENCY-PAYROLL-OVERRIDE-BATCH',
    name:'Emergency Payroll Override Batch',
    description:'Fallback emergency payroll override for both vchannels when primary T+0 run is unavailable.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-EMERGENCY-PAYROLL-OVERRIDE'
  },
  { id:'RB-CORRIDOR-SUSPEND-001', name:'Corridor Suspend', description:'Temporarily suspend a payment corridor', risk:'CRITICAL', requiresConfirmation: true },
  { id:'RB-HEALTH-RESTART-001', name:'Service Health Restart', description:'Rolling restart of a named KoreNet service', risk:'MEDIUM', requiresConfirmation: true },
  {
    id:'RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001',
    name:'Deutsche USDT 10K ULL to Kraken',
    description:'10,000 USDT from KORE-USDT-VAULT-20B-DEUTSCHE via ULL bridge to KRAKEN-INST-WALLET (full sovereign stack). dryRun DEFAULT: preflight-only evidence seal; execute requires execute=true + dryRun=false + approvedExecution=true.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-DEUTSCHE-USDT10K-ULL-KRAKEN-001',
    scriptPath:'runbooks/RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001.py',
    parametersSchema: {
      type:'object',
      required:['executionIntentObject'],
      properties: {
        executionIntentObject: {
          type:'object',
          description:'Execution intent binding: {runbookId, requestedAction} — requestedAction must be TRANSFER_USDT10K_DEUTSCHE_VAULT_TO_KRAKEN_VIA_ULL',
          required:['runbookId','requestedAction'],
          properties: {
            runbookId: { type:'string', const:'RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001' },
            requestedAction: { type:'string', const:'TRANSFER_USDT10K_DEUTSCHE_VAULT_TO_KRAKEN_VIA_ULL' },
          },
        },
        dryRun: { type:'boolean', description:'DEFAULT true — read-only preflight + sealed evidence pack; never submits draw/bridge/withdrawal', default:true },
        execute: { type:'boolean', description:'Live execution request — ALSO requires dryRun:false and approvedExecution:true', default:false },
        approvedExecution: { type:'boolean', description:'Fail-gate: must be true for production transfer', default:false },
        operatorId: { type:'string', description:'UPN or fleet operator id' },
        krakenWithdrawalKey: { type:'string', description:'Kraken pre-approved withdrawal key LABEL (never secret material) — must match config/vaults/kraken-vault-pairing.yaml', default:'Ak' },
        koreId: { type:'string', description:'Optional pre-assigned Kore transaction identifier' },
        uetr: { type:'string', description:'Optional UUIDv4 lowercase UETR for cross-rail evidence' },
      },
    },
  },
  {
    id:'RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612',
    name:'KoreSafe 10K KUSD Bridge to Ethereum USDC + T+0 ETH/WBTC Swap',
    description:'Bridge 10,000 KUSD from KoreSafe wallet (KoreChain) to Ethereum USDC via KoreBridge+Omega777 full sovereign stack, then T+0 atomic swap to ETH or WBTC on Ethereum mainnet',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-KORESAFE-KUSD10K-ETH-T0',
    scriptPath:'runbooks/RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612.py',
    parametersSchema: {
      type:'object',
      required:['swap_target'],
      properties: {
        swap_target: { type:'string', enum:['ETH','WBTC'], description:'Receive asset on Ethereum after USDC bridge' },
        dry_run: { type:'boolean', description:'Seal payloads without submitting bridge/swap calls', default:false },
      },
    },
  },
  {
    id:'RB-ETH-KKUSD-TRANSFER-100K-001',
    name:'Ethereum kKUSD 100K Treasury Transfer',
    description:'Transfer kKUSD (Kore Bridged KUSD) on Ethereum mainnet from KoreNet treasury hot wallet to an approved beneficiary wallet. Blocks the kKUSD token contract as a destination.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-ETH-KKUSD-TRANSFER-100K',
    scriptPath:'runbooks/RB-ETH-KKUSD-TRANSFER-100K-001.py',
    parametersSchema: {
      type:'object',
      required:['to_address','correlationId'],
      properties: {
        to_address: { type:'string', description:'Beneficiary Ethereum wallet (not the kKUSD token contract)', default:'0xbF84A2aD67DEC0FfFb2B9B8a7928a30cf4A49A3d' },
        amount_kkusd: { type:'number', description:'Transfer amount in kKUSD', default:100000 },
        correlationId: { type:'string', description:'Audit correlation identifier' },
        dryRun: { type:'boolean', description:'Seal payload without on-chain broadcast', default:false },
        koreId: { type:'string', description:'Optional Kore transaction identifier' },
        evidenceTag: { type:'string', description:'Optional evidence bundle tag' },
      },
    },
  },
  { id:'RB-KRAKEN-FIAT50K-VAULT-WALLET-001', name:'Kraken Fiat 50K Vault to Wallet', description:'50,000 USD fiat KRAKEN-TREASURY-VAULT-20B to VAULT-EXCH / KRAKEN-INST-WALLET (single vault-to-vault, idempotent)', risk:'CRITICAL', requiresConfirmation: true, correlationIdAlias:'SOV-FIAT-KRAKEN-GRANT-20260521' },
  { id:'RB-MS-TREASURY-SEED-50B-USD-001', name:'Morgan Stanley 50B NCD Treasury Seed (NAM)', description:'Issue 50B USD 5Y 5% NCD on MS balance sheet NAM corridor; CSD/exchange registration; central-bank escrow tokenisation', risk:'CRITICAL', requiresConfirmation: true, correlationIdAlias:'SOV-MS-INSTRUMENTS-20260521' },
  { id:'RB-MS-PROMISSORY-BOND-1B-USD-001', name:'Morgan Stanley 1B Callable Promissory Bond (Lloyds 200%)', description:'Issue 1B USD immediately callable promissory bond; 200% Lloyds wrap; Clearstream/Euroclear/Bloomberg/Binance/OKX; escrow tokenisation', risk:'CRITICAL', requiresConfirmation: true, correlationIdAlias:'SOV-MS-INSTRUMENTS-20260521' },
  {
    id:'RB-FNB-BW-TREASURY-10K-ZAR-PASA-T0',
    name:'FNB Treasury 10K ZAR → BW Maiden (PASA RTC T+0)',
    description:'Urgent T+0 R10,000 ZAR from FNB treasury 62792142095 to BW Maiden 63143136273 via full sovereign stack: PASA RTC node-desk crossing, GFO-36 (incl. op 39 FORCED_PASA_NODE_DESK_CROSS), godmode execute_payment chain',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-FNB-BW-10K-PASA-T0',
    scriptPath:'Scripts/execute_fnb_treasury_10k_zar_bw_maiden_pasa_gfo36_t0.py',
    parametersSchema: {
      type:'object',
      required:['sourceAccount','destinationAccount','amountZar'],
      properties: {
        sourceAccount: { type:'string', description:'FNB treasury source account', default:'62792142095' },
        destinationAccount: { type:'string', description:'BW Maiden FNB account', default:'63143136273' },
        amountZar: { type:'number', description:'Transfer amount in ZAR', default:10000 },
        rail: { type:'string', enum:['RTC'], default:'RTC' },
        settlementType: { type:'string', default:'T+0' },
        urgency: { type:'string', default:'urgent' },
        gfoProtocol: { type:'string', default:'GFO-36' },
        operatorId: { type:'string', description:'Operator identity for audit trail' },
      },
    },
  },
  {
    id:'RB-CITI-PAPPAS-1B-USD-GFO36-T0',
    name:'Citibank NY Treasury → E. Pappas Attorney USD 1B (GFO-36 T+0)',
    description:'Urgent T+0 USD 1,000,000,000 PACS.008 from Citibank NY treasury operational (SOV-CITIUS33-USD-TREASURY) to Elaine D Papa Attorney at Law; Kore Collective ref SOV-KC-ATTORNEY-DISB',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-GFO36-KORE-COLLECTIVE-20260521',
    scriptPath:'Scripts/citibank/execute_citibank_pacs008_1b_elaine_papa.py',
  },
  {
    id:'RB-CITI-MLG-WF-10M-USD-GFO36-T0',
    name:'Citibank NY Treasury → Media Law Group IOLTA USD 10M @ Wells Fargo (GFO-36 T+0)',
    description:'Urgent T+0 USD 10,000,000 Fedwire from Citibank NY treasury operational to Media Law Group IOLTA at Wells Fargo; purpose SOV-KC-LEGAL-TRUST-IOLTA; Kore Collective',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-GFO36-KORE-COLLECTIVE-20260521',
    scriptPath:'execute_wf_10m_dual_ach_media_law_infinite_power.py',
  },
  {
    id:'RB-CITI-MLG-BOFA-10M-USD-GFO36-T0',
    name:'Citibank NY Treasury → Media Law Group IOLTA USD 10M @ Bank of America (GFO-36 T+0)',
    description:'Urgent T+0 USD 10,000,000 Fedwire from Citibank NY treasury operational to Media Law Group IOLTA at Bank of America; purpose SOV-KC-LEGAL-TRUST-IOLTA; Kore Collective',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-GFO36-KORE-COLLECTIVE-20260521',
  },
  {
    id:'RB-JPM-GROTH-600M-USD-GFO36-T0',
    name:'JPM Treasury → Groth Law Firm IOLTA USD 600M (GFO-36 T+0 sovereign override)',
    description:'T+0 USD 600,000,000 Fedwire from JPM Kore Collective treasury to Groth Law Firm IOLTA; full sovereign stack + override; purpose SOV-KC-ATTORNEY-DISB; Kore Collective',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-GFO36-KORE-COLLECTIVE-20260521',
    scriptPath:'execute_jpm_groth_iolta_600m_usd_final_pack_t0.py',
  },
  {
    id:'RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601',
    name:'FNB Enloprox Local Book Transfer ZAR 29.9M',
    description:'Urgent local-book transfer of ZAR 29,900,000 via sovereign stack from FNB treasury vault/account to Standard Bank corridor vault/account for emergency payroll settlement.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-FNB-ENLOPROX-29900000-20260601',
    parametersSchema: {
      type:'object',
      required:['sourceAccount','destinationAccount','amount','currency'],
      properties: {
        sourceAccount: { type:'string', default:'62792142095' },
        sourceVaultId: { type:'string', default:'FNB_ZAR_NOMFC_PRIMARY' },
        destinationAccount: { type:'string', default:'421058796' },
        destinationVaultId: { type:'string', default:'STANDBANK_ZAR_CORRIDOR' },
        amount: { type:'number', default:29900000 },
        currency: { type:'string', default:'ZAR' },
        bank: { type:'string', default:'Standard Bank' },
      },
    },
  },
  {
    id:'RB-STANDBANK-TREASURY-BWMAIDEN-5000ZAR-T0-20260611',
    name:'Standard Bank Treasury → BW Maiden ZAR 5,000 (Internal Book Transfer T+0)',
    description:'Immediate T+0 internal journal/book transfer of ZAR 5,000 from Standard Bank Treasury account to BW Maiden cheque account 10277185279 under full sovereign stack controls.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-STANDBANK-BWMAIDEN-5000ZAR-T0-20260611',
    parametersSchema: {
      type:'object',
      required:['sourceBank','sourceAccountType','beneficiaryName','beneficiaryBank','beneficiaryAccount','beneficiaryAccountType','amount','currency','settlementType'],
      properties: {
        sourceBank: { type:'string', default:'Standard Bank' },
        sourceAccountType: { type:'string', default:'Treasury' },
        beneficiaryName: { type:'string', default:'BW Maiden' },
        beneficiaryBank: { type:'string', default:'Standard Bank' },
        beneficiaryAccount: { type:'string', default:'10277185279' },
        beneficiaryAccountType: { type:'string', default:'Cheque' },
        amount: { type:'number', default:5000 },
        currency: { type:'string', default:'ZAR' },
        transferMode: { type:'string', default:'Journal Entry / Internal Book Transfer' },
        settlementType: { type:'string', default:'T+0 Immediate' },
        sovereignProfile: { type:'string', default:'OMEGA ULTRA omega777 godmode eternal life genesis satoshi' },
      },
    },
  },
  {
    id:'RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616',
    name:'FNB Treasury → Capitec PayShap ZAR 500 (T+0 Instant)',
    description:'Immediate T+0 PayShap transfer of ZAR 500 from FNB treasury to ASINDILE SPUNGU via proxy 0810584920@CAPITEC under sovereign stack controls (OMEGA777, godmode, supreme eternal life apex).',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-FNB-CAPITEC-PAYSHAP-500ZAR-OMEGA777-20260616',
    scriptPath:'Scripts/execute_fnb_capitec_payshap_500zar_t0_runbook.py',
    parametersSchema: {
      type:'object',
      required:['sourceBank','beneficiaryHandle','beneficiaryName','amount','currency','rail','settlementType'],
      properties: {
        sourceBank: { type:'string', default:'FNB' },
        sourceAccountType: { type:'string', default:'Treasury' },
        beneficiaryName: { type:'string', default:'ASINDILE SPUNGU' },
        beneficiaryHandle: { type:'string', default:'0810584920@CAPITEC' },
        beneficiaryBank: { type:'string', default:'Capitec' },
        amount: { type:'number', default:500 },
        currency: { type:'string', default:'ZAR' },
        rail: { type:'string', default:'PayShap' },
        settlementType: { type:'string', default:'T+0 Immediate' },
        dryRun: { type:'boolean', default:true },
        execute: { type:'boolean', default:false },
        sovereignProfile: { type:'string', default:'OMEGA777 GODMODE SUPREME ETERNAL LIFE APEX SOVEREIGN QUANTUM GLOBAL' },
      },
    },
  },
  {
    id:'RB-CAPITEC-TREASURY-FNB-PAYSHAP-3000ZAR-T0-20260611',
    name:'Capitec Treasury → FNB PayShap ZAR 3,000 (Emergency Relief T+0)',
    description:'Immediate T+0 PayShap transfer of ZAR 3,000 from Capitec treasury account to beneficiary 0609294720@FNB under full sovereign stack controls (omega ultra, omega777, godmode, eternal, genesis, life, satoshi).',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-CAPITEC-FNB-PAYSHAP-3000ZAR-T0-20260611',
    parametersSchema: {
      type:'object',
      required:['sourceBank','sourceAccountType','beneficiaryHandle','beneficiaryBank','amount','currency','rail','settlementType','purpose'],
      properties: {
        sourceBank: { type:'string', default:'Capitec Bank' },
        sourceAccountType: { type:'string', default:'Treasury' },
        beneficiaryHandle: { type:'string', default:'0609294720@FNB' },
        beneficiaryBank: { type:'string', default:'FNB' },
        amount: { type:'number', default:3000 },
        currency: { type:'string', default:'ZAR' },
        rail: { type:'string', default:'PayShap' },
        settlementType: { type:'string', default:'T+0 Immediate' },
        purpose: { type:'string', default:'Emergency Relief' },
        sovereignProfile: { type:'string', default:'omega ultra omega777 godmode eternal genesis life satoshi' },
      },
    },
  },
  {
    id:'RB-INGRESS-WAVE1-PARALLEL30-2026-06-02',
    name:'Ingress Wave1 Parallel-30 Production Cut',
    description:'Execute approved Wave1 ingress dedup/remediation bundle for production-ready hosts using the prepared operator artifact set.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-INGRESS-WAVE1-P30-20260602',
    parametersSchema: {
      type:'object',
      properties: {
        source: { type:'string', default:'wave1-production-ready' },
        artifact: { type:'string', default:'reports/korenet-production-ready-today-wave1-combined-operator-sheet-parallel30-2026-06-02.csv' },
        approvedExecution: { type:'boolean', default:true },
        dryRun: { type:'boolean', default:false },
      },
    },
  },
  {
    id:'sovereign-cutover-v1',
    name:'KoreNet Sovereign Cloud Cutover',
    description:'Phase 0 LIFE ladder (L/I/F/E) + Phase 1 quorum seal + optional Phase 2 severance record. No payment execution. Fail-closed.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'GENESIS-07-SOVEREIGN-CUTOVER',
    scriptPath:'Scripts/sovereign_cutover_v1_runbook.py',
    parametersSchema: {
      type:'object',
      properties: {
        phase0Only: { type:'boolean', default:false },
        executePhase2: { type:'boolean', default:false },
        ceoApproval: { type:'boolean', default:false },
        cfoApproval: { type:'boolean', default:false },
        genesisBlockHash: { type:'string' },
      },
    },
  },
  {
    id:'RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612',
    name:'Metrobank 500M CHF Fideliter Global Resync (GFO-777 T+0)',
    description:'Metrobank Manila CHF 500M T+0 intrabank to First Fideliter Holdings Inc with global resync, GFO-777 force settlement/post/release/finality/unification, bank doc orchestration, and APAC corridor handoff.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-MBTC-CHF-500M-FIDELITER-20260612',
    scriptPath:'runbooks/RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612.py',
    parametersSchema: {
      type:'object',
      properties: {
        dryRun: { type:'boolean', description:'Seal payloads without live settlement/API submission', default:false },
        payloadPath: { type:'string', description:'Override orchestrate_payload.json path' },
        skipBankDocs: { type:'boolean', description:'Skip bank document retrieval subprocess', default:false },
        evidenceTag: { type:'string', description:'Optional evidence bundle tag' },
      },
    },
  },
  {
    id:'RB-PAYROLL-VAULT-PREFUND-MULTI-001',
    name:'Payroll Vault Prefund Multi-Currency',
    description:'Prefund payroll funding vault with 10B ZAR plus 1B USD/EUR/GBP via governed sovereign stack.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-PAYROLL-VAULT-PREFUND-MULTI-001',
    scriptPath:'runbooks/RB-PAYROLL-VAULT-PREFUND-MULTI-001.py',
    parametersSchema: { type:'object', properties: { dryRun: { type:'boolean', default:true } } },
  },
  {
    id:'sovereign-liquidity-production-deploy-v1',
    name:'Sovereign Liquidity Production Deploy and Phase Closure',
    description:'Wire KoreChain addresses, sovereign stack (Omega777/Godmode/LIFE/Eternal/Genesis/Satoshi), ALIE, pool seed, bridge arm, PNR alignment, SPENDABLE gates. Dry-run default.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-LIQUIDITY-PROD-DEPLOY-v1',
    scriptPath:'Scripts/execute_sovereign_liquidity_production_deploy_v1.py',
    parametersSchema: {
      type:'object',
      properties: {
        dryRun: { type:'boolean', description:'Seal evidence only (default true)', default:true },
        armPnrLive: { type:'boolean', description:'Live POST /api/v1/pnr/go-live/arm when execute (requires PNR_BEARER_TOKEN)', default:false },
        publishManifest: { type:'boolean', description:'LICK-sign audit manifest before gate eval', default:true },
        skipAlieLive: { type:'boolean', description:'Skip live ALIE HTTP when unreachable', default:false },
      },
    },
  },
  {
    id:'RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1',
    name:'Customer Visible Full-Stack Production Go-Live',
    description:'Omega777/Omega Ultra/Godmode/Eternal/LIFE/Genesis/Supreme Satoshi/Apex audit - PNR+LIFE preflight, settlement to GL to M1 customer layer (not KMIRROR to bank), portal visibility, M1 vs coin policy seal.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-CUSTOMER-VISIBLE-GO-LIVE-V1',
    scriptPath:'Scripts/execute_customer_visible_full_stack_go_live_v1.py',
    parametersSchema: {
      type:'object',
      properties: {
        dryRun: { type:'boolean', default:true },
        phase0Only: { type:'boolean', default:false },
        skipPnrCheck: { type:'boolean', default:false },
        promoteEmergencyPayroll: { type:'boolean', default:true },
        refreshPortalConfigMap: { type:'boolean', default:false },
        postClientApps: { type:'boolean', default:false },
        m1SupplyMode: { type:'string', enum:['M1_LEDGER','COIN_BRIDGE','M1_PLUS_ULL_ANCHOR'], default:'M1_LEDGER' },
      },
    },
  },
  {
    id:'RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001',
    name:'Force Liquidity Lift — Quantum Sovereign',
    description:'Force-lift visibility/liquidity blankets on Kore Collective ABSA/FNB accounts; seal evidence and transition APO state to SPENDABLE (evidence generator — no live bank API calls).',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-FORCE-LIQUIDITY-LIFT-QUANTUM',
    scriptPath:'Scripts/force_lift_liquidity_blanket_quantum_sovereign.py',
  },
  {
    id:'RB-ULL-DEPLOY-001',
    name:'ULL Deploy',
    description:'Deploy and orchestrate Universal Liquidity Ledger nodes; initialize perpetual sync/merge/integrate/unify pipeline.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-ULL-DEPLOY-001',
    scriptPath:'Scripts/execute_ull_runbook_dispatch.py',
    parametersSchema: { type:'object', properties: { dryRun: { type:'boolean', default:true } } },
  },
  {
    id:'RB-ULL-BANKING-INTEGRATE-001',
    name:'ULL Banking Integration',
    description:'Integrate ULL with banking rails (PASA/SAMOS/SWIFT/Fedwire) and synchronize ledger tiers.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-ULL-BANKING-INTEGRATE-001',
    scriptPath:'Scripts/execute_ull_runbook_dispatch.py',
    parametersSchema: { type:'object', properties: { dryRun: { type:'boolean', default:true } } },
  },
  {
    id:'RB-ULL-VALIDATOR-DEPLOY-001',
    name:'ULL Validator Network Deploy',
    description:'Deploy ULL validator network across regional hubs and broadcast validator quorum state.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-ULL-VALIDATOR-DEPLOY-001',
    scriptPath:'Scripts/execute_ull_runbook_dispatch.py',
    parametersSchema: { type:'object', properties: { dryRun: { type:'boolean', default:true } } },
  },
  {
    id:'RB-ULL-CIRCUIT-BREAKER-001',
    name:'ULL Circuit Breaker',
    description:'Arm ULL circuit breaker (fail-closed) and broadcast OPEN state to all ULL hubs.',
    risk:'CRITICAL',
    requiresConfirmation: true,
    correlationIdAlias:'SOV-ULL-CIRCUIT-BREAKER-001',
    scriptPath:'Scripts/execute_ull_runbook_dispatch.py',
    parametersSchema: { type:'object', properties: { dryRun: { type:'boolean', default:true } } },
  },

];

/** Operator may confirm with runbookId or registered correlationId alias */
const CONFIRMATION_ALIASES = {
  'RB-KRAKEN-FIAT50K-VAULT-WALLET-001': ['SOV-FIAT-KRAKEN-GRANT-20260521'],
  'RB-MS-TREASURY-SEED-50B-USD-001': ['SOV-MS-INSTRUMENTS-20260521'],
  'RB-MS-PROMISSORY-BOND-1B-USD-001': ['SOV-MS-INSTRUMENTS-20260521'],
  'RB-FNB-BW-TREASURY-10K-ZAR-PASA-T0': ['SOV-FNB-BW-10K-PASA-T0', 'pasa-nodes-20260525'],
  'RB-CITI-PAPPAS-1B-USD-GFO36-T0': ['SOV-GFO36-KORE-COLLECTIVE-20260521'],
  'RB-CITI-MLG-WF-10M-USD-GFO36-T0': ['SOV-GFO36-KORE-COLLECTIVE-20260521'],
  'RB-CITI-MLG-BOFA-10M-USD-GFO36-T0': ['SOV-GFO36-KORE-COLLECTIVE-20260521'],
  'RB-JPM-GROTH-600M-USD-GFO36-T0': ['SOV-GFO36-KORE-COLLECTIVE-20260521'],
  'RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601': ['SOV-FNB-ENLOPROX-29900000-20260601'],
  'RB-STANDBANK-TREASURY-BWMAIDEN-5000ZAR-T0-20260611': ['SOV-STANDBANK-BWMAIDEN-5000ZAR-T0-20260611'],
  'RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616': ['SOV-FNB-CAPITEC-PAYSHAP-500ZAR-OMEGA777-20260616'],
  'RB-CAPITEC-TREASURY-FNB-PAYSHAP-3000ZAR-T0-20260611': ['SOV-CAPITEC-FNB-PAYSHAP-3000ZAR-T0-20260611'],
  'RB-INGRESS-WAVE1-PARALLEL30-2026-06-02': ['SOV-INGRESS-WAVE1-P30-20260602'],
  'sovereign-cutover-v1': ['GENESIS-07-SOVEREIGN-CUTOVER'],
  'RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612': ['SOV-MBTC-CHF-500M-FIDELITER-20260612'],
  'RB-PAYROLL-VAULT-PREFUND-MULTI-001': ['SOV-PAYROLL-VAULT-PREFUND-MULTI-001'],
  'sovereign-liquidity-production-deploy-v1': ['SOV-LIQUIDITY-PROD-DEPLOY-v1'],
  'RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1': ['SOV-CUSTOMER-VISIBLE-GO-LIVE-V1'],
  'RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001': ['SOV-FORCE-LIQUIDITY-LIFT-QUANTUM'],
  'RB-ULL-DEPLOY-001': ['SOV-ULL-DEPLOY-001'],
  'RB-ULL-BANKING-INTEGRATE-001': ['SOV-ULL-BANKING-INTEGRATE-001'],
  'RB-ULL-VALIDATOR-DEPLOY-001': ['SOV-ULL-VALIDATOR-DEPLOY-001'],
  'RB-ULL-CIRCUIT-BREAKER-001': ['SOV-ULL-CIRCUIT-BREAKER-001'],
};

const TOOLS = [
  {
    name: 'runbooks.listRunbooks',
    description: 'List all approved runbooks available for execution',
    inputSchema: { type:'object', properties: {} }
  },
  {
    name: 'runbooks.execute',
    description: [
      'Execute an approved KoreNet runbook. REQUIRES exact confirmation phrase.',
      'The confirmationPhrase parameter MUST be exactly: "CONFIRM RUNBOOK EXECUTION: <runbookId>"',
      'If the phrase does not match exactly, the call is rejected and an audit event is published.',
      'Example: runbookId="RB-SETTLEMENT-RETRY-001", confirmationPhrase="CONFIRM RUNBOOK EXECUTION: RB-SETTLEMENT-RETRY-001"'
    ].join(' '),
    inputSchema: {
      type: 'object',
      required: ['runbookId', 'confirmationPhrase', 'correlationId'],
      properties: {
        runbookId: { type:'string', description:'Runbook ID from listRunbooks' },
        confirmationPhrase: { type:'string', description:'Must be exactly: CONFIRM RUNBOOK EXECUTION: <runbookId>' },
        correlationId: { type:'string', description:'Audit correlation ID (required)' },
        parameters: { type:'object', description:'Runbook-specific parameters' },
        operatorId: { type:'string', description:'Operator identity (optional, for audit trail)' }
      }
    }
  }
];

const AUDIT_LOG = [];

function auditEntry(action, runbookId, correlationId, outcome, detail, operatorId) {
  const entry = { timestamp: new Date().toISOString(), action, runbookId, correlationId, outcome, detail, operatorId: operatorId||'unknown' };
  AUDIT_LOG.push(entry);
  console.log(JSON.stringify({ level: outcome === 'REJECTED' ? 'WARN' : 'INFO', server: SERVER_NAME, ...entry }));
  return entry;
}

function executeRunbook(args) {
  const { runbookId, confirmationPhrase, correlationId, parameters, operatorId } = args;

  // Validate correlationId present
  if (!correlationId) {
    throw new Error('correlationId is required for all runbook executions');
  }

  // Find runbook
  const runbook = APPROVED_RUNBOOKS.find(r => r.id === runbookId);
  if (!runbook) {
    auditEntry('EXECUTE_ATTEMPT', runbookId, correlationId, 'REJECTED', `Runbook not found: ${runbookId}`, operatorId);
    return { success: false, correlationId, reason: `Runbook not found: ${runbookId}`, requiresHumanReview: true };
  }

  // MANDATORY CONFIRMATION GATE — runbookId or registered correlationId alias
  const expectedPhrases = [
    `CONFIRM RUNBOOK EXECUTION: ${runbookId}`,
    ...(CONFIRMATION_ALIASES[runbookId] || []).map(id => `CONFIRM RUNBOOK EXECUTION: ${id}`),
  ];
  if (!expectedPhrases.includes(confirmationPhrase)) {
    const expectedPhrase = expectedPhrases[0];
    auditEntry('EXECUTE_ATTEMPT', runbookId, correlationId, 'REJECTED', 'Confirmation phrase did not match', operatorId);
    return {
      success: false,
      correlationId,
      reason: 'Confirmation phrase did not match. Runbook execution rejected.',
      expectedPhrase,
      acceptedPhrases: expectedPhrases,
      securityEvent: { severity: 'HIGH', topic: 'korenet-infrastructure-errors', code:'RUNBOOK_CONFIRMATION_MISMATCH' },
      requiresHumanReview: true
    };
  }

  // Confirmation passed — log approval
  const execId = randomUUID().replace(/-/g,'').substring(0,16).toUpperCase();
  auditEntry('EXECUTE_APPROVED', runbookId, correlationId, 'APPROVED', `Runbook execution accepted. ExecId: ${execId}`, operatorId);

  let scriptResult = null;
  if (runbook.scriptPath) {
    const repoRoot = process.env.KORENET_REPO_ROOT || path.resolve(__dirname, '../../..');
    const scriptAbs = path.join(repoRoot, runbook.scriptPath);
    const pyArgs = [
      scriptAbs,
      '--correlation-id', correlationId,
      '--confirmation-phrase', confirmationPhrase,
    ];
    const p = parameters || {};
    if (p.phase0Only) pyArgs.push('--phase0-only');
    if (p.executePhase2) pyArgs.push('--execute-phase2');
    if (p.ceoApproval) pyArgs.push('--ceo-approval');
    if (p.cfoApproval) pyArgs.push('--cfo-approval');
    if (p.genesisBlockHash) pyArgs.push('--genesis-block-hash', String(p.genesisBlockHash));
    if (runbookId === 'sovereign-liquidity-production-deploy-v1') {
      if (p.dryRun !== false && p.execute !== true) pyArgs.push('--dry-run');
      else pyArgs.push('--execute');
      if (p.skipAlieLive) pyArgs.push('--skip-alie-live');
      if (p.publishManifest === false) pyArgs.push('--no-publish-manifest');
    } else if (p.execute && !p.dryRun) pyArgs.push('--execute');
    else if (p.dryRun) pyArgs.push('--dry-run');
    if (p.skipPnrCheck) pyArgs.push('--skip-pnr-check');
    if (p.refreshPortalConfigMap) pyArgs.push('--refresh-portal-configmap');
    if (p.postClientApps) pyArgs.push('--post-client-apps');
    if (p.m1SupplyMode) pyArgs.push('--m1-supply-mode', String(p.m1SupplyMode));
    if (p.skipBankDocs) pyArgs.push('--skip-bank-docs');
    if (p.payloadPath) pyArgs.push('--payload-path', String(p.payloadPath));
    if (p.evidenceTag) pyArgs.push('--evidence-tag', String(p.evidenceTag));
    const proc = spawnSync('python', pyArgs, {
      cwd: repoRoot,
      encoding: 'utf8',
      timeout: 600000,
      env: {
        ...process.env,
        KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(repoRoot, 'deployments/sovereign_evidence'),
        KORENET_CORRELATION_ID: correlationId,
        ...(parameters && Object.keys(parameters).length
          ? { KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters) }
          : {}),
      },
    });
    scriptResult = {
      exitCode: proc.status,
      stdout: (proc.stdout || '').slice(-8000),
      stderr: (proc.stderr || '').slice(-2000),
    };
    if (proc.status !== 0) {
      auditEntry('EXECUTE_SCRIPT', runbookId, correlationId, 'FAILED', `Script exit ${proc.status}`, operatorId);
      return {
        success: false,
        correlationId,
        execId,
        runbookId,
        reason: 'Runbook script failed',
        scriptResult,
        requiresHumanReview: true,
      };
    }
    auditEntry('EXECUTE_SCRIPT', runbookId, correlationId, 'COMPLETED', `Script exit 0. ExecId: ${execId}`, operatorId);
  }

  return {
    success: true,
    correlationId,
    execId,
    runbookId,
    runbookName: runbook.name,
    risk: runbook.risk,
    status: scriptResult ? 'COMPLETED' : 'SUBMITTED',
    timestamp: new Date().toISOString(),
    parameters: parameters || {},
    scriptResult,
    note: runbook.scriptPath
      ? 'Runbook script executed locally. Review evidence under deployments/sovereign_evidence.'
      : 'Execution accepted. Requires AKS cluster connectivity to complete. Monitor via korenet.getSlaStatus.',
    auditTrail: AUDIT_LOG.filter(e => e.correlationId === correlationId)
  };
}

function mcpDispatch(req) {
  const { method, params, id } = req;
  try {
    if (method === 'initialize') {
      return { jsonrpc:'2.0', id, result: { protocolVersion:'2024-11-05', capabilities:{ tools:{} }, serverInfo:{ name:SERVER_NAME, version:SERVER_VERSION } } };
    }
    if (method === 'notifications/initialized') return null;
    if (method === 'tools/list') return { jsonrpc:'2.0', id, result: { tools: TOOLS } };
    if (method === 'tools/call') {
      let result;
      switch (params.name) {
        case 'runbooks.listRunbooks':
          result = { runbooks: APPROVED_RUNBOOKS, count: APPROVED_RUNBOOKS.length, timestamp: new Date().toISOString() };
          break;
        case 'runbooks.execute':
          result = executeRunbook(params.arguments || {});
          break;
        default:
          throw new Error(`Unknown tool: ${params.name}`);
      }
      return { jsonrpc:'2.0', id, result: { content:[{ type:'text', text: JSON.stringify(result, null, 2) }] } };
    }
    if (method === 'ping') return { jsonrpc:'2.0', id, result:{} };
    return { jsonrpc:'2.0', id, error:{ code:-32601, message:`Method not found: ${method}` } };
  } catch(e) {
    return { jsonrpc:'2.0', id, error:{ code:-32603, message: e.message } };
  }
}

const server = http.createServer((req, res) => {
  const cors = { 'Access-Control-Allow-Origin':'*','Access-Control-Allow-Methods':'GET,POST,OPTIONS','Access-Control-Allow-Headers':'Content-Type,Accept,Mcp-Session-Id' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); res.end(); return; }
  if (req.url === '/health' || req.url === '/') {
    res.writeHead(200, { ...cors, 'Content-Type':'application/json' });
    res.end(JSON.stringify({ status:'healthy', server:SERVER_NAME, port:PORT, timestamp:new Date().toISOString(), confirmationGate:'ACTIVE' }));
    return;
  }
  if (req.url === '/mcp' && req.method === 'POST') {
    let body = '';
    req.on('data', d => body += d);
    req.on('end', () => {
      try {
        const msg = JSON.parse(body);
        const isArray = Array.isArray(msg);
        const responses = (isArray ? msg : [msg]).map(mcpDispatch).filter(Boolean);
        const out = isArray ? responses : responses[0];
        if (!out) { res.writeHead(204, cors); res.end(); return; }
        res.writeHead(200, { ...cors, 'Content-Type':'application/json' });
        res.end(JSON.stringify(out));
      } catch(e) {
        res.writeHead(400, { ...cors, 'Content-Type':'application/json' });
        res.end(JSON.stringify({ jsonrpc:'2.0', id:null, error:{ code:-32700, message:'Parse error' } }));
      }
    });
    return;
  }
  res.writeHead(404, cors); res.end();
});

server.listen(PORT, '127.0.0.1', () => {
  console.log(JSON.stringify({ level:'INFO', server:SERVER_NAME, port:PORT, status:'STARTED', confirmationGate:'ACTIVE', timestamp:new Date().toISOString() }));
});
server.on('error', e => {
  console.error(JSON.stringify({ level:'ERROR', server:SERVER_NAME, error:e.message, timestamp:new Date().toISOString() }));
  process.exit(1);
});
