import {
  acquireH2hAccessToken,
  DECIMAL,
  H2hTransportConfig,
  HttpsRequest,
  loadH2hTransportConfig,
  nodeHttpsRequest,
  requiredObject,
  requiredString,
  SHA256,
  sha256Hex,
  submitH2hJson,
  UUID_V4,
} from './h2hTransport';

export const STB_PAIN001_INNOVATORS_RUNBOOK_ID = 'RB-STB-PAIN001-INNOVATORS-2720M-ZAR-001';
export const STB_H2H_TENANT = 'standardbank@korenet.cloud' as const;
const EXPECTED_AMOUNT = '2720007000.00';
const EXPECTED_CURRENCY = 'ZAR';
const EXPECTED_CREDITOR_ACCOUNT = '020739273';
const BIC = 'SBZAZAJJ';
const ENV_PREFIX = 'STANDARD_BANK_H2H_';

export type StbPain001InnovatorsResult = {
  status: 'COMPLETED';
  runbookId: typeof STB_PAIN001_INNOVATORS_RUNBOOK_ID;
  correlationId: string;
  executedAt: string;
  verificationOnly: false;
  movementExecuted: false;
  bankInstructionSent: true;
  paymentOrSettlementTriggered: true;
  executionStatus: 'SUBMITTED_PENDING_BANK_STATUS';
  tenant: typeof STB_H2H_TENANT;
  uetr: string;
  endToEndId: string;
  messageId: string;
  bankPaymentId: string;
  bankStatus: string;
  instructionHash: string;
};

type ExecuteOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
  config?: H2hTransportConfig;
  request?: HttpsRequest;
};

export function loadStbH2HConfig(): H2hTransportConfig {
  return loadH2hTransportConfig(ENV_PREFIX, {
    scopeDefault: 'payments accounts host_to_host',
    tokenEndpointEnv: `${ENV_PREFIX}AUTH_URL`,
    paymentPathDefault: '/host-to-host/iso20022/pain001',
    armedEnv: `${ENV_PREFIX}ARMED`,
  });
}

export async function executeStbPain001Innovators(options: ExecuteOptions): Promise<StbPain001InnovatorsResult> {
  const { parameters, correlationId } = options;
  const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
  if (intent['runbookId'] !== STB_PAIN001_INNOVATORS_RUNBOOK_ID) throw new Error('executionIntentObject.runbookId mismatch');
  if (intent['requestedAction'] !== 'SUBMIT_STB_PAIN001_INNOVATORS') {
    throw new Error('executionIntentObject.requestedAction must be SUBMIT_STB_PAIN001_INNOVATORS');
  }
  if (intent['verificationOnly'] === true) throw new Error('executionIntentObject.verificationOnly must not be true');

  const tenant = requiredString(parameters['tenant'], 'tenant');
  if (tenant.toLowerCase() !== STB_H2H_TENANT) throw new Error(`tenant must be ${STB_H2H_TENANT}`);
  const uetr = requiredString(parameters['uetr'], 'uetr');
  const endToEndId = requiredString(parameters['endToEndId'], 'endToEndId');
  const messageId = requiredString(parameters['messageId'], 'messageId');
  const amount = requiredString(parameters['amount'], 'amount');
  const currency = requiredString(parameters['currency'], 'currency').toUpperCase();
  const requestedExecutionDate = requiredString(parameters['requestedExecutionDate'], 'requestedExecutionDate');
  const debtorAccount = requiredString(parameters['debtorAccount'], 'debtorAccount');
  const creditorAccount = requiredString(parameters['creditorAccount'], 'creditorAccount');
  const contractSha256 = requiredString(parameters['contractSha256'], 'contractSha256').toLowerCase();
  const invoiceSha256 = requiredString(parameters['invoiceSha256'], 'invoiceSha256').toLowerCase();
  const pain001Xml = requiredString(parameters['pain001Xml'], 'pain001Xml');
  const pain001Sha256 = requiredString(parameters['pain001Sha256'], 'pain001Sha256').toLowerCase();

  if (!UUID_V4.test(uetr)) throw new Error('uetr must be an RFC 4122 UUID v4');
  if (!DECIMAL.test(amount) || amount !== EXPECTED_AMOUNT) {
    throw new Error(`amount must equal ${EXPECTED_AMOUNT} exactly; any rounding or adjustment is rejected`);
  }
  if (currency !== EXPECTED_CURRENCY) throw new Error(`currency must be ${EXPECTED_CURRENCY}`);
  if (creditorAccount !== EXPECTED_CREDITOR_ACCOUNT) {
    throw new Error(`creditorAccount must equal ${EXPECTED_CREDITOR_ACCOUNT} at branch 011842`);
  }
  // The contract and invoice are bank-supplied documents; only their digests are carried.
  if (!SHA256.test(contractSha256)) throw new Error('contractSha256 must be a SHA-256 digest');
  if (!SHA256.test(invoiceSha256)) throw new Error('invoiceSha256 must be a SHA-256 digest');
  if (!SHA256.test(pain001Sha256)) throw new Error('pain001Sha256 must be a SHA-256 digest');
  if (sha256Hex(pain001Xml) !== pain001Sha256) throw new Error('pain001Sha256 does not match pain001Xml');

  const config = options.config ?? loadStbH2HConfig();
  if (config.allowedHosts.length === 0) throw new Error(`${ENV_PREFIX}ALLOWED_HOSTS is empty`);
  const request = options.request ?? nodeHttpsRequest;
  const accessToken = await acquireH2hAccessToken(config, request);

  const instructionHash = sha256Hex(JSON.stringify({
    tenant: STB_H2H_TENANT, uetr, endToEndId, messageId,
    amount, currency, debtorAccount, creditorAccount, requestedExecutionDate,
    contractSha256, invoiceSha256, pain001Sha256,
  }));
  const responseJson = await submitH2hJson(config, request, {
    tenant: STB_H2H_TENANT,
    channel: 'STANDARD_BANK_HOST_TO_HOST',
    messageType: 'pain.001.001.09',
    uetr,
    endToEndId,
    messageId,
    debtorBic: BIC,
    debtorAccount,
    creditorBic: BIC,
    creditorAccount,
    amount,
    currency,
    requestedExecutionDate,
    chargeBearer: 'DEBT',
    supportingDocumentSha256: { contract: contractSha256, invoice: invoiceSha256 },
    iso20022Xml: pain001Xml,
    idempotencyKey: uetr,
    instructionHash,
  }, { accessToken, correlationId, uetr, tenant: STB_H2H_TENANT });

  // Receipt acknowledgement is not acceptance and not settlement; the bank's own
  // paymentId must come back or the outcome is UNKNOWN — never synthesised.
  const bankPaymentId = requiredString(responseJson['paymentId'] ?? responseJson['payment_id'], 'Standard Bank acknowledgment paymentId');
  const bankStatus = requiredString(responseJson['status'], 'Standard Bank acknowledgment status');

  return {
    status: 'COMPLETED', runbookId: STB_PAIN001_INNOVATORS_RUNBOOK_ID, correlationId,
    executedAt: new Date().toISOString(), verificationOnly: false, movementExecuted: false,
    bankInstructionSent: true, paymentOrSettlementTriggered: true,
    executionStatus: 'SUBMITTED_PENDING_BANK_STATUS', tenant: STB_H2H_TENANT,
    uetr, endToEndId, messageId, bankPaymentId, bankStatus, instructionHash,
  };
}
