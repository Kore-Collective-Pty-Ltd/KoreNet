/**
 * Core Type Definitions for F.T.P. KoreGateway PASSPORT
 * 
 * This file contains the fundamental type definitions that form the backbone
 * of the KoreGateway PASSPORT system, including UFG structures, blockchain
 * interfaces, and quantum cryptography types.
 */

// =============================================================================
// UNIVERSAL FINANCIAL GRAMMAR (UFG) TYPES
// =============================================================================

export interface UFGPassport {
  ufgVersion: string;
  passport: {
    transactionId: string;
    timestamp: string; // ISO8601
    participants: {
      sender: KoreID;
      receiver: KoreID;
      intermediaries: KoreID[];
    };
    assets: {
      type: AssetType;
      amount: string; // Using string for precision with large numbers
      currency: string; // ISO4217 or ticker
      metadata: AssetMetadata;
    };
    compliance: {
      jurisdiction: ISO3166Country;
      regulations: string[];
      sanctions: Record<string, unknown>;
    };
    smartContract: {
      conditions: Record<string, unknown>;
      triggers: string[];
      escrow: boolean;
    };
  };
}

// =============================================================================
// IDENTITY AND AUTHENTICATION TYPES
// =============================================================================

export interface KoreID {
  id: string; // UUID v4
  type: "individual" | "institution" | "sovereign";
  credentials: {
    biometric: BiometricData;
    documents: Document[];
    certificates: Certificate[];
  };
  kycStatus: "pending" | "verified" | "rejected";
  amlRisk: "low" | "medium" | "high";
  jurisdiction: ISO3166Country;
  createdAt: Date;
  lastUpdated: Date;
}

export interface BiometricData {
  fingerprint: string; // encrypted hash
  faceId: string; // encrypted facial features
  voiceprint: string; // encrypted voice pattern
  retinalScan?: string; // optional
}

export interface Document {
  type: DocumentType;
  number: string;
  issuingAuthority: string;
  issuedDate: Date;
  expiryDate?: Date;
  digitalHash: string;
  verificationStatus: "pending" | "verified" | "invalid";
}

export interface Certificate {
  type: CertificateType;
  issuer: string;
  subject: string;
  serialNumber: string;
  validFrom: Date;
  validTo: Date;
  publicKey: string;
  signature: string;
}

export type DocumentType = 
  | "passport" 
  | "national_id" 
  | "drivers_license" 
  | "birth_certificate" 
  | "utility_bill" 
  | "bank_statement"
  | "business_registration"
  | "tax_id";

export type CertificateType = 
  | "identity" 
  | "institutional" 
  | "regulatory" 
  | "technical";

export type ISO3166Country = string; // ISO 3166-1 alpha-2 country codes

// =============================================================================
// ASSET AND TRANSACTION TYPES
// =============================================================================

export enum AssetType {
  FIAT = "fiat",
  CRYPTOCURRENCY = "crypto",
  CBDC = "cbdc",
  RWA_REAL_ESTATE = "rwa_real_estate",
  RWA_COMMODITY = "rwa_commodity",
  RWA_EQUITY = "rwa_equity",
  RWA_BOND = "rwa_bond"
}

export interface Asset {
  id: string;
  type: AssetType;
  symbol: string;
  name: string;
  decimals: number;
  totalSupply?: bigint;
  metadata: AssetMetadata;
  compliance: ComplianceRules;
}

export interface AssetMetadata {
  issuer: KoreID;
  custodian?: KoreID;
  underlyingAsset?: string;
  location?: GeographicCoordinate;
  certification?: Certificate[];
  additionalProperties?: Record<string, unknown>;
}

export interface GeographicCoordinate {
  latitude: number;
  longitude: number;
  accuracy?: number; // meters
}

export interface Transaction {
  id: string;
  ufgPassport: UFGPassport;
  status: TransactionStatus;
  route: SettlementRoute;
  fees: Fee[];
  timeline: TransactionEvent[];
  compliance: ComplianceCheck[];
  signatures: Signature[];
}

export enum TransactionStatus {
  INITIATED = "initiated",
  ROUTING = "routing",
  COMPLIANCE_CHECK = "compliance_check",
  EXECUTING = "executing",
  SETTLING = "settling",
  COMPLETED = "completed",
  FAILED = "failed",
  CANCELLED = "cancelled"
}

