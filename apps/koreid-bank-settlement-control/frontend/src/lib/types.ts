<<<<<<< HEAD
/** API contract types shared with the KoreID Bank Settlement Control backend module. */

export type OverallStatus = 'SUCCESS' | 'FAILED' | 'PARTIAL' | 'PENDING' | 'REJECTED';

export interface AccountResult {
  resolved: boolean;
  accountIdentifierMasked: string;
  bankName: string;
  eligible: boolean;
  uetr?: string | null;
}

export interface SettlementResult {
  status: string;
  timestampUtc?: string | null;
  amount?: string | null;
  currency?: string | null;
  settlementReference?: string | null;
  bankSearchableReference?: string | null;
  correlationId?: string | null;
  rawResponse?: unknown;
}

export interface ResyncResult {
  status: string;
  timestampUtc?: string | null;
  targetAccountMasked?: string | null;
  correlationId?: string | null;
  rawResponse?: unknown;
}

export interface Pacs028Result {
  status: string;
  supported: boolean;
  messageId?: string | null;
  investigationReference?: string | null;
  timestampUtc?: string | null;
  bankOrNetworkResponse?: string | null;
  rawResponse?: unknown;
}

export interface BankAcknowledgementResult {
  status: string;
  timestampUtc?: string | null;
  bankReference?: string | null;
  bankSearchableReference?: string | null;
  responseCode?: string | null;
  responseMessage?: string | null;
  rawBankIssuedResponse?: unknown;
}

export interface ReconciliationResult {
  status: string;
  paymentConfirmationStatus?: string | null;
  confirmationReference?: string | null;
  confirmationTimestampUtc?: string | null;
  matchResult?: string | null;
  matchedAmount?: string | null;
  matchedCurrency?: string | null;
  exceptionReason?: string | null;
  pendingRowInserted?: boolean;
  rawResponse?: unknown;
}

export interface AuditResult {
  auditRecordId?: string | null;
  immutableEventId?: string | null;
  requestTimestampUtc: string;
  completionTimestampUtc?: string | null;
  sovereignOverrideApplied?: boolean;
  sovereignAuthorityTier?: string | null;
}

export interface SettlementError {
  step: string;
  code: string;
  message: string;
  rawResponse?: unknown;
}

export interface ForceBankSettlementResponse {
  koreId: string;
  requestedBy: string;
  bankRequestReference: string;
  idempotencyKey: string;
  correlationId: string;
  causationId?: string | null;
  overallStatus: OverallStatus;
  account: AccountResult;
  settlement: SettlementResult;
  resync: ResyncResult;
  pacs028: Pacs028Result;
  bankAcknowledgement: BankAcknowledgementResult;
  reconciliation: ReconciliationResult;
  audit: AuditResult;
  errors?: SettlementError[];
}

export interface ForceBankSettlementRequest {
  koreId: string;
  bankRequestReference: string;
  bankName: string;
  settlementRail: string;
  accountIdentifier?: string;
  operatorNotes: string;
  forceResettle: boolean;
  forceResync: boolean;
  syncToLinkedBankAccount: boolean;
  pacs028NudgeRequired: boolean;
  paymentConfirmationReconciliationRequired: boolean;
  requestedBy: string;
  requestedAtUtc: string;
  idempotencyKey: string;
  correlationId: string;
  sovereignOverride: boolean;
}

export interface SettlementRail {
  id: string;
  name: string;
  status?: string | null;
  corridor?: string | null;
}

export interface SettlementRailCatalogue {
  status: string;
  correlationId: string;
  rails: SettlementRail[];
  count?: number;
}

export interface BankConfirmationSlipResult {
  koreId: string;
  correlationId: string;
  status: string;
  bankReference?: string | null;
  bankSearchableReference?: string | null;
  settlementReference?: string | null;
  confirmationTimestampUtc?: string | null;
  documentContentType?: string | null;
  documentBase64?: string | null;
  rawBankIssuedResponse?: unknown;
  sovereignOverrideApplied?: boolean;
}

export interface RetrieveBankConfirmationRequest {
  koreId: string;
  bankRequestReference: string;
  bankName: string;
  settlementReference?: string;
  uetr?: string;
  requestedBy: string;
  correlationId: string;
  sovereignOverride: boolean;
}
=======
/** API contract types shared with the KoreID Bank Settlement Control backend module. */

