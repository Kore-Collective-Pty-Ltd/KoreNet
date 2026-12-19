// Canonical requirements only; never a transaction or deployment receipt.
export const DLT_CONTRACT = {
  "fixId": "ISO20022-DLT-UNIFIED-SETTLEMENT-001",
  "source": "unified_settlement/spec/iso20022_dlt_unified_settlement_001.json",
  "sourceBlob": "05e938be039845302984f4397f1e5f585d1ec421",
  "models": [
    "DLT_NATIVE_ASSET",
    "TOKENIZED_DEPOSIT",
    "TOKENIZED_SECURITY",
    "STABLECOIN",
    "CBDC",
    "DELIVERY_VERSUS_PAYMENT",
    "PAYMENT_VERSUS_PAYMENT"
  ],
  "networkEvidence": [
    "NETWORK_IDENTITY",
    "CHAIN_OR_LEDGER_ID",
    "ASSET_IDENTITY",
    "ISSUER_IDENTITY_WHEN_APPLICABLE",
    "SMART_CONTRACT_OR_NATIVE_ASSET_ID",
    "TOKEN_STANDARD_WHEN_APPLICABLE",
    "SETTLEMENT_FINALITY_RULE",
    "AUTHORIZED_GATEWAY_OR_CUSTODIAN"
  ],
  "finality": [
    "VALID_TRANSACTION",
    "EXPECTED_NETWORK",
    "EXPECTED_ASSET",
    "EXPECTED_AMOUNT",
    "EXPECTED_SOURCE",
    "EXPECTED_DESTINATION",
    "NO_REVERT",
    "NETWORK_FINALITY_SATISFIED"
  ],
  "externalEvidence": [
    "NETWORK_ID",
    "TRANSACTION_HASH_OR_LEDGER_REFERENCE",
    "ASSET_ID",
    "SETTLEMENT_AMOUNT",
    "SOURCE_ENDPOINT",
    "DESTINATION_ENDPOINT",
    "BLOCK_OR_LEDGER_REFERENCE",
    "SETTLEMENT_TIMESTAMP",
    "FINALITY_EVIDENCE",
    "EVIDENCE_HASH"
  ],
  "reconciliation": [
    "PAYMENT_ID",
    "END_TO_END_ID_WHEN_PRESENT",
    "UETR_WHEN_PRESENT",
    "NETWORK",
    "ASSET",
    "AMOUNT",
    "ORIGINATOR",
    "BENEFICIARY",
    "SOURCE_ENDPOINT",
    "DESTINATION_ENDPOINT",
    "TRANSACTION_REFERENCE"
  ],
  "dvp": [
    "SECURITY_LEG_FINAL",
    "CASH_LEG_FINAL",
    "DELIVERY_AMOUNT_MATCH",
    "PAYMENT_AMOUNT_MATCH",
    "COUNTERPARTIES_MATCH",
    "RECONCILIATION_MATCHED"
  ],
  "pvp": [
    "FIRST_PAYMENT_LEG_FINAL",
    "SECOND_PAYMENT_LEG_FINAL",
    "CURRENCIES_OR_ASSETS_MATCH",
    "AMOUNTS_MATCH_EXPECTED_TERMS",
    "COUNTERPARTIES_MATCH",
    "RECONCILIATION_MATCHED"
  ],
  "bridge": [
    "SOURCE_CHAIN_TRANSACTION",
    "BRIDGE_ACCEPTANCE",
    "DESTINATION_CHAIN_TRANSACTION",
    "SOURCE_FINALITY",
    "DESTINATION_FINALITY",
    "ASSET_MAPPING",
    "AMOUNT_RECONCILIATION"
  ],
  "settled": [
    "BENEFICIARY_VERIFIED",
    "COMPLIANCE_APPROVED",
    "AUTHORIZED_ROUTE",
    "DLT_FINALITY_CONFIRMED",
    "EXTERNAL_SETTLEMENT_EVIDENCE_VERIFIED",
    "KORELEDGER_ENTRY_PRESENT",
    "RECONCILIATION_MATCHED"
  ]
} as const;
export const SETTLEMENT_EVIDENCE_REQUIREMENTS = {
  classification: 'SOURCE_CANDIDATE_REQUIREMENTS',
  authority: {
    CoreLedger: 'Authorized instruction and internal accounting reference',
    TRN: 'Route-reported transport progress',
    RTN: 'Institution-authenticated return evidence matched to the instruction',
    Ingestion: 'Scope-bound authentication, immutable capture and replay conflict detection',
    Oracle: 'Evidence integrity and independent provenance verification',
    PCF: 'Confirmation lifecycle and source correlation',
    LedgerTruth: 'Evidence-backed state and contradiction handling',
    LedgerFinality: 'Finality assessment under the applicable settlement rules',
    ULL: 'Liquidity and ledger reconciliation',
    Sentinel: 'Missing evidence and discrepancy monitoring',
    FlightRecorder: 'Immutable history with source event IDs',
    'UV/OmniView': 'Read-only presentation and distribution of ledger visibility',
  },
  candidateFeed: {
    coverage: 'Scoped inward confirmations only',
    scope: ['tenantId', 'reportingBankBic'],
    availableCorrelation: ['UETR', 'source message type', 'source payload digest'],
    origin: 'Institution-scoped HMAC assertion from the configured reporting bank',
    deduplication: 'Use eventId and an independently stored cursor per authorized bank',
    disposition: 'CAPTURED_FOR_VERIFICATION',
    consumers: 'DOWNSTREAM_WIRING_UNVERIFIED',
    recordAccess: 'INSTITUTIONAL_BACKEND_ONLY',
  },
  requiredCorrelation: [
    'tenant', 'authorized institution', 'KoreID', 'UETR', 'correlation ID',
    'immutable instruction reference', 'route ID', 'source event ID', 'source timestamp',
  ],
  operationalAuthority: 'EVIDENCE_AND_VISIBILITY_ONLY',
} as const;