export interface SettlementRoute {
  nodes: LiquidityNode[];
  totalCost: bigint;
  estimatedTime: number; // milliseconds
  riskScore: number; // 0-100
}

export interface Fee {
  type: FeeType;
  amount: bigint;
  currency: string;
  paidBy: KoreID;
  recipient: KoreID;
}

export type FeeType = 
  | "transaction" 
  | "network" 
  | "compliance" 
  | "exchange" 
  | "custody";

export interface TransactionEvent {
  timestamp: Date;
  event: string;
  details: Record<string, unknown>;
  node?: string;
}

// =============================================================================
// QUANTUM CRYPTOGRAPHY TYPES
// =============================================================================

export interface QuantumSafeKeyPair {
  publicKey: PublicKey;
  privateKey: PrivateKey;
  algorithm: PQCAlgorithm;
  keySize: number;
  createdAt: Date;
  expiresAt?: Date;
}

export interface PublicKey {
  data: Uint8Array;
  format: KeyFormat;
  algorithm: PQCAlgorithm;
}

export interface PrivateKey {
  data: Uint8Array;
  format: KeyFormat;
  algorithm: PQCAlgorithm;
  encrypted: boolean;
}

export interface KeyShard {
  shardId: string;
  shardData: Uint8Array;
  threshold: number;
  totalShards: number;
  nodeId: string;
}

export enum PQCAlgorithm {
  CRYSTALS_KYBER = "crystals-kyber",
  CRYSTALS_DILITHIUM = "crystals-dilithium",
  FALCON = "falcon",
  SPHINCS_PLUS = "sphincs-plus"
}

export enum KeyFormat {
  RAW = "raw",
  PEM = "pem",
  DER = "der",
  JWK = "jwk"
}

export interface Signature {
  data: Uint8Array;
  algorithm: PQCAlgorithm;
  publicKey: PublicKey;
  timestamp: Date;
  signer: KoreID;
}

export interface ZKProof {
  proof: Uint8Array;
  publicInputs: Uint8Array;
  circuitType: ZKCircuitType;
  verifierKey: Uint8Array;
}

export enum ZKCircuitType {
  PLONK = "plonk",
  GROTH16 = "groth16",
  STARK = "stark"
}

// =============================================================================
// BLOCKCHAIN INTEGRATION TYPES
// =============================================================================

export interface BlockchainNetwork {
  id: string;
  name: string;
  type: BlockchainType;
  consensus: ConsensusType;
  nativeCurrency: string;
  rpcEndpoints: string[];
  explorerUrl: string;
  chainId: number;
  isTestnet: boolean;
}

export enum BlockchainType {
  EVM = "evm",
  SOLANA = "solana",
  COSMOS = "cosmos",
  BITCOIN = "bitcoin",
  OTHER = "other"
}

export enum ConsensusType {
  PROOF_OF_WORK = "proof_of_work",
  PROOF_OF_STAKE = "proof_of_stake",
  PROOF_OF_HISTORY = "proof_of_history",
  TENDERMINT = "tendermint",
  OTHER = "other"
}

export interface BlockchainTransaction {
  hash: string;
  blockNumber?: number;
  blockHash?: string;
  transactionIndex?: number;
  from: string;
  to: string;
  value: bigint;
  gasUsed?: bigint;
  gasPrice?: bigint;
  timestamp: Date;
  status: "pending" | "confirmed" | "failed";
  confirmations: number;
  network: BlockchainNetwork;
}

// =============================================================================
// LIQUIDITY AND ROUTING TYPES
// =============================================================================

export enum LiquidityTier {
  SOVEREIGN = 1,    // CBDCs, Central Bank reserves
  TRADITIONAL = 2,  // Commercial banks, SWIFT network
  DIGITAL = 3,      // Crypto exchanges, DeFi protocols
  RWA = 4          // Tokenized assets, commodity pools
}

export interface LiquidityPool {
  id: string;
  tier: LiquidityTier;
  assetType: string;
  totalLiquidity: bigint;
  availableLiquidity: bigint;
  reserveRatio: number;
  lastUpdated: Date;
  provider: KoreID;
}

export interface LiquidityNode {
  id: string;
  name: string;
  tier: LiquidityTier;
  pools: LiquidityPool[];
  fees: Fee[];
  latency: number; // milliseconds
  reliability: number; // 0-100
  compliance: ComplianceLevel;
}