export type OverallStatus = 'SUCCESS' | 'FAILED' | 'PARTIAL' | 'PENDING' | 'REJECTED';

export interface AccountResult {
  resolved: boolean;
  accountIdentifierMasked: string;
  bankName: string;
  eligible: boolean;
  uetr?: string | null;
}

export interface SettlementResult {
  status: string;
  timestampUtc?: string | null;
  amount?: string | null;
  currency?: string | null;
  settlementReference?: string | null;
  bankSearchableReference?: string | null;
  correlationId?: string | null;
  rawResponse?: unknown;
}

export interface ResyncResult {
  status: string;
  timestampUtc?: string | null;
  targetAccountMasked?: string | null;
  correlationId?: string | null;
  rawResponse?: unknown;
}

export interface Pacs028Result {
  status: string;
  supported: boolean;
  messageId?: string | null;
  investigationReference?: string | null;
  timestampUtc?: string | null;
  bankOrNetworkResponse?: string | null;
  rawResponse?: unknown;
}

export interface BankAcknowledgementResult {
  status: string;
  timestampUtc?: string | null;
  bankReference?: string | null;
  bankSearchableReference?: string | null;
  responseCode?: string | null;
  responseMessage?: string | null;
  rawBankIssuedResponse?: unknown;
}

export interface ReconciliationResult {
  status: string;
  paymentConfirmationStatus?: string | null;
  confirmationReference?: string | null;
  confirmationTimestampUtc?: string | null;
  matchResult?: string | null;
  matchedAmount?: string | null;
  matchedCurrency?: string | null;
  exceptionReason?: string | null;
  pendingRowInserted?: boolean;
  rawResponse?: unknown;
}

export interface AuditResult {
  auditRecordId?: string | null;
  immutableEventId?: string | null;
  requestTimestampUtc: string;
  completionTimestampUtc?: string | null;
  sovereignOverrideApplied?: boolean;
  sovereignAuthorityTier?: string | null;
}

export interface SettlementError {
  step: string;
  code: string;
  message: string;
  rawResponse?: unknown;
}

export interface ForceBankSettlementResponse {
  koreId: string;
  requestedBy: string;
  bankRequestReference: string;
  idempotencyKey: string;
  correlationId: string;
  causationId?: string | null;
  overallStatus: OverallStatus;
  account: AccountResult;
  settlement: SettlementResult;
  resync: ResyncResult;
  pacs028: Pacs028Result;
  bankAcknowledgement: BankAcknowledgementResult;
  reconciliation: ReconciliationResult;
  audit: AuditResult;
  errors?: SettlementError[];
}

export interface ForceBankSettlementRequest {
  koreId: string;
  bankRequestReference: string;
  bankName: string;
  settlementRail: string;
  accountIdentifier?: string;
  operatorNotes: string;
  forceResettle: boolean;
  forceResync: boolean;
  syncToLinkedBankAccount: boolean;
  pacs028NudgeRequired: boolean;
  paymentConfirmationReconciliationRequired: boolean;
  requestedBy: string;
  requestedAtUtc: string;
  idempotencyKey: string;
  correlationId: string;
  sovereignOverride: boolean;
}

export interface SettlementRail {
  id: string;
  name: string;
  status?: string | null;
  corridor?: string | null;
}

export interface SettlementRailCatalogue {
  status: string;
  correlationId: string;
  rails: SettlementRail[];
  count?: number;
}

export interface BankConfirmationSlipResult {
  koreId: string;
  correlationId: string;
  status: string;
  bankReference?: string | null;
  bankSearchableReference?: string | null;
  settlementReference?: string | null;
  confirmationTimestampUtc?: string | null;
  documentContentType?: string | null;
  documentBase64?: string | null;
  rawBankIssuedResponse?: unknown;
  sovereignOverrideApplied?: boolean;
}

export interface RetrieveBankConfirmationRequest {
  koreId: string;
  bankRequestReference: string;
  bankName: string;
  settlementReference?: string;
  uetr?: string;
  requestedBy: string;
  correlationId: string;
  sovereignOverride: boolean;
}
>>>>>>> origin/main