export function finalityRequirements() {
  return {classification:'REPOSITORY_REQUIREMENTS',dlt:DLT_CONTRACT, settlementEvidence:SETTLEMENT_EVIDENCE_REQUIREMENTS,
    stages:['TRN_AUTHORIZED_INSTRUCTION','RAIL_ACCEPTANCE','NETWORK_OR_RAIL_FINALITY','DESTINATION_POSTING','RTN_AUTHENTICATED_EVIDENCE','LEDGER_RECONCILIATION','LEDGER_TRUTH_CONVERGENCE'],
    invariants:['DLT consensus is not bank posting','An upstream digest is not a signature','All applicable legs must be final','No finality on contradictory references or economics','Unknown outcomes require reconciliation, not automatic replay','No spendability assertion without authorized destination evidence'],
    decision:'NOT_ASSESSED'};
}
export async function finalityOverview(corrId:string,read:(name:string,correlationId:string)=>Promise<unknown>) {
  const names=['atomic.health','atomic.metrics','ledger.finality','ledger.reporting','ledger.truth','liquidity.status','sentinel.health','nodedesk.management','bridges.health'];
  const sections: Array<{name:string;status:string;result?:unknown}>=[];
  for(let i=0;i<names.length;i+=4){
    const batch=names.slice(i,i+4);
    const responses=await Promise.allSettled(batch.map(name=>read(name,corrId)));
    responses.forEach((r,j)=>sections.push(r.status==='fulfilled'?{name:batch[j],status:'RESPONSE_RECEIVED',result:r.value}:{name:batch[j],status:'UNAVAILABLE'}));
  }
  return {correlationId:corrId,sections,requirements:finalityRequirements(),transactionFinality:'NOT_ASSESSED',note:'Operational observations are not independently authenticated transaction evidence; no settlement or posting inferred.'};
}