export enum ComplianceLevel {
  BASIC = "basic",
  ENHANCED = "enhanced",
  INSTITUTIONAL = "institutional",
  SOVEREIGN = "sovereign"
}

// =============================================================================
// ORACLE AND IOT TYPES
// =============================================================================

export interface IoTDataFeed {
  sensorId: string;
  sensorType: SensorType;
  location: GeographicCoordinate;
  timestamp: Date;
  data: SensorReading;
  signature: Signature;
  certification: SensorCertification;
}

export enum SensorType {
  GPS = "gps",
  TEMPERATURE = "temperature",
  WEIGHT = "weight",
  HUMIDITY = "humidity",
  PRESSURE = "pressure",
  ACCELEROMETER = "accelerometer",
  RFID = "rfid",
  CAMERA = "camera"
}

export interface SensorReading {
  value: number;
  unit: string;
  accuracy: number;
  calibrationDate: Date;
}

export interface SensorCertification {
  certificationBody: string;
  certificateNumber: string;
  validFrom: Date;
  validTo: Date;
  standards: string[];
}

export interface OracleData {
  dataId: string;
  source: string;
  timestamp: Date;
  data: Record<string, unknown>;
  confidence: number; // 0-100
  signatures: Signature[];
}

// =============================================================================
// COMPLIANCE AND REGULATORY TYPES
// =============================================================================

export interface ComplianceRules {
  jurisdiction: ISO3166Country;
  regulations: RegulationRule[];
  sanctions: SanctionsRule[];
  reporting: ReportingRule[];
}

export interface RegulationRule {
  id: string;
  name: string;
  jurisdiction: ISO3166Country;
  type: RegulationType;
  requirements: string[];
  penalties: string[];
  effectiveDate: Date;
  expiryDate?: Date;
}

export enum RegulationType {
  KYC = "kyc",
  AML = "aml",
  SANCTIONS = "sanctions",
  TAX = "tax",
  LICENSING = "licensing",
  DATA_PROTECTION = "data_protection"
}

export interface SanctionsRule {
  listName: string;
  jurisdiction: ISO3166Country;
  entities: SanctionedEntity[];
  lastUpdated: Date;
}

export interface SanctionedEntity {
  id: string;
  name: string;
  type: "individual" | "entity" | "vessel" | "aircraft";
  identifiers: string[];
  reason: string;
  effectiveDate: Date;
}

export interface ReportingRule {
  type: ReportingType;
  threshold: bigint;
  timeframe: number; // hours
  authorities: string[];
  format: string;
}

export enum ReportingType {
  SAR = "sar", // Suspicious Activity Report
  CTR = "ctr", // Currency Transaction Report
  FBAR = "fbar", // Foreign Bank Account Report
  CRS = "crs" // Common Reporting Standard
}

export interface ComplianceCheck {
  id: string;
  type: RegulationType;
  status: ComplianceStatus;
  result: ComplianceResult;
  timestamp: Date;
  details: Record<string, unknown>;
}

export enum ComplianceStatus {
  PENDING = "pending",
  PASSED = "passed",
  FAILED = "failed",
  REQUIRES_REVIEW = "requires_review"
}

export interface ComplianceResult {
  approved: boolean;
  riskScore: number; // 0-100
  flags: ComplianceFlag[];
  recommendations: string[];
}

export interface ComplianceFlag {
  type: string;
  severity: "low" | "medium" | "high" | "critical";
  description: string;
  action: string;
}

// =============================================================================
// SWIFT INTEGRATION TYPES
// =============================================================================

export interface SWIFTMessage {
  messageType: string; // MT103, MT202, etc.
  senderBIC: string;
  receiverBIC: string;
  messageContent: string;
  timestamp: Date;
  reference: string;
  priority: SWIFTPriority;
}

export enum SWIFTPriority {
  URGENT = "urgent",
  NORMAL = "normal",
  SYSTEM = "system"
}

export interface ISO20022Message {
  messageType: string; // pacs.008, camt.053, etc.
  messageId: string;
  creationDateTime: Date;
  instructingAgent: string;
  instructedAgent: string;
  messageContent: Record<string, unknown>;
}

// =============================================================================
// SMART CONTRACT TYPES
// =============================================================================

export interface SmartContract {
  address: string;
  network: BlockchainNetwork;
  abi: ContractABI;
  bytecode: string;
  deployedAt: Date;
  version: string;
  verified: boolean;
}

