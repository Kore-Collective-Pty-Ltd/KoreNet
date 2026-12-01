export interface Rail {
  type: string;
  code: string;
}

export interface BankRecord {
  name: string;
  swift: string;
  region: string;
  country?: string;
  koreVaultId: string;
  rails: Rail[];
  integrationDate?: string;
}

export type TxState = "PENDING" | "LOCKED" | "SETTLED" | "FAILED" | "RETURNED";

export interface TxEvent {
  step: string;
  detail?: string;
}

export interface SettlementResult {
  txId: string;
  state: TxState;
  path: string[];
  beneficiaryAccount?: string;
  paymentReference?: string;
  fee: string;
  latencyMs: number;
  travelRuleRequired: boolean;
  collateralFilingRequired: boolean;
  failureReason?: string;
  events: TxEvent[];
}