export interface ContractABI {
  functions: ContractFunction[];
  events: ContractEvent[];
  constructor?: ContractFunction;
}

export interface ContractFunction {
  name: string;
  inputs: ContractParameter[];
  outputs: ContractParameter[];
  stateMutability: "pure" | "view" | "nonpayable" | "payable";
  type: "function" | "constructor" | "fallback" | "receive";
}

export interface ContractEvent {
  name: string;
  inputs: ContractParameter[];
  anonymous: boolean;
}

export interface ContractParameter {
  name: string;
  type: string;
  indexed?: boolean;
}

// =============================================================================
// SYSTEM MONITORING TYPES
// =============================================================================

export interface SystemMetrics {
  transactionMetrics: {
    totalTransactions: number;
    successfulTransactions: number;
    failedTransactions: number;
    averageProcessingTime: number;
    throughputPerSecond: number;
  };
  systemHealth: {
    cpuUtilization: number;
    memoryUtilization: number;
    diskUtilization: number;
    networkLatency: number;
    errorRate: number;
  };
  businessMetrics: {
    totalValueTransferred: bigint;
    uniqueActiveUsers: number;
    crossBorderTransactions: number;
    complianceViolations: number;
  };
}

export interface AlertConfig {
  metricName: string;
  warningThreshold: number;
  criticalThreshold: number;
  action: AlertAction;
}

export enum AlertAction {
  LOG = "log",
  EMAIL = "email",
  SMS = "sms",
  WEBHOOK = "webhook",
  AUTO_SCALE = "auto_scale",
  CIRCUIT_BREAKER = "circuit_breaker"
}

// =============================================================================
// API TYPES
// =============================================================================

export interface APIResponse<T = unknown> {
  success: boolean;
  data?: T;
  error?: APIError;
  timestamp: Date;
  requestId: string;
}

export interface APIError {
  code: string;
  message: string;
  details?: Record<string, unknown>;
}

export interface PaginatedResponse<T> extends APIResponse<T[]> {
  pagination: {
    page: number;
    limit: number;
    total: number;
    hasNext: boolean;
    hasPrevious: boolean;
  };
}

// =============================================================================
// CONFIGURATION TYPES
// =============================================================================

export interface SystemConfig {
  environment: "development" | "staging" | "production";
  security: SecurityConfig;
  blockchain: BlockchainConfig;
  compliance: ComplianceConfig;
  monitoring: MonitoringConfig;
}

export interface SecurityConfig {
  encryption: {
    algorithm: string;
    keySize: number;
  };
  authentication: {
    jwtSecret: string;
    sessionTimeout: number;
    mfaRequired: boolean;
  };
  rateLimiting: {
    windowMs: number;
    maxRequests: number;
  };
}

export interface BlockchainConfig {
  networks: BlockchainNetwork[];
  defaultNetwork: string;
  gasSettings: {
    maxGasPrice: bigint;
    gasMultiplier: number;
  };
}

export interface ComplianceConfig {
  defaultJurisdiction: ISO3166Country;
  strictMode: boolean;
  sanctions: {
    listsEnabled: string[];
    updateInterval: number;
  };
}

export interface MonitoringConfig {
  metricsEnabled: boolean;
  logLevel: "debug" | "info" | "warn" | "error";
  alerting: {
    enabled: boolean;
    channels: string[];
  };
}

// =============================================================================
// UTILITY TYPES
// =============================================================================

export type Prettify<T> = {
  [K in keyof T]: T[K];
} & {};

export type RequireAtLeastOne<T, Keys extends keyof T = keyof T> = 
  Pick<T, Exclude<keyof T, Keys>> & 
  {
    [K in Keys]-?: Required<Pick<T, K>> & Partial<Pick<T, Exclude<Keys, K>>>;
  }[Keys];

export type Optional<T, K extends keyof T> = Omit<T, K> & Partial<Pick<T, K>>;

export type DeepPartial<T> = {
  [P in keyof T]?: T[P] extends object ? DeepPartial<T[P]> : T[P];
};

export type NonEmptyArray<T> = [T, ...T[]];

// =============================================================================
// EXPORTS
// =============================================================================

// Re-export commonly used types for convenience
export type {
  UFGPassport,
  KoreID,
  Transaction,
  Asset,
  LiquidityNode,
  SmartContract,
  SystemMetrics,
  APIResponse
};